# SPDX-License-Identifier: GPL-3.0-only
"""Compare native PUSHF/INT/POPF stack behavior with the decompiler model."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12
from boot import boot

ASM='''.intel_syntax noprefix
.code16
.global _start
_start:
push cs
pop ds
mov ax,0x0240
mov es,ax
mov word ptr [before_sp],sp
call sample
mov word ptr [result],ax
mov word ptr [after_sp],sp
mov si,offset marker
mov cx,7
emit_marker:
lodsb
out 0xe9,al
loop emit_marker
mov si,offset result
mov cx,6
emit_record:
lodsb
out 0xe9,al
loop emit_record
cli
halt:
hlt
jmp halt
sample:
push ds
push cs
pop ds
push es
stc
pushf
mov ax,0x4a10
xor bx,bx
interrupt_site:
int 0x2f
popf
mov ax,0x1234
jc selected
mov ax,0xdead
selected:
pop es
pop ds
ret
marker: .ascii "SWISTK!"
result: .word 0
before_sp: .word 0
after_sp: .word 0
'''


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.mkdir(exist_ok=False)
    (out/'probe.s').write_text(ASM);shutil.copyfile(Path(__file__),out/'probe-builder.py')
    subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
    symbols={row.split()[-1]:int(row.split()[0],16)+0x100 for row in subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True).splitlines() if len(row.split())==3}
    image=out/'probe.img';source=ROOT/'images/pcdos2000/disk01.img';before=sha(source);disk=Fat12(source.read_bytes())
    for name,data in [('SWISTK.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nSWISTK\r\n')]:disk.replace(name,data)
    image.write_bytes(disk.data)
    expected=b'SWISTK!'+bytes.fromhex('3412fefffeff')
    console=boot(image,expected,startup_timeout=25,floppy_writable=True);(out/'native-console.bin').write_bytes(console)
    assert expected in console and sha(source)==before
    (out/'seeds.txt').write_text(f"{symbols['sample']:04x}\n")
    (out/'context.properties').write_text('ES=240\nSS=1000\n')
    project=out/'project';project.mkdir();script=ROOT/'research/ghidra/DosWholeProgram.java';shutil.copyfile(script,out/'analysis-script.java')
    command=['/opt/ghidra/support/analyzeHeadless',str(project),'SwiStack','-import',str(out/'probe.com'),'-loader','BinaryLoader','-loader-baseAddr','1000:0100','-processor','x86:LE:16:CapturedDOS2','-cspec','default','-noanalysis','-scriptPath',str(script.parent),'-postScript',script.name,str(out/'analysis'),'1000','1000',f"{0x100+(out/'probe.com').stat().st_size:x}",str(out/'seeds.txt'),'-','-',str(out/'context.properties'),'-','0100']
    report=dict(status='native invariant passed; decompilation running',source_image_sha256=before,
                probe_sha256=sha(out/'probe.com'),symbols=symbols,expected_result=0x1234,
                native_before_sp=0xfffe,native_after_sp=0xfffe,command=command,
                limitations=['One returning INT2F call; interrupt output registers and nonreturning services are not modeled by this invariant','The recorded C is diagnostic evidence; it is not compiled into the clone'])
    try:
        with (out/'console.log').open('w') as log:
            result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
        report['returncode']=result.returncode
        recovered=out/'analysis/functions'/f"1000_{symbols['sample']:04x}.c"
        assert result.returncode==0 and recovered.exists()
        report.update(status='native invariant and baseline decompilation retained',pseudocode_file=str(recovered.relative_to(ROOT)),pseudocode_sha256=sha(recovered))
        print(report['status']);print(recovered.read_text())
    except Exception as error:
        report.update(status='experiment failed; inspect retained artifacts',failure=repr(error));raise
    finally:(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
