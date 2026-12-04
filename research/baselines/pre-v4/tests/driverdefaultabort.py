# SPDX-License-Identifier: GPL-3.0-only
"""Default prompt Abort returns cleanly to the EXEC parent."""
import pathlib
import tempfile
import subprocess
import json
import hashlib
import driverload
import driverabort
import driverdefaultoracle


if __name__=='__main__':
    rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-default-abort-') as t:
        tmp=pathlib.Path(t)
        for mask in (None,0):
            captures={};screens={}
            driver,child=driverdefaultoracle.build(tmp,'A',mask=mask,signal=True)
            (tmp/'parent.s').write_text(driverabort.program())
            subprocess.run(['as','--32','-o',str(tmp/'parent.o'),str(tmp/'parent.s')],check=True)
            subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'parent.bin'),str(tmp/'parent.o')],check=True)
            ordinary=driverload.boot
            for native in (False,True):
                def boot(image,expected,commands=(),**kwargs):
                    output,screen,queue=driverdefaultoracle.interactive_boot(image,expected,'A',commands,mask=mask,signal=True)
                    screens['native' if native else 'reference']={'screen':screen,'queue':queue}
                    return output
                driverload.boot=boot
                r,output=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS /X:MiXeD Arg\r\n',tmp,driver,(tmp/'parent.bin').read_bytes(),
                    [('DFAIL.COM',child),('DGOOD.COM',bytes.fromhex('b8074ccd21'))])
                print(native,mask,r[:16].hex(),r[164:176].hex(),flush=True)
                assert r[:12]==bytes.fromhex('000200000000010007000000'),r.hex()
                assert r[12:14]==r[14:16],r.hex()
                assert output==b''
                captures['native' if native else 'reference']=r.hex()
            driverload.boot=ordinary
            assert captures['native'][:32]==captures['reference'][:32]
            rows.append({'mask':mask,'captures':captures,'screens':screens,
                         'driver_sha256':hashlib.sha256(driver).hexdigest(),
                         'child_sha256':hashlib.sha256(child).hexdigest(),
                         'parent_sha256':hashlib.sha256((tmp/'parent.bin').read_bytes()).hexdigest()})
    (driverload.ROOT/'build/driverdefaultabort-results.json').write_text(json.dumps({'cases':rows,
        'kernel_sha256':hashlib.sha256((driverload.ROOT/'build/kernel.bin').read_bytes()).hexdigest()},indent=2)+'\n')
