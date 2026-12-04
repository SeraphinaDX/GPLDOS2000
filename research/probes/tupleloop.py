# SPDX-License-Identifier: GPL-3.0-only
"""Authored multi-call register loop: native execution versus recovered C."""
import argparse,hashlib,json,os,shutil,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12
from boot import boot

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 assembly='''.intel_syntax noprefix
.code16
.global _start
_start:
push cs
pop ds
call authored_scan
mov word ptr [answer],ax
mov si,offset marker
mov cx,9
emit:
lodsb
out 0xe9,al
loop emit
cli
halt: hlt
jmp halt
authored_scan:
mov bx,0x100
mov bp,bx
cld
again:
call authored_next
jc done
call authored_compare
jnc again
mov bp,bx
jmp again
done:
mov ax,bp
ret
authored_next:
add bx,0x16
cmp bx,0x166
jb valid
stc
ret
valid:
clc
ret
authored_compare:
cmp bp,bx
ret
marker: .ascii "TUPLOOP"
answer: .word 0
'''
 (out/'probe.s').write_text(assembly);shutil.copyfile(Path(__file__),out/'probe-builder.py')
 subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
 symbols={r.split()[-1]:int(r.split()[0],16)+256 for r in subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True).splitlines() if len(r.split())==3}
 source=ROOT/'images/pcdos2000/disk01.img';disk=Fat12(source.read_bytes())
 for name,data in [('TUPLOOP.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nTUPLOOP\r\n')]:disk.replace(name,data)
 image=out/'probe.img';image.write_bytes(disk.data);expected=b'TUPLOOP'+struct.pack('<H',0x158);console=boot(image,expected,startup_timeout=25,floppy_writable=True);(out/'native-console.bin').write_bytes(console);assert expected in console
 script=ROOT/'research/ghidra/DosTupleLoopInspect.java';shutil.copyfile(script,out/'analysis-script.java');(out/'project').mkdir()
 names=['authored_scan','authored_next','authored_compare'];command=['/opt/ghidra/support/analyzeHeadless',str(out/'project'),'TupleLoop','-import',str(out/'probe.com'),'-loader','BinaryLoader','-loader-baseAddr','1000:0100','-processor','x86:LE:16:CapturedDOSFlags','-cspec','default','-noanalysis','-scriptPath',str(script.parent),'-postScript',script.name,str(out/'analysis')]+[f'{n}={symbols[n]:04x}' for n in names]
 report=dict(status='native loop passed; recovered C check pending',expected_ax=0x158,probe_sha256=sha(out/'probe.com'),source_image_sha256=sha(source),command=command,limitations=['Authored register-only loop; not vendor scanner or segmented memory validation'])
 try:
  with (out/'console.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
  assert r.returncode==0 and all((out/'analysis'/f'{n}.c').exists() for n in names)
  header='typedef int int3; typedef unsigned int uint3;\n#define CONCAT11(a,b) ((((unsigned int)(a)&255u)<<8)|((unsigned int)(b)&255u))\n#include <stdbool.h>\n#include <stdio.h>\n#define __cdecl16near\ntypedef unsigned short ushort;\ntypedef unsigned char byte;\ntypedef unsigned int uint;\ntypedef unsigned char undefined1;\ntypedef unsigned short undefined2;\ntypedef struct {ushort segment,offset,count,ax,bx,dx,si,bp,ds;bool carry,zero,direction;} register_result;\n'
  params=','.join(['ushort']*9+['bool']*3)
  text=header+''.join(f'register_result {n}({params});\n' for n in names)+''.join((out/'analysis'/f'{n}.c').read_text() for n in names)+'\nint main(void){register_result r=authored_scan(0,0,0,0,0,0,0,0,0,0,0,0);printf("%04x\\n",r.ax);return 0;}\n'
  (out/'host-check.c').write_text(text)
  with (out/'host-compile.log').open('w') as log:subprocess.run(['cc','-std=c11','-O2',str(out/'host-check.c'),'-o',str(out/'host-check')],stdout=log,stderr=subprocess.STDOUT,check=True)
  actual=subprocess.check_output([str(out/'host-check')],text=True,timeout=5);(out/'host-results.txt').write_text(actual);assert actual=='0158\n',actual
  report['status']='authored native and recovered multi-call loop agree';report['host_results_sha256']=sha(out/'host-results.txt');print(report['status'])
 except Exception as e:report.update(status='experiment failed; retained for investigation',failure=repr(e));raise
 finally:(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
