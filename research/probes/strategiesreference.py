# SPDX-License-Identifier: GPL-3.0-only
"""Record AH58 policies and small allocations without a UMB provider."""
import argparse,json,struct,subprocess,tempfile
from pathlib import Path
import commandmatrix
from commandmatrix import ROOT,run

VALUES=[0,1,2,0x40,0x41,0x42,0x80,0x81,0x82,0xc0,0xc1,0xc2,3,0x3f,0x43,0x83,0xc3,0x100,0xffff]
def source(links=False):
    lines=['.intel_syntax noprefix','.code16','.global _start','_start:',
           'cli','mov sp,0x1000','sti','mov bx,0x100','mov ah,0x4a','int 0x21','jc fail']
    for i,n in enumerate(VALUES):
        lines+=['xor bx,bx','mov ax,0x5801','int 0x21',f'mov byte ptr [index],{i}',
                'mov byte ptr [stage],0',f'mov bx,{n}','mov ax,0x5801','int 0x21','call record',
                'mov ax,0x5800','int 0x21','call record','mov bx,1','mov ah,0x48','int 0x21',
                'call record',f'jc next{i}','mov es,ax','mov ah,0x49','int 0x21','jc fail',
                f'next{i}:','mov ax,0x5800','int 0x21','call record']
    lines+=['xor bx,bx','mov ax,0x5801','int 0x21','mov ax,0x4c00','int 0x21',
            'fail:','mov ax,0x4c01','int 0x21']
    lines+='''record:
pushf
pusha
pushf
pop bp
mov di,ax
mov si,bx
mov bx,offset marker
mov cx,5
emit:
mov al,byte ptr [bx]
out 0xe9,al
inc bx
loop emit
mov al,byte ptr [index]
out 0xe9,al
mov al,byte ptr [stage]
out 0xe9,al
inc byte ptr [stage]
mov ax,di
out 0xe9,al
mov al,ah
out 0xe9,al
mov ax,si
out 0xe9,al
mov al,ah
out 0xe9,al
mov ax,bp
and al,1
out 0xe9,al
popa
popf
ret
index: .byte 0
stage: .byte 0
marker: .ascii "ASTR!"
'''.splitlines()
    result='\n'.join(lines)+'\n'
    if links:
        lines=['.intel_syntax noprefix','.code16','.global _start','_start:']
        for i,n in enumerate([0,1,2,0xffff]):
            lines += [f'mov byte ptr [index],{i}','mov byte ptr [stage],0',
                      f'mov bx,{n}','mov ax,0x5803','int 0x21','call record',
                      'mov ax,0x5802','int 0x21','call record']
        lines+=['mov ax,0x4c00','int 0x21']
        result='\n'.join(lines)+'\nrecord:\n'+result.split('record:\n',1)[1]
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--native',action='store_true');p.add_argument('--stem',required=True)
    p.add_argument('--links',action='store_true');a=p.parse_args()
    values=[0,1,2,0xffff] if a.links else VALUES
    artifacts=ROOT/'build'/f'{a.stem}-artifacts';artifacts.mkdir(exist_ok=True)
    s=source(a.links);(artifacts/'probe.s').write_text(s)
    with tempfile.TemporaryDirectory(prefix='strategies-') as t:
        w=Path(t);(w/'p.s').write_text(s)
        subprocess.run(['as','--32','-o',str(w/'p.o'),str(w/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
        data=(w/'p.com').read_bytes()
    (artifacts/'probe.com').write_bytes(data);logs=[];original=commandmatrix.boot
    def capture(*args,**kwargs):
        raw=original(*args,**kwargs);logs.append(raw);return raw
    commandmatrix.boot=capture
    report=run([dict(name='allocation-strategies',body='ASTR.COM')],a.stem,clone=not a.native,
        runtime='PC DOS' if a.native else 'GPL-DOS',files={'ASTR.COM':data},capture_stderr=True,
        target_path=None if a.native else a.package/'COMMAND.COM',image_path=None if a.native else a.package/'gpldos-boot.img')
    observations=[]
    for i,raw in enumerate(logs):
        (artifacts/f'group-{i}.log').write_bytes(raw);pos=0
        while True:
            pos=raw.find(b'ASTR!',pos)
            if pos<0:break
            index,stage,ax,bx,carry=struct.unpack_from('<BBHHB',raw,pos+5)
            observations.append(dict(policy=values[index],stage=stage,ax=ax,bx=bx,carry=carry));pos+=12
    count=2 if a.links else 4
    assert len(observations)==len(values)*count and report['cases'][0]['exec_status']==0,observations
    report['observations']=observations
    suffix='reference' if a.native else 'clone-gpldos'
    (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')
    for i,n in enumerate(values):print(hex(n),observations[i*count:i*count+count])

if __name__=='__main__':main()
