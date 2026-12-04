# SPDX-License-Identifier: GPL-3.0-only
"""Bound native message scratch storage and consumer-referenced startup strings."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();source=ROOT/'COMMAND.COM';b=bytes(256)+source.read_bytes()[:0x2670];runtime=ROOT/'build/pcdos-command-runtime-whole-v13/resident.bin';r=runtime.read_bytes()
 assert b[0x1567:0x1571]==r[0x1147:0x1151]==bytes.fromhex('bab404b94000b43fcd21');assert b[0x4b4:0x4f4]==bytes(64)
 native=ROOT/'build/pcdos-command-message-reads-v3/manifest.json';proof=json.loads(native.read_text());assert proof['source_sha256']==sha(source) and proof['status']=='native disk-backed message query and far return observed'
 capture=native.parent/'capture';cm=json.loads((capture/'manifest.json').read_text());assert sha(capture/'manifest.json')==proof['capture_manifest_sha256']
 for row in cm['checkpoints']:assert sha(capture/row['name']/'ram.bin')==row['ram_sha256']
 for read in proof['reads']:
  before,after=read['before'],read['after'];assert before['edx']==0x4b4 and before['ecx']==64 and after['eax']==64 and not after['eflags']&1
 strings=[]
 for start,consumer,prefix in [(0x20ef,0x19e2,'beef20'),(0x211c,0x2006,'be1c21'),(0x2122,0x2037,'ba2221'),(0x2129,0x2045,'ba2921'),(0x2134,0x19c1,'be3421')]:
  assert b[consumer:consumer+3].hex()==prefix;end=b.index(0,start)+1;strings.append(dict(start=start,end_exclusive=end,payload_hex=b[start:end].hex(),text=b[start:end-1].decode('ascii'),consumer=consumer,consumer_prefix_hex=prefix))
 assert sum(e['end_exclusive']-e['start'] for e in strings)==56
 report=dict(status='64-byte native scratch buffer and56 startup string bytes verified',source_sha256=sha(source),runtime_sha256=sha(runtime),native_proof_path=str(native.relative_to(ROOT)),native_proof_sha256=sha(native),buffer_start=0x4b4,buffer_end_exclusive=0x4f4,buffer_bytes=64,source_buffer_hex=b[0x4b4:0x4f4].hex(),strings=strings,startup_string_bytes=56,limitations=['Scratch values mutate; source zeros and runtime contents are different lifetime states','Static startup string consumers only; complete environment/path behavior remains open','No adjacent zero padding or stack region classified'])
 a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
