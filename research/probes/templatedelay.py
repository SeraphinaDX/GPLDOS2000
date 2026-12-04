# SPDX-License-Identifier: GPL-3.0-only
"""Recover the executable delay routine inside the copied initialization image."""
import argparse,hashlib,json,os,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--copy-proof',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--native-proof',type=Path);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);d=json.loads(a.copy_proof.read_text());assert d['status']=='native initialization template copy byte-verified' and d['kernel_sha256']==sha(ROOT/'IBMDOS.COM');binary=a.copy_proof.parent/'template.bin';assert sha(binary)==d['template_sha256'];data=binary.read_bytes();assert data[0x120d:0x1216].hex()=='518b0e1000e2fe59cb'
 original=(ROOT/'IBMDOS.COM').read_bytes();assert original[0xb550-0x3d60:0xb55a-0x3d60].hex()=='b09aaab80d12ab8cd0ab'
 shutil.copyfile(binary,out/'template.bin');seed=out/'seeds.txt';seed.write_text('120d\n');(out/'project').mkdir();script=ROOT/'research/ghidra/DosWholeProgram.java';shutil.copyfile(script,out/'analysis-script.java');shutil.copyfile(Path(__file__),out/'analysis-builder.py');cs=f"{d['destination_segment']:04x}"
 command=['/opt/ghidra/support/analyzeHeadless',str(out/'project'),'TemplateCode','-import',str(out/'template.bin'),'-loader','BinaryLoader','-loader-baseAddr',cs+':0000','-processor','x86:LE:16:CapturedDOSFlags','-cspec','default','-noanalysis','-scriptPath',str(script.parent),'-postScript',script.name,str(out/'analysis'),cs,'-','1216',str(seed),'-','-','-','-','120d']
 if a.native_proof:
  native=json.loads(a.native_proof.read_text());assert native['status']=='32 native embedded delay register/flags/stack cases passed' and native['kernel_sha256']==sha(ROOT/'IBMDOS.COM') and native['copy_proof_sha256']==sha(a.copy_proof)
  assert sha(a.native_proof.parent/'native-console.bin')==native['console_sha256'] and sha(a.native_proof.parent/'probe.com')==native['probe_sha256']
  assert len(native['cases'])==32 and {(c['count'],c['input_carry'],c['input_zero'],c['input_direction']) for c in native['cases']}=={(n,c,z,f) for n in (0,1,2,65535) for c in (0,1) for z in (0,1) for f in (0,1)}
  for case in native['cases']:assert case['returned_flags']&0xfd5==case['initial_flags']&0xfd5 and case['sp']==native['initial_sp'] and case['count_after']==case['count']
  start=command.index('DosWholeProgram.java')+1
  while len(command)-start<13:command.append('-')
  command.append('kernel-delay-registers');shutil.copyfile(a.native_proof,out/'native-return-proof.json')
 report=dict(status='template delay analysis running',kernel_sha256=sha(ROOT/'IBMDOS.COM'),copy_proof_sha256=sha(a.copy_proof),template_sha256=sha(binary),entry_offset=0x120d,source_offset=0xcccd,bytes=9,emitted_call_writer=0xb550,command=command,limitations=['Copied into native DOS data segment, but execution inside patched host not observed','Incoming DS supplies count word0010; do not assume DS equals code segment','Instruction timing and pure-loop observability are not established by pseudocode'])
 if a.native_proof:report['register_return_model']=dict(proof_sha256=sha(a.native_proof),calling_convention='__cdecl16far',storage_bytes=21,scope='Nine registers and CF/ZF/DF returned explicitly; timing and other flag representations remain open')
 try:
  with (out/'console.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
  assert r.returncode==0 and (out/'analysis/summary.txt').exists();report.update(status='embedded initialization delay routine exported; runtime timing open',summary=(out/'analysis/summary.txt').read_text());print(report['status'])
 except Exception as e:report.update(status='analysis failed; artifacts retained',failure=repr(e));raise
 finally:(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
