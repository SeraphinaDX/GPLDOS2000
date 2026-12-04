# SPDX-License-Identifier: GPL-3.0-only
"""Observe native PATH display/edit normalization and inherited values."""
import hashlib,json,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from boot import boot
from reference import Fat12
from voldata import Volume
from shelllookup import program
CASES=['PATH','PATH a:\\one;a:\\two','PATH','PATH ;','PATH','PATH=a:\\lower','PATH','PATH a:\\one; a:\\two','PATH','PATH=','PATH']
def main():
 media=ROOT/'images/pcdos2000/disk01.img';before=media.read_bytes();disk=Fat12(before);lines=['@ECHO OFF']
 for i,command in enumerate(CASES):lines.extend([command+f'>P{i}.TXT',f'SET>E{i}.TXT'])
 lines.append('DONE.COM');disk.replace('COMMAND.COM',(ROOT/'COMMAND.COM').read_bytes());disk.replace('DONE.COM',program('PATH REFERENCE DONE'));disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',('\r\n'.join(lines)+'\r\n').encode())
 with tempfile.TemporaryDirectory(prefix='gpldos-path-ref-') as temp:
  image=Path(temp)/'a.img';image.write_bytes(disk.data);boot(image,b'PATH REFERENCE DONE',floppy_writable=True,startup_timeout=30);v=Volume(image.read_bytes());rows=[]
  for i,c in enumerate(CASES):rows.append(dict(command=c,output=v.read_file(f'P{i}.TXT').decode('cp437'),path_entries=[s.decode('ascii') for s in v.read_file(f'E{i}.TXT').split(b'\r\n') if s.startswith(b'PATH=')]))
 (ROOT/'build/command-path-reference.json').write_text(json.dumps(dict(source_sha256=hashlib.sha256((ROOT/'COMMAND.COM').read_bytes()).hexdigest(),status='observed',cases=rows),indent=2)+'\n');assert media.read_bytes()==before;print(json.dumps(rows,indent=2))
if __name__=='__main__':main()
