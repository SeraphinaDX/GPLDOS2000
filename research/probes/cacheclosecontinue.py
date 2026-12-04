# SPDX-License-Identifier: GPL-3.0-only
"""Build original close continuation after cached-data failure, in isolation."""
import hashlib,json,pathlib,shutil,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
DEST=ROOT/'build/candidates/primary-cache-close-continue'


def main():
    assert not DEST.exists(),'Preserve prior experiment'
    source=ROOT/'build/candidates/primary-absolute-cache-overlay';shutil.copytree(source,DEST,symlinks=True)
    p=DEST/'src/fileclock.inc';s=p.read_text();old='''    # A truncated file still publishes both FAT copies and its directory
    # after a failed cached-data write, retaining the first failure.
    test byte ptr [di+27],8
    jz file_clock_close_error
''';assert old in s
    s=s.replace(old,'''    # PC DOS attempts metadata publication after failed data writeback even
    # for an existing untruncated file. Retain the failed-close indication.
''',1);p.write_text(s)
    subprocess.run(['as','--32','-o','build/kernel.o','src/kernel.s'],cwd=DEST,check=True)
    subprocess.run(['ld','-T','src/kernel.ld','-o','build/kernel.bin','build/kernel.o'],cwd=DEST,check=True)
    subprocess.run([str(ROOT/'build/mkimage'),'@'+str(ROOT/'tools/image.lst')],cwd=DEST/'build',check=True)
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    (DEST/'build/close-continue-manifest.json').write_text(json.dumps({'source_kernel_sha256':sha(source/'build/kernel.bin'),'kernel_sha256':sha(DEST/'build/kernel.bin'),'kernel_bytes':(DEST/'build/kernel.bin').stat().st_size,'scope':'Continue directory update after data flush fails; BIOS retry policy unchanged; candidate not promoted','sha256':{str(f.relative_to(ROOT)):sha(f) for f in [pathlib.Path(__file__).resolve(),p,DEST/'build/gpldos.img']}},indent=2)+'\n')


if __name__=='__main__':main()
