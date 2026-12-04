# SPDX-License-Identifier: GPL-3.0-only
"""Existing kernel API fixtures exercised through the isolated boot COMMAND."""
import hashlib
import sys
import json
import pathlib
from boot import ROOT, boot


def main():
    image=pathlib.Path(sys.argv[1]).resolve()/'build/gpldos.img' if len(sys.argv)>1 else ROOT/'build/candidates/primary-shell/build/gpldos.img'
    original=image.read_bytes()
    actions=[('sysquery',b'SYSQUERY PASS\r\n'),('sysvars',b'SYSVARS PASS\r\n'),
             ('dirquery',b'DIRQUERY PASS\r\n'),('memstrat',b'MEMSTRAT PASS\r\n'),
             ('dskquery',b'DSKQUERY PASS\r\n'),('console',b'CONSOLE PASS\r\n'),
             ('jfttest',b'JFTTEST PASS\r\n'),('jfttest',b'JFTTEST PASS\r\n'),
             ('probe',b'PROBE PASS\r\n'),('status',b'Exit code: 2A'),
             ('probe alpha',b'PROBE: argument alpha OK'),('parent',b'PARENT PASS\r\n'),
             ('status',b'Exit code: 11'),('memory',b'MEMORY PASS\r\n'),
             ('memory',b'MEMORY PASS\r\n'),('mzprobe.exe',b'MZ PASS\r\n'),
             ('status',b'Exit code: 33'),('alias.exe',b'ALIAS PASS\r\n'),
             ('fileio',b'FILEIO PASS\r\n'),('fileio',b'FILEIO PASS\r\n'),
             ('return',b'RETURN: exit through PSP INT20'),('status',b'Exit code: 00')]
    output=boot(image,b'GPL-DOS 2000 command interpreter\r\nA> ',actions)
    assert b'FAIL' not in output and b'THIS MUST NOT APPEAR' not in output
    assert output.count(b'JFTTEST PASS\r\n')==2
    assert output.count(b'FHCHILD PASS\r\n')==4
    assert image.read_bytes()==original
    (image.parent/'primary-shell-apis.json' if len(sys.argv)>1 else ROOT/'build/primary-shell-apis.json').write_text(json.dumps({'image_sha256':hashlib.sha256(original).hexdigest(),'probe_sha256':hashlib.sha256(__import__('pathlib').Path(__file__).read_bytes()).hexdigest(),'commands':[a for a,b in actions],'console':output.decode('ascii',errors='replace'),'scope':'Existing core API fixtures through primary shell; not full test target'},indent=2)+'\n')
    print('PASS core API fixtures through primary COMMAND')


if __name__=='__main__': main()
