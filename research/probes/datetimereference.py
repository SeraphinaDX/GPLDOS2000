# SPDX-License-Identifier: GPL-3.0-only
"""Record DATE/TIME grammar and blank-input cancellation on a fixed initial date."""
import argparse,json,struct,subprocess,tempfile
from pathlib import Path
import commandmatrix
from commandmatrix import ROOT,run

DATE_FORMS=['',' /?','/?',' /X',' /X /?',' /?extra',' 01-02-2000',' 1/2/00',
    ' 1.2.2000',' 2-29-2000',' 2-29-2001',' 13-01-2000',' 0-0-0',
    ' 1-1-80',' 1-1-79',' 1-1-2099',' 1-1-2100',' 1-1',' 1',' 2000-1-2',
    ' 1-2-2000 extra',' "1-2-2000"',' =1-2-2000']
TIME_FORMS=[' /?','/?',' /X',' /X /?',' 3:4',' 03:04:05',' 3:4:5.6',
    ' 24:00',' 12:00p',' 12:00a',' 1:02pm',' 23:59:59.99',' 0',' 12',
    ' 12:',' 12:00:00.999',' 12:00 extra',' "12:00"',' =12:00',' 25:00']
FIXTURE='''.intel_syntax noprefix
.code16
.global _start
_start:
mov cx,2000
mov dx,0x0102
mov ah,0x2b
int 0x21
test al,al
jnz failed
mov cx,0x0304
mov dx,0x0506
mov ah,0x2d
int 0x21
test al,al
jnz failed
mov ax,0x4c00
int 0x21
failed:
mov ax,0x4c01
int 0x21
'''

TRACE='''.intel_syntax noprefix
.code16
.global _start
_start:
mov ax,word ptr [0x16]
mov word ptr [parent],ax
mov si,0x81
skip:
lodsb
cmp al,' '
je skip
sub al,'0'
mov bl,al
lodsb
cmp al,'0'
jb id_ready
cmp al,'9'
ja id_ready
sub al,'0'
mov dl,al
mov al,bl
mov bl,10
mul bl
add al,dl
mov bl,al
id_ready:
mov byte ptr [case_id],bl
mov ax,0x3521
int 0x21
mov word ptr [old],bx
mov word ptr [old+2],es
mov dx,offset hook
mov ax,0x2521
int 0x21
mov dx,(end-_start+0x10f)/16
mov ax,0x3100
int 0x21
hook:
cmp ah,0x2c
je fixed_time
cmp ah,0x4c
je terminate
cmp ah,0x2b
je setter
cmp ah,0x2d
jne chain
setter:
push ax
push bx
mov bl,ah
mov al,'D'
out 0xe9,al
mov al,'T'
out 0xe9,al
mov al,'S'
out 0xe9,al
mov al,'E'
out 0xe9,al
mov al,'T'
out 0xe9,al
mov al,'!'
out 0xe9,al
mov al,byte ptr cs:[case_id]
out 0xe9,al
mov al,bl
out 0xe9,al
mov ax,cx
out 0xe9,al
mov al,ah
out 0xe9,al
mov ax,dx
out 0xe9,al
mov al,ah
out 0xe9,al
pop bx
pop ax
jmp chain
fixed_time:
mov cx,0x0304
mov dx,0x0506
iret
terminate:
pusha
push ds
mov ah,0x51
pushf
lcall cs:[old]
cmp bx,word ptr cs:[parent]
jne keep_hook
lds dx,dword ptr cs:[old]
mov ax,0x2521
pushf
lcall cs:[old]
keep_hook:
pop ds
popa
chain:
ljmp cs:[old]
old: .long 0
parent: .word 0
case_id: .byte 0
end:
'''


