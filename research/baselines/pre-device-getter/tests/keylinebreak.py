# SPDX-License-Identifier: GPL-3.0-only
"""BIOS-queued keyboard Ctrl-C during DOS buffered input."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from linebreak import program as redirected_program
from consoleline import ROW
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume


def program(enabled):
    source=redirected_program(enabled).replace('input: .asciz "INPUT.DAT"','input: .asciz "CON"')
    keys=((0x1e,65),(0x30,66),(0x2e,3),(0x2e,67),(0x20,68),(0x1c,13),(0x2c,90),(0x1c,13))
    queued='mov ax,0x0c00\nint 0x21\n'
    for scan,char in keys:
        queued+=f'mov cx,{scan*256+char}\nmov ah,5\nint 0x16\n'
    marker='push cs\npop es\nmov di,offset buffer'
    assert marker in source
    source=source.replace(marker,queued+marker,1)
    source=source.replace('mov al,byte ptr [traps]','mov ax,0x0c00\nint 0x21\nmov al,byte ptr [traps]',1)
    seek='xor bx,bx\nxor cx,cx\nxor dx,dx\nmov ax,0x4201\nint 0x21\nmov word ptr [position],ax\nmov word ptr [position+2],dx\n'
    assert seek in source
    source=source.replace(seek,'mov dword ptr [position],0\n',1)
    return source


def run(native,enabled,tmp):
    (tmp/'p.s').write_text(program(enabled))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('KBRK.COM',(tmp/'p.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nKBRK\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'CIN PASS',[('kbrk',b'CIN PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=volume.read_file('STATUS.BIN');echo=volume.read_file('OUTPUT.DAT')
    for i,line in enumerate((b'CD',b'Z')):
        row=result[i*ROW:(i+1)*ROW]
        assert row[:2]==bytes((16,len(line)))
        assert row[2:3+len(line)]==line+b'\r'
        assert row[3+len(line):ROW-2]==b'\xcc'*(ROW-5-len(line))
        assert row[-2:]==b'\x0d\x01'
    assert result[-1]==1
    assert echo==b'\r\nAB^C\r\nCD\rZ\r',echo
    assert volume.mirrors_equal()
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','break_enabled':enabled,
            'result_hex':result.hex(),'echo_hex':echo.hex(),
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-keylinebreak-') as t:
        records=[run(native,enabled,pathlib.Path(t)) for native in (False,True)
                 for enabled in (False,True)]
    (ROOT/'build/keylinebreak-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: BIOS-queued keyboard Ctrl-C, BREAK off/on, INT23 cancellation, guards and redirected echo; PC DOS oracle')
