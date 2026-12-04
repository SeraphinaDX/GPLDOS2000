# SPDX-License-Identifier: GPL-3.0-only
"""Close returns the pre-decrement reference count in AL, including aliases."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
import driverload


def build(tmp,name,attributes):
    fixture=(driverload.ROOT/'tests/programs/testdrv.s').read_text().replace('.word 0x8000',f'.word {attributes}',1)
    driver,_=driverload.build(tmp,fixture)
    source=driverload.program().replace('devname: .asciz "GLTEST"',f'devname: .asciz "{name}"')
    start=source.index('mov bx,ax\nmov ax,0x4400');end=source.index('copied:',start)
    calls='''xor si,si
mov cx,3
make_alias:
mov bx,word ptr [devhandle]
mov ah,0x45
int 0x21
jc failed
mov word ptr [aliases+si],ax
add si,2
loop make_alias
mov di,offset results
mov cx,3
close_alias:
sub si,2
mov bx,word ptr [aliases+si]
mov ah,0x3e
stc
int 0x21
mov word ptr [di],ax
pushf
pop dx
and dx,1
mov word ptr [di+2],dx
add di,4
loop close_alias
mov bx,word ptr [devhandle]
mov ah,0x3e
stc
int 0x21
mov word ptr [di],ax
pushf
pop dx
and dx,1
mov word ptr [di+2],dx
'''
    source=source[:start]+calls+source[end:]+'\naliases: .space 6\n'
    (tmp/'close.s').write_text(source)
    subprocess.run(['as','--32','-o',str(tmp/'close.o'),str(tmp/'close.s')],check=True)
    subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'close.bin'),str(tmp/'close.o')],check=True)
    return driver,(tmp/'close.bin').read_bytes()


if __name__=='__main__':
    rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-close-count-') as t:
        tmp=pathlib.Path(t)
        for name,attributes in (('GLTEST',0x8000),('GLTEST',0x8800),('CON',0x8000),('NUL',0x8000),('FDATA.DAT',0x8000)):
            driver,app=build(tmp,name,attributes);captures={}
            for native in (False,True):
                result,echo=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS /X:MiXeD Arg\r\n',tmp,driver,app,[('FDATA.DAT',b'abc')])
                assert result[:16]==bytes.fromhex('043e0000033e0000023e0000013e0000'),(name,native,result.hex())
                assert echo==b''
                captures['native' if native else 'reference']=result.hex()
            rows.append({'name':name,'attributes':attributes,**captures,
                         'driver_sha256':hashlib.sha256(driver).hexdigest(),'probe_sha256':hashlib.sha256(app).hexdigest()})
            print('PASS: close AL and alias reference counts',name,hex(attributes),flush=True)
    (driverload.ROOT/'build/closecount-results.json').write_text(json.dumps({
        'cases':rows,'kernel_sha256':hashlib.sha256((driverload.ROOT/'build/kernel.bin').read_bytes()).hexdigest()},indent=2)+'\n')
