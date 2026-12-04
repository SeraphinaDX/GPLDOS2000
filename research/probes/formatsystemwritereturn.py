# SPDX-License-Identifier: GPL-3.0-only
"""Trace the recovered FORMAT write call's native DOS return at IP7905."""
from pathlib import Path
import argparse,subprocess,json,hashlib,sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--control',action='store_true');p.add_argument('--reserve-paragraphs',type=int,default=0);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 s=(ROOT/'build/format-system-fault-api-trace-v2/launcher.s').read_text()
 s=s.replace('mov word ptr cs:[last_cs],ax\n','mov word ptr cs:[last_cs],ax\nmov ax,word ptr ss:[bp+12]\nmov word ptr cs:[last_outer],ax\n',1);s+='\nlast_outer:.word 0\n'
 if a.reserve_paragraphs:
  assert 0<a.reserve_paragraphs<65536
  s=s.replace('mov dx,offset utility\n',f'mov bx,{a.reserve_paragraphs}\nmov ah,0x48\nint 0x21\njc fail\nmov dx,offset utility\n',1)
 insertion='''pushf
push bp
mov bp,sp
cmp ah,0x40
jne write_chain
cmp word ptr ss:[bp+4],0x7905
jne write_chain
pop bp
popf
pusha
mov si,ax
mov di,bx
mov bp,cx
mov al,'['
out 0xe9,al
mov al,'W'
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
mov ax,word ptr cs:[last_outer]
out 0xe9,al
mov al,ah
out 0xe9,al
popa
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
write_chain:
pop bp
popf
jmp far ptr cs:[old21]
'''
 assert s.count('jmp far ptr cs:[old21]\n')==1;s=s.replace('jmp far ptr cs:[old21]\n',insertion)
 if a.control:s=s.replace('inc word ptr cs:[matches]\n','jmp chain13\ninc word ptr cs:[matches]\n',1)
 (out/'launcher.s').write_text(s);subprocess.run(['as','--32',str(out/'launcher.s'),'-o',str(out/'launcher.o')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),str(out/'launcher.o'),'-o',str(out/'launcher.com')],check=True);disk=Fat12((ROOT/'build/format-system-fault-api-trace-v2/boot.img').read_bytes());disk.replace('RUNFMT.COM',(out/'launcher.com').read_bytes());(out/'boot.img').write_bytes(disk.data);(out/'manifest.json').write_text(json.dumps(dict(status='prepared',control=a.control,scope='Trace DOS AH40 when caller returnIP7905; restore returned registers/FLAGS with original IF/TF',launcher_sha256=hashlib.sha256((out/'launcher.com').read_bytes()).hexdigest()),indent=2)+'\n')
if __name__=='__main__':main()
