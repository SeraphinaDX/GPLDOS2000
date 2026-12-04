# SPDX-License-Identifier: GPL-3.0-only
"""Compare the clone's BREAK/VERIFY output and shell state to native cases."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from boot import ROOT,boot
from reference import Fat12

def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
    base=a.package.resolve()/'gpldos-boot.img';original=base.read_bytes();records=[]
    for name in ['pcdos-command-onoff-v2','pcdos-command-onoff-on-v1','pcdos-command-onoff-syntax-v1']:
        native=ROOT/'build'/name;proof=json.loads((native/'manifest.json').read_text())
        assert proof['source_sha256']==hashlib.sha256((ROOT/'COMMAND.COM').read_bytes()).hexdigest()
        for rel,digest in proof['evidence_sha256'].items():assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==digest
        disk=Fat12(original);disk.replace('CASES.BAT',(native/'cases.bat').read_bytes())
        disk.replace('ERR7.COM',bytes.fromhex('b8074ccd21'))
        disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nCASES.BAT\r\n')
        image=out/(name+'.img');image.write_bytes(disk.data)
        console=boot(image,b'CASEEND\r\n',floppy_writable=True,startup_timeout=120)
        (out/(name+'.console')).write_bytes(console)
        console=re.sub(rb'(?m)^\[INT21 [^\r\n]*\]\r\n',b'',console)
        for i,case in enumerate(proof['cases']):
            start=(case['label']+'\r\n').encode();end=((proof['cases'][i+1]['label'] if i+1<len(proof['cases']) else 'CASEEND')+'\r\n').encode()
            assert console.count(start)==1 and console.count(end)==1
            actual=console.split(start,1)[1].split(end,1)[0]
            assert actual.hex()==case['output_hex'],(name,case['command'],case['argument'],actual,bytes.fromhex(case['output_hex']))
        records.append(dict(native_manifest_sha256=hashlib.sha256((native/'manifest.json').read_bytes()).hexdigest(),cases=len(proof['cases'])))
    assert base.read_bytes()==original
    report=dict(status='144 native BREAK/VERIFY output and state cases matched',records=records,
        image_sha256=hashlib.sha256(original).hexdigest(),command_sha256=hashlib.sha256((a.package/'COMMAND.COM').read_bytes()).hexdigest(),
        limitations=['Help, additional command-token punctuation and full parser grammar remain open',
            'ERRORLEVEL thresholds checked from preset7, not the complete child-return ABI'])
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])

if __name__=='__main__':main()
