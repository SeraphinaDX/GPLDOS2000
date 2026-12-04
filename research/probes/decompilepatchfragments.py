# SPDX-License-Identifier: GPL-3.0-only
"""Export individually copied host-patch snippets without assigning host semantics."""
import argparse,hashlib,json,os,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--inventory',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);inventory=json.loads(a.inventory.read_text());assert inventory['status']=='resident host-patch code/signature/descriptor inventory verified' and inventory['source_sha256']==sha(ROOT/'IBMDOS.COM');script=ROOT/'research/ghidra/DosWholeProgram.java';shutil.copyfile(script,out/'analysis-script.java');shutil.copyfile(Path(__file__),out/'analysis-builder.py');shutil.copyfile(a.inventory,out/'fragment-inventory.json')
 report=dict(status='copied patch fragment export running',source_sha256=inventory['source_sha256'],inventory_sha256=sha(a.inventory),fragments=[],limitations=inventory['limitations']+['Fragment boundaries are copy extents, not verified ordinary function boundaries','Successful engine exports do not establish generated-C equivalence or source execution'])
 try:
  for record in inventory['fragments']:
   dest=out/record['name'];dest.mkdir();binary=dest/'fragment.bin';binary.write_bytes(bytes.fromhex(record['payload_hex']));seed=dest/'seeds.txt';seed.write_text('0100\n');(dest/'project').mkdir()
   command=['/opt/ghidra/support/analyzeHeadless',str(dest/'project'),'PatchFragment','-import',str(binary),'-loader','BinaryLoader','-loader-baseAddr','1000:0100','-processor','x86:LE:16:CapturedDOSFlags','-cspec','default','-noanalysis','-scriptPath',str(script.parent),'-postScript',script.name,str(dest/'analysis'),'1000','-',f"{256+record['bytes']:x}",str(seed),'-','-','-','-','0100']
   with (dest/'console.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
   summary=dest/'analysis/summary.txt';assert r.returncode==0 and summary.exists()
   report['fragments'].append(dict(name=record['name'],source_start=record['start_offset'],source_end=record['end_offset_exclusive'],bytes=record['bytes'],command=command,binary_sha256=sha(binary),pseudocode_sha256=sha(dest/'analysis/format-recovered.c'),summary=summary.read_text()));print(record['name'],summary.read_text().splitlines()[0],flush=True)
  report['status']='eight resident patch fragments exported; patched-host semantics open'
 except Exception as e:report.update(status='fragment export failed; artifacts retained',failure=repr(e));raise
 finally:(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
