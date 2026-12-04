# SPDX-License-Identifier: GPL-3.0-only
"""SET editing, isolation and child inheritance on PC DOS and GPL-DOS."""
import hashlib,json,subprocess,tempfile
from pathlib import Path
from boot import ROOT,boot
from command import LAUNCHER
from reference import Fat12
from voldata import Volume

def main():
    reference=json.loads((ROOT/'build/command-set-reference.json').read_text())
    assert reference['source_sha256']==hashlib.sha256((ROOT/'COMMAND.COM').read_bytes()).hexdigest()
    clone=(ROOT/'build/command.com').read_bytes();records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-command-env-') as temp:
        temp=Path(temp);(temp/'start.s').write_text(LAUNCHER)
        subprocess.run(['as','--32',str(temp/'start.s'),'-o',str(temp/'start.o')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(temp/'start.com'),str(temp/'start.o')],check=True)
        for runtime,source in [('PC DOS',ROOT/'images/pcdos2000/disk01.img'),('GPL-DOS',ROOT/'build/bootfloppy/gpldos-boot.img')]:
            before=source.read_bytes();disk=Fat12(before);disk.replace('GPLCMD.COM',clone)
            if runtime=='PC DOS':
                disk.replace('START.COM',(temp/'start.com').read_bytes());disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nSTART.COM\r\n')
            image=temp/'a.img';image.write_bytes(disk.data);commands=[]
            if runtime=='GPL-DOS':commands.append(('gplcmd',b'GPL-DOS 2000 command interpreter\r\nA> '))
            for i,case in enumerate(reference['cases']):commands.extend([(case['command'],b'A> '),(f'set>E{i}.TXT',b'A> '),(f'gplcmd /c set>C{i}.TXT',b'A> ')])
            commands.extend([('gplcmd /c set GPLONLY=child',b'A> '),('set>ISOLATE.TXT',b'A> ')])
            log=boot(image,b'GPL-DOS 2000 command interpreter\r\nA> ',commands,floppy_writable=True)
            (ROOT/('build/command-env-'+runtime.replace(' ','-')+'-console.log')).write_bytes(log)
            volume=Volume(image.read_bytes());cases=[]
            for i,expected in enumerate(reference['cases']):
                parent=volume.read_file(f'E{i}.TXT');child=volume.read_file(f'C{i}.TXT');assert parent==child,(runtime,i,parent,child)
                (ROOT/'build/command-env-observed.bin').write_bytes(parent)
                filtered=[x.decode('ascii') for x in parent.split(b'\r\n') if b'GPL' in x]
                assert filtered==expected['variables'],(runtime,i,filtered,expected['variables'])
                cases.append(dict(command=expected['command'],variables=filtered,child_listing_equal=True))
            assert b'GPLONLY=' not in volume.read_file('ISOLATE.TXT') and source.read_bytes()==before
            records.append(dict(runtime=runtime,cases=cases,child_changes_isolated=True,console=log.decode(errors='replace')));print('PASS SET',runtime,flush=True)
    (ROOT/'build/command-environment-validation.json').write_text(json.dumps(dict(status='passed',command_sha256=hashlib.sha256(clone).hexdigest(),records=records,limitations=['2034-byte shell strings limit; kernel EXEC supports32768','Original inherited environment retained until shell exits','Shell environment trailer uses COMMAND.COM; full own-path metadata remains open','Native invalid-syntax diagnostic not yet compared']),indent=2)+'\n')
if __name__=='__main__':main()
