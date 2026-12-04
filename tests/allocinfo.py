# SPDX-License-Identifier: GPL-3.0-only
"""Legacy drive allocation information runtime oracle."""
import pathlib
import tempfile
import subprocess
import struct
import hashlib
import json
import sys
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume
from fcbdeletes import partitioned
sys.path.insert(0,str(ROOT/'tools'))
from mkvol import blank


def program(fat16=False, carry=True):
    s='.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'
    for i,(ah,drive) in enumerate(((0x1b,26),(0x1c,0),(0x1c,3 if fat16 else 1),(0x1c,26))):
        s+=f'''mov ax,{ah*256+0xcc}
mov dx,{drive}
mov cx,0x1234
push ds
stc
int 0x21
pushf
pop si
mov word ptr cs:[results+{i*8}],ax
mov word ptr cs:[results+{i*8+2}],cx
mov word ptr cs:[results+{i*8+4}],dx
and si,1
shl si,8
mov word ptr cs:[results+{i*8+6}],si
cmp al,0xff
je skip{i}
mov al,byte ptr [bx]
mov byte ptr cs:[results+{i*8+6}],al
skip{i}:
pop ds
'''
    s+='''mov dx,offset output
xor cx,cx
mov ah,0x3c
int 0x21
mov bx,ax
mov dx,offset results
mov cx,32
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
output: .asciz "RESULT.BIN"
message: .asciz "ALLOC PASS"
results: .space 32
'''
    return s if carry else s.replace("stc\nint 0x21", "clc\nint 0x21")


def run(native,tmp,fat16=False,carry=True):
    (tmp/'p.s').write_text(program(fat16,carry))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('ALLOC.COM',(tmp/'p.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nALLOC\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    if fat16:
        volume=blank((ROOT/'build/boot.bin').read_bytes(),size_mib=24)
        destination=tmp/'c.img'
        destination_bytes=bytes(volume if native else partitioned(volume))
        destination.write_bytes(destination_bytes)
    boot(image,b'A> ' if native else b'ALLOC PASS',[('alloc',b'ALLOC PASS')] if native else (),floppy_writable=True,
         hard_disk=destination if fat16 else None,hard_disk_readonly=False)
    result=Volume(image.read_bytes()).read_file('RESULT.BIN')
    rows=[struct.unpack_from('<4H',result,i*8) for i in range(4)]
    print('GPLDOS' if native else 'PC DOS',rows)
    expected=[(0x1b01,512,2847,0x1f0),(0x1c01,512,2847,0x1f0),
              (0x1c04,512,Volume(volume).clusters,0x1f8) if fat16 else (0x1c01,512,2847,0x1f0),
              (0x1cff,0x1234,26,0x100)]
    if not carry:
        expected=[row[:3]+(row[3]&255,) for row in expected]
    assert rows==expected,(rows,expected)
    if fat16:
        assert destination.read_bytes()==destination_bytes
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','fat_bits':16 if fat16 else 12,
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest(),
            'incoming_carry':carry,'rows':rows}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-allocinfo-') as t:
        tmp=pathlib.Path(t)
        records=[run(native,tmp,fat16,carry) for native in (False,True)
                 for fat16 in (False,True) for carry in (False,True)]
    (ROOT/'build/allocinfo-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: allocation geometry, media pointer, drive selection, invalid drive and carry preservation on FAT12/16; PC DOS oracle')
