# SPDX-License-Identifier: GPL-3.0-only
"""Account for selected consumer-proven objects in the mixed init template."""
import argparse,hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--copy-proof',type=Path,required=True);p.add_argument('--code-proof',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();copy=json.loads(a.copy_proof.read_text());code=json.loads(a.code_proof.read_text());assert copy['status']=='native initialization template copy byte-verified' and code['status']=='embedded initialization delay routine exported; runtime timing open';assert code['copy_proof_sha256']==sha(a.copy_proof)
 template=a.copy_proof.parent/'template.bin';assert sha(template)==copy['template_sha256']==code['template_sha256'];data=template.read_bytes();assert len(data)==4970
 inventory=ROOT/'build/pcdos-kernel-pointer-entries-v2.json';interfaces=json.loads(inventory.read_text());assert interfaces['kernel_sha256']==copy['kernel_sha256']
 objects=[]
 for name,lo,hi,reason in [('uppercase byte map including count',0xb2f,0xbb1,'128 byte entries consumed by XLAT in8BF4; selector13 byte-domain evidence'),('far interface slots',0x94,0xcc,'14 captured far slots with segment-qualified consumers'),('secondary interface count and slots',0xd30,0xd3a,'count2 and two far slots; indexed consumer4F61'),('near hook61',0x61,0x63,'startup writerB64D and SS near consumer9B3B'),('near hooks1209/120B',0x1209,0x120d,'startup writersB647/B64A; near indirect consumers'),('near hook1362',0x1362,0x1364,'startup writerB65D; SS near consumer9A58')]:
  objects.append(dict(name=name,template_start=lo,template_end_exclusive=hi,source_start=0xbac0+lo,source_end_exclusive=0xbac0+hi,bytes=hi-lo,payload_hex=data[lo:hi].hex(),evidence=reason))
 assert struct.unpack_from('<H',data,0xb2f)[0]==128 and struct.unpack_from('<H',data,0xd30)[0]==2
 known=set()
 for o in objects:
  new=set(range(o['template_start'],o['template_end_exclusive']));assert known.isdisjoint(new);known|=new
 assert len(known)==204
 executable=set(range(0x120d,0x1216));assert known.isdisjoint(executable)
 report=dict(status='selected init-template data objects and embedded code accounted separately',kernel_sha256=copy['kernel_sha256'],copy_proof_path=str(a.copy_proof),copy_proof_sha256=sha(a.copy_proof),code_proof_path=str(a.code_proof),code_proof_sha256=sha(a.code_proof),pointer_inventory_sha256=sha(inventory),objects=objects,classified_data_bytes=204,embedded_code_range=[0xcccd,0xccd6],embedded_code_bytes=9,remaining_template_bytes=4970-204-9,limitations=['Remaining4757 bytes are not blanket-classified as non-executable data','Selected data object structure does not prove all values or hook behavior','Embedded code export does not establish timing or patched-host execution'])
 a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
