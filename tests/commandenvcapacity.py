# SPDX-License-Identifier: GPL-3.0-only
"""Rejected environment edits must leave parent and child contents intact."""
import hashlib,json,tempfile
from pathlib import Path
from boot import ROOT,boot
from voldata import Volume

def main():
    image=ROOT/'build/bootfloppy/gpldos-boot.img';before=image.read_bytes()
    with tempfile.TemporaryDirectory(prefix='gpldos-env-capacity-') as temp:
        disk=Path(temp)/'a.img';disk.write_bytes(before)
        commands=[(f'set FILL{i}='+('x'*40),b'A> ') for i in range(44)]
        commands += [('set>BEFORE.TXT',b'A> '),('set OVER='+('y'*60),b'Out of environment space\r\nA> '),('set>AFTER.TXT',b'A> '),('command /c set>CHILD.TXT',b'A> '),('echo still running',b'still running\r\nA> ')]
        log=boot(disk,b'GPL-DOS 2000 command interpreter\r\nA> ',commands,floppy_writable=True)
        v=Volume(disk.read_bytes());parent=v.read_file('BEFORE.TXT');assert parent==v.read_file('AFTER.TXT')==v.read_file('CHILD.TXT')
        assert b'FILL0=' in parent and b'OVER=' not in parent
    assert image.read_bytes()==before
    (ROOT/'build/command-environment-capacity.json').write_text(json.dumps(dict(status='passed',image_sha256=hashlib.sha256(before).hexdigest(),rejected_edit_preserves_parent=True,child_inherits_unchanged_listing=True,listing_hex=parent.hex(),console=log.decode(errors='replace'),limitations=['Current2034-byte shell environment-string limit; not native DOS capacity equivalence']),indent=2)+'\n')
    print('PASS: full-environment rejection is atomic and child inheritance survives')
if __name__=='__main__':main()
