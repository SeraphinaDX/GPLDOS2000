# SPDX-License-Identifier: GPL-3.0-only
"""Recover the omitted runtime resident allocation helper and its original bytes."""
import argparse,hashlib,json,os,shutil,subprocess,csv
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 baseline=ROOT/'build/pcdos-command-runtime-whole-v13';m=json.loads((baseline/'manifest.json').read_text());assert m['source_sha256']==sha(ROOT/'COMMAND.COM');old=next(r for r in m['passes'] if r['region']=='resident');binary=(baseline/'resident.bin').read_bytes();assert sha(baseline/'resident.bin')==old['image_sha256'];original=bytes(256)+(ROOT/'COMMAND.COM').read_bytes()[:0x2670]
 assert binary[0x12c:0x130]==bytes.fromhex('7a11d50d') and binary[0x117a:0x11a0]==original[0x159a:0x15c0]
 expected=bytes.fromhex('8ae88ac8b80058cd218bd8d0c980e18080e37f0ad9b80158cd218addd0eb32ffb80358cd21cb');assert binary[0x117a:0x11a0]==expected
 shutil.copyfile(ROOT/'research/ghidra/DosWholeProgram.java',out/'analysis-script.java');shutil.copyfile(Path(__file__),out/'analysis-builder.py');results=[]
 for label,data,cs,start,end,seeds in [('runtime',binary,'0dd5',0,0x11a0,(baseline/'resident/seeds.txt').read_text()+'117a\n'),('original',original,'1000',0x159a,0x15c0,'159a\n')]:
  d=out/label;d.mkdir();(d/'project').mkdir();(d/'resident.bin').write_bytes(data);(d/'seeds.txt').write_text(seeds)
  if label=='runtime':
   cmd=list(old['command']);cmd[cmd.index('-import')+1]=str(d/'resident.bin');cmd[1]=str(d/'project');idx=cmd.index('DosWholeProgram.java')+1;cmd[idx]=str(d/'analysis');cmd[idx+4]=str(d/'seeds.txt')
  else:
   cmd=['/opt/ghidra/support/analyzeHeadless',str(d/'project'),'AllocationHelper','-import',str(d/'resident.bin'),'-loader','BinaryLoader','-loader-baseAddr',cs+':0000','-processor','x86:LE:16:CapturedDOSFlags','-cspec','dos-interrupt','-noanalysis','-scriptPath',str(ROOT/'research/ghidra'),'-postScript','DosWholeProgram.java',str(d/'analysis'),cs,'-',f'{end:x}',str(d/'seeds.txt'),'-','-','-','-',f'{start:x}','-','-','returning-swi']
  with (d/'console.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
  assert r.returncode==0 and (d/'analysis/summary.txt').exists();functions=list(csv.DictReader((d/'analysis/functions.csv').open()));assert any(int(f['entry'].split(':')[-1],16)==(0x117a if label=='runtime' else 0x159a) for f in functions)
  results.append(dict(region=label,command=cmd,summary=(d/'analysis/summary.txt').read_text(),functions=len(functions)))
 report=dict(status='omitted38-byte allocation helper exported in original and runtime coordinates',source_sha256=sha(ROOT/'COMMAND.COM'),baseline_manifest_sha256=sha(baseline/'manifest.json'),runtime_pointer_slot=0x12c,runtime_entry=0x117a,original_entry=0x159a,bytes=38,passes=results,limitations=['Runtime slot points to code in one captured profile; original slot is zero before initialization','No native invocation or full register/FLAGS contract yet','Main whole-program inventories must incorporate this delta; no full compatibility claim'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status']);print(results[0]['summary'])
if __name__=='__main__':main()
