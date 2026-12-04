# SPDX-License-Identifier: GPL-3.0-only
"""Observe native COMMAND directory builtin output and errorlevels."""
import hashlib,json,sys,tempfile,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'));sys.path.insert(0,str(ROOT/'research/probes'))
from fdiskstatus import SCREEN
from boot import boot
from reference import Fat12
from voldata import Volume
from shelllookup import program
cases=['md TESTDIR','mkdir TESTDIR','md NOBASE\\CHILD','md','rd NOBASE','md TESTDIR\\CHILD','rd TESTDIR','rmdir TESTDIR\\CHILD','rd TESTDIR','rd','md A B','md "QUOTED"','rd QUOTED']
def main():
 media=ROOT/'images/pcdos2000/disk01.img';original=media.read_bytes();disk=Fat12(original);commands=['@ECHO OFF']
 for i,case in enumerate(cases):commands += [f'COMMAND.COM /C {case}>R{i}.TXT',f'IF ERRORLEVEL 1 ECHO ERROR>S{i}.TXT',f'IF NOT ERRORLEVEL 1 ECHO OK>S{i}.TXT','CAP.COM',f'REN SCREEN.TXT C{i}.TXT']
 commands+=['DONE.COM'];clone=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None
 if clone:
  disk.replace('GPLCMD.COM',clone.read_bytes());commands=[c.replace('COMMAND.COM','GPLCMD.COM') for c in commands]
 disk.replace('COMMAND.COM',(ROOT/'COMMAND.COM').read_bytes());disk.replace('DONE.COM',program('DIRECTORY REFERENCE DONE'));disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',('\r\n'.join(commands)+'\r\n').encode())
 with tempfile.TemporaryDirectory(prefix='gpldos-dir-reference-') as temp:
  work=Path(temp);asm='.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'+SCREEN+'mov ax,0x4c00\nint 0x21\nfail:\nmov ax,0x4c01\nint 0x21\nscreen: .space 2000\nscreen_name: .asciz "SCREEN.TXT"\n';(work/'cap.s').write_text(asm);subprocess.run(['as','--32',str(work/'cap.s'),'-o',str(work/'cap.o')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'cap.com'),str(work/'cap.o')],check=True);disk.replace('CAP.COM',(work/'cap.com').read_bytes())
  image=Path(temp)/'a.img';image.write_bytes(disk.data);log=boot(image,b'DIRECTORY REFERENCE DONE',floppy_writable=True,startup_timeout=30);v=Volume(image.read_bytes());records=[dict(command=case,output=v.read_file(f'R{i}.TXT').decode('cp437'),status=v.read_file(f'S{i}.TXT').decode('ascii'),screen=v.read_file(f'C{i}.TXT').decode('cp437')) for i,case in enumerate(cases)]
 out=ROOT/('build/command-directory-clone.json' if clone else 'build/command-directory-reference.json');out.write_text(json.dumps(dict(source_sha256=hashlib.sha256((clone or (ROOT/'COMMAND.COM')).read_bytes()).hexdigest(),cases=records),indent=2)+'\n');print('Captured13 directory command outputs, statuses and screens');assert media.read_bytes()==original
if __name__=='__main__':main()
