# SPDX-License-Identifier: GPL-3.0-only
"""Public FindFirst/FindNext device metadata and path oracle."""
import hashlib,json,struct,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from boot import boot
from reference import Fat12
from voldata import Volume
from shelllookup import entry
CASES=[(name,attr) for name,attr in [('NUL',0),('NUL',6),('NUL',8),('NUL',16),('NUL',0xffff),('CON',6),('AUX',6),('PRN',6),('COM1',6),('LPT1',6),('NUL.TXT',6),('NUL.*',6),('N?L',6),('NUL?.TXT',6),('A:\\NUL',6),('A:NUL',6),('IFDIR\\NUL',6),('MISSING\\NUL',6),('Q:\\NUL',6),('PRESENT.DAT',6)]]
def main():
 clone='--clone' in sys.argv;installed='--installed' in sys.argv;cases=CASES+([('GLTEST',6),('GLTEST.TXT',6)] if installed else []);source=ROOT/('build/bootfloppy/gpldos-boot.img' if clone else 'images/pcdos2000/disk01.img');before=source.read_bytes();disk=Fat12(before)
 if not clone:disk.replace('SETUP1.OVL',b'');disk.replace('SETUP2.OVL',b'')
 disk.replace('PRESENT.DAT',b'present');disk.replace('IFDIR',bytes(512));pos=entry(disk,'IFDIR');disk.data[pos+11]=0x10;struct.pack_into('<I',disk.data,pos+28,0)
 descriptors='\n'.join(f'.word path{i},{attr},header{i}' for i,(_,attr) in enumerate(cases));paths='\n'.join(f'path{i}: .asciz "'+name.replace('\\','\\\\')+'"' for i,(name,_) in enumerate(cases))
 aliases={'COM1':'AUX','LPT1':'PRN'}
 headers='\n'.join(f'header{i}: .ascii \"{aliases.get(name.split(chr(92))[-1].split(chr(58))[-1].split(chr(46))[0],name.split(chr(92))[-1].split(chr(58))[-1].split(chr(46))[0]):8.8}\"' for i,(name,_) in enumerate(cases))
 asm=f'''.intel_syntax noprefix
.code16
.global _start
_start:
mov dx,offset output
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov word ptr [handle],ax
mov dx,offset dta
mov ah,0x1a
int 0x21
mov bp,{len(cases)}
again:
push cs
pop es
mov di,offset dta
mov cx,128
mov al,0xcc
rep stosb
mov cx,2024
mov dx,0x0203
mov ah,0x2b
int 0x21
mov cx,0x0c22
mov dx,0x3800
mov ah,0x2d
int 0x21
mov si,word ptr [cursor]
mov dx,word ptr [si+4]
call header_segment
mov si,word ptr [cursor]
mov dx,word ptr [si]
mov cx,word ptr [si+2]
add word ptr [cursor],6
mov ah,0x4e
int 0x21
pushf
pop bx
mov word ptr [record],ax
and bx,1
mov word ptr [record+2],bx
push cs
pop es
mov si,offset dta
mov di,offset record+4
mov cx,128
rep movsb
cmp word ptr [record+2],0
jne skip_next
mov ah,0x4f
int 0x21
pushf
pop bx
and bx,1
jmp next_record
skip_next:
mov ax,0xffff
mov bx,1
next_record:
mov word ptr [record+132],ax
mov word ptr [record+134],bx
mov bx,word ptr [handle]
mov dx,offset record
mov cx,138
mov ah,0x40
int 0x21
jc fail
cmp ax,138
jne fail
dec bp
jnz again
mov bx,word ptr [handle]
mov ah,0x3e
int 0x21
jc fail
mov si,offset marker
emit:
lodsb
test al,al
jz done
out 0xe9,al
jmp emit
done:
mov ax,0x4c00
int 0x21
fail:
mov ax,0x4c01
int 0x21
header_segment:
pusha
push es
mov word ptr [record+136],0xffff
mov ah,0x52
int 0x21
add bx,0x22
mov bp,256
header_next:
cmp bx,0xffff
je header_done
mov si,dx
mov di,10
mov cx,8
header_compare:
lodsb
cmp al,byte ptr es:[bx+di]
jne header_advance
inc di
loop header_compare
mov word ptr [record+136],es
jmp header_done
header_advance:
les bx,dword ptr es:[bx]
dec bp
jnz header_next
header_done:
pop es
popa
ret
output: .asciz "DEVRES.BIN"
marker: .asciz "DEVICE SEARCH DONE"
handle: .word 0
cursor: .word cases
cases:
{descriptors}
{paths}
{headers}
dta: .space 128
record: .space 138
'''
 with tempfile.TemporaryDirectory(prefix='gpldos-search-device-') as temp:
  work=Path(temp);(work/'probe.s').write_text(asm);subprocess.run(['as','--32',str(work/'probe.s'),'-o',str(work/'probe.o')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'probe.com'),str(work/'probe.o')],check=True);disk.replace('DEVFIND.COM',(work/'probe.com').read_bytes());disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nDEVFIND.COM\r\n');config=b'FILES=40\r\nLASTDRIVE=Z\r\n'
  if installed:
   from driverload import build
   driver,_=build(work);disk.replace('GLTEST.SYS',driver);config=b'DEVICE=A:\\GLTEST.SYS /X:MiXeD Arg\r\n'+config
  disk.replace('CONFIG.SYS',config);image=work/'a.img';image.write_bytes(disk.data);log=boot(image,b'DEVICE SEARCH DONE',floppy_writable=True,startup_timeout=20);data=Volume(image.read_bytes()).read_file('DEVRES.BIN');assert len(data)==len(cases)*138
 assert source.read_bytes()==before
 rows=[]
 for i,(name,attr) in enumerate(cases):
  record=data[i*138:(i+1)*138];ax,carry=struct.unpack_from('<2H',record);dta=record[4:132];nextax,nextcarry=struct.unpack_from('<2H',record,132);row=dict(path=name,attributes=attr,ax=ax,carry=carry,dta_hex=dta.hex(),public_hex=dta[21:43].hex(),next_ax=nextax,next_carry=nextcarry,header_segment=struct.unpack_from('<H',record,136)[0]);rows.append(row);print(name,hex(attr),hex(ax),carry,dta[21:43].hex(),hex(nextax),nextcarry)
 out=ROOT/('build/search-device'+('-installed' if installed else '')+('-clone.json' if clone else '-reference.json'));out.write_text(json.dumps(dict(status='observed',source_image_sha256=hashlib.sha256(before).hexdigest(),cases=rows,assembly=asm,console=log.decode(errors='replace')),indent=2)+'\n')
if __name__=='__main__':main()
