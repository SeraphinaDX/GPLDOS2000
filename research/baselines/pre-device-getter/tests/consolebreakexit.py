# SPDX-License-Identifier: GPL-3.0-only
"""Ctrl-C termination status and inherited standard-handle cleanup."""
import pathlib
import tempfile
import struct
import hashlib
import json
from consolebreak import program
from exitclock import PARENT,compile_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume


def run(native,default,fn,tmp):
    child=program().replace('mov ah,1\nstc',f'mov ah,{fn}\nstc',1)
    child=child.replace('inc byte ptr cs:[traps]\niret','inc byte ptr cs:[traps]\nstc\nretf')
    if default:
        start=child.index('mov ax,0x3523\n')
        end=child.index('xor bx,bx\nxor cx,cx\nxor dx,dx\nmov ax,0x4200',start)
        child=child[:start]+child[end:]
        child=child.replace('push ds\nlds dx,dword ptr [old23]\nmov ax,0x2523\nint 0x21\npop ds\n','')
        marker='push ax\n'+''.join(f'mov al,{c}\nout 0xe9,al\n' for c in b'BREAKENTER')+'pop ax\n'
        child=child.replace(f'mov ah,{fn}\nstc',marker+f'mov ah,{fn}\nstc',1)
    parent=PARENT
    start=parent.index('cmp ax,0x2a\n')
    end=parent.index('mov dx,offset output',start)
    parent=parent[:start]+'''mov word ptr [results],ax
mov word ptr [results+2],0
mov al,byte ptr [parent_pic]
out 0x21,al
'''+parent[end:]
    compile_program(tmp,'CHILD',child);compile_program(tmp,'PARENT',parent)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    for name in ('CHILD','PARENT'):
        disk.replace(name+'.COM',(tmp/f'{name}.com').read_bytes())
    disk.replace('INPUT.DAT',b'\x03X\r');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nPARENT\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    parent_return=True
    try:
        boot(image,b'A> ' if native else b'EXITCLOCK PASS',[('parent',b'EXITCLOCK PASS')] if native else (),
             floppy_writable=True,startup_timeout=3 if default and not native else 12)
    except AssertionError as error:
        if native or not default:
            raise
        emitted=str(error).split('console=',1)[-1]
        assert 'BREAKENTER' in emitted and 'EXITCLOCK PASS' not in emitted
        parent_return=False
    if not parent_return:
        assert source.read_bytes()==original
        return {'runtime':'PC DOS','default_handler':True,'function':fn,
                'parent_return_observed':False,'bounded_observation':True,
                'source_sha256':hashlib.sha256(original).hexdigest(),
                'child_sha256':hashlib.sha256((tmp/'CHILD.com').read_bytes()).hexdigest()}
    volume=Volume(image.read_bytes());status=struct.unpack('<2H',volume.read_file('EXIT.BIN'))
    echo=volume.read_file('OUTPUT.DAT')
    assert status==(0x0100,0),(native,default,fn,status)
    assert echo==b'\r\n^C\r\n',echo
    assert volume.mirrors_equal()
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','default_handler':default,'function':fn,
            'parent_return_observed':True,
            'status':status,'echo_hex':echo.hex(),
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'parent_sha256':hashlib.sha256((tmp/'PARENT.com').read_bytes()).hexdigest(),
            'child_sha256':hashlib.sha256((tmp/'CHILD.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-break-exit-') as t:
        records=[run(native,default,fn,pathlib.Path(t)) for native in (False,True)
                 for default in (False,True) for fn in (1,8)]
    (ROOT/'build/consolebreakexit-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: custom Ctrl-C termination matches PC DOS; native default termination and bounded reference COMMAND behavior recorded')
