# SPDX-License-Identifier: GPL-3.0-only
"""Extend both kernel layouts with the observed rmdir computed-call edge."""
import argparse,hashlib,json,os,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--proof',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);proof=json.loads(a.proof.read_text());assert proof['status']=='native rmdir SI target and local path observed' and proof['source_sha256']==sha(ROOT/'IBMDOS.COM');capture=a.proof.parent/'capture';assert sha(capture/'manifest.json')==proof['capture_manifest_sha256']
 for row in json.loads((capture/'manifest.json').read_text())['checkpoints']:assert sha(capture/row['name']/'ram.bin')==row['ram_sha256']
 original=(ROOT/'IBMDOS.COM').read_bytes();assert original[0x5ec2-0x3d60:0x5ec5-0x3d60].hex()=='be4f6f';assert original[0x5f6a-0x3d60:0x5f6c-0x3d60].hex()=='ffd6';base=ROOT/'build/pcdos-kernel-editor-dispatch-v2';baseline=json.loads((base/'manifest.json').read_text());results=[]
 for record in baseline['passes']:
  label=record['region'];d=out/label;d.mkdir();(d/'project').mkdir();cmd=list(record['command']);binary=Path(cmd[cmd.index('-import')+1]);shutil.copyfile(binary,d/'kernel.bin');i=cmd.index('DosWholeProgram.java')+1;(d/'seeds.txt').write_text(Path(cmd[i+4]).read_text()+'6f4f\n7aff\n7b1b\n');(d/'computed-edges.txt').write_text(Path(cmd[i+8]).read_text()+'5f6a 6f4f\n');cmd[1]=str(d/'project');cmd[cmd.index('-import')+1]=str(d/'kernel.bin');cmd[i]=str(d/'analysis');cmd[i+4]=str(d/'seeds.txt');cmd[i+8]=str(d/'computed-edges.txt');shutil.copyfile(ROOT/'research/ghidra/DosWholeProgram.java',d/'analysis-script.java')
  with (d/'console.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
  assert r.returncode==0 and (d/'analysis/summary.txt').exists();results.append(dict(region=label,command=cmd,summary=(d/'analysis/summary.txt').read_text()));print(label,results[-1]['summary'])
 shutil.copyfile(Path(__file__),out/'analysis-builder.py');report=dict(status='native rmdir edge exported in both kernel layouts',source_sha256=sha(ROOT/'IBMDOS.COM'),native_proof_path=str(a.proof),native_proof_sha256=sha(a.proof),baseline_path=str(base.relative_to(ROOT)),baseline_manifest_sha256=sha(base/'manifest.json'),passes=results,limitations=['One successful native empty-directory invocation; error and network cases remain open','Function boundaries, segments and FLAGS semantics remain provisional'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
