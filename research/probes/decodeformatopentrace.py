# SPDX-License-Identifier: GPL-3.0-only
"""Decode ordered DOS-open/return and BIOS-call records from research trace."""
from pathlib import Path
import argparse,struct,json,hashlib

def main():
 p=argparse.ArgumentParser();p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();b=a.input.read_bytes();events=[];i=0
 while i<len(b):
  tag=b[i:i+3]
  if tag==b'[O]':end=b.index(b'\r\n',i);events.append(dict(kind='open',path=b[i+3:end].decode('ascii'),byte_offset=i));i=end+2
  elif tag==b'[R]':ax,f=struct.unpack_from('<2H',b,i+3);events.append(dict(kind='return',ax=ax,carry=f&1,flags=f,byte_offset=i));i+=9
  elif tag==b'[B]':ax,cx,dx=struct.unpack_from('<3H',b,i+3);events.append(dict(kind='bios',ax=ax,cx=cx,dx=dx,byte_offset=i));i+=9
  else:i+=1
 calls=[];current=None
 for e in events:
  if e['kind']=='open':assert current is None;current=dict(path=e['path'],bios=[])
  elif e['kind']=='bios' and current is not None:current['bios'].append(e)
  elif e['kind']=='return':assert current is not None;current.update(ax=e['ax'],carry=e['carry']);calls.append(current);current=None
 missing=[r for r in calls if r['path'].endswith('MISSING.COM')];assert len(missing)==4 and all(r['ax']==2 and r['carry']==1 for r in missing);assert all(not r['bios'] for r in missing[2:]);assert all(r['bios'] for r in missing[:2]);a.output.mkdir(exist_ok=False);(a.output/'trace.json').write_text(json.dumps(dict(status='ordered trace verified',input_sha256=hashlib.sha256(b).hexdigest(),calls=calls,events=events,findings=['First two missing-source opens issue BIOS reads','Later two missing-source failures have no BIOS calls between open and return'],limitations=['No BIOS call proves no fresh floppy directory read, not the exact DOS cache implementation','Call-entry BIOS trace does not inspect returned sector contents','One source-swap scenario']),indent=2)+'\n');print(len(calls),'DOS opens;',len(events),'events')
if __name__=='__main__':main()
