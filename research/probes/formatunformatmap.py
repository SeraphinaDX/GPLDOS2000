# SPDX-License-Identifier: GPL-3.0-only
"""Validate saved FORMAT MIRROR metadata using selected input/capture BPBs."""
from pathlib import Path
import argparse,struct,json,hashlib
ROOT=Path(__file__).resolve().parents[2]
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--control-cluster',type=int,help='Explicit observed control cluster; retain default first-free prediction separately');p.add_argument('--input',type=Path,default=ROOT/'build/format-fat99-fixture-v2/input.img');p.add_argument('--capture',type=Path,default=ROOT/'build/format-save-native-v1/logical-formatted.img');a=p.parse_args();a.output.mkdir(exist_ok=False)
 original=a.input.read_bytes();after=a.capture.read_bytes();code=(ROOT/'build/pcdos-format-whole-v8/code-memory.bin').read_bytes();base=63;boot=original[base*512:(base+1)*512];total=struct.unpack_from('<H',boot,19)[0] or struct.unpack_from('<I',boot,32)[0];fat=struct.unpack_from('<H',boot,22)[0];reserved=struct.unpack_from('<H',boot,14)[0];roots=(struct.unpack_from('<H',boot,17)[0]*32+511)//512;spc=boot[13];assert reserved==1 and boot[16]==2
 data_start=reserved+2*fat+roots;clusters=(total-data_start)//spc;bits=12 if clusters+1<=0xff6 else 16
 def fat_entry(cluster):
  at=(base+reserved)*512+(cluster*3//2 if bits==12 else cluster*2)
  value=struct.unpack_from('<H',original,at)[0]
  return (value>>4 if cluster&1 else value&0xfff) if bits==12 else value
 candidate=clusters+1
 while fat_entry(candidate)!=0:
  candidate-=1;assert candidate>=2
 predicted_candidate=candidate
 if a.control_cluster is not None:
  candidate=a.control_cluster;assert 2<=candidate<=clusters+1 and fat_entry(candidate)==0
 control_relative=data_start+(candidate-2)*spc;control_sector=base+control_relative;control=after[control_sector*512:(control_sector+1)*512];signature=bytearray(code[0x60ea:0x60ea+21]);signature[0]=ord('A');assert control[4:25]==signature
 header_relative=struct.unpack_from('<I',control)[0];sources=[0]+list(range(reserved,reserved+fat))+list(range(reserved+2*fat,data_start));map_sectors=(84+len(sources)*8+511)//512;header_start=(base+header_relative)*512;header=after[header_start:header_start+map_sectors*512];assert header.startswith(b'C:\\MIRROR.FIL\0');rows=[]
 reserved_map_sectors=max(2,(len(sources)*8+86+511)//512)
 payload_relative=struct.unpack_from('<I',header,88)[0];assert payload_relative==header_relative+reserved_map_sectors
 for i,expected in enumerate(sources):
  src,dst=struct.unpack_from('<II',header,84+i*8);assert src==expected and dst==payload_relative+i
  old=original[(base+src)*512:(base+src+1)*512];saved=after[(base+dst)*512:(base+dst+1)*512];same=old==saved
  if not same:
   assert reserved+2*fat<=src<data_start
   for offset in range(0,512,32):
    x,y=old[offset:offset+32],saved[offset:offset+32]
    if x!=y:assert x[0] in [0,0xe5] and y[:11] in [b'\xe5IRORSAVFIL',b'\xe5IRROR  FIL'],(src,offset,x,y)
  rows.append(dict(original_relative_sector=src,saved_relative_sector=dst,input_equal=same,saved_sha256=sha(saved)))
 report=dict(status='map placement and saved-sector payloads verified on selected fixture',input_path=str(a.input),capture_path=str(a.capture),input_sha256=sha(original),output_sha256=sha(after),fat_bits=bits,fat_sectors=fat,data_start=data_start,spc=spc,clusters=clusters,control_cluster=candidate,predicted_first_free_cluster=predicted_candidate,first_free_prediction_matches=candidate==predicted_candidate,explicit_control_cluster=a.control_cluster,occupied_tail_clusters_skipped=sum(fat_entry(c)!=0 for c in range(candidate+1,clusters+2)),free_tail_clusters_skipped=[c for c in range(candidate+1,clusters+2) if fat_entry(c)==0],control_physical_sector=control_sector,control_relative_sector=control_relative,control_distance_from_end=total-control_relative,control_signature=bytes(signature).decode(),map_physical_sector=base+header_relative,map_sectors=map_sectors,map_byte_offset=84,entries=rows,exact_sector_count=sum(r['input_equal'] for r in rows),root_exception='Only new deleted temporary entries accepted at previously unused/deleted root slots',limitations=['Fresh placement prediction; existing-control reuse and search limit not modeled','FAT width follows MIRROR max-cluster comparison; exact cutoff not newly runtime-tested here','Header fields beyond sector map and control pointer not fully decoded','No UNFORMAT recovery execution'])
 report['payload_relative_start']=payload_relative;report['reserved_map_sectors']=reserved_map_sectors;report['sectors_between_map_minimum_and_payload']=payload_relative-header_relative-map_sectors
 (a.output/'map.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS',len(rows),'entries;',report['exact_sector_count'],'exact; control distance',report['control_distance_from_end'])
if __name__=='__main__':main()
