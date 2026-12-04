# SPDX-License-Identifier: GPL-3.0-only
"""Observe protected-media API timing on disposable PC DOS and candidate images."""
import pathlib,sys,tempfile,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from boot import boot
from reference import Fat12
from voldata import Volume
from floppywrites import seed_directory
SOURCE=r'''.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
mov ax,0x3524
int 0x21
mov word ptr [old24],bx
mov word ptr [old24+2],es
mov dx,offset critical
mov ax,0x2524
int 0x21
mov dx,offset lock
mov ax,0x3d02
int 0x21
mov word ptr [handle],ax
call record
mov bx,word ptr [handle]
mov dx,offset payload
mov cx,1
mov ah,0x40
int 0x21
call record
mov bx,word ptr [handle]
mov cx,0x645c
mov dx,0x5822
mov ax,0x5701
int 0x21
call record
mov bx,word ptr [handle]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
mov bx,word ptr [handle]
xor cx,cx
mov ah,0x40
int 0x21
call record
mov bx,word ptr [handle]
mov ah,0x3e
int 0x21
call record
mov dx,offset fresh
xor cx,cx
mov ah,0x3c
int 0x21
call record
mov dx,offset folder
mov ah,0x39
int 0x21
call record
mov dx,offset lock
mov di,offset fresh
push cs
pop es
mov ax,0x5600
int 0x21
call record
mov dx,offset empty
mov ah,0x3a
int 0x21
call record
mov dx,offset lock
mov ah,0x41
int 0x21
call record
mov dx,offset lock
mov cx,1
mov ax,0x4301
int 0x21
call record
push ds
lds dx,dword ptr [old24]
mov ax,0x2524
int 0x21
pop ds
mov si,offset done
emit:
lodsb
test al,al
jz exit
out 0xe9,al
jmp emit
exit:
mov ax,0x4c00
int 0x21
record:
pushf
pusha
mov dx,ax
call hex
mov bp,sp
mov dx,word ptr [bp+16]
and dx,1
call hex
mov dx,word ptr [calls]
call hex
mov dx,word ptr [critax]
call hex
mov dx,word ptr [critdi]
call hex
xor bx,bx
mov ax,0x5900
int 0x21
mov dx,ax
call hex
mov dx,bx
call hex
mov dx,cx
call hex
mov al,10
out 0xe9,al
popa
popf
ret
hex:
mov cx,4
hexloop:
rol dx,4
mov al,dl
and al,15
add al,'0'
cmp al,'9'
jbe outchar
add al,7
outchar:
out 0xe9,al
loop hexloop
ret
critical:
push ds
push cs
pop ds
inc word ptr [calls]
mov word ptr [critax],ax
mov word ptr [critdi],di
pop ds
mov al,3
iret
handle: .word 0
old24: .long 0
calls: .word 0
critax: .word 0
critdi: .word 0
lock: .asciz "A:\\LOCK.DAT"
fresh: .asciz "A:\\NEW.DAT"
folder: .asciz "A:\\NEWDIR"
empty: .asciz "A:\\EMPTY"
payload: .byte 'X'
done: .asciz "PTIME DONE"
'''

def main():
 records=[]
 with tempfile.TemporaryDirectory(prefix='gpldos-protected-timeline-') as t:
  tmp=pathlib.Path(t);(tmp/'p.s').write_text(SOURCE)
  subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
  subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
  probe=(tmp/'p.com').read_bytes()
  for native in (False,True):
   src=pathlib.Path('/tmp/gpldos-staletime-testroot/build/gpldos.img') if native else ROOT/'images/pcdos2000/disk01.img'
   original=src.read_bytes();disk=Fat12(original)
   disk.replace('PTIME.COM',probe);disk.replace('LOCK.DAT',b'protected payload')
   disk.replace('CONFIG.SYS',b'FILES=64\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nPTIME\r\n')
   v=Volume(disk.data);seed_directory(v);image=tmp/'disk.img';image.write_bytes(v.data)
   output=boot(image,b'A> ' if native else b'PTIME DONE',[('ptime',b'PTIME DONE')] if native else ())
   assert image.read_bytes()==v.data and src.read_bytes()==original
   lines=[line for line in output.splitlines() if len(line)==32 and all(c in b'0123456789ABCDEF' for c in line)]
   assert len(lines)==11,(native,output)
   rows=[dict(zip(['ax','carry','calls','critical_ax','critical_di','extended_ax','extended_bx','extended_cx'],[int(line[i:i+4],16) for i in range(0,32,4)])) for line in lines]
   records.append({'native':native,'source_sha256':hashlib.sha256(original).hexdigest(),'probe_sha256':hashlib.sha256(probe).hexdigest(),'operations':dict(zip(['open','overwrite','settime','truncate','close','create','mkdir','rename','rmdir','delete','setattr'],rows))})
   print(json.dumps(records[-1]),flush=True)
 (ROOT/'build/protected-timeline-results.json').write_text(json.dumps(records,indent=2)+'\n')
if __name__=='__main__':main()
