# SPDX-License-Identifier: GPL-3.0-only
"""Native public media-ID getter packets on a disposable divergent-label volume."""
import hashlib,json,struct,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from boot import boot
from reference import Fat12
from voldata import Volume
from shelllookup import entry
CASES=[('default',0x6900,0,0,0x100),('drive-a',0x6900,1,0,0x101),('high-bx',0x6900,0xff01,0,0x123),('info-input',0x6900,1,0xffff,0x100),('ioctl',0x440d,1,0,0x101),('invalid-subfunction',0x6902,1,0,0x100),('invalid-drive',0x6900,27,0,0x100)]
CASES=[(*row,carry) for carry in [False,True] for row in CASES]

def main():
 clone='--clone' in sys.argv;source=ROOT/('build/bootfloppy/gpldos-boot.img' if clone else 'images/pcdos2000/disk01.img');before=source.read_bytes();disk=Fat12(before)
 if not clone:disk.replace('SETUP1.OVL',b'');disk.replace('SETUP2.OVL',b'')
 disk.data[38]=0x29;struct.pack_into('<I',disk.data,39,0x1234abcd);disk.data[43:54]=b'BOOTVOL    ';disk.data[54:62]=b'CUSTOMFS'
 for pos in range(19*512,33*512,32):
  if disk.data[pos] not in (0,0xe5) and disk.data[pos+11]&8:disk.data[pos]=0xe5
 disk.replace('ROOTVOL',b'');disk.data[entry(disk,'ROOTVOL')+11]=8
 code=''
 for i,(_,ax,bx,info,offset,carry) in enumerate(CASES):
  code+=f'''push cs
pop es
mov di,offset buffer
mov al,0xcc
mov cx,0x200
rep stosb
mov word ptr [buffer+{offset}],{info}
mov dx,offset buffer+{offset}
mov bx,{bx}
mov cx,0x0866
mov ax,{ax}
{"stc" if carry else "clc"}
int 0x21
pushf
pop bx
mov word ptr [record],ax
and bx,1
mov word ptr [record+2],bx
mov si,offset buffer+{offset}
mov di,offset record+4
mov cx,29
rep movsb
mov bx,word ptr [handle]
mov dx,offset record
mov cx,33
mov ah,0x40
int 0x21
jc fail
'''
 asm='''.intel_syntax noprefix
.code16
.global _start
_start:
mov dx,offset output
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov word ptr [handle],ax
'''+code+'''mov bx,word ptr [handle]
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
output: .asciz "MIDRES.BIN"
marker: .asciz "MEDIA IDENTIFIER DONE"
handle: .word 0
record: .space 33
.balign 256
buffer: .space 512
'''
 with tempfile.TemporaryDirectory(prefix='gpldos-mediaid-') as temp:
  work=Path(temp);(work/'probe.s').write_text(asm);subprocess.run(['as','--32',str(work/'probe.s'),'-o',str(work/'probe.o')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'probe.com'),str(work/'probe.o')],check=True);disk.replace('MID.COM',(work/'probe.com').read_bytes());disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nMID.COM\r\n');disk.replace('CONFIG.SYS',b'FILES=40\r\nLASTDRIVE=Z\r\n');image=work/'a.img';image.write_bytes(disk.data);boot_before=bytes(disk.data[:512]);log=boot(image,b'MEDIA IDENTIFIER DONE',floppy_writable=True,startup_timeout=20);after=image.read_bytes();assert after[:512]==boot_before;data=Volume(after).read_file('MIDRES.BIN');assert len(data)==len(CASES)*33
 assert source.read_bytes()==before;rows=[]
 for i,(name,ax,bx,info,offset,incoming) in enumerate(CASES):
  record=data[i*33:(i+1)*33];actual,carry=struct.unpack_from('<2H',record);row=dict(name=name,input_ax=ax,input_bx=bx,incoming_carry=incoming,info_level=info,buffer_low_offset=offset&255,ax=actual,carry=carry,packet_hex=record[4:].hex());rows.append(row);print(name,hex(actual),carry,record[4:].hex())
 (ROOT/('build/mediaid-clone.json' if clone else 'build/mediaid-reference.json')).write_text(json.dumps(dict(status='observed',image_sha256=hashlib.sha256(before).hexdigest(),boot_sector_hex=boot_before.hex(),cases=rows,assembly=asm,console=log.decode(errors='replace'),limitations=['Getter and invalid request cases only; 6901/0846 setter, older BPBs and wrap buffers remain open']),indent=2)+'\n')
if __name__=='__main__':main()
