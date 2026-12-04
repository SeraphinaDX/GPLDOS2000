# SPDX-License-Identifier: GPL-3.0-only
"""Observe native batch line reading, echo suppression, EOF and direct chaining."""
import hashlib,json,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from boot import boot
from reference import Fat12
from voldata import Volume
from shelllookup import program
from commandbatch import prepare_path_batch
SCRIPTS={'FIRST.BAT':b'@ECHO OFF\r\nREM comment\r\n:LABEL\r\n\r\nECHO first\r\nECHO second\r\n','LF.BAT':b'@ECHO OFF\nREM comment\nECHO lone\n','TAIL.BAT':b'@ECHO OFF\r\nECHO last','STOP.BAT':b'@ECHO OFF\r\nECHO before\r\n\x1aECHO forbidden\r\n','CHAIN.BAT':b'@ECHO OFF\r\nECHO parent\r\nFIRST.BAT\r\nECHO forbidden\r\n','LOUD.BAT':b'ECHO loud\r\n'}
def main():
 source=ROOT/'images/pcdos2000/disk01.img';before=source.read_bytes();disk=Fat12(before);lines=['@ECHO OFF','PATH A:\\BATCHES']
 for i,(name,data) in enumerate(SCRIPTS.items()):disk.replace(name,data);lines.append(f'COMMAND.COM /C {name}>O{i}.TXT')
 prepare_path_batch(disk,SCRIPTS['FIRST.BAT'])
 for i,invocation in enumerate(['FIRST','PATHJOB','PATHJOB.BAT'],len(SCRIPTS)):lines.append(f'COMMAND.COM /C {invocation}>O{i}.TXT')
 lines.append('DONE.COM');disk.replace('COMMAND.COM',(ROOT/'COMMAND.COM').read_bytes());disk.replace('DONE.COM',program('BATCH REFERENCE DONE'));disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',('\r\n'.join(lines)+'\r\n').encode())
 with tempfile.TemporaryDirectory(prefix='gpldos-batch-ref-') as temp:
  image=Path(temp)/'a.img';image.write_bytes(disk.data);boot(image,b'BATCH REFERENCE DONE',floppy_writable=True,startup_timeout=30);v=Volume(image.read_bytes());rows=[dict(name=name,script_hex=data.hex(),output_hex=v.read_file(f'O{i}.TXT').hex()) for i,(name,data) in enumerate(SCRIPTS.items())]
 for i,invocation in enumerate(['FIRST','PATHJOB','PATHJOB.BAT'],len(SCRIPTS)):rows.append(dict(name='FIRST.BAT',invocation=invocation,script_hex=SCRIPTS['FIRST.BAT'].hex(),output_hex=v.read_file(f'O{i}.TXT').hex()))
 (ROOT/'build/command-batch-reference.json').write_text(json.dumps(dict(status='observed',source_sha256=hashlib.sha256((ROOT/'COMMAND.COM').read_bytes()).hexdigest(),cases=rows),indent=2)+'\n');assert source.read_bytes()==before
 for r in rows:print(r['name'],repr(bytes.fromhex(r['output_hex'])))
if __name__=='__main__':main()
