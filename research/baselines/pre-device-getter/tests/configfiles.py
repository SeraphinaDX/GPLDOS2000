# SPDX-License-Identifier: GPL-3.0-only
"""FILES capacity, public SFT metadata and exhaustion/recovery oracle."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from consoleout import program as output_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume

CONFIGS=(b'',b'FILES=8\r\n',b'FILES=1\r\n',b'FILES=255\r\n',b'FILES=256\r\n',b' files = 40 \r\n',
         b'FILES=40\r\nFILES=1\r\n',b'FILES=40\r\nFILES=0\r\n',b'FILES=40\r\nFILES=7\r\n',
         b'FILES=40\r\nFILES=20\r\n',b'FILES=40\r\nFILES=256\r\n',b'FILES 40\r\n',b'FILES=40junk\r\n',
         b'FILES=0080\r\n',b'REM '+b'x'*600+b'\r\nFILES=255',b'FILES=40\rFILES=255\r',
         b'FILES=40\nFILES=255\n',b'LASTDRIVE=Z\r\nBREAK=ON\r\nFILES=255\r\n')
SIZE=48


def program():
    s=output_program();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a)
    calls='''mov bx,260
mov ah,0x67
int 0x21
jc failed
xor bp,bp
open_next:
mov dx,offset dataname
mov ax,0x3d00
int 0x21
jc full
mov si,bp
shl si,1
mov word ptr [handles+si],ax
inc bp
cmp bp,260
jb open_next
jmp failed
full:
mov word ptr [results+40],bp
mov word ptr [results+42],ax
mov si,bp
dec si
shl si,1
mov bx,word ptr [handles+si]
mov dx,offset results+46
mov cx,1
mov ah,0x3f
int 0x21
jc failed
cmp ax,1
jne failed
cmp byte ptr [results+46],117
jne failed
call record
jc failed
cmp dword ptr es:[di+21],1
jne failed
cmp dword ptr es:[di+17],9
jne failed
close_next:
test bp,bp
jz reopen
 dec bp
mov si,bp
shl si,1
mov bx,word ptr [handles+si]
mov ah,0x3e
int 0x21
jc failed
jmp close_next
reopen:
mov dx,offset dataname
mov ax,0x3d00
int 0x21
jc failed
mov word ptr [results+44],ax
mov bx,ax
mov ah,0x3e
int 0x21
jc failed
'''
    s=s[:a]+calls+s[b:]
    initial='''mov ax,cs
mov es,ax
mov bx,0x1000
mov ah,0x4a
int 0x21
jc failed
mov ax,cs
mov es,ax
mov si,0x18
mov di,offset results
mov cx,5
rep movsb
mov ah,0x30
int 0x21
cmp al,4
jb stride_ready
mov word ptr [stride],0x3b
stride_ready:
mov ah,0x52
int 0x21
les di,dword ptr es:[bx+4]
mov word ptr [nodes],32
node:
cmp di,0xffff
je tables_done
mov bx,di
mov cx,word ptr es:[di+4]
add word ptr [results+6],cx
add di,6
jcxz next_node
record_scan:
cmp word ptr es:[di],0
je capacity_record_next
inc word ptr [results+8]
capacity_record_next:
add di,word ptr [stride]
loop record_scan
next_node:
les di,dword ptr es:[bx]
dec word ptr [nodes]
jnz node
jmp failed
tables_done:
'''
    for i in range(5):
        initial+=f'''mov bx,{i}
call record
jc failed
mov ax,word ptr es:[di]
mov word ptr [results+{10+i*6}],ax
mov ax,word ptr es:[di+2]
mov word ptr [results+{12+i*6}],ax
mov ax,word ptr es:[di+5]
mov word ptr [results+{14+i*6}],ax
'''
    s=s.replace('_start:\n','_start:\n'+initial,1)
    s=s.replace('mov cx,24\nmov ah,0x40',f'mov cx,{SIZE}\nmov ah,0x40')
    helper=(ROOT/'tests/programs/sfttest.s').read_text();helper=helper[helper.index('record:\n'):helper.index('fail:\n')]
    return s.replace('results: .space 24',f'''results: .space {SIZE}
handles: .space 520
stride: .word 0x35
index: .word 0
nodes: .word 0
dataname: .asciz "DATA.DAT"
'''+helper)


def run(native,config,tmp,probe):
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=source.read_bytes()
    disk=Fat12(original);disk.replace('CFILES.COM',probe);disk.replace('DATA.DAT',b'unchanged')
    disk.replace('CONFIG.SYS',config);disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nCFILES\r\n')
    image=tmp/'boot.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'COUT PASS',[('cfiles',b'COUT PASS')] if native else (),floppy_writable=True,command_timeout=20)
    v=Volume(image.read_bytes());result=v.read_file('STATUS.BIN')
    assert len(result)==SIZE and v.mirrors_equal() and source.read_bytes()==original
    assert v.read_file('CONFIG.SYS')==config and v.read_file('DATA.DAT')==b'unchanged' and v.read_file('OUTPUT.DAT')==b''
    return result

if __name__=='__main__':
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-configfiles-') as t:
        tmp=pathlib.Path(t);(tmp/'p.s').write_text(program())
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],cwd=ROOT,check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        for config in CONFIGS:
            reference=run(False,config,tmp,(tmp/'p.com').read_bytes())
            native=run(True,config,tmp,(tmp/'p.com').read_bytes())
            assert native==reference,(config,native.hex(),reference.hex())
            assert int.from_bytes(native[40:42],'little')==int.from_bytes(native[6:8],'little')-4
            assert native[42:44]==b'\x04\x00'
            records.append(dict(config=config.decode(),reference=reference.hex(),native=native.hex()))
    (ROOT/'build/configfiles-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),indent=2)+'\n')
    print(f'FILES: {len(CONFIGS)} configuration/public-SFT/exhaustion/recovery comparisons match PC DOS through 255 entries')
