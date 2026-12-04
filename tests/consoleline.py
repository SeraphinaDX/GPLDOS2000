# SPDX-License-Identifier: GPL-3.0-only
"""Buffered DOS line input over redirected standard handles."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from consolein import program as byte_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume

CASES=((b'Alpha\rBeta\r',16),(b'ab\x08C\rZ\r',16),
       (b'A\x09B\rC\r',16),(b'ABCDEFG\rZ\r',5),
       (b'AB\nCD\rZ\r',16),(b'A\x1aB\rZ\r',16),
       (b'A\t\x08B\rC\r',16),(b'A\x1a\x08B\rC\r',16),
       (b'AB\rZ\r',0),(b'AB\rZ\r',1),(b'A'*260+b'\rZ\r',255),
       (b'ABCD\x08\x08\x08Z\rQ\r',16))
BUFFER=260
ROW=BUFFER+2


def program(maximum,carry=True):
    source=byte_program()
    start=source.index('mov ah,0x0b\n')
    end=source.index('mov bx,word ptr [savein]',start)
    calls=''
    for i in range(2):
        calls+=f'''push cs
pop es
mov di,offset buffer
mov cx,{BUFFER}
mov al,0xcc
rep stosb
mov byte ptr [buffer],{maximum}
mov byte ptr [buffer+1],0
mov dx,offset buffer
mov ax,0x0acc
stc
int 0x21
mov byte ptr [results+{i*ROW+BUFFER}],al
pushf
pop ax
and ax,1
mov byte ptr [results+{i*ROW+BUFFER+1}],al
mov si,offset buffer
mov di,offset results+{i*ROW}
mov cx,{BUFFER}
rep movsb
'''
    calls+='xor bx,bx\nxor cx,cx\nxor dx,dx\nmov ax,0x4201\nint 0x21\nmov word ptr [position],ax\nmov word ptr [position+2],dx\n'
    source=source[:start]+calls+source[end:]
    source=source.replace('mov cx,20\nmov ah,0x40',f'mov cx,{ROW*2+4}\nmov ah,0x40').replace('results: .space 20',f'results: .space {ROW*2}\nposition: .long 0\nbuffer: .space {BUFFER}')
    return source if carry else source.replace('stc\nint 0x21','clc\nint 0x21')


def run(native,tmp,data,maximum,carry=True,source_image=None,flush=False):
    assembly=program(maximum,carry)
    if flush:assembly=assembly.replace('mov ax,0x0acc','mov ax,0x0c0a')
    (tmp/'p.s').write_text(assembly)
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=pathlib.Path(source_image) if source_image is not None else ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('CLINE.COM',(tmp/'p.com').read_bytes());disk.replace('INPUT.DAT',data)
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nCLINE\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'CIN PASS',[('cline',b'CIN PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=volume.read_file('STATUS.BIN');echo=volume.read_file('OUTPUT.DAT')
    for i in range(2):
        row=result[i*ROW:(i+1)*ROW]
        if maximum==0:
            assert row[:2]==bytes(2)
            assert row[2:BUFFER]==bytes((0xcc,))*(BUFFER-2)
            assert row[BUFFER:]==bytes((0,int(carry))),row[BUFFER:].hex()
        else:
            assert row[0]==maximum and row[1]<maximum
            assert row[2+row[1]]==13
            assert row[3+row[1]:BUFFER]==bytes((0xcc,))*(BUFFER-3-row[1])
            assert row[BUFFER:]==bytes((13,int(carry)))
    assert int.from_bytes(result[ROW*2:ROW*2+4],'little')==(len(data) if maximum else 0)
    assert volume.read_file('INPUT.DAT')==data
    assert volume.mirrors_equal()
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','input_hex':data.hex(),'maximum':maximum,
            'incoming_carry':carry,'flush':flush,'result_hex':result.hex(),'echo_hex':echo.hex(),
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-consoleline-') as t:
        records=[]
        for data,maximum in CASES:
            for carry in (False,True):
                reference=run(False,pathlib.Path(t),data,maximum,carry)
                native=run(True,pathlib.Path(t),data,maximum,carry)
                assert native['result_hex']==reference['result_hex'],(data,reference,native)
                assert native['echo_hex']==reference['echo_hex'],(data,reference,native)
                records.extend((reference,native))
    (ROOT/'build/consoleline-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: redirected buffered lines, echo/editing/overflow, guard bytes, AL and carry; PC DOS oracle')
