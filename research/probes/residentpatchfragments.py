# SPDX-License-Identifier: GPL-3.0-only
"""Inventory resident host-patch signatures, descriptors and copied code fragments."""
import hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];BIAS=0x3d60
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 source=ROOT/'IBMDOS.COM';data=source.read_bytes();span=lambda lo,hi:data[lo-BIAS:hi-BIAS];fragments=[]
 for name,lo,length,site,helper in [('control-read',0xaff2,6,0xb10b,0xb219),('control-restore',0xaff8,5,0xb129,0xb22d),('save-state',0xb00a,15,0xb14d,0xb219),('restore-state',0xb019,15,0xb161,0xb22d),('push-registers',0xb035,9,0xb1a4,0xb219),('pop-registers',0xb03e,9,0xb1b1,0xb219),('push-state',0xb052,4,0xb1cf,0xb219),('pop-state',0xb056,5,0xb1df,0xb22d)]:
  assert span(site,site+6)==b'\xbe'+struct.pack('<H',lo)+b'\xb9'+struct.pack('<H',length);assert span(site+6,site+7)==b'\xe8';assert site+9+struct.unpack('<h',span(site+7,site+9))[0]==helper
  fragments.append(dict(name=name,start_offset=lo,end_offset_exclusive=lo+length,bytes=length,payload_hex=span(lo,lo+length).hex(),consumer_offset=site,helper_offset=helper))
 assert span(0xb232,0xb234).hex()=='f3a4';assert span(0xb220,0xb221)==b'\xe8' and 0xb223+struct.unpack('<h',span(0xb221,0xb223))[0]==0xb22d
 descriptors=[];signatures=[]
 for offset,consumer in [(0xb05b,0xb0f4),(0xb065,0xb13c),(0xb06f,0xb186),(0xb079,0xb1c1)]:
  first,l1,second,l2,distance=struct.unpack('<5H',span(offset,offset+10));assert span(consumer,consumer+3)==b'\xbb'+struct.pack('<H',offset)
  descriptors.append(dict(start_offset=offset,end_offset_exclusive=offset+10,first=first,first_length=l1,second=second,second_length=l2,maximum_distance=distance,payload_hex=span(offset,offset+10).hex()))
  for lo,length in [(first,l1),(second,l2)]:signatures.append(dict(start_offset=lo,end_offset_exclusive=lo+length,payload_hex=span(lo,lo+length).hex()))
 for lo,length,site,helper in [(0xafd9,10,0xb0d1,0xb245),(0xafe3,8,0xb0dc,0xb245),(0xb032,3,0xb192,0xb248)]:
  assert span(site,site+6)==b'\xbe'+struct.pack('<H',lo)+b'\xba'+struct.pack('<H',length);assert site+9+struct.unpack('<h',span(site+7,site+9))[0]==helper
  signatures.append(dict(start_offset=lo,end_offset_exclusive=lo+length,payload_hex=span(lo,lo+length).hex()))
 known_data={p for r in signatures+descriptors for p in range(r['start_offset'],r['end_offset_exclusive'])};known_code={p for r in fragments for p in range(r['start_offset'],r['end_offset_exclusive'])};assert len(known_data)==98 and len(known_code)==68 and known_data.isdisjoint(known_code)
 assert set(range(0xafd9,0xb083))-known_data-known_code==set(range(0xb04b,0xb04f))
 report=dict(status='resident host-patch code/signature/descriptor inventory verified',source_sha256=sha(source),source_range=[0xafd9,0xb083],fragments=fragments,signatures=signatures,descriptors=descriptors,classified_data_bytes=98,copied_code_bytes=68,unclassified_ranges=[[0xb04b,0xb04f]],limitations=['Copied fragments require patched-host register/stack context and continuations','Two15-byte payloads contain zero displacement fields rewritten after copying; original snippet globals are placeholders','Four unconsumed bytes remain unclassified; no native host-patch execution claimed'])
 (ROOT/'build/pcdos-resident-patch-inventory.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
