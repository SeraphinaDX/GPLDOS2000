# SPDX-License-Identifier: GPL-3.0-only
"""Inventory and decompile startup replacement snippets as research artifacts."""
import argparse,hashlib,json,os,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];BIAS=0x3d60

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);source=ROOT/'IBMDOS.COM';b=source.read_bytes();span=lambda lo,hi:b[lo-BIAS:hi-BIAS]
 # Source selections, copy lengths, emitted instructions and skipped bytes.
 assert span(0xb430,0xb437).hex()=='be89b2b166f3a4'
 assert span(0xb465,0xb47d).hex()=='be89b2b103f3a4b89048ab4646b114f3a4ab4646b14bf3a4'
 assert span(0xb49a,0xb4b1).hex()=='be89b2b103f3a4b048aa4646b114f3a4aa4646b14bf3a4'
 for site,ip in [(0xb418,0xb2ef),(0xb442,0xb333),(0xb487,0xb377),(0xb4b9,0xb3b9)]:assert span(site,site+3)==bytes([0xbe,ip&255,ip>>8])
 assert span(0xb4cd,0xb4d2).hex()=='57f3a67519'
 payload=span(0xb289,0xb2ef);assert len(payload)==102
 variants=[('direct',payload),('word-adjusted',payload[:3]+bytes.fromhex('9048')+payload[5:25]+bytes.fromhex('9048')+payload[27:]),('byte-adjusted',payload[:3]+bytes.fromhex('48')+payload[5:25]+bytes.fromhex('48')+payload[27:])]
 signatures=[dict(start_offset=lo,end_offset_exclusive=hi,bytes=hi-lo,payload_hex=span(lo,hi).hex()) for lo,hi in [(0xb2ef,0xb333),(0xb333,0xb377),(0xb377,0xb3b9),(0xb3b9,0xb3d9)]]
 report=dict(status='replacement variant analysis running',source_sha256=sha(source),source_range=[0xb289,0xb2ef],source_payload_bytes=102,comparison_signatures=signatures,signature_bytes=234,variants=[],limitations=['Copied code snippets continue into a patched host; standalone function boundaries/return conventions are provisional','Original address arithmetic is preserved; host segment/stack/data preconditions are unknown','Pattern matching and checksums do not prove target execution or complete patcher compatibility'])
 shutil.copyfile(Path(__file__),out/'analysis-builder.py');script=ROOT/'research/ghidra/DosWholeProgram.java';shutil.copyfile(script,out/'analysis-script.java')
 try:
  for name,data in variants:
   dest=out/name;dest.mkdir();binary=dest/'replacement.bin';binary.write_bytes(data);seeds=dest/'seeds.txt';seeds.write_text('0100\n');(dest/'project').mkdir()
   command=['/opt/ghidra/support/analyzeHeadless',str(dest/'project'),'Replacement','-import',str(binary),'-loader','BinaryLoader','-loader-baseAddr','1000:0100','-processor','x86:LE:16:CapturedDOSFlags','-cspec','default','-noanalysis','-scriptPath',str(script.parent),'-postScript',script.name,str(dest/'analysis'),'1000','-',f'{256+len(data):x}',str(seeds),'-','-','-','-','0100']
   with (dest/'console.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
   summary=dest/'analysis/summary.txt';assert r.returncode==0 and summary.exists()
   report['variants'].append(dict(name=name,bytes=len(data),binary_sha256=sha(binary),command=command,summary=summary.read_text(),pseudocode_sha256=sha(dest/'analysis/format-recovered.c')))
  report['status']='three copied replacement variants exported; host-context semantics open';print(report['status'])
 except Exception as e:report.update(status='analysis failed; artifacts retained',failure=repr(e));raise
 finally:(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
