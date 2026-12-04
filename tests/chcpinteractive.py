# SPDX-License-Identifier: GPL-3.0-only
"""Exercise typed CHCP commands and preserved status in the primary shell."""
import argparse,hashlib,json,tempfile
from pathlib import Path
from boot import boot
from reference import Fat12
from shelllookup import program


def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    source=a.package/'gpldos-boot.img';original=source.read_bytes();disk=Fat12(original)
    disk.replace('ERR7.COM',program('CHCP PRIOR7').replace(b'\xb8\x00\x4c\xcd\x21',b'\xb8\x07\x4c\xcd\x21'))
    prompt=b'A:\\>'
    actions=[('err7',b'CHCP PRIOR7'),('status',b'Exit code: 07\r\n'+prompt),
        ('chcp',b'Active code page: 437\r\n'+prompt),
        ('chcp 850',b'NLSFUNC not installed\r\n'+prompt),
        ('chcp 0',b'Parameter value not in allowed range -  0\r\n'+prompt),
        ('chcp/?',b'Displays or sets the active code page number.'),
        ('chcp',b'Active code page: 437\r\n'+prompt),('status',b'Exit code: 07\r\n'+prompt)]
    with tempfile.TemporaryDirectory(prefix='chcp-interactive-') as t:
        image=Path(t)/'a.img';image.write_bytes(disk.data)
        raw=boot(image,b'GPL-DOS 2000 command interpreter\r\n'+prompt,actions,floppy_writable=True,command_prompt_suffix=prompt)
    assert source.read_bytes()==original
    a.output.write_text(json.dumps(dict(status='passed',image_sha256=hashlib.sha256(original).hexdigest(),
        actions=[x[0] for x in actions],console=raw.decode('ascii',errors='backslashreplace'),
        limitations=['GPL-DOS primary console integration; native behavior compared in separate fixtures',
                     'No real NLSFUNC, code-page driver or locale validation']),indent=2)+'\n')
    print('PASS typed CHCP and preserved prior status')


if __name__=='__main__':main()
