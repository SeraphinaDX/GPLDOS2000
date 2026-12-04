# SPDX-License-Identifier: GPL-3.0-only
"""Materialize current source-kernel and COMMAND residual ranges without guessing roles."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
 evidence={}
 def read(name):
  p=ROOT/'build'/name;evidence[name]=hashlib.sha256(p.read_bytes()).hexdigest();return json.loads(p.read_text())
 audit=read('pcdos-recovery-audit.json');resources=read('pcdos-kernel-dispatch-resources.json');kernel=set();command=set()
 for label,target in [('kernel',kernel),('command_resident',command)]:
  for r in audit['regions'][label]['unclassified_ranges']:target.update(range(r['start_offset'],r['end_offset']+1))
 for r in resources['ranges']:kernel.difference_update(range(r['start_offset'],r['end_offset_exclusive']))
 for kind in ('data_ranges','code_ranges'):
  for r in resources['resident_patch_material'][kind]:kernel.difference_update(range(r['start_offset'],r['end_offset_exclusive']))
 for r in read('pcdos-kernel-resident-data.json')['ranges']:kernel.difference_update(range(r['start'],r['end_exclusive']))
 for r in read('pcdos-kernel-control-tables.json')['ranges']:kernel.difference_update(range(r['start'],r['end_exclusive']))
 for r in read('pcdos-kernel-device-tables.json')['ranges']:kernel.difference_update(range(r['start'],r['end_exclusive']))
 create_error=read('pcdos-xlat-error-review.json');kernel.difference_update(range(create_error['table_start'],create_error['table_end_exclusive']))
 kernel.difference_update(range(0x8c54,0x8c60))
 error=read('pcdos-kernel-error-filter.json');kernel.difference_update(range(error['start_offset'],error['end_offset_exclusive']))
 for lo,hi in read('pcdos-command-resident-map-v3.json')['source_gap_mapped_ranges']:command.difference_update(range(lo,hi))
 for lo,hi in [(0x159a,0x15c0),(0x594,0x77f),(0x793,0xd54),(0x274e,0x2764),(0x77f,0x793),(0x2232,0x274e),(0x21c2,0x21cd),(0x1c4,0x1c9)]:command.difference_update(range(lo,hi))
 for r in read('pcdos-command-startup-tables.json')['ranges']:command.difference_update(range(r['start'],r['end_exclusive']))
 for r in read('pcdos-command-startup-data.json')['ranges']:command.difference_update(range(r['start'],r['end_exclusive']))
 storage=read('pcdos-command-resident-storage.json');command.difference_update(range(storage['buffer_start'],storage['buffer_end_exclusive']))
 for r in storage['strings']:command.difference_update(range(r['start'],r['end_exclusive']))
 assert len(kernel)==audit['regions']['kernel']['remaining_unclassified_after_all_classification']
 assert len(command)==audit['regions']['command_resident']['remaining_unclassified_after_resident_classification']
 def ranges(values,data,bias):
  result=[]
  for i in sorted(values):
   if result and result[-1]['end_exclusive']==i:result[-1]['end_exclusive']=i+1
   else:result.append(dict(start=i,end_exclusive=i+1))
  for r in result:r.update(bytes=r['end_exclusive']-r['start'],source_payload_hex=data[r['start']-bias:r['end_exclusive']-bias].hex())
  return result
 report=dict(status=f'exact{len(kernel)}-byte kernel and{len(command)}-byte COMMAND source residual inventories checked',evidence_sha256=evidence,kernel_resident=ranges(kernel,(ROOT/'IBMDOS.COM').read_bytes(),0x3d60),command_source_resident=ranges(command,(ROOT/'COMMAND.COM').read_bytes(),256),limitations=['Residual means unclassified under the current evidence, not padding, dead code or incompatible behavior','Runtime data can differ from source payloads','Not a complete semantic or indirect-target inventory'])
 (ROOT/'build/pcdos-residual-ranges.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
