# SPDX-License-Identifier: GPL-3.0-only
"""Default critical UI resets cooked tab position, even with redirected stdout."""
import hashlib
import json
import pathlib
import subprocess
import tempfile
import driverload
import driverdefaultoracle


if __name__ == '__main__':
    rows = []
    ordinary = driverload.boot
    with tempfile.TemporaryDirectory(prefix='gpldos-default-column-') as directory:
        tmp = pathlib.Path(directory)
        for console in (False, True):
            driver, _ = driverdefaultoracle.build(tmp, 'FF', signal=True)
            source = (tmp/'default.s').read_text()
            prefix = ''
            if console:
                prefix = 'mov bx,word ptr [saved]\nmov cx,1\nmov ah,0x46\nint 0x21\n'
            prefix += 'mov dl,13\nmov ah,2\nint 0x21\nmov dl,10\nint 0x21\nmov dl,88\nint 0x21\n'
            marker = 'mov bx,word ptr [devhandle]\nmov dx,offset results+16'
            source = source.replace(marker, prefix+marker, 1)
            source = source.replace('mov ah,1\nint 0x16\npushf', '''mov dl,9
mov ah,2
int 0x21
mov dl,89
int 0x21
mov ah,3
xor bh,bh
int 0x10
xor dh,dh
mov word ptr [results+26],dx
mov ah,1
int 0x16
pushf''', 1)
            (tmp/'column.s').write_text(source)
            subprocess.run(['as','--32','-o',str(tmp/'column.o'),str(tmp/'column.s')],check=True)
            subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'column.bin'),str(tmp/'column.o')],check=True)
            captures = {}
            try:
                for native in (False, True):
                    def boot(image, expected, commands=(), **kwargs):
                        return driverdefaultoracle.interactive_boot(image,expected,'FF',commands,signal=True)[0]
                    driverload.boot = boot
                    result, output = driverload.run(native,b'DEVICE=A:\\GLTEST.SYS /X:MiXeD Arg\r\n',tmp,driver,(tmp/'column.bin').read_bytes())
                    captures['native' if native else 'reference'] = {'column':driverload.word(result,26),'output':output.hex()}
            finally:
                driverload.boot = ordinary
            assert captures['native'] == captures['reference'], captures
            if console:
                assert captures['native']['column'] == 9, captures
            else:
                assert bytes.fromhex(captures['native']['output']) == b'\r\nX'+b' '*8+b'Y', captures
            rows.append({'console':console, **captures})
            print(rows[-1], flush=True)
    (driverload.ROOT/'build/driverdefaultcolumn-results.json').write_text(json.dumps({'cases':rows,'kernel_sha256':hashlib.sha256((driverload.ROOT/'build/kernel.bin').read_bytes()).hexdigest()},indent=2)+'\n')
