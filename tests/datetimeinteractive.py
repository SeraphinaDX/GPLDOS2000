# SPDX-License-Identifier: GPL-3.0-only
"""Verify DATE/TIME change/readback and invalid-input cancellation in a primary shell."""
import argparse,hashlib,json,tempfile
from pathlib import Path
from boot import boot
from reference import Fat12
from shelllookup import program


def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    source=a.package/'gpldos-boot.img';original=source.read_bytes();disk=Fat12(original)
    disk.replace('ERR7.COM',program('CLOCK PRIOR7').replace(b'\xb8\x00\x4c\xcd\x21',b'\xb8\x07\x4c\xcd\x21'))
    prompt=b'A:\\>'
    actions=[('err7',b'CLOCK PRIOR7'),('date 2-29-2000',b'\r\n'+prompt),
        ('date\n',b'Current date is Tue 02-29-2000\r\nEnter new date (mm-dd-yy): '),
        ('date 2-29-2001\n',b'Invalid date\r\nEnter new date (mm-dd-yy): '),
        ('date\n',b'Current date is Tue 02-29-2000\r\nEnter new date (mm-dd-yy): '),
        ('time 1:02pm',b'\r\n'+prompt),('time\n',b'Current time is  1:02:'),
        ('time 25:00\n',b'Invalid time\r\nEnter new time: '),
        ('time\n',b'Current time is  1:02:'),('status',b'Exit code: 07\r\n'+prompt)]
    with tempfile.TemporaryDirectory(prefix='datetime-interactive-') as t:
        image=Path(t)/'a.img';image.write_bytes(disk.data)
        raw=boot(image,b'GPL-DOS 2000 command interpreter\r\n'+prompt,actions,floppy_writable=True,command_prompt_suffix=prompt)
    assert b'p\r\nEnter new time:' in raw
    assert source.read_bytes()==original
    a.output.write_text(json.dumps(dict(status='passed',image_sha256=hashlib.sha256(original).hexdigest(),
        actions=[x[0] for x in actions],console=raw.decode('ascii',errors='backslashreplace'),
        limitations=['GPL-DOS primary integration; native parser/call behavior compared separately',
                     'Time readback checks hour/minute/PM within one minute, not live hundredths or all locale/cancellation behavior']),indent=2)+'\n')
    print('PASS interactive date/time readback, cancellation and status')


if __name__=='__main__':main()
