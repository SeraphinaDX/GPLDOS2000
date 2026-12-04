# SPDX-License-Identifier: GPL-3.0-only
"""Measure critical-error policy for character-device readiness failures."""
import argparse
import hashlib
import pathlib
import tempfile
import subprocess
import json
import driverload
import driverstatus


def build(tmp,action=3,first=False,legacy=False,busy=False,app_source=None,driver_source=None):
    source=(driverload.ROOT/'tests/programs/testdrv.s').read_text()
    source=source.replace('    cmp al,10\n    je okay','    cmp al,10\n    je status_error')
    source=source.replace('    jmp okay\nflush:', '    jmp status_error\nflush:')
    source=source.replace('okay:\n', '    jmp okay\nstatus_error:\n    cmp byte ptr es:[bx+2],10\n    jne set_error\n    inc word ptr cs:[info+138]\nset_error:\n    mov word ptr es:[bx+3],0x8103\n    jmp done\nokay:\n',1)
    source=source.replace('\npeek:\n','\npeek:\n    inc word ptr cs:[info+136]\n')
    if busy:
        source=source.replace('0x8103','0x8303')
    driver,_=driverload.build(tmp,driver_source or source)
    app=(app_source or driverstatus.program(legacy=legacy)).replace('_start:\n', '''_start:
mov ax,0x3524
int 0x21
mov word ptr [old24],bx
mov word ptr [old24+2],es
mov dx,offset critical
mov ax,0x2524
int 0x21
''',1)
    app=app.replace('mov bx,word ptr [saved]\n', '''mov ax,word ptr [critical_count]
mov word ptr [results+100],ax
push cs
pop es
mov si,offset critical_regs
mov di,offset results+104
mov cx,10
rep movsw
mov eax,dword ptr [devptr]
mov dword ptr [results+124],eax
lds dx,dword ptr [old24]
mov ax,0x2524
int 0x21
push cs
pop ds
mov bx,word ptr [saved]
''',1)
    app+='''
critical:
mov word ptr cs:[critical_regs],ax
mov word ptr cs:[critical_regs+2],di
mov word ptr cs:[critical_regs+4],si
mov word ptr cs:[critical_regs+6],bp
mov word ptr cs:[critical_regs+12],bx
mov word ptr cs:[critical_regs+14],cx
mov word ptr cs:[critical_regs+16],dx
push ax
mov ax,ds
mov word ptr cs:[critical_regs+8],ax
mov ax,es
mov word ptr cs:[critical_regs+10],ax
pushf
pop ax
mov word ptr cs:[critical_regs+18],ax
pop ax
inc word ptr cs:[critical_count]
mov al,3
iret
critical_regs: .space 20
critical_count: .word 0
old24: .long 0
'''
    if first:
        app=app.replace('critical:\n',
            'critical:\ncmp word ptr cs:[critical_count],0\njne critical_count_only\n')
        app=app.replace('inc word ptr cs:[critical_count]',
                        'critical_count_only:\ninc word ptr cs:[critical_count]')
    response=("cmp word ptr cs:[critical_count],1\nmov al,3\njne critical_return\n"
              "mov al,1\ncritical_return:\niret") if action=='retry_once' else f'mov al,{action}\niret'
    app=app.replace('mov al,3\niret',response)
    (tmp/'error.s').write_text(app)
    subprocess.run(['as','--32','-o',str(tmp/'error.o'),str(tmp/'error.s')],check=True)
    subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'error.bin'),str(tmp/'error.o')],check=True)
    return driver,(tmp/'error.bin').read_bytes()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--kernel',type=pathlib.Path)
    args=parser.parse_args()
    rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-driver-error-') as t:
        tmp=pathlib.Path(t)
        cases=[(legacy,action,first,False) for legacy in (False,True)
               for action in (0,3,'retry_once') for first in (False,True)]
        cases += [(legacy,3,False,True) for legacy in (False,True)]
        for legacy,action,first,busy in cases:
            driver,app=build(tmp,action,first,legacy,busy)
            captures=[]
            for native in (False,True):
                extra=[('KERNEL.SYS',args.kernel.read_bytes())] if native and args.kernel else ()
                result,echo=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS /X:MiXeD Arg\r\n',tmp,driver,app,extra)
                assert result[:32]==driverstatus.expected_prefix(False,False,legacy)
                assert driverload.word(result,100)==(6 if action=='retry_once' else 5)
                assert driverload.word(result,104)==(0xbe1f if first else 0xbf1f)
                assert driverload.word(result,106)==3
                assert result[108:112]==result[124:128]
                assert result[112:114]==result[126:128]
                counts=(4,0,4 if action=='retry_once' else 3,2,1,0)
                assert result[164:176]==b''.join(n.to_bytes(2,'little') for n in counts)
                assert echo==b''
                captures.append(result.hex())
            rows.append({'legacy':legacy,'action':action,'first':first,'busy_error':busy,
                         'reference':captures[0],'native':captures[1],
                         'driver_sha256':hashlib.sha256(driver).hexdigest(),
                         'probe_sha256':hashlib.sha256(app).hexdigest()})
            print('PASS: busy error',busy,'legacy',legacy,'action',action,'first callback' if first else 'last callback')
    report={'cases':rows,'kernel_sha256':hashlib.sha256(
        (args.kernel or driverload.ROOT/'build/kernel.bin').read_bytes()).hexdigest()}
    (driverload.ROOT/'build/driverstatuserror-results.json').write_text(json.dumps(report,indent=2)+'\n')
