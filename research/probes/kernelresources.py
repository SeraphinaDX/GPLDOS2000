# SPDX-License-Identifier: GPL-3.0-only
"""Classify only byte-verified kernel dispatch-table data inside raw export gaps."""
import argparse,csv,hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];BIAS=0x3d60

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--kernel',type=Path,required=True);p.add_argument('--kernel-file',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--replacements',type=Path);p.add_argument('--template-objects',type=Path);p.add_argument('--server-proof',type=Path);p.add_argument('--resident-patches',type=Path);a=p.parse_args();source=ROOT/'IBMDOS.COM';original=source.read_bytes();runtime=(a.kernel/'kernel-runtime.bin').read_bytes();dispatch_path=ROOT/'build/pcdos-re/dispatch.json';d=json.loads(dispatch_path.read_text());assert d['sha256']==sha(source)
 assert runtime[0x40e3:0x40f5].hex()=='2e8b9f1e3e871eea058e1eec0536ff16ea05'
 start=d['table_runtime_linear']-0x60;assert start==0x3e1e and len(d['entries'])==109
 assert list(struct.unpack('<109H',runtime[start:start+218]))==[e['target_ip'] for e in d['entries']]
 assert runtime[0x46f9:0x4712].hex()=='e86209b10e57bfcf46060e07f2ae075fd1e18be92effa6dd46'
 assert runtime[0x5fa4:0x5fb9].hex()=='8cde161f3c11770d8bf881e7ff0003ff2effa5805f'
 assert runtime[0x3ef8:0x3efc].hex()=='a143fc3e' and runtime[0x3efc]==48
 assert runtime[0x4f17:0x4f3d].hex()=='558bec538b5e062e8a1f385e0473178a5e0432ffd1e343035e062e8b1f895e065b5d83c404c3'
 ranges=[]
 for label,lo,hi,consumer in [('INT21 near dispatch words',start,start+218,0x40e3),('console scan selectors and near words',0x46cf,0x46f9,0x46f9),('IOCTL indexed near words',0x5f80,0x5fa4,0x5fa4),('multiplex AH12 selector count and near words',0x3efc,0x3f5d,0x4f17)]:
  payload=runtime[lo:hi];assert payload==original[lo-BIAS:hi-BIAS]
  ranges.append(dict(label=label,start_offset=lo,end_offset_exclusive=hi,bytes=len(payload),consumer_offset=consumer,payload_hex=payload.hex()))
 if a.server_proof:
  server=json.loads(a.server_proof.read_text());assert server['status']=='native AH5D selector6 return dispatch and full static table inventoried' and server['kernel_sha256']==sha(source)
  assert runtime[0xa117:0xa125].hex()=='2eff36dca02eff36daa050e8f2ad' and runtime[0xa0da:0xa0de].hex()=='dea02da1' and runtime[0xa0de]==11
  assert list(struct.unpack_from('<11H',runtime,0xa0df))==server['table_targets']
  payload=runtime[0xa0da:0xa0f5];assert payload==original[0xa0da-BIAS:0xa0f5-BIAS]
  ranges.append(dict(label='AH5D continuation/table pointers and bounded words',start_offset=0xa0da,end_offset_exclusive=0xa0f5,bytes=27,consumer_offset=0xa117,payload_hex=payload.hex()))
 known={ip for r in ranges for ip in range(r['start_offset'],r['end_offset_exclusive'])};assert len(known)==(420 if a.server_proof else 393)
 regions=[]
 for path,cs in [(a.kernel,6),(a.kernel_file,json.loads((a.kernel_file/'manifest.json').read_text())['model_cs'])]:
  gaps=set()
  for row in csv.DictReader((path/'analysis/unclassified-ranges.csv').open()):
   def off(s):seg,ip=s.split(':');return int(seg,16)*16+int(ip,16)-cs*16
   gaps.update(range(off(row['start']),off(row['end'])+1))
  assert known<=gaps
  regions.append(dict(export=str(path),manifest_sha256=sha(path/'manifest.json'),raw_unclassified_bytes=len(gaps),classified_dispatch_data_bytes=len(known),residual_unclassified_bytes=len(gaps-known)))
 report=dict(status='five kernel dispatch data ranges byte-verified' if a.server_proof else 'four kernel dispatch data ranges byte-verified',source_sha256=sha(source),dispatch_evidence_sha256=sha(dispatch_path),ranges=ranges,classified_data_bytes=len(known),regions=regions,limitations=['Only consumer-proven data ranges classified; residual bytes may include code or other data','Table interpretation does not establish full target sets, function boundaries or behavior','Resident and startup inventories overlap and must not be added'])
 if a.replacements:
  replacement=json.loads(a.replacements.read_text());assert replacement['status']=='three copied replacement variants exported; host-context semantics open' and replacement['source_sha256']==sha(source)
  lo,hi=replacement['source_range'];assert [lo,hi]==[0xb289,0xb2ef]
  for variant in replacement['variants']:
   dest=a.replacements.parent/variant['name'];assert sha(dest/'replacement.bin')==variant['binary_sha256'] and sha(dest/'analysis/format-recovered.c')==variant['pseudocode_sha256']
   assert 'failed=0' in variant['summary']
  assert (a.replacements.parent/'direct/replacement.bin').read_bytes()==original[lo-BIAS:hi-BIAS]
  signature_bytes=set()
  for item in replacement['comparison_signatures']:
   start,end=item['start_offset'],item['end_offset_exclusive'];assert original[start-BIAS:end-BIAS].hex()==item['payload_hex'];signature_bytes.update(range(start,end))
  assert len(signature_bytes)==234 and signature_bytes==set(range(0xb2ef,0xb3d9))
  region=regions[1];region['classified_signature_data_bytes']=234;region['separately_analyzed_copied_code_bytes']=102;region['residual_after_all_classification']=region['residual_unclassified_bytes']-336
  report['startup_replacements']=dict(proof_path=str(a.replacements),proof_sha256=sha(a.replacements),source_code_range=[lo,hi],signature_ranges=replacement['comparison_signatures'],signature_data_bytes=234,separately_analyzed_copied_code_bytes=102)
  report['limitations'].append('Copied code is separately exported; its patched-host execution and continuation remain unverified')
 if a.template_objects:
  objects=json.loads(a.template_objects.read_text());assert objects['status']=='selected init-template data objects and embedded code accounted separately' and objects['kernel_sha256']==sha(source)
  known_objects=set()
  for item in objects['objects']:
   lo,hi=item['source_start'],item['source_end_exclusive'];assert original[lo-BIAS:hi-BIAS].hex()==item['payload_hex'];known_objects.update(range(lo,hi))
  assert len(known_objects)==204
  codeproof=ROOT/objects['code_proof_path'];assert sha(codeproof)==objects['code_proof_sha256'];code=json.loads(codeproof.read_text());assert code['status']=='embedded initialization delay routine exported; runtime timing open' and 'failed=0' in code['summary']
  assert original[0xcccd-BIAS:0xccd6-BIAS].hex()=='518b0e1000e2fe59cb'
  report['initialization_objects']=dict(proof_path=str(a.template_objects),proof_sha256=sha(a.template_objects),objects=objects['objects'],classified_data_bytes=204,embedded_code_range=[0xcccd,0xccd6],embedded_code_bytes=9)
  regions[1]['classified_initialization_data_bytes']=204;regions[1]['separately_analyzed_initialization_code_bytes']=9
  regions[1]['residual_after_all_classification']=regions[1].get('residual_after_all_classification',regions[1]['residual_unclassified_bytes'])-213
 if a.resident_patches:
  patches=json.loads(a.resident_patches.read_text());assert patches['status']=='eight resident patch fragments exported; patched-host semantics open' and patches['source_sha256']==sha(source)
  inventory_path=a.resident_patches.parent/'fragment-inventory.json';assert sha(inventory_path)==patches['inventory_sha256'];inventory=json.loads(inventory_path.read_text())
  data_ranges=inventory['signatures']+inventory['descriptors'];code_ranges=inventory['fragments'];patch_data=set();patch_code=set()
  for item in data_ranges+code_ranges:
   lo,hi=item['start_offset'],item['end_offset_exclusive'];assert original[lo-BIAS:hi-BIAS].hex()==item['payload_hex']
  for item in data_ranges:patch_data.update(range(item['start_offset'],item['end_offset_exclusive']))
  for item in code_ranges:patch_code.update(range(item['start_offset'],item['end_offset_exclusive']))
  assert len(patch_data)==98 and len(patch_code)==68 and patch_data.isdisjoint(patch_code)
  for fragment in patches['fragments']:
   path=a.resident_patches.parent/fragment['name'];assert sha(path/'fragment.bin')==fragment['binary_sha256'] and sha(path/'analysis/format-recovered.c')==fragment['pseudocode_sha256'] and 'failed=0' in fragment['summary']
  report['resident_patch_material']=dict(proof_path=str(a.resident_patches),proof_sha256=sha(a.resident_patches),data_ranges=data_ranges,code_ranges=code_ranges,classified_data_bytes=98,separately_analyzed_code_bytes=68)
  for region in regions:
   region['classified_host_patch_data_bytes']=98;region['separately_analyzed_host_patch_code_bytes']=68;region['residual_after_all_classification']=region.get('residual_after_all_classification',region['residual_unclassified_bytes'])-166
 a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status']);print(regions)
if __name__=='__main__':main()
