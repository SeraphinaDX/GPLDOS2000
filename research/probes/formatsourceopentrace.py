# SPDX-License-Identifier: GPL-3.0-only
"""Build disposable native source-retry probe with nonmutating DOS-open tracing."""
from pathlib import Path
import argparse,subprocess,sys,json,hashlib
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--template',type=Path,default=ROOT/'build/format-system-env-missing-native-v3');p.add_argument('--returns',action='store_true');p.add_argument('--bios',action='store_true');p.add_argument('--reset-before-open',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 src=(a.template/'launcher.s').read_text();src=src.replace('mov dx,offset utility\n','''mov ax,0x3521
int 0x21
mov word ptr [old21],bx
mov word ptr [old21+2],es
mov dx,offset trace21
mov ax,0x2521
int 0x21
push cs
pop es
mov dx,offset utility
''',1);src=src.replace('mov word ptr [record+4],ax\n','''mov word ptr [record+4],ax
push ds
lds dx,dword ptr [old21]
mov ax,0x2521
int 0x21
pop ds
''',1)
 src+='''
trace21:
pushf
cmp ah,0x3d
jne trace_chain
pusha
cld
mov al,'['
out 0xe9,al
mov al,'O'
out 0xe9,al
mov al,']'
out 0xe9,al
mov si,dx
mov cx,80
trace_path:
lodsb
or al,al
jz trace_end
out 0xe9,al
loop trace_path
trace_end:
mov al,13
out 0xe9,al
mov al,10
out 0xe9,al
popa
trace_chain:
popf
jmp far ptr cs:[old21]
old21:.long 0
'''
 if a.returns:
  src=src.replace('popa\ntrace_chain:\n','''popa
popf
pushf
call far ptr cs:[old21]
pushf
push ax
push bx
push bp
mov bp,sp
mov al,'['
out 0xe9,al
mov al,'R'
out 0xe9,al
mov al,']'
out 0xe9,al
mov ax,word ptr ss:[bp+4]
out 0xe9,al
mov al,ah
out 0xe9,al
mov ax,word ptr ss:[bp+6]
out 0xe9,al
mov al,ah
out 0xe9,al
mov al,13
out 0xe9,al
mov al,10
out 0xe9,al
mov ax,word ptr ss:[bp+6]
and ax,0xfcff
mov bx,word ptr ss:[bp+12]
and bx,0x300
or ax,bx
mov word ptr ss:[bp+12],ax
pop bp
pop bx
pop ax
popf
iret
trace_chain:
''')
 if a.reset_before_open:
  src=src.replace('jne trace_chain\npusha\n','''jne trace_chain
pusha
push ds
push es
mov ah,0x0d
pushf
call far ptr cs:[old21]
pop es
pop ds
popa
pusha
''',1)
 if a.bios:
  src=src.replace('mov ax,0x3521\n','''mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov dx,offset trace13
mov ax,0x2513
int 0x21
mov ax,0x3521
''',1)
  src+='''
trace13:
pushf
cmp dl,2
jae bios_chain
pusha
mov si,ax
mov di,cx
mov bp,dx
mov al,'['
out 0xe9,al
mov al,'B'
out 0xe9,al
mov al,']'
out 0xe9,al
mov ax,si
out 0xe9,al
mov al,ah
out 0xe9,al
mov ax,di
out 0xe9,al
mov al,ah
out 0xe9,al
mov ax,bp
out 0xe9,al
mov al,ah
out 0xe9,al
popa
bios_chain:
popf
jmp far ptr cs:[old13]
old13:.long 0
'''
 (out/'launcher.s').write_text(src)
 subprocess.run(['as','--32',str(out/'launcher.s'),'-o',str(out/'launcher.o')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),str(out/'launcher.o'),'-o',str(out/'launcher.com')],check=True);disk=Fat12((a.template/'boot.img').read_bytes());disk.replace('RUNFMT.COM',(out/'launcher.com').read_bytes());(out/'boot.img').write_bytes(disk.data);(out/'manifest.json').write_text(json.dumps(dict(status='prepared',returns=a.returns,template=str(a.template),scope='Log native INT21 AH3D paths; optional DOS call return AX/FLAGS with original caller IF/TF retained',launcher_sha256=hashlib.sha256((out/'launcher.com').read_bytes()).hexdigest()),indent=2)+'\n')
if __name__=='__main__':main()
