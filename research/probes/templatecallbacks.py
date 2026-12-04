# SPDX-License-Identifier: GPL-3.0-only
"""Decompile callback code inside the byte-verified initialization template."""
import argparse,hashlib,json,os,shutil,struct,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--gateways',action='store_true');p.add_argument('--all-gateways',action='store_true');p.add_argument('--frame-candidate',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);copy=ROOT/'build/pcdos-template-copy-v1';proof=json.loads((copy/'manifest.json').read_text());assert proof['status']=='native initialization template copy byte-verified';assert proof['kernel_sha256']==sha(ROOT/'IBMDOS.COM') and sha(copy/'template.bin')==proof['template_sha256'];b=(ROOT/'IBMDOS.COM').read_bytes();slots=[]
 for slot in (0x8c54,0x8c58,0x8c5c):
  ip,cs=struct.unpack_from('<HH',b,slot-0x3d60);assert cs==0;slots.append(dict(slot=slot,offset=ip))
 assert [r['offset'] for r in slots]==[0x10e8,0x10fc,0x1110]
 for site,slot in [(0xb624,0x8c56),(0xb629,0x8c5a),(0xb62e,0x8c5e)]:assert b[site-0x3d60:site-0x3d60+5]==bytes.fromhex('2e8c1e')+struct.pack('<H',slot)
 gateways=[]
 if a.gateways:
  template=(copy/'template.bin').read_bytes()
  for index in range(8 if a.all_gateways else 6):
   entry=(0x108c if a.all_gateways else 0x10a0)+index*10;slot=(0x1064 if a.all_gateways else 0x106c)+index*4
   assert template[entry:entry+3]==bytes.fromhex('eb03e8')
   assert template[entry+5:entry+10]==bytes.fromhex('2eff2e')+struct.pack('<H',slot)
   assert entry+5+struct.unpack_from('<h',template,entry+3)[0]==0x1167
   gateways.append(dict(entry=entry,helper_entry=entry+2,pointer_slot=slot,payload_hex=template[entry:entry+10].hex()))
 shutil.copyfile(copy/'template.bin',out/'template.bin');shutil.copyfile(Path(__file__),out/'analysis-builder.py');shutil.copyfile(ROOT/'research/ghidra/DosWholeProgram.java',out/'analysis-script.java');(out/'seeds.txt').write_text('10e8\n10fc\n1110\n120d\n'+''.join(f"{g['entry']:04x}\n{g['helper_entry']:04x}\n" for g in gateways)+('10f7\n110b\n1115\n' if a.gateways else '')+('1116\n1157\n' if a.frame_candidate else ''));(out/'project').mkdir();cs=f"{proof['destination_segment']:04x}";cmd=['/opt/ghidra/support/analyzeHeadless',str(out/'project'),'TemplateCallbacks','-import',str(out/'template.bin'),'-loader','BinaryLoader','-loader-baseAddr',cs+':0000','-processor','x86:LE:16:CapturedDOSFlags','-cspec','dos-interrupt','-noanalysis','-scriptPath',str(ROOT/'research/ghidra'),'-postScript','DosWholeProgram.java',str(out/'analysis'),cs,'-','136a',str(out/'seeds.txt'),'-','-','-','-',('108c' if a.all_gateways else '10a0') if a.gateways else '10e8','-','-','returning-swi']
 exit_proofs={}
 if a.gateways:
  for name in ('pcdos-template-callback-native-v1','pcdos-template-int24-native-v1','pcdos-template-int28-native-v2'):
   path=ROOT/'build'/name/'manifest.json';native=json.loads(path.read_text());assert native['source_sha256']==sha(ROOT/'IBMDOS.COM');exit_proofs[name]=sha(path)
  index=cmd.index('DosWholeProgram.java')+1
  while len(cmd)-index<15:cmd.append('-')
  cmd.append('callback-exit-bodies')
 report=dict(status='callback template analysis running',source_sha256=sha(ROOT/'IBMDOS.COM'),copy_proof_sha256=sha(copy/'manifest.json'),template_sha256=sha(out/'template.bin'),slots=slots,gateways=gateways,unreferenced_frame_candidate=0x1116 if a.frame_candidate else None,exit_proof_sha256=exit_proofs,command=cmd,limitations=['Copied callbacks and direct callees; arbitrary indirect targets and ABI remain unresolved','Original segment words are zero until startup patches them','No native invocation established by this static export'])
 try:
  with (out/'console.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
  assert r.returncode==0 and (out/'analysis/summary.txt').exists();report.update(status='copied template callbacks exported; indirect frame semantics open',summary=(out/'analysis/summary.txt').read_text());print(report['summary'])
 except Exception as e:report.update(status='analysis failed; retained',failure=repr(e));raise
 finally:(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
