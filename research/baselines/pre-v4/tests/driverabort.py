# SPDX-License-Identifier: GPL-3.0-only
"""INT24 Abort must return to EXEC parent with critical-error termination status."""
import argparse
import hashlib
import pathlib
import tempfile
import subprocess
import json
import driverload
import driverstatuserror


def program():
    source=driverload.program()
    start=source.index('mov dx,offset devname')
    end=source.index('copied:',start)
    calls='''mov ax,cs
mov es,ax
mov bx,0x1000
mov ah,0x4a
int 0x21
jc failed
call count_sfts
mov word ptr [results+12],ax
mov ax,0x3524
int 0x21
mov word ptr [before24],bx
mov word ptr [before24+2],es
mov ax,cs
mov es,ax
mov word ptr [execparams+4],ax
mov dx,offset abort_child
mov bx,offset execparams
mov ax,0x4b00
int 0x21
jc failed
mov ah,0x4d
int 0x21
mov word ptr [results],ax
pushf
pop dx
and dx,1
mov word ptr [results+2],dx
mov ah,0x4d
int 0x21
mov word ptr [results+4],ax
mov ax,0x3524
int 0x21
xor ax,ax
cmp bx,word ptr [before24]
jne vector_done
mov dx,es
cmp dx,word ptr [before24+2]
jne vector_done
inc ax
vector_done:
mov word ptr [results+6],ax
call count_sfts
mov word ptr [results+14],ax
mov ah,0x34
int 0x21
mov ax,word ptr es:[bx-1]
mov word ptr [results+10],ax
mov ax,cs
mov es,ax
mov dx,offset good_child
mov bx,offset execparams
mov ax,0x4b00
int 0x21
jc failed
mov ah,0x4d
int 0x21
mov word ptr [results+8],ax
'''
    return (source[:start]+calls+source[end:])+'''
count_sfts:
pushad
push es
mov ah,0x30
int 0x21
mov word ptr [sft_stride],53
cmp al,4
jb count_stride_ready
mov word ptr [sft_stride],59
count_stride_ready:
mov ah,0x52
int 0x21
les di,dword ptr es:[bx+4]
xor dx,dx
count_node:
cmp di,0xffff
je count_done
mov eax,dword ptr es:[di]
mov dword ptr [sft_next],eax
mov cx,word ptr es:[di+4]
add di,6
jcxz count_next
count_entry:
cmp word ptr es:[di],0
je count_unused
inc dx
count_unused:
add di,word ptr [sft_stride]
loop count_entry
count_next:
les di,dword ptr [sft_next]
jmp count_node
count_done:
mov word ptr [sft_total],dx
pop es
popad
mov ax,word ptr [sft_total]
ret
sft_next: .long 0
sft_stride: .word 0
sft_total: .word 0
before24: .long 0
abort_child: .asciz "DFAIL.COM"
good_child: .asciz "DGOOD.COM"
'''


def build(tmp,legacy=False,operation=None,binary=False):
    if operation and operation.startswith('notify_'):
        from drivernotifyoracle import build as notify_build
        driver,child=notify_build(tmp,operation.split('_',1)[1],2)
    elif operation:
        from driverioerror import build as io_build
        driver,child=io_build(tmp,action=2,operation=operation,binary=binary)
    else:
        driver,child=driverstatuserror.build(tmp,action=2,legacy=legacy)
    (tmp/'parent.s').write_text(program())
    subprocess.run(['as','--32','-o',str(tmp/'parent.o'),str(tmp/'parent.s')],check=True)
    subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'parent.bin'),str(tmp/'parent.o')],check=True)
    return driver,child,(tmp/'parent.bin').read_bytes()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--kernel',type=pathlib.Path)
    args=parser.parse_args()
    rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-critical-abort-') as t:
        tmp=pathlib.Path(t)
        cases=[(False,None,False),(True,None,False)]
        cases += [(False,operation,binary) for operation in ('read','write') for binary in (False,True)]
        cases += [(False,'notify_open',False),(False,'notify_close',False)]
        for legacy,operation,binary in cases:
            driver,child,parent=build(tmp,legacy,operation,binary)
            captures={}
            for native in (False,True):
                extra=[('DFAIL.COM',child),('DGOOD.COM',bytes.fromhex('b8074ccd21'))]
                if native and args.kernel:
                    extra.append(('KERNEL.SYS',args.kernel.read_bytes()))
                result,echo=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS /X:MiXeD Arg\r\n',tmp,driver,parent,extra)
                assert result[:12]==bytes.fromhex('000200000000010007000000'), result.hex()
                assert result[12:14]==result[14:16],('SFT leak after abort',result.hex())
                if not operation:
                    assert result[164:176]==bytes.fromhex('000000000100000000000000'), result.hex()
                elif not operation.startswith('notify_'):
                    assert driverload.word(result,164)==int(operation=='read')
                    assert driverload.word(result,166)==int(operation=='write')
                assert echo==b''
                print('PASS:', 'native' if native else 'reference', 'legacy',legacy,
                      operation,binary,'critical abort status, vector restoration and subsequent EXEC')
                captures['native' if native else 'reference']=result.hex()
            if operation and operation.startswith('notify_'):
                ref=bytes.fromhex(captures['reference']);our=bytes.fromhex(captures['native'])
                assert ref[164:176]==our[164:176],(operation,ref.hex(),our.hex())
            rows.append({'legacy':legacy,'operation':operation,'binary':binary,**captures,
                         'driver_sha256':hashlib.sha256(driver).hexdigest(),
                         'child_sha256':hashlib.sha256(child).hexdigest(),
                         'parent_sha256':hashlib.sha256(parent).hexdigest()})
        (driverload.ROOT/'build/driverabort-results.json').write_text(json.dumps({'cases':rows,'kernel_sha256':hashlib.sha256(
            (args.kernel or driverload.ROOT/'build/kernel.bin').read_bytes()).hexdigest()},indent=2)+'\n')
