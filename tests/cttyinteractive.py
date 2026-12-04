# SPDX-License-Identifier: GPL-3.0-only
"""Check NUL-to-CON recovery inside a batch and subsequent primary input."""
import argparse,hashlib,json,tempfile
from pathlib import Path
from boot import boot
from reference import Fat12

def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    source=a.package/'gpldos-boot.img';original=source.read_bytes();disk=Fat12(original)
    disk.replace('CREC.BAT',b'@ECHO OFF\r\nCTTY NUL\r\nECHO forbidden-terminal-output\r\nCTTY CON\r\nECHO terminal-restored\r\n')
    prompt=b'A:\\>'
    actions=[('crec',b'terminal-restored\r\n'+prompt),
        ('echo interactive-ready',b'interactive-ready\r\n'+prompt),
        ('ctty con',b'\r\n'+prompt),('echo console-ready',b'console-ready\r\n'+prompt)]
    with tempfile.TemporaryDirectory(prefix='ctty-interactive-') as t:
        image=Path(t)/'a.img';image.write_bytes(disk.data)
        raw=boot(image,b'GPL-DOS 2000 command interpreter\r\n'+prompt,actions,
            floppy_writable=True,command_prompt_suffix=prompt)
    assert b'forbidden-terminal-output' not in raw
    assert source.read_bytes()==original
    a.output.write_text(json.dumps(dict(status='passed',image_sha256=hashlib.sha256(original).hexdigest(),
        actions=[x[0] for x in actions],console=raw.decode('ascii',errors='backslashreplace'),
        limitations=['Primary GPL-DOS integration; serial/printer/custom devices, break and failure recovery unverified']),indent=2)+'\n')
    print('PASS batch NUL/CON recovery and primary console input')

if __name__=='__main__':main()
