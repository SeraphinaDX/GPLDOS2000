# SPDX-License-Identifier: GPL-3.0-only
"""Measure original COMMAND environment edits and child inheritance."""
import hashlib,json,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12
from voldata import Volume
from boot import boot
from shelllookup import program
CASES=['SET GPLCASE=Alpha Beta','SET gplcase=second','SET GPLCASE=trailing ','SET GPLCASE=','SET GPLCASE=a=b','SET GPLCASE =spaced-name','SET "GPLQUOTE=value"','SET GPLCASE=']
def main():
 media=ROOT/'images/pcdos2000/disk01.img';before=media.read_bytes();disk=Fat12(before);lines=['@ECHO OFF']
 for i,command in enumerate(CASES):lines += [command,f'SET>E{i}.TXT',f'COMMAND.COM /C SET>C{i}.TXT']
 lines+=['DONE.COM'];disk.replace('COMMAND.COM',(ROOT/'COMMAND.COM').read_bytes());disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',('\r\n'.join(lines)+'\r\n').encode('ascii'));disk.replace('DONE.COM',program('SET REFERENCE DONE'))
 with tempfile.TemporaryDirectory(prefix='gpldos-set-reference-') as temp:
  image=Path(temp)/'a.img';image.write_bytes(disk.data);boot(image,b'SET REFERENCE DONE',floppy_writable=True,startup_timeout=30);v=Volume(image.read_bytes());records=[]
  for i,command in enumerate(CASES):
   parent=v.read_file(f'E{i}.TXT');child=v.read_file(f'C{i}.TXT');assert parent==child
   filtered=[line.decode('ascii') for line in parent.split(b'\r\n') if b'GPL' in line]
   records.append(dict(command=command,parent_listing_hex=parent.hex(),child_listing_hex=child.hex(),variables=filtered,child_inherits_exact_listing=True))
 report=dict(source_sha256=hashlib.sha256((ROOT/'COMMAND.COM').read_bytes()).hexdigest(),status='observed',cases=records,environment='PC DOS2000 default shell; QEMU PC/TCG16MiB; disposable disk1',limitations=['Bounded SET assignment/deletion/listing and child inheritance; capacity/error cases not yet observed'])
 (ROOT/'build/command-set-reference.json').write_text(json.dumps(report,indent=2)+'\n');assert media.read_bytes()==before
 for r in records:print(r['command'],r['variables'])
if __name__=='__main__':main()
