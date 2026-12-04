# SPDX-License-Identifier: GPL-3.0-only
"""FCB close/termination timestamp oracle, separate from handle semantics."""
import pathlib
import tempfile
import struct
import hashlib
import json
from exitclock import PARENT,compile_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume

CHILD='''.intel_syntax noprefix
.code16
.global _start
_start:
in al,0x21
or al,1
out 0x21,al
mov cx,2024
mov dx,0x0506
mov ah,0x2b
int 0x21
mov cx,0x0c22
mov dx,0x3800
mov ah,0x2d
int 0x21
mov dx,offset fcb
mov ah,0x16
int 0x21
cmp al,0
jne failed
mov word ptr [fcb+14],4
mov dx,offset payload
mov ah,0x1a
int 0x21
mov dx,offset fcb
mov ah,0x15
int 0x21
cmp al,0
jne failed
mov cx,0x0e00
xor dx,dx
mov ah,0x2d
int 0x21
# CLOSE
mov ax,0x4c2a
int 0x21
failed:
mov ax,0x4c01
int 0x21
fcb: .byte 0
.ascii "NEW     DAT"
.space 25
payload: .ascii "data"
'''


def run(native,close,tmp):
    action=''
    if close:
        if close in ('override','clean-override'):
            action+='mov word ptr [fcb+22],0x0842\nmov word ptr [fcb+20],0x2a23\n'
        if isinstance(close,str) and 'size-' in close:
            action+=f'mov dword ptr [fcb+16],{int(close.rsplit('-',1)[1])}\n'
        if isinstance(close,str) and close.startswith('clean-'):
            action='mov dx,offset fcb\nmov ah,0x10\nint 0x21\nmov dx,offset fcb\nmov ah,0x0f\nint 0x21\n'+action
        action+='mov dx,offset fcb\nmov ah,0x10\nint 0x21'
    child=CHILD.replace('# CLOSE',action)
    compile_program(tmp,'CHILD',child)
    parent=PARENT
    start=parent.index('mov dx,offset filename\nmov di,offset checked')
    end=parent.index('mov al,byte ptr [parent_pic]',start)
    parent=parent[:start]+parent[end:]
    compile_program(tmp,'PARENT',parent)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    for name in ('PARENT','CHILD'):
        disk.replace(name+'.COM',(tmp/f'{name}.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nPARENT\r\n')
    before=Volume(disk.data)
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'EXITCLOCK PASS',[('parent',b'EXITCLOCK PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes())
    stamp=struct.unpack('<2H',volume.read_file('EXIT.BIN'))
    print('GPLDOS' if native else 'PC DOS',close,stamp,volume.read_file('NEW.DAT'))
    assert stamp==((0x0842,0x2a23) if close=='override' else (0x645b,0x58a6)),stamp
    if isinstance(close,str) and 'size-' in close:
        length=4 if close.startswith('clean-') else int(close.rsplit('-',1)[1])
        record=volume.lookup('NEW.DAT')
        assert record['size']==length
        assert len(list(volume.chain(record['cluster'])))==1
        content=volume.read_file('NEW.DAT')
        assert len(content)==length
        assert content[:min(4,length)]==b'data'[:min(4,length)]
    else:
        assert volume.read_file('NEW.DAT')==(b'data' if close else b'')
    if not close:
        assert volume.lookup('NEW.DAT')['cluster']==0
    new_allocations={c for c in range(2,volume.clusters+2) if before.get(c)==0 and volume.get(c)!=0}
    for name in ('NEW.DAT','EXIT.BIN'):
        new_allocations.difference_update(volume.chain(volume.lookup(name)['cluster']))
    assert len(new_allocations)==(0 if close else 1)
    assert volume.mirrors_equal()
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','close':close,'stamp':stamp,
            'size':volume.lookup('NEW.DAT')['size'],
            'published_chain_length':len(list(volume.chain(volume.lookup('NEW.DAT')['cluster']))),
            'unpublished_allocations':len(new_allocations),
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'parent_sha256':hashlib.sha256((tmp/'PARENT.com').read_bytes()).hexdigest(),
            'child_sha256':hashlib.sha256((tmp/'CHILD.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-fcbclock-') as t:
        records=[run(native,close,pathlib.Path(t)) for native in (False,True)
                 for close in (False,True,'override','size-0','size-2','size-8','clean-size-2','clean-override')]
    (ROOT/'build/fcbclock-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: FCB close/exit metadata, caller timestamps, unpublished file length and allocation persistence; PC DOS oracle')
