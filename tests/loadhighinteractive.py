# SPDX-License-Identifier: GPL-3.0-only
"""Primary-shell LH/LOADHIGH conventional fallback integration."""
import argparse,hashlib,json,tempfile
from pathlib import Path
from boot import boot
from reference import Fat12
from shelllookup import program

def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    source=a.package/'gpldos-boot.img';original=source.read_bytes();disk=Fat12(original)
    disk.replace('LHTEST.COM',program('LH CHILD',tail=' one two').replace(b'\xb8\x00\x4c\xcd\x21',b'\xb8\x07\x4c\xcd\x21'))
    disk.replace('LHB.BAT',b'@ECHO OFF\r\nECHO forbidden\r\n')
    prompt=b'A:\\>'
    actions=[('lh /l:0 lhtest one two',b'LH CHILD\r\n'+prompt),
        ('status',b'Exit code: 07\r\n'+prompt),
        ('loadhigh lhtest one two',b'LH CHILD\r\n'+prompt),
        ('lh lhb.bat',b'Cannot Loadhigh batch file\r\n'+prompt),
        ('lh missing',b'File not found\r\n'+prompt),
        ('status',b'Exit code: 07\r\n'+prompt),
        ('echo restored',b'restored\r\n'+prompt)]
    with tempfile.TemporaryDirectory(prefix='lh-interactive-') as t:
        image=Path(t)/'a.img';image.write_bytes(disk.data)
        raw=boot(image,b'GPL-DOS 2000 command interpreter\r\n'+prompt,actions,
            floppy_writable=True,command_prompt_suffix=prompt)
    assert b'LOOKUP BADTAIL' not in raw and b'forbidden' not in raw
    assert source.read_bytes()==original
    a.output.write_text(json.dumps(dict(status='passed',image_sha256=hashlib.sha256(original).hexdigest(),
        actions=[x[0] for x in actions],console=raw.decode('ascii',errors='backslashreplace'),
        limitations=['Conventional fallback only; UMB allocation and full LOADHIGH compatibility remain unfinished']),indent=2)+'\n')
    print('PASS primary LOADHIGH/LH fallback, tails, status and batch rejection')

if __name__=='__main__':main()
