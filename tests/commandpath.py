# SPDX-License-Identifier: GPL-3.0-only
"""Compare PATH environment command with PC DOS on both kernels."""
import hashlib,json,subprocess,tempfile
from pathlib import Path
from boot import ROOT,boot
from command import LAUNCHER
from reference import Fat12
from voldata import Volume

def main():
    reference=json.loads((ROOT/'build/command-path-reference.json').read_text());clone=(ROOT/'build/command.com').read_bytes();records=[]
    assert reference['source_sha256']==hashlib.sha256((ROOT/'COMMAND.COM').read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(prefix='gpldos-command-path-') as temp:
        temp=Path(temp);(temp/'start.s').write_text(LAUNCHER);subprocess.run(['as','--32',str(temp/'start.s'),'-o',str(temp/'start.o')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(temp/'start.com'),str(temp/'start.o')],check=True)
        for runtime,source in [('PC DOS',ROOT/'images/pcdos2000/disk01.img'),('GPL-DOS',ROOT/'build/bootfloppy/gpldos-boot.img')]:
            before=source.read_bytes();disk=Fat12(before);disk.replace('GPLCMD.COM',clone)
            if runtime=='PC DOS':disk.replace('START.COM',(temp/'start.com').read_bytes());disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nSTART.COM\r\n')
            image=temp/'a.img';image.write_bytes(disk.data);commands=[]
            if runtime=='GPL-DOS':commands.append(('gplcmd',b'GPL-DOS 2000 command interpreter\r\nA> '))
            commands.append(('path ;',b'A> '))
            for i,case in enumerate(reference['cases']):commands += [(case['command']+f'>P{i}.TXT',b'A> '),(f'set>E{i}.TXT',b'A> ')]
            commands += [('gplcmd /c path>CHILD.TXT',b'A> '),('set PATH=',b'A> '),('path>EMPTY.TXT',b'A> '),('path=',b'A> '),('set>FINAL.TXT',b'A> ')]
            log=boot(image,b'GPL-DOS 2000 command interpreter\r\nA> ',commands,floppy_writable=True);v=Volume(image.read_bytes());rows=[]
            for i,expected in enumerate(reference['cases']):
                output=v.read_file(f'P{i}.TXT').decode('cp437');values=[s.decode('ascii') for s in v.read_file(f'E{i}.TXT').split(b'\r\n') if s.startswith(b'PATH=')];assert output==expected['output'] and values==expected['path_entries'],(runtime,i,output,values,expected);rows.append(dict(command=expected['command'],output=output,path_entries=values))
            assert v.read_file('CHILD.TXT')==v.read_file(f"P{len(reference['cases'])-1}.TXT") and v.read_file('EMPTY.TXT')==b'No Path\r\n\r\n'
            assert not any(line.startswith(b'PATH=') for line in v.read_file('FINAL.TXT').split(b'\r\n'))
            assert source.read_bytes()==before;records.append(dict(runtime=runtime,cases=rows,child_path_inherited=True,empty_equals_queries_without_creating_variable=True,console=log.decode(errors='replace')));print('PASS PATH',runtime,flush=True)
    (ROOT/'build/command-path-validation.json').write_text(json.dumps(dict(status='passed',command_sha256=hashlib.sha256(clone).hexdigest(),records=records,limitations=['Environment editing/display only; executable PATH search not implemented yet','Extra-argument diagnostics not compared; output and retained value are checked','Arbitrary quoting, normalization and all path forms remain open']),indent=2)+'\n')
if __name__=='__main__':main()
