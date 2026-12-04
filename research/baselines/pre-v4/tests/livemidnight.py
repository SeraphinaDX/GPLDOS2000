# SPDX-License-Identifier: GPL-3.0-only
"""Real IRQ0-driven BIOS midnight rollover, without an injected day flag."""
import pathlib
import tempfile
import subprocess
import struct
import hashlib
import json
import datetime
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume


DATES=((2000,2,28),(2001,2,28),(2024,12,31),(2099,12,31))


def program(timefirst,date):
    source='''.intel_syntax noprefix
.code16
.global _start
_start:
mov cx,2000
mov dx,0x021c
mov ah,0x2b
int 0x21
cmp al,0
jne failed
mov ax,0x40
mov es,ax
cli
mov eax,dword ptr es:[0x6c]
mov dword ptr [saved_ticks],eax
mov al,byte ptr es:[0x70]
mov byte ptr [saved_roll],al
mov dword ptr es:[0x6c],0x1800ae
mov byte ptr es:[0x70],0
sti
mov di,100
wait_midnight:
hlt
cmp byte ptr es:[0x70],0
jne midnight
 dec di
jnz wait_midnight
jmp failed
midnight:
mov eax,dword ptr es:[0x6c]
mov dword ptr [results+20],eax
mov al,byte ptr es:[0x70]
mov byte ptr [results+28],al
'''
    if timefirst:
        source+='mov ah,0x2c\nint 0x21\n'
    for phase in range(2):
        source+=f'''mov ax,0x2acc
int 0x21
mov word ptr [results+{phase*10}],cx
mov word ptr [results+{phase*10+2}],dx
mov word ptr [results+{phase*10+4}],ax
mov ah,0x2c
int 0x21
mov word ptr [results+{phase*10+6}],cx
mov word ptr [results+{phase*10+8}],dx
'''
        if phase==0:
            source+='''mov ax,0x40
mov es,ax
mov eax,dword ptr es:[0x6c]
add eax,3
mov di,100
wait_progress:
hlt
cmp dword ptr es:[0x6c],eax
jae progressed
 dec di
jnz wait_progress
jmp failed
progressed:
'''
    source+='''mov ax,0x40
mov es,ax
cli
mov eax,dword ptr es:[0x6c]
mov dword ptr [results+24],eax
mov al,byte ptr es:[0x70]
mov byte ptr [results+29],al
mov eax,dword ptr [saved_ticks]
mov dword ptr es:[0x6c],eax
mov al,byte ptr [saved_roll]
mov byte ptr es:[0x70],al
sti
mov dx,offset output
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
failed:
mov al,'!'
out 0xe9,al
mov ax,0x4c01
int 0x21
saved_ticks: .long 0
saved_roll: .byte 0
output: .asciz "RESULT.BIN"
message: .asciz "LIVE PASS"
results: .space 32
'''
    year,month,day=date
    return source.replace('mov cx,2000\nmov dx,0x021c',f'mov cx,{year}\nmov dx,{month*256+day}')


def run(native,timefirst,date,tmp):
    (tmp/'p.s').write_text(program(timefirst,date))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('LIVE.COM',(tmp/'p.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nLIVE\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'LIVE PASS',[('live',b'LIVE PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=volume.read_file('RESULT.BIN')
    first=struct.unpack_from('<5H',result,0)
    second=struct.unpack_from('<5H',result,10)
    ticks_before,ticks_after=struct.unpack_from('<2I',result,20)
    expected=min(datetime.date(*date)+datetime.timedelta(days=1),datetime.date(2099,12,31))
    assert first[:3]==second[:3]==(expected.year,expected.month*256+expected.day,
                                  0x2a00+(expected.weekday()+1)%7),(first,second)
    assert first[3]==second[3]==0
    def hundredths(value):
        return (value>>8)*100+(value&255)
    assert 0<=hundredths(first[4])<hundredths(second[4])<200
    assert 0<=ticks_before<ticks_after<36
    assert result[28:30]==b'\x01\x00',result.hex()
    assert volume.mirrors_equal()
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','time_first':timefirst,
            'starting_date':date,
            'first':first,'second':second,'ticks_before':ticks_before,'ticks_after':ticks_after,
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-livemidnight-') as t:
        records=[run(native,timefirst,date,pathlib.Path(t)) for native in (False,True)
                 for timefirst in (False,True) for date in DATES]
    (ROOT/'build/livemidnight-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: live IRQ0 midnight, leap/non-leap/year/date-limit boundaries, exactly-once dates and timer progression; PC DOS oracle')
