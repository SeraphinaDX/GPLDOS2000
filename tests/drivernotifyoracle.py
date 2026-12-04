# SPDX-License-Identifier: GPL-3.0-only
"""Compare character-device open/close notification critical-error policy."""
import hashlib
import pathlib
import tempfile
import json
import driverload
import driverstatuserror


def build(tmp,kind,action,duplicate=False,inherit=False,force=False,replace=False,create=False):
    driver=(driverload.ROOT/'tests/programs/testdrv.s').read_text().replace('.word 0x8000','.word 0x8800',1)
    if kind=='open':
        driver=driver.replace('opened:\n    inc word ptr cs:[info+136]\n    jmp okay',
            'opened:\n    inc word ptr cs:[info+136]\n    mov word ptr es:[bx+3],0x8103\n    jmp done')
    else:
        driver=driver.replace('closed:\n    inc word ptr cs:[info+138]',
            'closed:\n    inc word ptr cs:[info+138]\n    mov word ptr es:[bx+3],0x8103\n    jmp done')
    app=driverload.program(duplicate=duplicate,inherit=inherit,create=create).replace('mov ah,0x3e\nint 0x21\ncopied:',
        'mov ah,0x3e\nint 0x21\nmov word ptr [results+8],ax\npushf\npop dx\nand dx,1\nmov word ptr [results+10],dx\ncopied:',1)
    if force:
        marker='mov bx,word ptr [devhandle]\nmov ah,0x3e\nint 0x21\nmov word ptr [results+8]'
        calls='mov bx,word ptr [devhandle]\nmov cx,10\nmov ah,0x46\nint 0x21\njc failed\nmov bx,10\nmov ah,0x3e\nint 0x21\n'
        if replace:
            operation=calls[:calls.index('mov bx,10\n')]
            calls=operation+calls
        app=app.replace(marker,calls+marker,1)
    return driverstatuserror.build(tmp,action=action,driver_source=driver,app_source=app)


if __name__=='__main__':
    rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-driver-notify-') as t:
        tmp=pathlib.Path(t)
        cases=[(kind,action,{}) for kind in ('open','close') for action in (0,3,'retry_once')]
        cases += [(kind,3,options) for kind in ('open','close') for options in
                  (dict(duplicate=True),dict(inherit=True),dict(force=True),dict(force=True,replace=True),dict(create=True))]
        for kind,action,options in cases:
            driver,app=build(tmp,kind,action,**options);captures={}
            for native in (False,True):
                result,echo=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS /X:MiXeD Arg\r\n',tmp,driver,app,[('DCHILD.COM',bytes.fromhex('b8004ccd21'))])
                captures['native' if native else 'reference']=result.hex()
                print(native,kind,action,result[:16].hex(),'callbacks',driverload.word(result,100),
                      'notifications',result[168:172].hex(),flush=True)
            ref=bytes.fromhex(captures['reference']);our=bytes.fromhex(captures['native'])
            for start,end in ((0,20),(100,108),(164,208)):
                assert our[start:end]==ref[start:end],(kind,action,start,our.hex(),ref.hex())
            for r in (ref,our):
                base=3 if options.get('replace') else 2 if any(options.get(k) for k in ('duplicate','inherit','force')) else 1
                assert driverload.word(r,100)==base+int(action=='retry_once'),(kind,options,r.hex())
                assert driverload.word(r,104)==0xbe1f and driverload.word(r,106)==3
                assert r[108:112]==r[124:128] and r[112:114]==r[126:128]
            rows.append({'kind':kind,'action':action,'options':options,**captures,
                         'driver_sha256':hashlib.sha256(driver).hexdigest(),
                         'probe_sha256':hashlib.sha256(app).hexdigest()})
    (driverload.ROOT/'build/drivernotify-oracle.json').write_text(json.dumps({'cases':rows,'kernel_sha256':hashlib.sha256((driverload.ROOT/'build/kernel.bin').read_bytes()).hexdigest()},indent=2)+'\n')
