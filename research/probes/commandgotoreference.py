# SPDX-License-Identifier: GPL-3.0-only
"""Native GOTO observations; supplied runtime preserved, disposable FAT12 images."""
import hashlib,json,sys,tempfile,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from boot import boot
from reference import Fat12
from voldata import Volume
from shelllookup import program
sys.path.insert(0,str(ROOT/'research/probes'))
from fdiskstatus import SCREEN
BODIES={
'forward':'GOTO done\r\nECHO forbidden\r\n:done\r\nECHO forward',
'backward':'GOTO start\r\n:back\r\nECHO backward\r\nGOTO end\r\n:start\r\nGOTO back\r\n:end',
'case':'GOTO mIxEd\r\nECHO forbidden\r\n:MiXeD\r\nECHO case',
'prefix':'GOTO abc\r\n:abcdef\r\nECHO forbidden\r\nGOTO end\r\n:abc\r\nECHO prefix\r\n:end',
'spaces':'GOTO done\r\n  :done\r\nECHO spaces',
'colon':'GOTO :done\r\nECHO forbidden\r\n:done\r\nECHO colon',
'extra':'GOTO done extra\r\nECHO forbidden\r\n:done\r\nECHO extra',
'eight':'GOTO abcdefgh\r\n:abcdefghijk\r\nECHO eight',
'missing':'GOTO missing\r\nECHO forbidden',
'empty':'GOTO\r\nECHO forbidden',
'eof':'GOTO :EOF\r\nECHO forbidden',
'labelspace':'GOTO done\r\n: done\r\nECHO labelspace',
'longarg':'GOTO abcdefghijk\r\n:abcdefghYYY\r\nECHO longarg',
'first':'GOTO done\r\n:done\r\nECHO first\r\nGOTO end\r\n:done\r\nECHO forbidden\r\n:end',
}
def run(clone=False):
 source=ROOT/'images/pcdos2000/disk01.img';before=source.read_bytes();disk=Fat12(before);lines=['@ECHO OFF'];command='GPLCMD.COM' if clone else 'COMMAND.COM'
 # Reserve output space in this disposable copy; retain the supplied image.
 disk.replace('SETUP2.OVL',b'')
 disk.replace('COMMAND.COM',(ROOT/'COMMAND.COM').read_bytes())
 if clone:disk.replace('GPLCMD.COM',(ROOT/'build/command.com').read_bytes())
 cases=[]
 for i,(name,body) in enumerate(BODIES.items()):
  script=('@ECHO OFF\r\n'+body+'\r\n').encode();filename=f'G{i}.BAT';disk.replace(filename,script);lines.extend([f'{command} /C {filename}>O{i}.TXT',f'IF ERRORLEVEL 1 ECHO ERROR>S{i}.TXT',f'IF NOT ERRORLEVEL 1 ECHO OK>S{i}.TXT','CAP.COM',f'REN SCREEN.TXT C{i}.TXT']);cases.append(dict(name=name,filename=filename,script_hex=script.hex()))
 lines.append('DONE.COM');disk.replace('DONE.COM',program('GOTO PROBE DONE'));disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',('\r\n'.join(lines)+'\r\n').encode())
 with tempfile.TemporaryDirectory(prefix='gpldos-goto-ref-') as temp:
  work=Path(temp);(work/'cap.s').write_text('.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'+SCREEN+'mov ax,0x4c00\nint 0x21\nfail:\nmov ax,0x4c01\nint 0x21\nscreen: .space 2000\nscreen_name: .asciz \"SCREEN.TXT\"\n');subprocess.run(['as','--32',str(work/'cap.s'),'-o',str(work/'cap.o')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'cap.com'),str(work/'cap.o')],check=True);disk.replace('CAP.COM',(work/'cap.com').read_bytes())
  free_clusters=sum(disk.get(n)==0 for n in range(2,2849));assert free_clusters>=128,free_clusters
  image=Path(temp)/'a.img';image.write_bytes(disk.data);log=boot(image,b'GOTO PROBE DONE',floppy_writable=True,startup_timeout=30);v=Volume(image.read_bytes())
  for i,row in enumerate(cases):row.update(output_hex=v.read_file(f'O{i}.TXT').hex(),screen=v.read_file(f'C{i}.TXT').decode('cp437'),exit_status=v.read_file(f'S{i}.TXT').decode('ascii'))
 assert all(len(row['screen'])==2000 and row['exit_status'] in ['OK\r\n','ERROR\r\n'] for row in cases), 'incomplete capture'
 assert source.read_bytes()==before
 report=dict(status='observed',source_sha256=hashlib.sha256((ROOT/'COMMAND.COM').read_bytes()).hexdigest(),cases=cases,console=log.decode(errors='replace'))
 out=ROOT/('build/command-goto-clone-native.json' if clone else 'build/command-goto-reference.json');out.write_text(json.dumps(report,indent=2)+'\n')
 for row in cases:print(row['name'],repr(bytes.fromhex(row['output_hex'])))
 print(log.decode(errors='replace'))
if __name__=='__main__':run('--clone' in sys.argv)