def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--native',action='store_true');p.add_argument('--stem',required=True)
    p.add_argument('--utility',choices=['DATE','TIME'],default='DATE')
    p.add_argument('--trace',action='store_true')
    p.add_argument('--more',action='store_true')
    p.add_argument('--empty-fields',action='store_true')
    p.add_argument('--date-empty-more',action='store_true')
    p.add_argument('--fixture-year',type=int,default=2000)
    p.add_argument('--query-hour',type=int)
    p.add_argument('--retry',action='store_true')
    p.add_argument('--input-help',action='store_true');a=p.parse_args()
    forms=DATE_FORMS if a.utility=='DATE' else TIME_FORMS
    if a.trace and a.utility=='TIME':forms=['']+forms
    if a.more:
        forms=([' 1-2',' 1-2-1',' 1-2-99',' 1-2-100',' 1-2-65535',' 1-2-65536',
                ' 255-1-2000',' 256-1-2000',' 1-255-2000',' 1-256-2000',
                ' 1/2-2000',' 1 2 2000',' 01-02-2000 ',' +1-2-2000',
                ' 1-2-2000,',' 1-2-2000 /?'] if a.utility=='DATE' else
               [' 3:4:5.60',' 3:4:5.100',' 3:4:5.255',' 3:4:5.256',
                ' 25:99:99.99',' 256:0',' 1:02p',' 1:02PM',' 1:02 pm',
                ' 0a',' 0p',' 13a',' 13p',' 12p',' 12a',' 23:59:59.1'])
    if a.empty_fields:
        forms=([' 1-',' 1--2000',' -2-2000',' 1-2-',' 1/2/',
                ' 1.2.',' 1-2-2000-',' 1-2-2000,,',' 1-2-2000;',
                ' 1-2-2000 ,',' 1-2-2000\t',' 1-2-2000='] if a.utility=='DATE' else
               [' 1:',' 1::',' 1::2',' 1:2:',' 1:2:.3',' 1:2:3.',
                ' 1.2',' 1:2.3',' :2',' 1:2:3,',' 1:2:3;', ' 1:2:3='])
    if a.date_empty_more:
        assert a.utility=='DATE'
        forms=[' 1/2/0',' 1/2/-',' 1/2/.',' 1-2/',' 1.2/',
               ' 1-2- ',' 1-2-,',' 1-2-.',' --',' //',' ..',
               ' 1-2-0',' 1-2-00',' 1/2',' 1-',' -2']
    if a.query_hour is not None:
        assert a.trace and a.utility=='TIME' and 0<=a.query_hour<24
        forms=['']
    if a.retry:forms=[' /X','']
    if a.input_help:forms=[' /X','']
    artifacts=ROOT/'build'/f'{a.stem}-artifacts';artifacts.mkdir(exist_ok=True)
    assert 1980<=a.fixture_year<=2099
    fixture=FIXTURE.replace('mov cx,2000',f'mov cx,{a.fixture_year}')
    (artifacts/'clock.s').write_text(fixture)
    with tempfile.TemporaryDirectory(prefix='datetime-') as t:
        w=Path(t);(w/'p.s').write_text(fixture)
        subprocess.run(['as','--32','-o',str(w/'p.o'),str(w/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
        data=(w/'p.com').read_bytes();(artifacts/'clock.com').write_bytes(data)
        files={'CLOCK.COM':data,'ENTER.DAT':b'\r\n\r\n\r\n'}
        if a.retry:files['ENTER.DAT']=b'bad\r\n'+(b'2-29-2000\r\n' if a.utility=='DATE' else b'1:02pm\r\n')
        if a.input_help:files['ENTER.DAT']=b'/?\r\n\r\n\r\n'
        if a.trace:
            trace=TRACE if a.query_hour is None else TRACE.replace('mov cx,0x0304',f'mov cx,{a.query_hour*256+4}')
            (w/'t.s').write_text(trace);(artifacts/'trace.s').write_text(trace)
            subprocess.run(['as','--32','-o',str(w/'t.o'),str(w/'t.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'t.com'),str(w/'t.o')],check=True)
            files['DTRACE.COM']=(w/'t.com').read_bytes();(artifacts/'trace.com').write_bytes(files['DTRACE.COM'])
    cases=[dict(name=f'{a.utility.lower()}-{i:02}',body=f'CLOCK.COM\r\nIF ERRORLEVEL 1 ECHO fixture-clock-failed\r\n'+(f'DTRACE.COM {i}\r\n' if a.trace else '')+f'ERR7.COM\r\n{a.utility}{tail}') for i,tail in enumerate(forms)]
    original_boot=commandmatrix.boot;logs=[]
    def capture(*args,**kwargs):
        raw=original_boot(*args,**kwargs);logs.append(raw);return raw
    commandmatrix.boot=capture
    report=run(cases,a.stem,clone=not a.native,runtime='PC DOS' if a.native else 'GPL-DOS',
        files=files,stdin_path='ENTER.DAT',capture_stderr=True,
        target_path=None if a.native else a.package/'COMMAND.COM',image_path=None if a.native else a.package/'gpldos-boot.img')
    if a.trace:
        calls=[]
        for i,raw in enumerate(logs):
            (artifacts/f'group-{i}.log').write_bytes(raw);pos=0
            while True:
                pos=raw.find(b'DTSET!',pos)
                if pos<0:break
                case_id,function,cx,dx=struct.unpack_from('<BBHH',raw,pos+6)
                assert case_id<len(cases) and function in (0x2b,0x2d)
                calls.append(dict(case_id=case_id,function=hex(function),cx=cx,dx=dx));pos+=12
        report['setter_calls']=calls
        suffix='reference' if a.native else 'clone-gpldos'
        (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')
        print('setter calls',calls)


if __name__=='__main__':main()
