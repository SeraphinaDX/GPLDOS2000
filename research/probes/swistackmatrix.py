# SPDX-License-Identifier: GPL-3.0-only
"""Validate a returning-interrupt stack model against eight native cases."""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12
from boot import boot


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--untracked-df',action='store_true')
    args=parser.parse_args();out=args.output.resolve();out.mkdir(exist_ok=False)
    cases=[]
    for name,vector,prepare in [('version',0x21,'mov ax,0x3000'),('multiplex',0x2f,'mov ax,0x4a10\nxor bx,bx'),('video',0x10,'mov ax,0x0f00'),('shift',0x16,'mov ax,0x0200')]:
        for carry in (0,1):cases.append(dict(name=f'{name}-cf{carry}',label=f'{name}_cf{carry}',vector=vector,prepare=prepare,carry=carry,expected=0x1234 if carry else 0x5678))
    assembly=['.intel_syntax noprefix','.code16','.global _start','_start:','push cs','pop ds','mov ax,0x240','mov es,ax','mov word ptr [initial_sp],sp']
    for index,case in enumerate(cases):assembly += [f"call {case['label']}",f'mov word ptr [records+{index*4}],ax',f'mov word ptr [records+{index*4+2}],sp']
    assembly += ['mov si,offset marker','mov cx,41','emit:','lodsb','out 0xe9,al','loop emit','cli','halt:','hlt','jmp halt']
    for case in cases:
        label=case['label'];assembly += [label+':','push ds','push cs','pop ds','push es','stc' if case['carry'] else 'clc','pushf',case['prepare'],label+'_interrupt:',f"int 0x{case['vector']:x}",'popf','mov ax,0x1234',f'jc {label}_selected','mov ax,0x5678',label+'_selected:','pop es','pop ds','ret']
    assembly += ['marker: .ascii "SWIMAT!"','initial_sp: .word 0','records: .space 32']
    (out/'probe.s').write_text('\n'.join(assembly)+'\n');shutil.copyfile(Path(__file__),out/'probe-builder.py')
    subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
    symbols={row.split()[-1]:int(row.split()[0],16)+0x100 for row in subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True).splitlines() if len(row.split())==3}
    (out/'cases.txt').write_text(''.join(f"{c['name']} {symbols[c['label']]:04x} {symbols[c['label']+'_interrupt']:04x} {c['vector']:02x}\n" for c in cases))
    source=ROOT/'images/pcdos2000/disk01.img';source_hash=sha(source);disk=Fat12(source.read_bytes())
    for name,data in [('SWIMAT.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nSWIMAT\r\n')]:disk.replace(name,data)
    image=out/'probe.img';image.write_bytes(disk.data)
    expected=b'SWIMAT!'+struct.pack('<H',0xfffe)+b''.join(struct.pack('<HH',case['expected'],0xfffe) for case in cases)
    console=boot(image,expected,startup_timeout=25,floppy_writable=True);(out/'native-console.bin').write_bytes(console)
    assert expected in console and sha(source)==source_hash
    script=ROOT/'research/ghidra/DosSwiMatrixInspect.java';shutil.copyfile(script,out/'analysis-script.java')
    compiler=ROOT/'research/ghidra/captured-dos-language/data/languages/x86-16-dos-interrupt.cspec';shutil.copyfile(compiler,out/'interrupt-compiler.cspec')
    language='x86:LE:16:CapturedDOSFlags' if args.untracked_df else 'x86:LE:16:CapturedDOS2'
    report=dict(status='native matrix passed; model comparisons running',source_image_sha256=source_hash,probe_sha256=sha(out/'probe.com'),script_sha256=sha(script),compiler_sha256=sha(compiler),language=language,native_cases=8,passes=[],cases=cases,
                limitations=['Saved-CF and caller-SP invariants only; not a service-specific register/FLAGS ABI validation','Returning interrupts only; nonreturning services, hooks, HMA and exception paths remain open'])
    try:
        for mode,compiler_id in [('baseline','default'),('override','dos-interrupt')]:
            dest=out/mode;dest.mkdir();(dest/'project').mkdir()
            command=['/opt/ghidra/support/analyzeHeadless',str(dest/'project'),'SwiMatrix','-import',str(out/'probe.com'),'-loader','BinaryLoader','-loader-baseAddr','1000:0100','-processor',language,'-cspec',compiler_id,'-noanalysis','-scriptPath',str(script.parent),'-postScript',script.name,str(dest/'analysis'),str(out/'cases.txt'),mode]
            with (dest/'console.log').open('w') as log:result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
            assert result.returncode==0 and (dest/'analysis/results.csv').exists()
            matches=[]
            for case in cases:
                path=dest/'analysis'/(case['name']+'.c');text=path.read_text();returns=re.findall(r'return (0x[0-9a-f]+);',text)
                matches.append(dict(name=case['name'],literal_returns=returns,matches_native=returns==[f"0x{case['expected']:x}"],pseudocode_sha256=sha(path)))
            report['passes'].append(dict(mode=mode,command=command,cases=matches,matching_cases=sum(c['matches_native'] for c in matches)))
        assert report['passes'][1]['matching_cases']==8
        assert report['passes'][0]['matching_cases']<8
        report['status']='eight native invariants matched by zero-stack-shift model; baseline mismatch reproduced'
        print(report['status']);print([(p['mode'],p['matching_cases']) for p in report['passes']])
    except Exception as error:
        report.update(status='experiment failed; inspect retained artifacts',failure=repr(error));raise
    finally:(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
