# SPDX-License-Identifier: GPL-3.0-only
"""Observe BREAK/VERIFY parser and resulting state through original COMMAND."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from boot import boot
from reference import Fat12
from command import LAUNCHER

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    p.add_argument('--initial',choices=['ON','OFF'],default='OFF')
    p.add_argument('--extended',action='store_true');p.add_argument('--status',action='store_true')
    p.add_argument('--syntax',action='store_true');a=p.parse_args()
    out=a.output.resolve();out.mkdir(exist_ok=False)
    args=['','ON','OFF','on','off','=ON','=OFF',' = on','ON extra','OFF extra',
          'ON OFF','O','OF','NO','==ON','ON=','ON/OFF','\tON\t','ON,','ON;']
    if a.extended:args+=['ON,,','ON,OFF',',ON',';ON','ON:','ON.','ON =',' =','=', 'ON /X',' ON ','=ON,','ON\tOFF']
    if a.syntax:args=['/?','ON /?','OFF /?','/X','/ON','/OFF','?','ON ,','ON, ','ON,\t','= OFF,',
                     '@=ON','@=OFF','@,ON','@;ON','@/ON','@/?','@=','@:ON']
    cases=[];batch=['@ECHO OFF']
    for command in ['BREAK','VERIFY']:
        for argument in args:
            i=len(cases);label=f'CASE{i:02d}'
            line=command+argument[1:] if a.syntax and argument.startswith('@') else command+(' '+argument if argument else '')
            cases.append(dict(label=label,command=command,argument=argument,line=line))
            batch += [f'echo {label}',command+' '+a.initial]
            if a.status:batch+=['ERR7.COM']
            batch += [line]
            if a.status:batch+=['IF ERRORLEVEL 7 ECHO HIGH7','IF NOT ERRORLEVEL 7 ECHO LOW7',
                                'IF ERRORLEVEL 1 ECHO NONZERO','IF NOT ERRORLEVEL 1 ECHO ZERO']
            batch += [command]
    batch+=['echo CASEEND']
    (out/'cases.bat').write_bytes(('\r\n'.join(batch)+'\r\n').encode())
    launcher=LAUNCHER.replace('"GPLCMD.COM"','"COMMAND.COM"').replace('tail: .byte 0,13',
        'tail: .byte 13\n.ascii " /C CASES.BAT"\n.byte 13')
    if a.status or a.syntax:launcher=launcher.replace('test al,al\njnz fail_restore\n','')
    (out/'start.s').write_text(launcher)
    subprocess.run(['as','--32','-o',str(out/'start.o'),str(out/'start.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'start.com'),str(out/'start.o')],check=True)
    base=ROOT/'images/pcdos2000/disk01.img';original=base.read_bytes();disk=Fat12(original)
    for name,data in [('COMMAND.COM',(ROOT/'COMMAND.COM').read_bytes()),('START.COM',(out/'start.com').read_bytes()),
            ('CASES.BAT',(out/'cases.bat').read_bytes()),('CONFIG.SYS',b'FILES=40\r\n'),
            ('AUTOEXEC.BAT',b'@ECHO OFF\r\nSTART.COM\r\n')]:disk.replace(name,data)
    disk.replace('ERR7.COM',bytes.fromhex('b8074ccd21'))
    image=out/'probe.img';image.write_bytes(disk.data)
    console=boot(image,b'CMD PARENT RESUMED',floppy_writable=True,startup_timeout=40)
    assert b'CMD LAUNCHER FAIL' not in console and base.read_bytes()==original
    (out/'console.bin').write_bytes(console)
    for i,case in enumerate(cases):
        start=(case['label']+'\r\n').encode();end=((cases[i+1]['label'] if i+1<len(cases) else 'CASEEND')+'\r\n').encode()
        assert console.count(start)==1 and console.count(end)==1
        case['output_hex']=console.split(start,1)[1].split(end,1)[0].hex()
    sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    report=dict(status=f'{len(cases)} native BREAK/VERIFY parser and resulting-state cases observed',
        initial_state=a.initial,status_observation=a.status,
        source_sha256=sha(ROOT/'COMMAND.COM'),image_source_sha256=sha(base),cases=cases,
        evidence_sha256={str(path.relative_to(ROOT)):sha(path) for path in [out/'console.bin',out/'cases.bat',out/'start.s',out/'start.com']},
        decompilation='build/pcdos-command-whole-v17/manifest.json',
        limitations=['One English PC DOS profile; exact observed parser cases only',
            'ERRORLEVEL thresholds probe shell status, not the complete child return ABI',
            'Help, cancellation, code pages, devices and all parser grammar remain open'])
    (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'])
    for case in cases:print(case['command'],repr(case['argument']),bytes.fromhex(case['output_hex']).decode(errors='replace').strip())

if __name__=='__main__':main()
