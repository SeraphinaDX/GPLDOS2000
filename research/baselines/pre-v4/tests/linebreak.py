# SPDX-License-Identifier: GPL-3.0-only
"""INT 23h during buffered line input, with BREAK off/on."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from consoleline import program as line_program,ROW
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume


def program(enabled):
    source=line_program(16)
    setup=f'''mov ax,0x3523
int 0x21
mov word ptr [old23],bx
mov word ptr [old23+2],es
mov dx,offset handler
mov ax,0x2523
int 0x21
mov ax,0x3300
int 0x21
mov byte ptr [oldbreak],dl
mov dl,{int(enabled)}
mov ax,0x3301
int 0x21
'''
    source=source.replace('_start:\n','_start:\n'+setup,1)
    restore='''mov al,byte ptr [traps]
mov byte ptr [trap_result],al
mov dl,byte ptr [oldbreak]
mov ax,0x3301
int 0x21
push ds
lds dx,dword ptr [old23]
mov ax,0x2523
int 0x21
pop ds
'''
    source=source.replace('mov bx,word ptr [savein]',restore+'mov bx,word ptr [savein]',1)
    source=source.replace(f'mov cx,{ROW*2+4}\nmov ah,0x40',f'mov cx,{ROW*2+5}\nmov ah,0x40')
    source=source.replace('position: .long 0','position: .long 0\ntrap_result: .byte 0')
    source+='''
old23: .long 0
oldbreak: .byte 0
traps: .byte 0
handler:
inc byte ptr cs:[traps]
iret
'''
    return source


def run(native,enabled,tmp,data=b'AB\x03CD\rZ\r'):
    (tmp/'p.s').write_text(program(enabled))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('LBRK.COM',(tmp/'p.com').read_bytes());disk.replace('INPUT.DAT',data)
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nLBRK\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'CIN PASS',[('lbrk',b'CIN PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=volume.read_file('STATUS.BIN');echo=volume.read_file('OUTPUT.DAT')
    assert result[-1]==data.count(b'\x03')
    assert int.from_bytes(result[-5:-1],'little')==len(data)
    expected_lines=(data.split(b'\r')[0].split(b'\x03')[-1],data.split(b'\r')[1])
    for i,line in enumerate(expected_lines):
        row=result[i*ROW:(i+1)*ROW]
        assert row[:2]==bytes((16,len(line)))
        assert row[2:3+len(line)]==line+b'\r'
        assert row[3+len(line):ROW-2]==b'\xcc'*(ROW-5-len(line))
        assert row[-2:]==b'\x0d\x01'
    assert volume.read_file('INPUT.DAT')==data
    assert volume.mirrors_equal()
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','break_enabled':enabled,
            'input_hex':data.hex(),'result_hex':result.hex(),'echo_hex':echo.hex(),
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-linebreak-') as t:
        records=[]
        for enabled in (False,True):
            for data in (b'AB\x03CD\rZ\r', b'ABCD\x03Z\rQ\r', b'\x03\x03Z\rQ\r', b'A\t\x03Z\rQ\r'):
                reference=run(False,enabled,pathlib.Path(t),data)
                native=run(True,enabled,pathlib.Path(t),data)
                assert native['result_hex']==reference['result_hex'],(enabled,data)
                assert native['echo_hex']==reference['echo_hex'],(enabled,data)
                records.extend((reference,native))
    (ROOT/'build/linebreak-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: buffered Ctrl-C cancellation, BREAK off/on, repeated callbacks, preserved guards, input positions and echo; PC DOS oracle')
