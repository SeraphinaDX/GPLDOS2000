# SPDX-License-Identifier: GPL-3.0-only
"""Retain decoded, directly branched-to kernel blocks missing from function bodies."""
import argparse,hashlib,json,os,re,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);base=ROOT/'build/pcdos-kernel-rmdir-recovery-v2';m=json.loads((base/'manifest.json').read_text());residual=ROOT/'build/pcdos-residual-ranges.json';regions=json.loads(residual.read_text())['kernel_resident'];unknown={i for r in regions for i in range(r['start'],r['end_exclusive'])};source=(ROOT/'IBMDOS.COM').read_bytes();refs=[]
 for line in (base/'resident/analysis/listing.asm').read_text().splitlines():
  match=re.match(r'0006:([0-9a-f]+)  J[A-Z]+ 0x([0-9a-f]{4}):([0-9a-f]{4})$',line)
  if not match:continue
  site,seg,off=[int(x,16) for x in match.groups()];target=seg*16+off-96
  if target not in unknown:continue
  code=source[site-0x3d60:site-0x3d60+2];assert len(code)==2 and 0x70<=code[0]<=0x7f;assert (site+2+int.from_bytes(code[1:],'little',signed=True))&65535==target;refs.append(dict(site=site,target=target,prefix_hex=code.hex()))
 shutil.copyfile(residual,out/'residual-before.json')
 seeds=sorted({r['target'] for r in refs});assert seeds==[0x858a,0x85b3,0x85ce,0x85cf,0x85d3,0x8817];passes=[]
 for record in m['passes']:
  label=record['region'];d=out/label;d.mkdir();(d/'project').mkdir();cmd=list(record['command']);i=cmd.index('DosWholeProgram.java')+1;shutil.copyfile(Path(cmd[cmd.index('-import')+1]),d/'kernel.bin');(d/'seeds.txt').write_text(Path(cmd[i+4]).read_text()+''.join(f'{v:04x}\n' for v in seeds));cmd[1]=str(d/'project');cmd[cmd.index('-import')+1]=str(d/'kernel.bin');cmd[i]=str(d/'analysis');cmd[i+4]=str(d/'seeds.txt');shutil.copyfile(ROOT/'research/ghidra/DosWholeProgram.java',d/'analysis-script.java')
  with (d/'console.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
  assert r.returncode==0 and (d/'analysis/summary.txt').exists();passes.append(dict(region=label,command=cmd,summary=(d/'analysis/summary.txt').read_text()));print(label,passes[-1]['summary'])
 shutil.copyfile(Path(__file__),out/'analysis-builder.py');report=dict(status='directly referenced orphan kernel blocks exported in both layouts',source_sha256=sha(ROOT/'IBMDOS.COM'),baseline_path=str(base.relative_to(ROOT)),baseline_manifest_sha256=sha(base/'manifest.json'),residual_inventory_sha256=sha(residual),residual_inventory_path=str((out/'residual-before.json').relative_to(ROOT)),branch_references=refs,block_seeds=seeds,passes=passes,limitations=['Seeds preserve code blocks, not verified standalone function ABIs','Direct branches establish static reachability edges, not native path execution','Coverage regressions and semantic effects must be reviewed before audit integration'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
