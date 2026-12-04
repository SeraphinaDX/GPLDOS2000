# SPDX-License-Identifier: GPL-3.0-only
"""Export the exclusive-create helper missed by the shared indirect dispatcher."""
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    base=ROOT/'build/pcdos-kernel-call5-recovery-v1'
    out=ROOT/'build/pcdos-kernel-exclusive-helper-v1';out.mkdir(exist_ok=True)
    source=(ROOT/'IBMDOS.COM').read_bytes()
    assert int.from_bytes(source[0x3e1e-0x3d60+2*0x5b:0x3e20-0x3d60+2*0x5b],'little')==0xac5a
    assert source[0xac5a-0x3d60:0xac61-0x3d60].hex()=='51b94d68e91bff'
    assert source[0x684d-0x3d60:0x6852-0x3d60].hex()=='b401e934ff'
    passes=[]
    for record in json.loads((base/'manifest.json').read_text())['passes']:
        label=record['region'];d=out/label;d.mkdir();(d/'project').mkdir()
        cmd=list(record['command']);i=cmd.index('DosWholeProgram.java')+1
        shutil.copyfile(Path(cmd[cmd.index('-import')+1]),d/'kernel.bin')
        (d/'seeds.txt').write_text(Path(cmd[i+4]).read_text()+'684d\n')
        cmd[1]=str(d/'project');cmd[cmd.index('-import')+1]=str(d/'kernel.bin')
        cmd[i]=str(d/'analysis');cmd[i+4]=str(d/'seeds.txt')
        shutil.copyfile(ROOT/'research/ghidra/DosWholeProgram.java',d/'analysis-script.java')
        with (d/'console.log').open('w') as log:
            result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
        assert result.returncode==0
        passes.append(dict(region=label,command=cmd,summary=(d/'analysis/summary.txt').read_text()))
        print(label,passes[-1]['summary'],flush=True)
    shutil.copyfile(Path(__file__),out/'analysis-builder.py')
    report=dict(status='exclusive-create helper exported in both kernel layouts',source_sha256=sha(ROOT/'IBMDOS.COM'),
        baseline_manifest_path=str((base/'manifest.json').relative_to(ROOT)),baseline_manifest_sha256=sha(base/'manifest.json'),
        entry=0x684d,dispatch_entry=0xac5a,interrupt_service=0x5b,passes=passes,
        limitations=['Whole exports retain prior seeds; body deltas and losses must be checked before integration',
            'Source helper sets AH1 then branches6786, bypassing XOR AH,AH at6784; full exclusive-create semantics remain open'])
    (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main()
