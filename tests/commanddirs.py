# SPDX-License-Identifier: GPL-3.0-only
"""Directory command comparison plus actual GPL-DOS floppy persistence."""
import hashlib,json,tempfile
from pathlib import Path
from boot import ROOT,boot
from voldata import Volume

def main():
    reference=json.loads((ROOT/'build/command-directory-reference.json').read_text())
    clone=json.loads((ROOT/'build/command-directory-clone.json').read_text())
    assert reference['source_sha256']==hashlib.sha256((ROOT/'COMMAND.COM').read_bytes()).hexdigest()
    assert clone['source_sha256']==hashlib.sha256((ROOT/'build/command.com').read_bytes()).hexdigest()
    assert len(reference['cases'])==len(clone['cases'])==13
    for expected,observed in zip(reference['cases'],clone['cases']):
        assert expected==observed,(expected['command'],expected,observed)
    image=ROOT/'build/bootfloppy/gpldos-boot.img';before=image.read_bytes()
    assert Volume(before).read_file('COMMAND.COM')==(ROOT/'build/command.com').read_bytes()
    with tempfile.TemporaryDirectory(prefix='gpldos-command-dirs-') as temp:
        disk=Path(temp)/'a.img';disk.write_bytes(before)
        commands=[('md NEST',b'A> '),('cd NEST',b'A> '),('mkdir CHILD',b'A> '),('cd CHILD',b'A> '),('cd',b'A:\\NEST\\CHILD\r\nA> '),('cd ..',b'A> '),('rd CHILD',b'A> '),('cd \\',b'A> '),('rmdir NEST',b'A> '),('md KEEP',b'A> '),('echo directory data>KEEP\\SAVED.TXT',b'A> ')]
        first=boot(disk,b'GPL-DOS 2000 command interpreter\r\nA> ',commands,floppy_writable=True)
        volume=Volume(disk.read_bytes())
        assert volume.read_file('KEEP/SAVED.TXT')==b'directory data\r\n'
        try:volume.lookup('NEST')
        except FileNotFoundError:pass
        else:raise AssertionError('Removed directory remains present')
        second=boot(disk,b'GPL-DOS 2000 command interpreter\r\nA> ',[('type KEEP\\SAVED.TXT',b'directory data\r\nA> '),('rd KEEP',b'Invalid path, not directory,\r\nor directory not empty\r\nA> ')],floppy_writable=True)
        assert Volume(disk.read_bytes()).read_file('KEEP/SAVED.TXT')==b'directory data\r\n'
    assert image.read_bytes()==before
    report=dict(status='passed',command_sha256=clone['source_sha256'],native_comparison_cases=13,native_checks=['redirected output','parent-observed status','full captured VGA screen'],gpldos_checks=['MD/MKDIR aliases','nested CD','RD/RMDIR aliases','persistent file in directory after reboot','nonempty directory protection'],console=first.decode(errors='replace'),reboot_console=second.decode(errors='replace'),limitations=['Selected directory command cases; arbitrary parsing, switches, localization and all DOS errors remain open'])
    (ROOT/'build/command-directory-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS:13 native comparisons and GPL-DOS nested-directory/reboot persistence')

if __name__=='__main__':main()
