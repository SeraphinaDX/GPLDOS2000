# SPDX-License-Identifier: GPL-3.0-only
"""Read/write critical-error actions, byte counts and partial request results."""
import argparse
import pathlib
import tempfile
import json
import hashlib
import driverload
import driverstatuserror


def build(tmp,binary=False,action=3,count=0,status=0x8103,delay=0,recover=False,operation="both",prefill=0):
    source=(driverload.ROOT/'tests/programs/testdrv.s').read_text()
    original=source
    start=source.index('read:\n');end=source.index('peek:\n',start)
    source=source[:start]+f'''read:
    inc word ptr cs:[info+132]
    mov ax,word ptr es:[bx+18]
    mov word ptr cs:[info+140],ax
    jmp io_fault
write:
    inc word ptr cs:[info+134]
io_fault:
    mov word ptr es:[bx+18],{count}
    mov word ptr es:[bx+3],{status}
    jmp done
'''+source[end:]
    if delay or recover:
        source=original.replace('    inc word ptr cs:[info+132]',
            f'    inc word ptr cs:[info+132]\n    cmp word ptr cs:[info+132],{1 if recover else delay}\n    {"je" if recover else "ja"} delayed_read_fault')
        source=source.replace('    inc word ptr cs:[info+134]',
            f'    inc word ptr cs:[info+134]\n    cmp word ptr cs:[info+134],{1 if recover else delay}\n    {"je" if recover else "ja"} delayed_fault')
        source=source.replace('peek:\n',f'''delayed_read_fault:
    mov ax,word ptr es:[bx+18]
    mov word ptr cs:[info+140],ax
delayed_fault:
    mov word ptr es:[bx+18],{count}
    mov word ptr es:[bx+3],{status}
    jmp done
peek:
''',1)
    source=source.replace(f'    mov word ptr es:[bx+18],{count}',f'''    mov ax,word ptr es:[bx+18]
    cmp ax,{count}
    jbe fault_count_ready
    mov ax,{count}
fault_count_ready:
    mov word ptr es:[bx+18],ax''')
    source=source.replace('    inc word ptr cs:[info+132]',
        '    inc word ptr cs:[info+132]\n    mov ax,word ptr es:[bx+14]\n    mov word ptr cs:[info+138],ax\n    mov ax,word ptr es:[bx+16]\n    mov word ptr cs:[info+28],ax')
    source=source.replace('    inc word ptr cs:[info+134]',
        '    inc word ptr cs:[info+134]\n    mov ax,word ptr es:[bx+18]\n    mov word ptr cs:[info+136],ax')
    app=driverload.program(binary=binary,public=True)
    app=app.replace('mov ax,word ptr es:[si+5]','mov ax,word ptr es:[si+21]')
    app=app.replace('mov ax,word ptr es:[si+11]\nor ax,word ptr es:[si+17]\nor ax,word ptr es:[si+19]',
                    'mov ax,word ptr es:[si+23]')
    app=app.replace('mov bx,word ptr [saved]\n',
        'mov ax,cs\nmov word ptr [results+128],ax\nmov ax,offset results+16\nmov word ptr [results+130],ax\nmov bx,word ptr [saved]\n',1)
    if prefill:
        marker='mov bx,word ptr [devhandle]\nmov dx,offset results+16'
        fill=f'push cs\npop es\nmov di,offset results+16\nmov cx,4\nmov al,{prefill}\nrep stosb\n'
        app=app.replace(marker,fill+marker,1)
    if operation=='write':
        start=app.index('mov bx,word ptr [devhandle]\nmov dx,offset results+16')
        end=app.index('mov bx,word ptr [devhandle]\nmov dx,offset payload',start)
        app=app[:start]+app[end:]
    return driverstatuserror.build(tmp,action=action,app_source=app,driver_source=source)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--kernel',type=pathlib.Path)
    parser.add_argument('--oracle-only',action='store_true')
    args=parser.parse_args();rows=[]
    cases=[(binary,action,count,0x8103,0,False,0)
           for binary in (False,True) for count in (0,1) for action in (0,3,'retry_once')]
    cases += [(binary,3,count,0x0100,0,False,0) for binary in (False,True) for count in (0,1)]
    cases += [(False,action,0,0x8103,1,False,0) for action in (0,3,'retry_once')]
    cases += [(binary,1,1,0x8103,0,True,0) for binary in (False,True)]
    cases += [(True,action,4,0x8103,0,False,0) for action in (0,3,'retry_once')]
    cases += [(True,1,4,0x8103,0,True,0)]
    cases += [(False,0,0,0x8103,0,False,0x55),(False,3,0,0x8103,0,False,0x55),
              (True,0,0,0x8103,0,False,0x55),(False,3,0,0x0100,0,False,0x55)]
    cases=cases[-4:]+cases[:-4]
    with tempfile.TemporaryDirectory(prefix='gpldos-driver-ioerror-') as t:
        tmp=pathlib.Path(t)
        for binary,action,count,status,delay,recover,prefill in cases:
            driver,app=build(tmp,binary,action,count,status,delay,recover,prefill=prefill)
            captures={}
            for native in ((False,) if args.oracle_only else (False,True)):
                extra=[('KERNEL.SYS',args.kernel.read_bytes())] if native and args.kernel else ()
                r,echo=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS /X:MiXeD Arg\r\n',tmp,driver,app,extra)
                assert echo==b''
                captures['native' if native else 'reference']=r.hex()
            if not args.oracle_only:
                ref=bytes.fromhex(captures['reference']);our=bytes.fromhex(captures['native'])
                for start,end in ((0,20),(28,32),(100,108),(164,170),(172,208)):
                    assert our[start:end]==ref[start:end], (binary,action,count,status,delay,recover,start,our.hex(),ref.hex())
                def relative(r):
                    return (driverload.word(r,60)-driverload.word(r,128))*16+driverload.word(r,170)
                assert relative(our)==relative(ref), (our.hex(),ref.hex())
                for r in (ref,our):
                    assert driverload.word(r,130)<=relative(r)<=driverload.word(r,130)+4
                if driverload.word(ref,100):
                    for r in (ref,our):
                        assert r[108:112]==r[124:128]
                        assert r[112:114]==r[126:128]
            rows.append({'count':count,'delay':delay,'status':status,'recover':recover,'prefill':prefill,'binary':binary,'action':action,**captures,
                         'driver_sha256':hashlib.sha256(driver).hexdigest(),'probe_sha256':hashlib.sha256(app).hexdigest()})
            print('PASS: binary',binary,'action',action,'count',count,'status',hex(status),'delay',delay,'recover',recover,'prefill',prefill,flush=True)
    report={'cases':rows,'kernel_sha256':None if args.oracle_only else hashlib.sha256(
        (args.kernel or driverload.ROOT/'build/kernel.bin').read_bytes()).hexdigest()}
    (driverload.ROOT/'build/driverioerror-results.json').write_text(json.dumps(report,indent=2)+'\n')
