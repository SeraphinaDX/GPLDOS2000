# SPDX-License-Identifier: GPL-3.0-only
"""Exercise prompt editing, cwd updates, and parent/child environment isolation."""
import argparse
import hashlib
import json
import tempfile
from pathlib import Path
from boot import boot


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--package',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();source=a.package/'gpldos-boot.img';original=source.read_bytes()
    actions=[('prompt literal',b'\r\nliteral'),
             ('echo visible',b'visible\r\nliteral'),
             ('md pdir',b'\r\nliteral'),('cd pdir',b'\r\nliteral'),
             ('prompt $p$g',b'\r\nA:\\PDIR>'),
             ('command /c prompt child',b'\r\nA:\\PDIR>'),
             ('command',b'GPL-DOS 2000 command interpreter\r\nA:\\PDIR>'),
             ('prompt child',b'\r\nchild'),('exit',b'\r\nA:\\PDIR>'),
             ('prompt',b'\r\nA:\\PDIR>'),('cd \\',b'\r\nA:\\>'),
             ('echo parent survives',b'parent survives\r\nA:\\>')]
    with tempfile.TemporaryDirectory(prefix='prompt-interactive-') as t:
        image=Path(t)/'a.img';image.write_bytes(original)
        raw=boot(image,b'GPL-DOS 2000 command interpreter\r\nA:\\>',actions,
                 floppy_writable=True,command_prompt_suffix=None)
    assert source.read_bytes()==original
    a.output.write_text(json.dumps(dict(status='passed',image_sha256=hashlib.sha256(original).hexdigest(),
        actions=[x[0] for x in actions],console=raw.decode('ascii',errors='backslashreplace'),
        limitations=['GPL-DOS interactive integration; native prompt rendering checked separately',
                     'No environment-full, Ctrl-C, device or output-error cases']),indent=2)+'\n')
    print('PASS interactive PROMPT, cwd and child environment isolation')


if __name__=='__main__':main()
