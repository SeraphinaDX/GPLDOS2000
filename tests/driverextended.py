# SPDX-License-Identifier: GPL-3.0-only
"""Observe extended-error state before, during and after driver I/O errors."""
import argparse
import pathlib
import tempfile
import subprocess
import hashlib
import json
import driverload
import driverioerror


def build(tmp,action,status=0x8103,family='io',recover=False,count=0,zero_request=False):
    if family.startswith('notify_'):
        import drivernotifyoracle
        driver,_=drivernotifyoracle.build(tmp,family.split('_',1)[1],action)
    elif family=='status':
        import driverstatuserror
        driver,_=driverstatuserror.build(tmp,action=action)
    else:
        driver,_=driverioerror.build(tmp,binary=family!='cooked',action=action,status=status,recover=recover,count=count)
    if family in ('status','notify_open','notify_close') and (status!=0x8103 or recover):
        fixture=(tmp/'driver.s').read_text().replace('0x8103',hex(status))
        if recover:
            if family.startswith('notify_'):
                counter=136 if family=='notify_open' else 138
                marker=f'    inc word ptr cs:[info+{counter}]'
                fixture=fixture.replace(marker,marker+f'\n    cmp word ptr cs:[info+{counter}],1\n    jne okay',1)
            else:
                fixture=fixture.replace('set_error:\n','''set_error:
    cmp byte ptr es:[bx+2],10
    je status_recovery_output
    cmp word ptr cs:[info+136],1
    jne okay
    jmp status_recovery_fault
status_recovery_output:
    cmp word ptr cs:[info+138],1
    jne okay
status_recovery_fault:
''',1)
        driver,_=driverload.build(tmp,fixture)
    source=(tmp/'error.s').read_text()
    if zero_request:
        source=source.replace('mov cx,4\nmov ah,0x3f','mov cx,0\nmov ah,0x3f',1)
        source=source.replace('mov cx,5\nmov ah,0x40','mov cx,0\nmov ah,0x40',1)
    source=source.replace('critical:\n','''critical:
push di
mov di,offset critical_error_sample
call sample_error
pop di
''',1)
    source=source.replace('mov dx,offset devname','''mov dx,offset absent_name
mov ax,0x3d00
int 0x21
push di
mov di,offset seed_error_sample
call sample_error
pop di
mov dx,offset devname''',1)
    source=source.replace('mov word ptr [devhandle],ax','''mov word ptr [devhandle],ax
push di
mov di,offset open_error_sample
call sample_error
pop di''',1)
    source=source.replace('copied:','''push di
mov di,offset close_error_sample
call sample_error
pop di
copied:''',1)
    source=source.replace('mov word ptr [results+2],dx','''mov word ptr [results+2],dx
push di
mov di,offset first_status_sample
call sample_error
pop di''',1)
    source=source.replace('mov word ptr [results+10],dx'  ,'''mov word ptr [results+10],dx
push di
mov di,offset read_error_sample
call sample_error
pop di''',1)
    source=source.replace('mov word ptr [results+14],dx','''mov word ptr [results+14],dx
push di
mov di,offset write_error_sample
call sample_error
pop di''',1)
    source=source.replace('mov bx,word ptr [saved]\n','''push cs
pop es
mov si,offset critical_error_sample
mov di,offset results+132
mov cx,16
rep movsw
mov si,offset open_error_sample
mov di,offset results+36
mov cx,12
rep movsw
mov bx,word ptr [saved]
''',1)
    source+='''
sample_error:
pushf
pushad
push ds
push es
push di
mov ax,0x5900
xor bx,bx
mov cx,0xa55a
stc
int 0x21
pop di
mov word ptr cs:[di],ax
mov word ptr cs:[di+2],bx
mov word ptr cs:[di+4],cx
pushf
pop ax
and ax,1
mov word ptr cs:[di+6],ax
pop es
pop ds
popad
popf
ret
critical_error_sample: .space 8
read_error_sample: .space 8
write_error_sample: .space 8
seed_error_sample: .space 8
open_error_sample: .space 8
close_error_sample: .space 8
first_status_sample: .space 8
absent_name: .asciz "NOFILE.ZZZ"
'''
    (tmp/'extended.s').write_text(source)
    subprocess.run(['as','--32','-o',str(tmp/'extended.o'),str(tmp/'extended.s')],check=True)
    subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'extended.bin'),str(tmp/'extended.o')],check=True)
    return driver,(tmp/'extended.bin').read_bytes()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--kernel',type=pathlib.Path)
    parser.add_argument('--oracle-only',action='store_true')
    args=parser.parse_args();rows=[]
    families=('io','cooked','notify_open','notify_close','status')
    cases=[(family,3,0x100,False,0,True) for family in ('io','cooked')]
    cases += [('io',3,0x8100|code,False,0,False) for code in (*range(16),16,18,19,22,31,34,83,255)]
    cases += [(family,action,0x8103,False,0,False) for family in families for action in (0,3,'retry_once')]
    cases += [(family,3,0x100,False,0,False) for family in families]
    cases += [(family,1,0x8103,True,1,False) for family in ('io','cooked')]
    cases += [(family,1,0x8100,True,0,False) for family in ('notify_open','notify_close','status')]
    cases=list(dict.fromkeys(cases))
    with tempfile.TemporaryDirectory(prefix='gpldos-driver-extended-') as t:
        tmp=pathlib.Path(t)
        for family,action,status,recover,count,zero_request in cases:
            driver,app=build(tmp,action,status,family,recover,count,zero_request);captures={}
            for native in ((False,) if args.oracle_only else (False,True)):
                extra=[('KERNEL.SYS',args.kernel.read_bytes())] if native and args.kernel else ()
                result,echo=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS /X:MiXeD Arg\r\n',tmp,driver,app,extra)
                assert echo==b''
                captures['native' if native else 'reference']=result.hex()
            if not args.oracle_only:
                expected=bytes.fromhex(captures['reference']);actual=bytes.fromhex(captures['native'])
                for start,end in ((0,20),(36,60),(100,108),(132,164)):
                    assert actual[start:end]==expected[start:end],(family,action,status,recover,zero_request,start,actual.hex(),expected.hex())
            rows.append({'family':family,'action':action,'status':status,'recover':recover,'zero_request':zero_request,**captures,
                         'driver_sha256':hashlib.sha256(driver).hexdigest(),'probe_sha256':hashlib.sha256(app).hexdigest()})
            print('PASS: extended errors',family,action,hex(status),'retry recovery',recover,'zero request',zero_request,flush=True)
    report={'cases':rows,'kernel_sha256':None if args.oracle_only else hashlib.sha256(
        (args.kernel or driverload.ROOT/'build/kernel.bin').read_bytes()).hexdigest()}
    (driverload.ROOT/'build/driverextended-results.json').write_text(json.dumps(report,indent=2)+'\n')
