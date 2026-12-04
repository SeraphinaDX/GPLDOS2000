# SPDX-License-Identifier: GPL-3.0-only
"""Bounded EOF waiting probes; separate from nonblocking AH=06h tests."""
import pathlib
import tempfile
import subprocess
import json
import hashlib
from boot import ROOT,boot
from reference import Fat12


def run(native,fn,tmp,package=None):
    source_code=f'''.intel_syntax noprefix
.code16
.global _start
_start:
mov dx,offset filename
mov ax,0x3d00
int 0x21
mov bx,ax
xor cx,cx
mov ah,0x46
int 0x21
mov ah,0x3e
int 0x21
mov si,offset waiting
call emit
mov ah,{fn}
int 0x21
mov si,offset returned
call emit
mov ax,0x4c00
int 0x21
emit:
lodsb
test al,al
jz done
out 0xe9,al
jmp emit
done:
ret
filename: .asciz "EMPTY.DAT"
waiting: .asciz "EOFWAIT"
returned: .asciz "EOFRETURN"
'''
    (tmp/'p.s').write_text(source_code)
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=pathlib.Path(package)/'gpldos-boot.img' if native and package else ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('EOF.COM',(tmp/'p.com').read_bytes());disk.replace('EMPTY.DAT',b'')
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\n' if native else b'@ECHO OFF\r\nEOF\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    try:
        boot(image,b'A> ' if native else b'EOFRETURN',
             [('eof',b'EOFRETURN')] if native else (), command_timeout=2, startup_timeout=3)
    except AssertionError as error:
        # Native timeout tuples include the expected response as a separate item;
        # require the actual emitted-byte span to contain no return marker.
        if native:
            assert isinstance(error.args[0],tuple)
            assert b'EOFWAIT' in error.args[0][1] and b'EOFRETURN' not in error.args[0][1]
        else:
            emitted=str(error).split('console=',1)[-1]
            assert 'EOFWAIT' in emitted and 'EOFRETURN' not in emitted
    else:
        raise AssertionError(f'AH={fn:02x} returned at physical EOF')
    assert image.read_bytes()==disk.data
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','function':fn,'bounded_wait_verified':True,
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-console-eof-') as t:
        records=[run(native,fn,pathlib.Path(t)) for native in (False,True) for fn in (1,7,8)]
    (ROOT/'build/consoleeof-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: AH=01/07/08 do not return at redirected physical EOF during bounded observations; PC DOS oracle')
