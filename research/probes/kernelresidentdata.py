# SPDX-License-Identifier: GPL-3.0-only
"""Bound kernel fixed-output messages and packed character-class table."""
import argparse,hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();source=ROOT/'IBMDOS.COM';b=source.read_bytes();bias=0x3d60
 checks=[(0x448a,'be66460e1fb96300'),(0x8e35,'be51462e8b1e6446'),(0x8c2c,'3c7e731453bbb48bd0e82ed75b730651b104d2e859240fc3b00fc3')]
 for offset,prefix in checks:assert b[offset-bias:offset-bias+len(bytes.fromhex(prefix))].hex()==prefix
 assert b[0x4651-bias:0x4664-bias]==b'\r\nDivide overflow\r\n';assert struct.unpack_from('<H',b,0x4664-bias)[0]==19
 assert len(b[0x4666-bias:0x46c9-bias])==99 and b[0x46c9-bias:0x46cf-bias]==b'YNyn\x1b\x00'
 for offset,constant in [(0x49d3,0x46c9),(0x49da,0x46cb),(0x49e1,0x46ca),(0x49e8,0x46cc)]:assert b[offset-bias:offset-bias+5]==bytes.fromhex('2e3a16')+struct.pack('<H',constant)
 assert b[0x5102-bias:0x5107-bias]==bytes.fromhex('2e3a06ce46') and b[0x5119-bias:0x511e-bias]==bytes.fromhex('2e3a06cd46')
 table=b[0x8bb4-bias:0x8bf3-bias];assert len(table)==63
 native=ROOT/'build/pcdos-multiplex-characters-v1/manifest.json';m=json.loads(native.read_text());assert m['kernel_sha256']==sha(source) and m['status']=='all512 native selector13 byte/direction cases matched table-derived output flags and SP';assert m['classification_table_hex']==table.hex();assert sha(native.parent/'probe.com')==m['probe_sha256'] and sha(native.parent/'native-console.bin')==m['console_sha256']
 ranges=[]
 for lo,hi,kind in [(0x4651,0x4664,'fixed-output message'),(0x4664,0x4666,'message length word'),(0x4666,0x46c9,'fixed-output message'),(0x46c9,0x46cf,'referenced character constants'),(0x8bb4,0x8bf3,'packed character-class nibbles')]:ranges.append(dict(start=lo,end_exclusive=hi,kind=kind,payload_hex=b[lo-bias:hi-bias].hex()))
 report=dict(status='189 kernel message and character-table bytes consumer-verified',source_sha256=sha(source),bytes=189,ranges=ranges,consumer_checks=[dict(offset=o,prefix_hex=h) for o,h in checks],native_character_proof_path=str(native.relative_to(ROOT)),native_character_proof_sha256=sha(native),limitations=['Message structure and static length/constant references, not native exceptional output','Prior512 native selector13 cases corroborate table-dependent behavior, not every nibble consumer','Source/runtime layouts overlap;189 bytes are one data classification'])
 a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
