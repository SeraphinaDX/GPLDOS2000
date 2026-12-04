# SPDX-License-Identifier: GPL-3.0-only
"""Temporary file creation semantics and unique-name persistence."""
import pathlib
import tempfile
import subprocess
import struct
import json
import hashlib
import posixpath
import sys
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume
from fcbdeletes import partitioned
sys.path.insert(0,str(ROOT/'tools'))
from mkvol import blank

PATHS=('', 'A:', 'A:/', 'MISSING/', '.', 'A:.')

def program(subdirectory=False,drive='A'):
    s='.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'
    if drive=='C':
        s+='mov dl,2\nmov ah,0x0e\nint 0x21\n'
    if subdirectory:
        s+='''mov dx,offset directory
mov ah,0x39
int 0x21
mov dx,offset directory
mov ah,0x3b
int 0x21
jc failed
'''
    for i,path in enumerate(PATHS):
        s+=f'''mov dx,offset path{i}
mov cx,2
mov ah,0x5a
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
mov word ptr [result{i}],ax
'''
    s+='''mov dx,offset output
xor cx,cx
mov ah,0x3c
int 0x21
mov bx,ax
mov dx,offset result0
mov cx,396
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
mov dl,0
mov ah,0x0e
int 0x21
mov ax,0x4c00
int 0x21
failed:
mov al,'!'
out 0xe9,al
mov ax,0x4c01
int 0x21
directory: .asciz "SUB"
payload: .ascii "temp"
output: .asciz "RESULT.BIN"
message: .asciz "TEMP PASS"
'''
    for i,path in enumerate(PATHS):
        data=path.replace('A:',drive+':').replace('/',chr(92)).encode()+b'\0'
        s+=f'result{i}: .word 0\npath{i}: .byte '+','.join(str(x) for x in data)+f'\n.space {64-len(data)}\n'
    return s


def run(native,tmp,subdirectory=False,fat16=False):
    drive='C' if fat16 else 'A'
    (tmp/'p.s').write_text(program(subdirectory,drive))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('TEMP.COM',(tmp/'p.com').read_bytes())
    if fat16:
        target=Volume(blank((ROOT/'build/boot.bin').read_bytes(),size_mib=24))
        target.add_file('00000001',b'keep this existing file')
        destination=tmp/'c.img'
        destination.write_bytes(target.data if native else partitioned(target.data))
    else:
        disk.replace('00000001',b'keep this existing file')
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nTEMP\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    def start():
        boot(image,b'A> ' if native else b'TEMP PASS',[('temp',b'TEMP PASS')] if native else (),floppy_writable=True,
             hard_disk=destination if fat16 else None,hard_disk_readonly=False)
    def contents():
        data=destination.read_bytes() if fat16 else image.read_bytes()
        return data[63*512:63*512+24*1024*1024] if fat16 and not native else data
    start()
    result_path='SUB/RESULT.BIN' if subdirectory else 'RESULT.BIN'
    volume=Volume(contents());result=volume.read_file(result_path)
    rows=[(struct.unpack_from('<H',result,i*66)[0],result[i*66+2:i*66+66].split(b'\0')[0].decode('ascii')) for i in range(6)]
    print('GPLDOS' if native else 'PC DOS',rows)
    def resolve(name):
        path=name.removeprefix(drive+':').replace('\\','/')
        return posixpath.normpath(path if path.startswith('/') else
                                 ('SUB/' if subdirectory else '')+path).lstrip('/')
    def inspect(rows, volume):
        assert [row[0] for row in rows]==[0,0,0,3,0,0]
        for index in (0,1,2,4,5):
            _,name=rows[index]
            prefix=PATHS[index].replace('A:',drive+':').replace('/','\\').rstrip('\\')+'\\'
            assert name.startswith(prefix)
            filename=name[len(prefix):]
            assert len(filename)==8 and filename.isalnum(),name
            relative=resolve(name)
            assert volume.read_file(relative)==b'temp'
            assert volume.lookup(relative)['attributes']==34
        assert len({resolve(name) for error,name in rows if not error})==5
        assert volume.read_file('00000001')==b'keep this existing file'
        assert volume.mirrors_equal()
    inspect(rows,volume)
    # Reboot resets the original generator; exclusive creation must resolve
    # collisions with persistent names rather than truncate those files.
    start()
    reboot_volume=Volume(contents())
    result=reboot_volume.read_file(result_path)
    reboot_rows=[(struct.unpack_from('<H',result,i*66)[0],result[i*66+2:i*66+66].split(b'\0')[0].decode('ascii')) for i in range(6)]
    inspect(reboot_rows,reboot_volume)
    first_names={resolve(name) for error,name in rows if not error}
    assert first_names.isdisjoint({resolve(name) for error,name in reboot_rows if not error})
    for error,name in rows:
        if error:
            continue
        relative=resolve(name)
        assert reboot_volume.lookup(relative)==volume.lookup(relative)
        assert reboot_volume.read_file(relative)==b'temp'
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','first':rows,'reboot':reboot_rows,
            'subdirectory':subdirectory,
            'fat_bits':16 if fat16 else 12,
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-tempfiles-') as t:
        tmp=pathlib.Path(t)
        records=[run(native,tmp,subdirectory,fat16) for native in (False,True)
                 for subdirectory in (False,True) for fat16 in (False,True)]
    (ROOT/'build/tempfile-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: temporary files, prefixes, attributes, missing parent, unique names and reboot collision recovery; PC DOS oracle')
