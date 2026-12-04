# SPDX-License-Identifier: GPL-3.0-only
"""Map native moved COMMAND resident bytes to original-file analysis gaps."""
import argparse,csv,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def physical(s):seg,off=s.split(':');return int(seg,16)*16+int(off,16)
def gaps(root,segment):
 result=set()
 for r in csv.DictReader((root/'resident/analysis/unclassified-ranges.csv').open()):result.update(range(physical(r['start'])-segment*16,physical(r['end'])-segment*16+1))
 return result
def main():
 p=argparse.ArgumentParser();p.add_argument('--source-export',type=Path,required=True);p.add_argument('--runtime-export',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--copy-proof',type=Path,required=True);a=p.parse_args();source=ROOT/'COMMAND.COM';data=source.read_bytes();sm=json.loads((a.source_export/'manifest.json').read_text());rm=json.loads((a.runtime_export/'manifest.json').read_text());assert sm['source_sha256']==rm['source_sha256']==sha(source)
 runtime=a.runtime_export/'resident.bin';assert sha(runtime)==next(r for r in rm['passes'] if r['region']=='resident')['image_sha256'];image=runtime.read_bytes();layout=rm['runtime_layout'];capture=ROOT/layout['capture'];assert sha(capture/'manifest.json')==layout['capture_manifest_sha256'];cm=json.loads((capture/'manifest.json').read_text());stages={r['name']:r for r in cm['checkpoints']};initial=capture/'command-load/ram.bin';live=capture/'transient-gateway/ram.bin';assert sha(initial)==stages['command-load']['ram_sha256'] and sha(live)==stages['transient-gateway']['ram_sha256'];cs=layout['resident_cs'];assert stages['command-load']['registers']['cs']==cs
 initial_ram=initial.read_bytes();live_ram=live.read_bytes();assert initial_ram[cs*16+256:cs*16+256+len(data)]==data
 assert data[0xc60:0x14c0]==image[0x940:0x11a0]==live_ram[cs*16+0x940:cs*16+0x11a0]
 assert initial_ram[cs*16+0xd60:cs*16+0x15c0]==data[0xc60:0x14c0]
 cp=json.loads(a.copy_proof.read_text());assert cp['status']=='full2144-byte native COMMAND resident copy observed' and cp['source_sha256']==sha(source)
 copy_capture=a.copy_proof.parent/'capture';assert sha(copy_capture/'manifest.json')==cp['capture_manifest_sha256']
 native_copy=json.loads((copy_capture/'manifest.json').read_text())
 for row in native_copy['checkpoints']:assert sha(copy_capture/row['name']/'ram.bin')==row['ram_sha256']
 assert cp['before']['ecx']==0x860 and cp['before']['esi']==0xd60 and cp['before']['edi']==0x940
 original=bytes(256)+data[:0x2670];assert original[0x135:0x1c4]==image[0x135:0x1c4] and original[0x1c9:0x2a4]==image[0x1c9:0x2a4]
 sg=gaps(a.source_export,0x1000);rg=gaps(a.runtime_export,cs);mapped={ip+0x420 for ip in range(0x940,0x11a0) if ip not in rg};gap_mapped=sg&mapped
 runtime_functions=list(csv.DictReader((a.runtime_export/'resident/analysis/functions.csv').open()));seeds=[]
 for row in runtime_functions:
  ip=physical(row['entry'])-cs*16
  if 0x1c9<=ip<0x2a4:
   assert original[ip:ip+16]==image[ip:ip+16];seeds.append(dict(offset=ip,prefix_hex=image[ip:ip+16].hex(),runtime_entry=row['entry']))
 assert len(seeds)==8
 ranges=[]
 for ip in sorted(gap_mapped):
  if ranges and ranges[-1][1]==ip:ranges[-1][1]=ip+1
  else:ranges.append([ip,ip+1])
 report=dict(status='native resident byte mapping and preserved low entry candidates verified',source_sha256=sha(source),source_export=str(a.source_export),source_manifest_sha256=sha(a.source_export/'manifest.json'),copy_proof_path=str(a.copy_proof),copy_proof_sha256=sha(a.copy_proof),runtime_export=str(a.runtime_export),runtime_manifest_sha256=sha(a.runtime_export/'manifest.json'),capture_manifest_sha256=sha(capture/'manifest.json'),runtime_resident_sha256=sha(runtime),copy=dict(source_file_start=0xc60,source_file_end=0x14c0,source_image_start=0xd60,source_image_end=0x15c0,runtime_start=0x940,runtime_end=0x11a0,bytes=2144,shift=0x420),low_entry_candidates=seeds,mapped_runtime_function_body_bytes=len(mapped),source_gap_bytes_with_runtime_body_mapping=len(gap_mapped),source_gap_mapped_ranges=ranges,source_gap_total=len(sg),synthetic_original_prefix_bytes=256,limitations=['Runtime body maps inherit provisional function boundaries and semantic limitations','Copied bytes mapped to runtime analysis are not additional unique code or independent compatibility evidence','One primary-shell placement; discarded startup, secondary shells and alternate layouts remain open'])
 a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'],len(gap_mapped),'source gap bytes mapped')
if __name__=='__main__':main()
