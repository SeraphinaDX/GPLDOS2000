# SPDX-License-Identifier: GPL-3.0-only
"""Observe native FORMAT/S copy strategy with parent memory reservations."""
from pathlib import Path
import argparse,subprocess,sys,struct,json,re,hashlib
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from boot import boot
from voldata import Volume

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--reserve',type=int,required=True);a=p.parse_args();out=a.output.resolve()
 subprocess.run([sys.executable,str(ROOT/'research/probes/formatsystemwritereturn.py'),'--output',str(out),'--control','--reserve-paragraphs',str(a.reserve)],check=True);before=(ROOT/'build/format-fat99-fixture-v2/input.img').read_bytes();(out/'target.img').write_bytes(before);log=boot(out/'boot.img',b'NATIVE FORMAT DONE',floppy_writable=True,hard_disk=out/'target.img',hard_disk_readonly=False,hard_disk_geometry=(100,16,63));(out/'console.bin').write_bytes(log);v=Volume((out/'boot.img').read_bytes());result=list(struct.unpack('<3H',v.read_file('FRES.BIN')));s=v.read_file('FDSTAT.TXT');(out/'screen.txt').write_text('\n'.join(s[i:i+80].decode('cp437').rstrip() for i in range(0,2000,80))+'\n');rows=[]
 for m in re.finditer(rb'\[W\](.{8})(.*?)\[R\](.{4})',log,re.S):
  row=dict(zip(['ax','bx','requested','copy_return_ip'],struct.unpack('<4H',m.group(1))));ax,flags=struct.unpack('<2H',m.group(3));row.update(returned_ax=ax,carry=flags&1);rows.append(row)
 report=dict(status='observed',reserved_paragraphs=a.reserve,exit_words=result,writes=rows,target_unchanged=(out/'target.img').read_bytes()==before,trace_sha256=hashlib.sha256(log).hexdigest(),limitations=['Parent allocation changes guest memory availability; original FORMAT bytes unchanged','One memory reservation/layout; no full low-memory contract claim']);(out/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
