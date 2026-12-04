# SPDX-License-Identifier: GPL-3.0-only
"""Direct disk AH4400 observations across create/read/write/seek/reopen."""
import argparse,json,struct,subprocess,tempfile
from pathlib import Path
import commandmatrix
from commandmatrix import ROOT,run

SOURCE='''.intel_syntax noprefix
.code16
.global _start
_start:
mov dx,offset name
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov word ptr [handle],ax
call snapshot
xor cx,cx
call write
call snapshot
mov cx,1
call write
call snapshot
call rewind
call snapshot
mov cx,1
call read
call snapshot
mov cx,1
call read
call snapshot
call rewind
call snapshot
xor cx,cx
call read
call snapshot
call close
mov ax,0x3d00
call open
call snapshot
mov cx,1
call read
call snapshot
mov cx,1
call read
call snapshot
call close
mov ax,0x3d02
call open
call snapshot
mov cx,1
call write
call snapshot
call close
mov dx,offset empty
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov word ptr [handle],ax
call snapshot
mov cx,1
call read
call snapshot
call rewind
call snapshot
mov cx,1
call write
call snapshot
mov cx,1
call read
call snapshot
call close
mov ax,0x4c00
int 0x21
open:
mov dx,offset name
int 0x21
jc fail
mov word ptr [handle],ax
ret
close:
mov bx,word ptr [handle]
mov ah,0x3e
int 0x21
jc fail
ret
rewind:
mov bx,word ptr [handle]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
jc fail
ret
read:
mov ah,0x3f
jmp transfer
write:
mov ah,0x40
transfer:
mov bx,word ptr [handle]
mov dx,offset data
int 0x21
jc fail
ret
snapshot:
pusha
mov bx,word ptr [handle]
mov ax,0x4400
int 0x21
pushf
pop bp
mov bx,ax
mov si,offset marker
mov cx,6
emit:
lodsb
out 0xe9,al
loop emit
mov al,byte ptr [index]
out 0xe9,al
inc byte ptr [index]
mov ax,bx
out 0xe9,al
mov al,ah
out 0xe9,al
mov ax,dx
out 0xe9,al
mov al,ah
out 0xe9,al
mov ax,bp
and al,1
out 0xe9,al
popa
ret
fail:
mov ax,0x4c01
int 0x21
handle: .word 0
index: .byte 0
data: .byte 65
name: .asciz "FIO.DAT"
empty: .asciz "FEMPTY.DAT"
marker: .ascii "FINFO!"
'''

def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--native',action='store_true');p.add_argument('--stem',required=True)
    p.add_argument('--readonly-failure',action='store_true');a=p.parse_args()
    source=SOURCE
    if a.readonly_failure:
        source=source.replace('call close\nmov ax,0x4c00','''call close
mov ax,0x3d00
call open
call snapshot
mov bx,word ptr [handle]
mov dx,offset data
mov cx,1
mov ah,0x40
int 0x21
jnc fail
cmp ax,5
jne fail
call snapshot
call close
mov ax,0x4c00''')
    artifacts=ROOT/'build'/f'{a.stem}-artifacts';artifacts.mkdir(exist_ok=True)
    (artifacts/'probe.s').write_text(source)
    with tempfile.TemporaryDirectory(prefix='disk-info-') as t:
        w=Path(t);(w/'p.s').write_text(source)
        subprocess.run(['as','--32','-o',str(w/'p.o'),str(w/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
        data=(w/'p.com').read_bytes()
    (artifacts/'probe.com').write_bytes(data);logs=[];original=commandmatrix.boot
    def capture(*args,**kwargs):
        raw=original(*args,**kwargs);logs.append(raw);return raw
    commandmatrix.boot=capture
    report=run([dict(name='disk-information',body='DINFO.COM')],a.stem,
        clone=not a.native,runtime='PC DOS' if a.native else 'GPL-DOS',files={'DINFO.COM':data},
        target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img',capture_stderr=True)
    observations=[]
    for i,raw in enumerate(logs):
        (artifacts/f'group-{i}.log').write_bytes(raw);pos=0
        while True:
            pos=raw.find(b'FINFO!',pos)
            if pos<0:break
            index,ax,dx,carry=struct.unpack_from('<BHHB',raw,pos+6)
            observations.append(dict(index=index,ax=ax,dx=dx,carry=carry));pos+=12
    assert len(observations)==(20 if a.readonly_failure else 18) and report['cases'][0]['exec_status']==0,report
    report['observations']=observations
    suffix='reference' if a.native else 'clone-gpldos'
    (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')
    print(observations)

if __name__=='__main__':main()
