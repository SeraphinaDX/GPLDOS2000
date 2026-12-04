# SPDX-License-Identifier: GPL-3.0-only
"""Native CONFIG/LASTDRIVE coherence across capacity, CDS slots and DPB chain."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume
from partselect import disk_image


def program(actual,capacity):
    s=f'''.intel_syntax noprefix
.code16
.global _start
_start:
mov dl,0
mov ah,0x0e
stc
int 0x21
jnc failed
cmp al,{capacity}
jne failed
mov ah,0x52
int 0x21
cmp byte ptr es:[bx+0x20],{actual}
jne failed
cmp byte ptr es:[bx+0x21],{capacity}
jne failed
push es
push bx
les di,dword ptr es:[bx]
'''
    for i in range(actual):
        s+=f'cmp byte ptr es:[di],{i}\njne failed\ncmp word ptr es:[di+2],512\njne failed\n'
        if i+1==actual:s+='cmp dword ptr es:[di+24],0xffffffff\njne failed\n'
        else:s+='cmp dword ptr es:[di+24],0xffffffff\nje failed\nles di,dword ptr es:[di+24]\n'
    s+='pop bx\npop es\nles di,dword ptr es:[bx+0x16]\n'
    for i in range(capacity):
        s+=f'cmp word ptr es:[di],{0x3a00+65+i}\njne failed\ncmp word ptr es:[di+2],0x005c\njne failed\n'
        if i<actual:
            s+=f'''test word ptr es:[di+67],0x4000
jz failed
push es
push di
les bx,dword ptr es:[di+69]
cmp byte ptr es:[bx],{i}
jne failed
pop di
pop es
'''
        else:s+='cmp word ptr es:[di+67],0\njne failed\ncmp dword ptr es:[di+69],0xffffffff\njne failed\n'
        s+='add di,81\n'
    return s+'''mov si,offset message
emit:
lodsb
test al,al
jz done
out 0xe9,al
jmp emit
done:
mov ax,0x4c00
int 0x21
failed:
mov al,'!'
out 0xe9,al
mov ax,0x4c01
int 0x21
message: .asciz "CONFIGSTATE PASS"
'''

if __name__=='__main__':
    original=(ROOT/'build/gpldos.img').read_bytes();records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-configstate-') as t:
        tmp=pathlib.Path(t)
        for config,actual,capacity in ((None,2,5),(b'LASTDRIVE=A\r\n',2,2),(b'LASTDRIVE=Z\r\n',2,26),
                                      (b'LASTDRIVE=A\r\n',6,6),(b'LASTDRIVE=Z\r\n',6,26)):
            (tmp/'p.s').write_text(program(actual,capacity))
            subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            floppy=Fat12(original);floppy.replace('CFGSTATE.COM',(tmp/'p.com').read_bytes());floppy.replace('CONFIG.SYS',config or b'')
            image=tmp/'boot.img';image.write_bytes(floppy.data)
            hard=None
            if actual>2:
                hard=tmp/'c.img';before=disk_image((False,False,False),4);hard.write_bytes(before)
            boot(image,b'A> ',[('cfgstate',b'CONFIGSTATE PASS')],floppy_writable=True,hard_disk=hard,hard_disk_readonly=False)
            volume=Volume(image.read_bytes());assert volume.mirrors_equal() and volume.read_file('CONFIG.SYS')==(config or b'')
            if hard is not None:assert hard.read_bytes()==before
            records.append(dict(config=None if config is None else config.decode(),actual=actual,capacity=capacity))
    assert (ROOT/'build/gpldos.img').read_bytes()==original
    (ROOT/'build/configstate-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),indent=2)+'\n')
    print('CONFIG state: capacity, active/reserved CDS records and DPB chains passed in five native configurations')
