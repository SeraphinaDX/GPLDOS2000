# SPDX-License-Identifier: GPL-3.0-only
"""Validate /E numeric range structure against consumers and native boundary cases."""
import argparse,hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--proof',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();m=json.loads(a.proof.read_text());assert m['status']=='four native copied-table environment parser boundary results observed';assert m['source_sha256']==sha(ROOT/'COMMAND.COM');b=bytes(256)+(ROOT/'COMMAND.COM').read_bytes()[:0x2670];tpath=ROOT/'build/pcdos-command-runtime-whole-v13/transient.bin';t=tpath.read_bytes()
 checks=[(0x4e65,'268b7706268a043c007506b801ffeb729046268a043c00745f46'),(0x4e87,'263b4c0372367706263b5401722e263b4c0777287239263b54057720'),(0x4ec3,'83c609fec8')]
 for offset,prefix in checks:assert t[offset:offset+len(bytes.fromhex(prefix))].hex()==prefix
 assert struct.unpack_from('<H',b,0x21bc)[0]==0x21c2
 assert b[0x21c2:0x21c5]==bytes([1,1,1]);lower,upper=struct.unpack_from('<II',b,0x21c5);assert (lower,upper)==(160,32768)
 cap=a.proof.parent/'capture';cm=json.loads((cap/'manifest.json').read_text());assert sha(cap/'manifest.json')==m['capture_sha256'] and cm['status']=='all declared boot checkpoints captured'
 for i,c in enumerate(m['cases']):
  row=cm['checkpoints'][i];ram=cap/row['name']/'ram.bin';assert sha(ram)==row['ram_sha256'];r=row['registers'];assert r==c['registers'];valid=lower<=c['input']<=upper;assert r['eax']==(0 if valid else 6);result=bytes.fromhex(c['result_hex']);assert result[0]==1 and result[1]==(1 if valid else 255) and int.from_bytes(result[2:4],'little')==0x21bf and int.from_bytes(result[4:8],'little')==c['input']
  mem=ram.read_bytes();start=r['cs']*16+0x2225;assert mem[start:start+13]==result
 report=dict(status='11-byte startup numeric range and four native boundaries verified',source_sha256=sha(ROOT/'COMMAND.COM'),transient_sha256=sha(tpath),native_proof_path=str(a.proof),native_proof_sha256=sha(a.proof),start_offset=0x21c2,end_offset_exclusive=0x21cd,bytes=11,payload_hex=b[0x21c2:0x21cd].hex(),lower=lower,upper=upper,tag=1,range_count=1,consumer_checks=[dict(offset=o,prefix_hex=h) for o,h in checks],limitations=['Unsigned positive boundary cases only; signed grammar and overflow remain open','Two following zero bytes21CD..21CE remain unclassified','Copied-table direct parser call, not full startup equivalence'])
 a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
