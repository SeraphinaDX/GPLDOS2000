# SPDX-License-Identifier: GPL-3.0-only
"""Date validation, weekday and RTC oracle."""
import pathlib
import tempfile
import subprocess
import struct
import datetime
import json
import hashlib
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume

DATES=((1980,1,1),(2000,2,29),(2024,2,29),(2099,12,31),
       (1979,12,31),(2100,1,1),(2001,2,29),(2000,4,31),
       (2000,0,1),(2000,13,1),(2000,1,0))


def program(carry=True):
    s='.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'
    s+='''mov ax,0x2acc
stc
int 0x21
mov word ptr [initial],ax
mov word ptr [initial+2],cx
mov word ptr [initial+4],dx
mov ah,4
int 0x1a
mov word ptr [initial+6],cx
mov word ptr [initial+8],dx
'''
    for i,(year,month,day) in enumerate(DATES):
        s+=f'''mov cx,{year}
mov dx,{month*256+day}
mov ax,0x2bcc
stc
int 0x21
mov word ptr [results+{i*16}],ax
pushf
pop ax
and ax,1
mov word ptr [results+{i*16+2}],ax
mov ax,0x2acc
stc
int 0x21
mov word ptr [results+{i*16+4}],ax
mov word ptr [results+{i*16+6}],cx
mov word ptr [results+{i*16+8}],dx
pushf
pop ax
and ax,1
mov word ptr [results+{i*16+14}],ax
mov ah,4
int 0x1a
mov word ptr [results+{i*16+10}],cx
mov word ptr [results+{i*16+12}],dx
'''
    s+=f'''mov dx,offset output
xor cx,cx
mov ah,0x3c
int 0x21
mov bx,ax
mov dx,offset results
mov cx,{len(DATES)*16+16}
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
message: .asciz "DATES PASS"
results: .space {len(DATES)*16}
initial: .space 16
'''
    return s if carry else s.replace('stc\nint 0x21','clc\nint 0x21')


def run(native,tmp,carry=True):
    (tmp/'p.s').write_text(program(carry))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('DATES.COM',(tmp/'p.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nDATES\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'DATES PASS',[('dates',b'DATES PASS')] if native else (),floppy_writable=True)
    result=Volume(image.read_bytes()).read_file('RESULT.BIN')
    rows=[struct.unpack_from('<8H',result,i*16) for i in range(len(DATES))]
    print('GPLDOS' if native else 'PC DOS',rows)
    previous=None
    for value,row in zip(DATES,rows):
        try:
            date=datetime.date(*value)
            valid=1980<=date.year<=2099
        except ValueError:
            valid=False
        if valid:
            previous=date
        assert previous is not None
        weekday=(previous.weekday()+1)%7
        rtc_year=int(f'{previous.year:04d}',16)
        rtc_month_day=int(f'{previous.month:02d}{previous.day:02d}',16)
        expected=(0x2b00 if valid else 0x2bff,int(carry),0x2a00+weekday,
                  previous.year,previous.month*256+previous.day,rtc_year,
                  rtc_month_day,int(carry))
        assert row==expected,(value,row,expected)
    assert source.read_bytes()==original
    initial=struct.unpack_from('<5H',result,len(DATES)*16)
    rtc_year=int(f'{initial[3]:04x}')
    rtc_month=int(f'{initial[4]>>8:02x}')
    rtc_day=int(f'{initial[4]&255:02x}')
    rtc_date=datetime.date(rtc_year,rtc_month,rtc_day)
    assert initial[:3]==(0x2a00+(rtc_date.weekday()+1)%7,rtc_year,rtc_month*256+rtc_day)
    return {'runtime':'GPLDOS' if native else 'PC DOS','incoming_carry':carry,
            'dates':DATES,'rows':rows,'initial':initial,'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-dates-') as t:
        tmp=pathlib.Path(t)
        records=[run(native,tmp,carry) for native in (False,True) for carry in (False,True)]
    (ROOT/'build/date-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: date set/get, year bounds, leap days, weekday, RTC update, rejected-date preservation and carry; PC DOS oracle')
