# SPDX-License-Identifier: GPL-3.0-only
"""Rebuild the isolated integrated kernel and development floppy from source."""
import hashlib,json,pathlib,shutil,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parents[2]


def main():
    destination=pathlib.Path(sys.argv[1]).resolve()
    assert not destination.exists(),'Choose a new directory to preserve existing evidence'
    patch=pathlib.Path(sys.argv[2]).resolve() if len(sys.argv)>2 else ROOT/'research/probes/integrated-cache-shell-v4.patch'
    subprocess.run([sys.executable,str(ROOT/'research/probes/replayabsolute.py'),str(destination),str(patch)],check=True)
    for name in ['tools','tests']:shutil.copytree(ROOT/name,destination/name)
    shutil.copy2(ROOT/'Makefile',destination/'Makefile')
    with (destination/'Makefile').open('a') as file:file.write('\n# Include isolated kernel modules in rebuild dependencies.\nbuild/kernel.o: $(wildcard src/*.inc)\n')
    kernel=(destination/'build/kernel.bin').read_bytes()
    with (destination/'build/native-build.log').open('w') as log:subprocess.run(['make','all'],cwd=destination,stdout=log,stderr=subprocess.STDOUT,check=True)
    assert (destination/'build/kernel.bin').read_bytes()==kernel
    sys.path.insert(0,str(ROOT/'tests'))
    from reference import Fat12
    disk=Fat12((destination/'build/gpldos.img').read_bytes())
    assert disk.read('COMMAND.COM')==(destination/'build/command.com').read_bytes()
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    files=[pathlib.Path(__file__).resolve(),patch,ROOT/'Makefile',destination/'Makefile',destination/'build/kernel.bin',destination/'build/command.com',destination/'build/gpldos.img',destination/'build/native-build.log']
    report={'status':'Development candidate only; not promoted or complete diagnostic/setup distribution','kernel_bytes':len(kernel),'kernel_limit':57344,'packaged_command_matches':True,'sha256':{str(p):sha(p) for p in files}}
    (destination/'build/integrated-manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Built isolated development image',destination/'build/gpldos.img')


if __name__=='__main__':main()
