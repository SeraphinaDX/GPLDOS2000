# SPDX-License-Identifier: GPL-3.0-only
"""Inventory captured interface-slot candidates without imposing segment context."""
import argparse,hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=ROOT/'build/pcdos-kernel-pointer-entries-v2.json');args=parser.parse_args()
 capture=ROOT/'build/pcdos-kernel-analysis/capture-default';m=json.loads((capture/'manifest.json').read_text());assert m['supplied_kernel_sha256']==sha(ROOT/'IBMDOS.COM') and sha(capture/'ram.bin')==m['ram_sha256'];ram=(capture/'ram.bin').read_bytes();ds=struct.unpack_from('<H',ram,0x60+0x3d67)[0];records=[]
 for slot in list(range(0x94,0xcc,4))+[0xd32]:
  ip,cs=struct.unpack_from('<HH',ram,ds*16+slot);assert cs==6;records.append(dict(kind='far',segment=ds,slot=slot,target_segment=cs,target_offset=ip))
 for slot in [0x61,0x1209,0x1362]:records.append(dict(kind='near',segment=ds,slot=slot,target_segment=6,target_offset=struct.unpack_from('<H',ram,ds*16+slot)[0]))
 consumers=[]
 for site,hexbytes,slot in [(0xaf1c,'ff1e9400',0x94),(0xaf47,'ff1e9800',0x98),(0xaecd,'ff1ea800',0xa8),(0x6421,'ff1f',0xd32),(0x9a53,'36ff160912',0x1209),(0x9a58,'36ff166213',0x1362),(0x9b3b,'36ff166100',0x61)]:
  assert ram[site+0x60:site+0x60+len(bytes.fromhex(hexbytes))].hex()==hexbytes;consumers.append(dict(site_offset=site,bytes_hex=hexbytes,slot=slot,segment_register='ES' if site==0x5020 else 'SS' if site in (0x9a53,0x9a58,0x9b3b) else 'DS'))
 assert ram[0x60+0x641e:0x60+0x6421].hex()=='bb320d'
 report=dict(status='captured kernel interface-slot candidates inventoried',kernel_sha256=sha(ROOT/'IBMDOS.COM'),capture=str(capture.relative_to(ROOT)),capture_manifest_sha256=sha(capture/'manifest.json'),ram_sha256=sha(capture/'ram.bin'),data_segment=ds,records=records,consumers=consumers,targets=sorted({r['target_offset'] for r in records}),limitations=['Captured slot values and byte-backed consumers, not observations of every call executing','A consumer reaches a candidate only under appropriate segment/slot state; no global DS/SS context imposed','Slots can change; complete hooks, target sets and function semantics remain open'])
 report['rejected_slot_associations']=[dict(site_offset=0x5020,reason='ES explicitly zero at501A..501D; ES:A8 reads IVT2A rather than DOS data segment slotA8',setup_hex=ram[0x60+0x5019:0x60+0x5025].hex())]
 out=args.output;out.write_text(json.dumps(report,indent=2)+'\n');print(report['status'],[hex(ip) for ip in report['targets']])
if __name__=='__main__':main()
