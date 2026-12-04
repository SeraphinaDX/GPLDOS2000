# SPDX-License-Identifier: GPL-3.0-only
"""Exclusive-create service oracle; existing files must remain intact."""
import pathlib
import tempfile
import subprocess
import struct
import json
import hashlib
from boot import ROOT, boot
from reference import Fat12
from voldata import Volume

CASES = ('NEW.DAT','EXIST.DAT','HIDDEN.DAT','READONLY.DAT','SUB','MISSING/NEW.DAT','NUL')

def program():
    s='''.intel_syntax noprefix
.code16
.global _start
_start:
'''
    for i, name in enumerate(CASES):
        s+=f'''mov dx,offset name{i}
mov cx,2
mov ah,0x5b
int 0x21
jc error{i}
mov bx,ax
mov dx,offset payload
mov cx,4
mov ah,0x40
int 0x21
mov ah,0x3e
int 0x21
xor ax,ax
error{i}:
mov word ptr [results+{i*2}],ax
'''
    s+='''mov di,offset handles
fill_handles:
mov dx,offset name6
mov ax,0x3d00
int 0x21
jc handles_full
stosw
cmp di,offset handles_end
jb fill_handles
jmp failed
handles_full:
cmp ax,4
jne failed
mov word ptr [handle_end],di
'''
    for i, label in enumerate(('name1','fullnew','name5')):
        s+=f'''mov dx,offset {label}
xor cx,cx
mov ah,0x5b
int 0x21
jc full_error{i}
mov bx,ax
mov ah,0x3e
int 0x21
xor ax,ax
full_error{i}:
mov word ptr [results+{14+i*2}],ax
'''
    s+='''mov si,word ptr [handle_end]
close_handles:
sub si,2
mov bx,word ptr [si]
mov ah,0x3e
int 0x21
cmp si,offset handles
ja close_handles
mov dx,offset output
xor cx,cx
mov ah,0x3c
int 0x21
mov bx,ax
mov dx,offset results
mov cx,20
mov ah,0x40
int 0x21
mov ah,0x3e
int 0x21
mov si,offset message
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
output: .asciz "RESULT.BIN"
message: .asciz "EXCL PASS"
payload: .ascii "data"
results: .space 20
handles: .space 256
handles_end:
handle_end: .word 0
fullnew: .asciz "FULLNEW.DAT"
'''
    for i,name in enumerate(CASES):
        if '/' in name:
            left,right=name.split('/')
            s+=f'name{i}: .ascii "{left}"\n.byte 92\n.asciz "{right}"\n'
        else:
            s+=f'name{i}: .asciz "{name}"\n'
    return s


def run(native, tmp):
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes()
    disk=Fat12(original)
    disk.replace('EXCL.COM',(tmp/'p.com').read_bytes())
    for name in ('EXIST.DAT','HIDDEN.DAT','READONLY.DAT','SUB'):
        disk.replace(name,bytes(512) if name=='SUB' else b'original data'*100)
    volume=Volume(disk.data)
    for name,attr in (('HIDDEN.DAT',2),('READONLY.DAT',1),('SUB',16)):
        volume.data[volume.lookup(name)['offset']+11]=attr
    entry=volume.lookup('SUB')
    struct.pack_into('<I',volume.data,entry['offset']+28,0)
    offset=volume.cluster_offset(entry['cluster'])
    for index,(name,cluster) in enumerate(((b'.          ',entry['cluster']),(b'..         ',0))):
        pos=offset+index*32
        volume.data[pos:pos+11]=name
        volume.data[pos+11]=16
        struct.pack_into('<H',volume.data,pos+26,cluster)
    before=Volume(volume.data)
    disk.data=volume.data
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nEXCL\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'EXCL PASS', [('excl',b'EXCL PASS')] if native else (),floppy_writable=True)
    result=Volume(image.read_bytes())
    errors=struct.unpack('<10H',result.read_file('RESULT.BIN'))
    print('GPLDOS' if native else 'PC DOS',errors)
    assert errors==(0,80,80,80,5,3,0,4,4,4),errors
    assert result.read_file('NEW.DAT')==b'data'
    assert result.lookup('NEW.DAT')['attributes']==34
    try:
        result.lookup('FULLNEW.DAT')
    except FileNotFoundError:
        pass
    else:
        raise AssertionError('handle exhaustion created a directory entry')
    for name in ('EXIST.DAT','HIDDEN.DAT','READONLY.DAT','SUB'):
        assert result.lookup(name)==before.lookup(name)
        if name!='SUB':
            assert result.read_file(name)==before.read_file(name)
    assert result.mirrors_equal()
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','errors':errors,
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest(),
            'source_sha256':hashlib.sha256(original).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-exclusive-') as t:
        tmp=pathlib.Path(t);(tmp/'p.s').write_text(program())
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        records=[run(native,tmp) for native in (False,True)]
    (ROOT/'build/exclusive-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: exclusive creation, existing-name protection, attributes, missing parent, NUL and handle-exhaustion priority; PC DOS oracle')
