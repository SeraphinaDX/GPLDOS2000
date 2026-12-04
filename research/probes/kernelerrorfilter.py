# SPDX-License-Identifier: GPL-3.0-only
"""Account for the counted service/error-byte table consumed at kernel4342."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();source=ROOT/'IBMDOS.COM';b=source.read_bytes();bias=0x3d60;checks=[(0x434b,'be6b3d8af88a1e3b032ead3cff740c3ac3740c86e032e403f0ebee'),(0x436a,'8acc32ed2eac3ac77402e2f832e4')]
 for off,prefix in checks:assert b[off-bias:off-bias+len(bytes.fromhex(prefix))].hex()==prefix
 rows=[];cursor=0x3d6b
 while cursor<0x3e1e and b[cursor-bias]!=255:
  service,count=b[cursor-bias:cursor-bias+2];end=cursor+2+count;assert count and end<=0x3e1d;values=list(b[cursor-bias+2:end-bias]);rows.append(dict(offset=cursor,service=service,count=count,error_bytes=values,end_exclusive=end));cursor=end
 assert cursor==0x3e1d and b[cursor-bias]==255 and len(rows)==34 and len({r['service'] for r in rows})==34
 report=dict(status='179-byte counted kernel error-filter table fully accounted',source_sha256=sha(source),start_offset=0x3d6b,end_offset_exclusive=0x3e1e,bytes=179,entries=rows,terminator_offset=cursor,payload_hex=b[0x3d6b-bias:0x3e1e-bias].hex(),consumer_checks=[dict(offset=o,prefix_hex=h) for o,h in checks],limitations=['Static count/skip/error comparison structure; native remapping semantics remain open','LODSW reads one byte beyond theFF sentinel into the following dispatch table, but AH is ignored on the sentinel branch','Services need not be sorted; input byte values and duplicate semantics preserved'])
 a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
