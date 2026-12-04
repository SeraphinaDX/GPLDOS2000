# SPDX-License-Identifier: GPL-3.0-only
"""Resolve the kernel line-editor computed jump from its bounded key scan."""
import argparse,hashlib,json,os,shutil,struct,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);b=(ROOT/'IBMDOS.COM').read_bytes();start=0x3d60;keys=b[0x46cf-start:0x46dd-start];targets=list(struct.unpack_from('<14H',b,0x46dd-start));assert keys.hex()=='404d3b533c3e3d3d3f4b52524141';assert b[0x46fc-start:0x4712-start].hex()=='b10e57bfcf46060e07f2ae075fd1e18be92effa6dd46'
 results=[]
 for label,base in [('resident',ROOT/'build/pcdos-kernel-whole-v19'),('startup',ROOT/'build/pcdos-kernel-startup-whole-v18')]:
  m=json.loads((base/'manifest.json').read_text());assert m['source_sha256']==sha(ROOT/'IBMDOS.COM');d=out/label;d.mkdir();(d/'project').mkdir();cmd=list(m['command']);binary=Path(cmd[cmd.index('-import')+1]);shutil.copyfile(binary,d/'kernel.bin');cmd[1]=str(d/'project');cmd[cmd.index('-import')+1]=str(d/'kernel.bin');i=cmd.index('DosWholeProgram.java')+1
  seeds=Path(cmd[i+4]).read_text();(d/'seeds.txt').write_text(seeds+''.join(f'{t:04x}\n' for t in sorted(set(targets))));edges=Path(cmd[i+8]).read_text();(d/'computed-edges.txt').write_text(edges+''.join(f'470d {t:04x} switch\n' for t in sorted(set(targets))));cmd[i]=str(d/'analysis');cmd[i+4]=str(d/'seeds.txt');cmd[i+8]=str(d/'computed-edges.txt');shutil.copyfile(ROOT/'research/ghidra/DosWholeProgram.java',d/'analysis-script.java')
  with (d/'console.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
  assert r.returncode==0 and (d/'analysis/summary.txt').exists();results.append(dict(region=label,baseline_manifest_path=str(base.relative_to(ROOT)/'manifest.json'),baseline_manifest_sha256=sha(base/'manifest.json'),command=cmd,summary=(d/'analysis/summary.txt').read_text()));print(label,results[-1]['summary'])
 report=dict(status='bounded14-key kernel editor dispatch exported in both layouts',source_sha256=sha(ROOT/'IBMDOS.COM'),key_start=0x46cf,key_bytes_hex=keys.hex(),table_start=0x46dd,targets=targets,site=0x470d,selection='Remaining CX after REPNE SCASB, doubled; earliest equal key selects slot13-index, exhausted search selects slot0',passes=results,limitations=['Static bounded dispatch derivation; native editing keys not exercised here','Duplicate keys and fallback share slots; target list does not prove all semantics','Code/data classification and return contracts still require review'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
