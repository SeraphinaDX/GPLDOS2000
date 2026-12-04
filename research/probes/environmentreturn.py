# SPDX-License-Identifier: GPL-3.0-only
"""Observe PROMPT lookup's flags and register results in two native fixtures."""
import argparse
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.mkdir(exist_ok=False)
    source=ROOT/'images/pcdos2000/disk01.img';original=source.read_bytes();results=[]
    for name,present,batch in [('present',True,b'@ECHO OFF\r\nPROMPT ABI-VALUE-$P$G\r\n'),('absent',False,b'@ECHO OFF\r\nSET PROMPT=\r\n')]:
        case=out/name;case.mkdir();disk=Fat12(original)
        for filename,data in [('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',batch)]:disk.replace(filename,data)
        image=case/'probe.img';image.write_bytes(disk.data);(case/'AUTOEXEC.BAT').write_bytes(batch)
        checkpoints=[dict(name='before',physical=0x973b3,prefix_hex='e8aa05'),dict(name='after',physical=0x973b6,prefix_hex='7206')]
        (case/'checkpoints.json').write_text(json.dumps(checkpoints,indent=2)+'\n')
        subprocess.run(['python3',str(ROOT/'research/probes/capturebootstages.py'),'--output',str(case/'capture'),'--checkpoints',str(case/'checkpoints.json'),'--image',str(image)],check=True)
        capture=json.loads((case/'capture/manifest.json').read_text());assert capture['status']=='all declared boot checkpoints captured'
        before,after=[row['registers'] for row in capture['checkpoints']]
        assert before['eip']==0x2033 and after['eip']==0x2036 and before['cs']==after['cs']==before['ds']
        assert before['esp']==after['esp'] and before['ss']==after['ss']
        assert bool(after['eflags']&1)==(not present)
        ram=(case/'capture/after/ram.bin').read_bytes();assert sha(case/'capture/after/ram.bin')==capture['checkpoints'][1]['ram_sha256']
        pointer=(after['es']&0xffff)*16+(after['edi']&0xffff)
        tail=ram[pointer:pointer+512];value=tail.split(b'\0',1)[0]
        if present:assert value==b'ABI-VALUE-$P$G'
        else:assert value==b''
        results.append(dict(name=name,present=present,before=before,after=after,
                            carry=after['eflags']&1,zero=(after['eflags']>>6)&1,
                            value_hex=value.hex(),capture_manifest_sha256=sha(case/'capture/manifest.json')))
    assert source.read_bytes()==original
    report=dict(status='native PROMPT environment return cases observed',source_sha256=sha(ROOT/'COMMAND.COM'),
                source_image_sha256=hashlib.sha256(original).hexdigest(),cases=results,
                limitations=['ASCII PROMPT present/absent in a primary shell; other names, empty stored values, DBCS and error paths remain open','Observed result registers do not by themselves establish every clobber or preservation invariant'])
    (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['status']);print([(c['name'],c['carry'],c['zero'],c['after']['es'],c['after']['edi']) for c in results])


if __name__=='__main__':main()
