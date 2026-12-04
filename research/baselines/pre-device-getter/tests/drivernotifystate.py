# SPDX-License-Identifier: GPL-3.0-only
"""Open/close callbacks observe an unpublished JFT and a reserved public SFT."""
import pathlib
import tempfile
import subprocess
import json
import hashlib
import driverload
import drivernotifyoracle


def build(tmp,kind,action):
    driver,_=drivernotifyoracle.build(tmp,kind,action)
    source=(tmp/'error.s').read_text().replace('_start:\n','''_start:
mov ah,0x30
int 0x21
cmp al,4
jb stride_set
mov word ptr [stride_seen],59
stride_set:
mov ah,0x52
int 0x21
les bx,dword ptr es:[bx+4]
mov cx,4
sft_walk:
cmp cx,word ptr es:[bx+4]
jb sft_found
sub cx,word ptr es:[bx+4]
les bx,dword ptr es:[bx]
jmp sft_walk
sft_found:
imul cx,word ptr [stride_seen]
add bx,6
add bx,cx
mov word ptr [refptr],bx
mov word ptr [refptr+2],es
''',1)
    # The controlled template uses handle 6 / SFT slot 4 for GLTEST. Verify
    # that mapping after open rather than silently assuming the SFT layout.
    source=source.replace('mov word ptr [devhandle],ax','''mov word ptr [devhandle],ax
mov bx,ax
mov dl,byte ptr [bx+0x18]
mov byte ptr [actual_index],dl''',1)
    source=source.replace('critical:\n','''critical:
push ax
push bx
push es
mov al,byte ptr cs:[0x1e]
mov byte ptr cs:[seen_jft],al
les bx,dword ptr cs:[refptr]
mov ax,word ptr es:[bx]
mov word ptr cs:[seen_refs],ax
pop es
pop bx
pop ax
''',1)
    source=source.replace('mov bx,word ptr [saved]\n','''mov al,byte ptr [seen_jft]
mov byte ptr [results+136],al
mov ax,word ptr [seen_refs]
mov word ptr [results+138],ax
mov al,byte ptr [actual_index]
mov byte ptr [results+140],al
mov bx,word ptr [saved]
''',1)
    source+='''
seen_jft: .byte 0
seen_refs: .word 0
actual_index: .byte 0
refptr: .long 0
stride_seen: .word 53
'''
    (tmp/'seen.s').write_text(source)
    subprocess.run(['as','--32','-o',str(tmp/'seen.o'),str(tmp/'seen.s')],check=True)
    subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'seen.bin'),str(tmp/'seen.o')],check=True)
    return driver,(tmp/'seen.bin').read_bytes()


if __name__=='__main__':
    rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-notify-state-') as t:
        tmp=pathlib.Path(t)
        for kind in ('open','close'):
            for action in (0,3,'retry_once'):
                driver,app=build(tmp,kind,action);captures={}
                for native in (False,True):
                    r,echo=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS /X:MiXeD Arg\r\n',tmp,driver,app)
                    assert r[136]==0xff and driverload.word(r,138)==0xffff and r[140]==4,r.hex()
                    assert driverload.word(r,100)==(2 if action=='retry_once' else 1)
                    assert echo==b''
                    captures['native' if native else 'reference']=r.hex()
                rows.append({'kind':kind,'action':action,**captures,
                             'driver_sha256':hashlib.sha256(driver).hexdigest(),
                             'probe_sha256':hashlib.sha256(app).hexdigest()})
                print('PASS: notification JFT/SFT state',kind,action,flush=True)
    (driverload.ROOT/'build/drivernotifystate-results.json').write_text(json.dumps({
        'cases':rows,'kernel_sha256':hashlib.sha256((driverload.ROOT/'build/kernel.bin').read_bytes()).hexdigest()},indent=2)+'\n')
