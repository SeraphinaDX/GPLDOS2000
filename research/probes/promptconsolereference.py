# SPDX-License-Identifier: GPL-3.0-only
"""Snapshot primary PROMPT before line input using an authored resident probe."""
import argparse
import hashlib
import json
import re
import struct
import subprocess
import tempfile
from pathlib import Path
from commandmatrix import ROOT
from reference import Fat12
from boot import boot


PROFILES=[('default',None,False),('literal','MARK',False),
          ('symbols','$B$G$L$Q$$',False),('drive','$N',False),
          ('path','$P$G',False),('subdir','$P$G',True),
          ('lowercase','$p$g$n',True),('unknown','a$Xb$zc$',False),
          ('backspace','ab$Hc',False),('newline','a$_b',False),
          ('escape','a$Eb',False),('version','$V',False),
          ('date','$D',False),('time','$T',False),
          ('mixed','[$D][$T][$P][$V]',True),('dollar','$$x$$',False)]


SOURCE='''.intel_syntax noprefix
.code16
.global _start
.global resident_end
_start:
mov ax,3
int 0x10
mov ax,0x3521
int 0x21
mov word ptr [old21],bx
mov word ptr [old21+2],es
mov dx,offset handler
mov ax,0x2521
int 0x21
mov dx,(resident_end+15)/16
mov ax,0x3100
int 0x21
handler:
cmp ah,0x2a
je date
cmp ah,0x2c
je time
cmp ah,0x0a
je snapshot
cmp ax,0x0c0a
je snapshot
ljmp cs:[old21]
date:
mov cx,2000
mov dx,0x0102
xor al,al
iret
time:
mov cx,0x0304
mov dx,0x0506
iret
snapshot:
cli
push cs
pop ds
xor bx,bx
mov ah,3
int 0x10
mov word ptr [header+5],dx
mov si,offset header
mov cx,7
emit_header:
lodsb
out 0xe9,al
loop emit_header
mov ax,0xb800
mov ds,ax
xor si,si
mov cx,4000
emit_screen:
lodsb
out 0xe9,al
loop emit_screen
push cs
pop ds
mov si,offset done
mov cx,16
emit_done:
lodsb
out 0xe9,al
loop emit_done
stop:
hlt
jmp stop
old21: .long 0
header: .ascii "PMSC!"
.word 0
done: .ascii "PROMPT SNAP DONE"
.byte 10
resident_end:
'''


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--package',type=Path,required=True)
    p.add_argument('--native',action='store_true')
    p.add_argument('--stem',default='prompt-console-v1')
    p.add_argument('--hook',choices=['absent','empty','pending','wrong'])
    a=p.parse_args()
    source=ROOT/'images/pcdos2000/disk01.img' if a.native else a.package/'gpldos-boot.img'
    original=source.read_bytes()
    artifacts=ROOT/'build'/f'{a.stem}-artifacts'
    artifacts.mkdir(exist_ok=True)
    probe_source=SOURCE
    profiles=PROFILES
    if a.hook:
        profiles=[('hook-'+a.hook,'MARK',False)]
        install='''mov ax,0x352f
int 0x21
mov word ptr [old2f],bx
mov word ptr [old2f+2],es
mov dx,offset hook2f
mov ax,0x252f
int 0x21
'''
        reply={'absent':'mov ax,0\nmov cx,2',
               'empty':'mov ax,0xbabe\nxor cx,cx',
               'pending':'mov ax,0xbabe\nmov cx,word ptr cs:[pending]',
               'wrong':'mov ax,0xbabf\nmov cx,2'}[a.hook]
        hook='''hook2f:
cmp ax,0x4a10
jne hook_chain
cmp bx,0
je hook_poll
cmp bx,1
jne hook_chain
push ax
mov al,'H'
out 0xe9,al
mov al,'K'
out 0xe9,al
mov al,'A'
out 0xe9,al
mov al,'!'
out 0xe9,al
push bx
push cx
mov ax,0x0e2b
xor bx,bx
int 0x10
pop cx
pop bx
pop ax
dec word ptr cs:[pending]
iret
hook_poll:
push ax
mov al,'H'
out 0xe9,al
mov al,'K'
out 0xe9,al
mov al,'P'
out 0xe9,al
mov al,'!'
out 0xe9,al
pop ax
'''+reply+'''
iret
hook_chain:
ljmp cs:[old2f]
old2f: .long 0
pending: .word 2
'''
        probe_source=probe_source.replace('mov ax,0x3521',install+'mov ax,0x3521')
        probe_source=probe_source.replace('resident_end:\n',hook+'resident_end:\n')
    (artifacts/'probe.s').write_text(probe_source)
    # Linker computes the resident size because the end label is relocated.
    fixture=probe_source.replace('mov dx,(resident_end+15)/16','mov dx,offset resident_paras')
    with tempfile.TemporaryDirectory(prefix='prompt-console-') as t:
        w=Path(t)
        (w/'p.s').write_text(fixture)
        (w/'p.ld').write_text('OUTPUT_FORMAT(binary)\nOUTPUT_ARCH(i386)\nENTRY(_start)\nSECTIONS { . = 0x100; .text : { *(.text) } resident_paras = (resident_end+15)/16; /DISCARD/ : { *(.data) *(.bss) } }\n')
        subprocess.run(['as','--32','-o',str(w/'p.o'),str(w/'p.s')],check=True)
        subprocess.run(['ld','-T',str(w/'p.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
        data=(w/'p.com').read_bytes()
        (artifacts/'probe.s').write_text(fixture)
        (artifacts/'probe.ld').write_bytes((w/'p.ld').read_bytes())
        (artifacts/'probe.com').write_bytes(data)
        rows=[]
        for name,prompt,cwd in profiles:
            disk=Fat12(original)
            disk.replace('CONFIG.SYS',b'FILES=40\r\n')
            startup='@ECHO OFF\r\n'+('MD PDIR\r\nCD PDIR\r\n' if cwd else '')
            startup+=('PROMPT\r\n' if prompt is None else 'PROMPT '+prompt+'\r\n')
            startup+='\\PSNAP.COM\r\n'
            disk.replace('AUTOEXEC.BAT',startup.encode())
            disk.replace('PSNAP.COM',data)
            image=w/'a.img';image.write_bytes(disk.data)
            raw=boot(image,b'PROMPT SNAP DONE',floppy_writable=True,command_prompt_suffix=None)
            pos=raw.index(b'PMSC!')+5
            cursor=struct.unpack_from('<H',raw,pos)[0]
            video=raw[pos+2:pos+4002]
            assert len(video)==4000
            (artifacts/f'{name}.log').write_bytes(raw)
            events=[x.decode() for x in re.findall(rb'HK([PA])!',raw[:pos-5])]
            rows.append(dict(name=name,prompt=prompt,cwd=cwd,cursor=cursor,video_hex=video.hex(),hook_events=events,
                screen='\n'.join(video[::2][i:i+80].decode('cp437').rstrip() for i in range(0,2000,80)),
                autoexec_sha256=hashlib.sha256(startup.encode()).hexdigest()))
            print(name,hex(cursor),repr(rows[-1]['screen'].rstrip()))
    assert source.read_bytes()==original
    report=dict(status='observed',runtime='PC DOS' if a.native else 'GPL-DOS',
        source_image_sha256=hashlib.sha256(original).hexdigest(),
        probe_com_sha256=hashlib.sha256(data).hexdigest(),snapshots=rows,
        artifacts=str(artifacts.relative_to(ROOT)),
        limitations=['Primary page0 mode3 before first line input only',
                     'Authored INT21 hook fixes date/time return values; live timing and locale variants unverified',
                     'External prompt hooks, failure paths, alternate devices and output redirection unverified'])
    suffix='reference' if a.native else 'clone-gpldos'
    (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
