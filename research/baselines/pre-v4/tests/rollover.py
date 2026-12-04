# SPDX-License-Identifier: GPL-3.0-only
"""Controlled BIOS midnight indicator and DOS calendar interaction oracle."""
import pathlib
import tempfile
import subprocess
import struct
import datetime
import json
import hashlib
from clocktime import program as time_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume

CASES=((2000,2,28,1,False),(2000,2,28,1,True),
       (2000,2,29,1,True),(2001,2,28,1,False),
       (2024,12,31,1,True),(2024,1,1,2,True),(2099,12,31,1,False),
       (2024,12,31,1,'settime'),(2024,12,31,1,'setdate'),(2024,1,1,0,False))


def program():
    template=time_program()
    marker='mov ax,0x40\nmov es,ax\nmov dword ptr es:[0x6c],0'
    s=template[:template.index(marker)]
    for i,(year,month,day,count,timefirst) in enumerate(CASES):
        s+=f'''mov cx,{year}
mov dx,{month*256+day}
mov ah,0x2b
int 0x21
mov ax,0x40
mov es,ax
mov dword ptr es:[0x6c],0
mov byte ptr es:[0x70],{count}
'''
        if timefirst=='settime':
            s+='xor cx,cx\nxor dx,dx\nmov ah,0x2d\nint 0x21\n'
        elif timefirst=='setdate':
            s+='mov cx,2020\nmov dx,0x0101\nmov ah,0x2b\nint 0x21\n'
        elif timefirst:
            s+='mov ah,0x2c\nint 0x21\n'
        for j in range(2):
            s+=f'''mov ax,0x2acc
int 0x21
mov word ptr [results+{i*20+j*6}],cx
mov word ptr [results+{i*20+j*6+2}],dx
mov word ptr [results+{i*20+j*6+4}],ax
'''
        s+=f'''mov ah,4
int 0x1a
mov word ptr [results+{i*20+12}],cx
mov word ptr [results+{i*20+14}],dx
mov ax,0x40
mov es,ax
mov al,byte ptr es:[0x70]
mov byte ptr [results+{i*20+16}],al
'''
    suffix=template[template.index('mov ax,0x40\nmov es,ax\nmov eax,dword ptr [saved]'):]
    suffix=suffix.replace('mov cx,64\n',f'mov cx,{len(CASES)*20}\n').replace('results: .space 48',f'results: .space {len(CASES)*20}')
    return s+suffix


def run(native,tmp):
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('CLOCK.COM',(tmp/'p.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nCLOCK\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'CLOCK PASS',[('clock',b'CLOCK PASS')] if native else (),floppy_writable=True)
    result=Volume(image.read_bytes()).read_file('RESULT.BIN')
    rows=[struct.unpack_from('<10H',result,i*20) for i in range(len(CASES))]
    print('GPLDOS' if native else 'PC DOS',rows)
    for case,row in zip(CASES,rows):
        year,month,day,count,mode=case
        original_date=datetime.date(year,month,day)
        expected=min(original_date+datetime.timedelta(days=count),datetime.date(2099,12,31))
        if mode=='setdate':
            expected=datetime.date(2020,1,1)
        rtc_date=expected if mode in ('settime','setdate') else original_date
        rtc_year=int(f'{rtc_date.year:04d}',16)
        rtc_month_day=int(f'{rtc_date.month:02d}{rtc_date.day:02d}',16)
        date_words=(expected.year,expected.month*256+expected.day,
                    0x2a00+(expected.weekday()+1)%7)
        assert row==date_words*2+(rtc_year,rtc_month_day,0,0),(case,row)
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','cases':CASES,'rows':rows,
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-rollover-') as t:
        tmp=pathlib.Path(t);(tmp/'p.s').write_text(program())
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        reference=run(False,tmp)
        native=run(True,tmp)
    (ROOT/'build/rollover-results.json').write_text(json.dumps([reference,native],indent=2)+'\n')
    print('PASS: midnight counts, date/time query order, leap/month/year boundaries, cap, setters and RTC synchronization; PC DOS oracle')
