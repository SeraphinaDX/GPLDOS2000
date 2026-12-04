# SPDX-License-Identifier: GPL-3.0-only
"""Custom critical handlers see the critical flag with DOS idle, then restore it."""
import pathlib
import tempfile
import subprocess
import json
import hashlib
import driverload
import driverioerror
import driverstatuserror


def build(tmp,kind):
    if kind in ('cooked','binary'):
        driver,_=driverioerror.build(tmp,binary=kind=='binary',action=3)
    else:
        driver,_=driverstatuserror.build(tmp,legacy=kind=='legacy',action=3)
    source=(tmp/'error.s').read_text().replace('_start:\n','''_start:
mov ah,0x34
int 0x21
mov word ptr [busy_ptr],bx
mov word ptr [busy_ptr+2],es
''',1)
    source=source.replace('critical:\n','''critical:
push ax
push bx
push es
les bx,dword ptr cs:[busy_ptr]
mov ax,word ptr es:[bx-1]
mov word ptr cs:[busy_seen],ax
pop es
pop bx
pop ax
''',1)
    source=source.replace('mov bx,word ptr [saved]\n','''mov ax,word ptr [busy_seen]
mov word ptr [results+132],ax
push bx
push es
les bx,dword ptr [busy_ptr]
mov ax,word ptr es:[bx-1]
mov word ptr [results+134],ax
pop es
pop bx
mov bx,word ptr [saved]
''',1)
    source+='\nbusy_ptr: .long 0\nbusy_seen: .word 0\n'
    (tmp/'flags.s').write_text(source)
    subprocess.run(['as','--32','-o',str(tmp/'flags.o'),str(tmp/'flags.s')],check=True)
    subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'flags.bin'),str(tmp/'flags.o')],check=True)
    return driver,(tmp/'flags.bin').read_bytes()


if __name__=='__main__':
    rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-critical-flags-') as t:
        tmp=pathlib.Path(t)
        for kind in ('readiness','legacy','cooked','binary'):
            driver,app=build(tmp,kind);captures={}
            for native in (False,True):
                r,echo=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS /X:MiXeD Arg\r\n',tmp,driver,app)
                assert r[132:136]==bytes.fromhex('01000000'),(kind,native,r.hex())
                assert echo==b''
                captures['native' if native else 'reference']=r.hex()
            rows.append({'kind':kind,**captures,'driver_sha256':hashlib.sha256(driver).hexdigest(),
                         'probe_sha256':hashlib.sha256(app).hexdigest()})
            print('PASS: critical/InDOS state and restoration:',kind,flush=True)
    report={'cases':rows,'kernel_sha256':hashlib.sha256((driverload.ROOT/'build/kernel.bin').read_bytes()).hexdigest()}
    (driverload.ROOT/'build/drivercriticalflags-results.json').write_text(json.dumps(report,indent=2)+'\n')
