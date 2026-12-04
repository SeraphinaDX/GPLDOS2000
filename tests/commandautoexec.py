# SPDX-License-Identifier: GPL-3.0-only
"""Check that secondary permanent shells run root AUTOEXEC on both runtimes."""
import argparse
import hashlib
import json
from pathlib import Path
from boot import ROOT, boot
from reference import Fat12
from shelllookup import program

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--package',type=Path,default=ROOT/'build/bootfloppy')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--expect-clone-skip',action='store_true')
    args=parser.parse_args();out=args.output.resolve();out.mkdir(exist_ok=False)
    records=[]
    for runtime,base in [('pcdos',ROOT/'images/pcdos2000/disk01.img'),('gpldos',args.package.resolve()/'gpldos-boot.img')]:
        original=base.read_bytes();disk=Fat12(original)
        disk.replace('MARK.COM',program('AUTOEXEC-MARK'))
        disk.replace('SECOND.COM',program('AUTOEXEC-SECOND'))
        disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nA:\\MARK.COM\r\n')
        if runtime=='pcdos':disk.replace('CONFIG.SYS',b'FILES=40\r\n')
        image=out/(runtime+'.img');image.write_bytes(disk.data)
        skipped=False
        try:
            console=boot(image,b'AUTOEXEC-MARK\r\n',
                         [('command.com /c a:\\second.com',b'AUTOEXEC-SECOND\r\n'),
                          ('command.com /p',b'AUTOEXEC-MARK\r\n')],
                         floppy_writable=True,command_timeout=5,startup_timeout=20,command_prompt_suffix=None)
        except AssertionError as error:
            if not (runtime=='gpldos' and args.expect_clone_skip):raise
            assert isinstance(error.args[0],tuple) and error.args[0][0]=='command.com /p',repr(error)
            console=error.args[0][1];assert b'GPL-DOS 2000 command interpreter' in console
            assert b'AUTOEXEC-MARK' not in console;skipped=True
        if runtime=='gpldos':assert skipped==args.expect_clone_skip
        if not skipped:
            assert console.count(b'AUTOEXEC-MARK\r\n')==2
            assert console.count(b'AUTOEXEC-SECOND\r\n')==1
        assert base.read_bytes()==original
        records.append(dict(runtime=runtime,base_sha256=hashlib.sha256(original).hexdigest(),
            secondary_autoexec=not skipped,console=console.decode(errors='replace')))
    report=dict(status='expected baseline gap reproduced' if args.expect_clone_skip else 'secondary /P AUTOEXEC matched PC DOS',
        records=records,nonpermanent_c_does_not_run_autoexec=True,
        limitations=['Current drive A, root AUTOEXEC, default PSP drive only',
            'Other /P arguments, startup error recovery and full shell compatibility remain open'])
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])

if __name__=='__main__':main()
