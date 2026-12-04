# SPDX-License-Identifier: GPL-3.0-only
"""Export both static IBMBIO load views; vendor output is research material."""
import argparse,hashlib,json,os,subprocess,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    p.add_argument('--view',choices=['loader','resident','init','init-high'],required=True)
    p.add_argument('--extra-seed',type=lambda s:int(s,0),action='append',default=[]);a=p.parse_args()
    out=a.output.resolve();out.mkdir();source=ROOT/'IBMBIO.COM';before=sha(source)
    data=source.read_bytes();start,end=({'loader':(0,0x5a6),'resident':(0x5a6,len(data)),
                                      'init':(0x44e6,len(data)),
                                      'init-high':(0x44e6,len(data))})[a.view]
    cs='8e66' if a.view=='init-high' else '0464' if a.view=='init' else '0070'
    binary=out/'view.bin';binary.write_bytes(data[start:end])
    seeds=([0x4f3] if a.view=='init-high' else [0x269,0x419] if a.view=='init' else [0,0x138,0x238] if a.view=='loader' else
           [0,0x15f1,0x5b1,0x5bc,0x5c1,0x5c8,0x5cf,0x5d6,0x5dd,0x5e3,0x5e9,0x5ef,0x5f5,0x5fa,0x648,0x688,0x6f4,0x734,0x22bd])
    seeds=sorted(set(seeds+a.extra_seed));assert all(0<=n<end-start for n in seeds)
    seedfile=out/'seeds.txt';seedfile.write_text(''.join(f'{n:04x}\n' for n in seeds))
    script=ROOT/'research/ghidra/DosWholeProgram.java';project=out/'project';project.mkdir()
    shutil.copyfile(Path(__file__),out/'builder.py');shutil.copyfile(script,out/'analysis-script.java')
    cmd=['/opt/ghidra/support/analyzeHeadless',str(project),'Bio'+a.view,
         '-import',str(binary),'-loader','BinaryLoader','-loader-baseAddr',cs+':0000',
         '-processor','x86:LE:16:CapturedDOSFlags','-cspec','dos-interrupt','-noanalysis',
         '-scriptPath',str(script.parent),'-postScript',script.name,str(out/'analysis'),
         cs,'-',f'{len(data[start:end]):x}',str(seedfile),'-','-','-','-','0000','-','-','returning-swi']
    manifest=dict(status='export running',source='IBMBIO.COM',source_sha256=before,
        view=a.view,file_range=[start,end],mapping=f'Static load view at{cs}:0000; original file bytes, not patched runtime bytes',
        view_sha256=sha(binary),script_sha256=sha(script),builder_sha256=sha(__file__),command=cmd,
        limitations=['Boot loader and resident tail are distinct load views; later relocation/fixups/overlays remain unresolved',
                     'Seed-driven whole-view export does not establish complete functions/indirect targets/code-data recovery',
                     'Initial DS/SS intentionally unknown; returning-interrupt model has register/FLAGS limitations'])
    if a.view in ['init','init-high']:
        capture=ROOT/'build/pcdos-kernel-boot-handoff-v3';m=json.loads((capture/'manifest.json').read_text())
        ram=(capture/'ram.bin').read_bytes();assert sha(capture/'ram.bin')==m['ram_sha256']
        observed=ram[int(cs,16)*16:int(cs,16)*16+len(data[start:end])]
        differences=[dict(offset=i,original=x,observed=y) for i,(x,y) in enumerate(zip(data[start:end],observed,strict=True)) if x!=y]
        if a.view=='init':assert len(differences)==8
        assert observed[0x4f3:0x50f]==data[start+0x4f3:start+0x50f]
        manifest['mapping_evidence']=dict(capture_manifest_sha256=sha(capture/'manifest.json'),
            ram_sha256=m['ram_sha256'],compared_bytes=len(observed),differences=differences,
            limitations=['Verified snapshot is at later kernel handoff; eight byte differences are retained without assuming all causes'])
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    with (out/'console.log').open('x') as log:
        result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,
            env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
    assert sha(source)==before
    summary=out/'analysis/summary.txt';inventory=out/'analysis/functions.csv'
    manifest.update(status='export finished; recovery incomplete' if result.returncode==0 and inventory.exists() else 'decompilation failed',
        returncode=result.returncode,console_sha256=sha(out/'console.log'),
        summary=summary.read_text() if summary.exists() else None,
        exported_files_sha256={str(f.relative_to(out)):sha(f) for f in (out/'analysis').rglob('*') if f.is_file()})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(manifest['status']);print(manifest['summary'])
    if manifest['status']=='decompilation failed':raise SystemExit(1)

if __name__=='__main__':main()
