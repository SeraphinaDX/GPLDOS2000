# SPDX-License-Identifier: GPL-3.0-only
"""Verify custom register/FLAGS returns against native authored machine code."""
import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12
from boot import boot

CASES=[(1,2),(2,2),(3,2),(0xffff,0)]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--extended',action='store_true')
    parser.add_argument('--preserve-flags',action='store_true')
    parser.add_argument('--untracked-df',action='store_true')
    parser.add_argument('--full-registers',action='store_true')
    parser.add_argument('--indirect',action='store_true')
    args=parser.parse_args();args.extended=args.extended or args.preserve_flags or args.full_registers;out=args.output.resolve();out.mkdir(exist_ok=False)
    cases=CASES*2 if args.preserve_flags else CASES
    flag_inputs=[(i&1,(i>>1)&1,(i>>2)&1) for i in range(8)] if args.preserve_flags else [(int(a<b),int(a==b),0) for a,b in cases]
    assembly=['.intel_syntax noprefix','.code16','.global _start','_start:','push cs','pop ds','mov ax,0x120','mov es,ax','mov word ptr cs:[initial_sp],sp']
    for index,(left,right) in enumerate(cases):
        assembly += [f'mov ax,{left}',f'mov bx,{right}']
        if args.preserve_flags:
            cf,zf,df=flag_inputs[index];assembly += ['cmp ax,ax' if zf else 'or ax,1','stc' if cf else 'clc','std' if df else 'cld']
        if args.full_registers:
            assembly += [f'mov ax,{left}',f'mov bx,{right}']+([] if args.preserve_flags else ['std'])+['call synthetic_compare']
            for offset,register in enumerate(('es','di','cx','ax','bx','dx','si','bp','ds')):assembly += [f'mov word ptr cs:[records+{index*22+offset*2}],{register}']
            assembly += ['pushf','pop ax','and ax,0x441',f'mov word ptr cs:[records+{index*22+18}],ax',f'mov word ptr cs:[records+{index*22+20}],sp']
        elif args.extended:assembly += ([] if args.preserve_flags else ['std'])+['call synthetic_compare',f'mov word ptr [records+{index*12}],ax',f'mov word ptr [records+{index*12+2}],cx','pushf','pop ax','and ax,0x441',f'mov word ptr [records+{index*12+4}],di',f'mov word ptr [records+{index*12+6}],es',f'mov word ptr [records+{index*12+8}],ax',f'mov word ptr [records+{index*12+10}],sp']
        else:assembly += ['call synthetic_compare','pushf','pop ax','and ax,0x41',f'mov word ptr [records+{index*8}],ax',f'mov word ptr [records+{index*8+2}],di',f'mov word ptr [records+{index*8+4}],es',f'mov word ptr [records+{index*8+6}],sp']
    record_size=22 if args.full_registers else 12 if args.extended else 8
    assembly += ['push cs','pop ds','cld','mov si,offset marker',f'mov cx,{9+record_size*len(cases)}','emit:','lodsb','out 0xe9,al','loop emit','cli','halt:','hlt','jmp halt','synthetic_compare:']
    if not args.preserve_flags:assembly += ['cmp ax,bx']
    if args.full_registers:assembly += ['mov dx,0x120','mov ds,dx']
    assembly += ['mov dx,0x240','mov es,dx','mov di,0x4242']
    if args.extended:assembly += ['mov ax,0x5151','mov cx,0x3131']
    if args.full_registers:assembly += ['mov bx,0x2222','mov dx,0x6060','mov si,0x7171','mov bp,0x8181']
    if args.extended and not args.preserve_flags:assembly += ['cld']
    if args.indirect:
        assembly=[item for line in assembly for item in (['mov dx,offset synthetic_compare','call dx'] if line=='call synthetic_compare' else [line])]
    assembly += ['ret','marker: .ascii "REGRET!"','initial_sp: .word 0',f'records: .space {record_size*len(cases)}']
    (out/'probe.s').write_text('\n'.join(assembly)+'\n');shutil.copyfile(Path(__file__),out/'probe-builder.py')
    subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
    symbols={row.split()[-1]:int(row.split()[0],16)+0x100 for row in subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True).splitlines() if len(row.split())==3}
    source=ROOT/'images/pcdos2000/disk01.img';source_hash=sha(source);disk=Fat12(source.read_bytes())
    for name,data in [('REGRET.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nREGRET\r\n')]:disk.replace(name,data)
    image=out/'probe.img';image.write_bytes(disk.data)
    expected=b'REGRET!'+struct.pack('<H',0xfffe)+b''.join(struct.pack('<11H',0x240,0x4242,0x3131,0x5151,0x2222,0x6060,0x7171,0x8181,0x120,cf|(zf<<6)|(df<<10),0xfffe) if args.full_registers else struct.pack('<6H',0x5151,0x3131,0x4242,0x240,cf|(zf<<6)|(df<<10),0xfffe) if args.extended else struct.pack('<4H',cf|(zf<<6),0x4242,0x240,0xfffe) for cf,zf,df in flag_inputs)
    console=boot(image,expected,startup_timeout=25,floppy_writable=True);(out/'native-console.bin').write_bytes(console)
    assert expected in console and sha(source)==source_hash
    script=ROOT/'research/ghidra/DosRegisterReturnInspect.java';shutil.copyfile(script,out/'analysis-script.java')
    language='x86:LE:16:CapturedDOSFlags' if args.untracked_df else 'x86:LE:16:CapturedDOS2'
    report=dict(status='native cases passed; register-return analysis running',source_image_sha256=source_hash,probe_sha256=sha(out/'probe.com'),script_sha256=sha(script),extended=args.extended,full_registers=args.full_registers,preserve_flags=args.preserve_flags,untracked_df=args.untracked_df,indirect=args.indirect,language=language,cases=cases,input_flags=flag_inputs,passes=[],limitations=['Authored near-call code only; vendor routine interfaces require separate evidence','Selected register/FLAGS outputs plus caller-SP checked; not every x86 flag/register or calling convention'])
    try:
        for mode in ('baseline','custom'):
            dest=out/mode;dest.mkdir();(dest/'project').mkdir()
            variant=('full-' if args.full_registers else '')+('preserve' if args.preserve_flags else 'extended' if args.extended else 'basic')
            command=['/opt/ghidra/support/analyzeHeadless',str(dest/'project'),'RegisterReturn','-import',str(out/'probe.com'),'-loader','BinaryLoader','-loader-baseAddr','1000:0100','-processor',language,'-cspec','dos-register-state' if args.indirect else 'default','-noanalysis','-scriptPath',str(script.parent),'-postScript',script.name,str(dest/'analysis'),f"{symbols['synthetic_compare']:04x}",variant,mode]+(['indirect'] if args.indirect else [])
            with (dest/'console.log').open('w') as log:result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
            assert result.returncode==0 and (dest/'analysis/callee.c').exists()
            report['passes'].append(dict(mode=mode,command=command,callee_sha256=sha(dest/'analysis/callee.c'),caller_sha256=sha(dest/'analysis/caller.c')))
        generated=(out/'custom/analysis/callee.c').read_text()
        fields='ushort segment; ushort offset; '+('ushort count; ushort ax; ' if args.extended else '')+('ushort bx; ushort dx; ushort si; ushort bp; ushort ds; ' if args.full_registers else '')+'bool carry; bool zero;'+('bool direction;' if args.extended else '')
        header='#include <stdbool.h>\n#include <stdint.h>\n#include <stdio.h>\n#define __cdecl16near\ntypedef unsigned short ushort;\ntypedef struct register_result { '+fields+' } register_result;\n'
        output='printf("%04x %04x %04x %04x %04x %04x %04x %04x %04x %u %u %u\\n",r.segment,r.offset,r.count,r.ax,r.bx,r.dx,r.si,r.bp,r.ds,r.carry,r.zero,r.direction);' if args.full_registers else 'printf("%04x %04x %04x %04x %u %u %u\\n",r.segment,r.offset,r.count,r.ax,r.carry,r.zero,r.direction);' if args.extended else 'printf("%04x %04x %u %u\\n",r.segment,r.offset,r.carry,r.zero);'
        driver='\nint main(void) {\n'+''.join(f'{{register_result r=synthetic_compare({left}u,{right}u'+(f',{cf},{zf},{df}' if args.preserve_flags else '')+f');{output}}}\n' for (left,right),(cf,zf,df) in zip(cases,flag_inputs))+'return 0;}\n'
        (out/'host-check.c').write_text(header+generated+driver)
        with (out/'host-compile.log').open('w') as log:subprocess.run(['cc','-std=c11','-O2',str(out/'host-check.c'),'-o',str(out/'host-check')],stdout=log,stderr=subprocess.STDOUT,check=True)
        if args.indirect:
            caller=(out/'custom/analysis/caller.c').read_text()
            assert 'comparator_result ' in caller and all('.'+field in caller for field in ('carry','zero','direction','offset','count','ax','dx','si'))
            assert (out/'custom/analysis/indirect-overrides.txt').read_text()==f'Calls={len(cases)}\n'
            compiler=ROOT/'research/ghidra/captured-dos-language/data/languages/x86-16-dos-register-state.cspec'
            shutil.copyfile(compiler,out/'register-state-compiler.cspec')
            report['indirect_compiler_sha256']=sha(compiler)
            report['limitations'].append('Indirect caller check establishes selected result-field propagation only; authored callee intentionally clobbers registers preserved by vendor comparators, so whole caller equivalence is not claimed')
        actual=subprocess.check_output([str(out/'host-check')],text=True);(out/'host-results.txt').write_text(actual)
        expected_lines=[f'0240 4242 '+('3131 5151 ' if args.extended else '')+('2222 6060 7171 8181 0120 ' if args.full_registers else '')+f'{cf} {zf}'+(f' {df}' if args.extended else '') for cf,zf,df in flag_inputs]
        assert actual.splitlines()==expected_lines
        report.update(status='Custom register return storage matched native cases and compiled authored pseudocode',native_cases=len(cases),host_results_sha256=sha(out/'host-results.txt'))
        print(report['status']);print(generated)
    except Exception as error:
        report.update(status='experiment failed; inspect retained artifacts',failure=repr(error));raise
    finally:(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
