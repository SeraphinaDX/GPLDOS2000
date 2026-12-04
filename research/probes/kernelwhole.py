# SPDX-License-Identifier: GPL-3.0-only
"""Broad runtime-backed kernel export seeded from every saved INT21 target."""
import argparse,hashlib,json,os,shutil,subprocess
from pathlib import Path
from kernelconsoletable import console_edges
from interruptmodel import enable_interrupt_model
from registercontracts import enable_register_contracts
from mkdiredges import mkdir_edge
from openedges import open_edges
from kernelvectors import vector_seeds
from kernelpointers import pointer_seeds
from lockedges import lock_edge
from serverseeds import server_seeds
from framecontracts import frame_contracts
from charactercontracts import character_contracts
ROOT=Path(__file__).resolve().parents[2]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'build/pcdos-kernel-whole-v1');p.add_argument('--resolve-dispatch',action='store_true');p.add_argument('--resident-layout',type=Path);p.add_argument('--console-dispatch',type=Path);p.add_argument('--interrupt-stack-proof',type=Path);p.add_argument('--register-return-proof',type=Path);p.add_argument('--mkdir-proof',type=Path);p.add_argument('--open-proof',type=Path);p.add_argument('--vector-proof',type=Path);p.add_argument('--character-proof',type=Path);p.add_argument('--unknown-segments',action='store_true');p.add_argument('--pointer-proof',type=Path);p.add_argument('--lock-proof',type=Path);p.add_argument('--server-proof',type=Path);p.add_argument('--frame-proof',type=Path);a=p.parse_args();a.unknown_segments=a.unknown_segments or bool(a.character_proof);a.resolve_dispatch=a.resolve_dispatch or bool(a.resident_layout) or bool(a.console_dispatch) or bool(a.mkdir_proof) or bool(a.open_proof) or bool(a.lock_proof);out=a.output.resolve();out.mkdir(exist_ok=False);capture=ROOT/'build/pcdos-kernel-analysis/capture-default';dispatch=ROOT/'build/pcdos-re/dispatch.json';d=json.loads(dispatch.read_text());source=ROOT/'IBMDOS.COM';assert sha(source)==d['sha256'];ram=(capture/'ram.bin').read_bytes();code=ram[0x60:0x10060];assert len(code)==65536;binary=out/'kernel-runtime.bin';binary.write_bytes(code);seeds={0x3ffe}|{e['target_ip'] for e in d['entries']};seedfile=out/'seeds.txt';seedfile.write_text(''.join(f'{ip:04x}\n' for ip in sorted(seeds)));context=out/'context.properties';context.write_text('SS=ee\n');project=out/'project';project.mkdir();script=ROOT/'research/ghidra/DosWholeProgram.java';shutil.copyfile(script,out/'analysis-script.java');shutil.copyfile(Path(__file__),out/'analysis-builder.py')
 cmd=['/opt/ghidra/support/analyzeHeadless',str(project),'KernelWhole','-import',str(binary),'-loader','BinaryLoader','-loader-baseAddr','0006:0000','-processor','x86:LE:16:CapturedDOS2','-cspec','default','-noanalysis','-scriptPath',str(ROOT/'research/ghidra'),'-postScript','DosWholeProgram.java',str(out/'analysis'),'0006','00ee','10000',str(seedfile),'-','-',str(context)]
 report=dict(status='running',source_sha256=sha(source),capture_manifest=str((capture/'manifest.json').relative_to(ROOT)),capture_manifest_sha256=sha(capture/'manifest.json'),ram_sha256=sha(capture/'ram.bin'),code_sha256=sha(binary),dispatch_sha256=sha(dispatch),script_sha256=sha(script),seeds=len(seeds),command=cmd,limitations=['Captured CS0006 window includes code and data; static whole-program boundaries remain provisional','DS/SS00EE are observed DOS context assumptions; ES and dynamically loaded/driver regions are not fully modeled','Indirect/far/overlay targets and decompiler FLAGS/boundary failures require review; no full kernel recovery claim'])
 if a.unknown_segments:
  position=cmd.index('DosWholeProgram.java')+1;cmd[position+2]='-';context.write_text('')
  report['segment_model']='Incoming DS and SS unknown globally; explicit segment operations remain authoritative'
  report['limitations'][1]='Captured DS/SS values apply to observed checkpoints, not globally to arbitrary interrupt handlers or callers'
 if a.resolve_dispatch:
  assert code[0x40e3:0x40f5].hex()=='2e8b9f1e3e871eea058e1eec0536ff16ea05'
  table=d['table_runtime_linear']-0x60
  for index,entry in enumerate(d['entries']):
   assert int(entry['ah_hex'],16)==index
   assert entry['target_cs']==6
   assert int.from_bytes(code[table+index*2:table+index*2+2],'little')==entry['target_ip']
  edges=out/'computed-calls.txt'
  edges.write_text('# Observed INT21 table, consumed at CS0006:40E3 then called at 40F0.\n'+''.join(f'40f0 {ip:04x}\n' for ip in sorted({e['target_ip'] for e in d['entries']})))
  cmd.append(str(edges))
  report['resolved_dispatch']=dict(site='0006:40f0',table_offset=table,entries=len(d['entries']),unique_targets=len({e['target_ip'] for e in d['entries']}),edges_sha256=sha(edges),scope='Saved default runtime table only; hooks and later table mutations remain unverified')
  if a.console_dispatch:
   extra,record=console_edges(code,0,a.console_dispatch)
   with edges.open('a') as stream:stream.write(extra)
   report['console_dispatch']=record;report['resolved_dispatch']['edges_sha256']=sha(edges)
 bound_note='Candidate bound is the captured CS0006 window; code/data classification remains provisional.'
 if a.resident_layout:
  layout=json.loads(a.resident_layout.read_text());assert layout['status']=='kernel resident copy and INT21 relocation verified';assert layout['source_kernel_sha256']==sha(source)
  evidence=ROOT/layout['capture'];assert sha(evidence/'manifest.json')==layout['capture_manifest_sha256']
  bounds=layout['resident'];assert bounds['segment']==6 and bounds['start_offset']<=min(seeds) and max(seeds)<bounds['end_offset_exclusive']
  position=cmd.index('DosWholeProgram.java')+1;cmd[position+3]=f"{bounds['end_offset_exclusive']:x}";cmd.append(f"{bounds['start_offset']:x}")
  report['resident_layout']=dict(evidence_sha256=sha(a.resident_layout),**bounds)
  bound_note='Candidate ownership bound follows the verified resident copy; other original-file/startup code is retained in separate exports.'
 if a.console_dispatch:
  correction=out/'same-frame-blocks.txt';correction.write_text('50c2 46f9 5142\n');shutil.copyfile(ROOT/'research/probes/kernelconsoletable.py',out/'console-table-analysis.py')
  position=cmd.index('DosWholeProgram.java')+1
  while len(cmd)-position<11:cmd.append('0000' if len(cmd)-position==9 else '-')
  cmd.append(str(correction));report['console_dispatch']['boundary_file_sha256']=sha(correction)
 if a.mkdir_proof:
  report['mkdir_call_target']=mkdir_edge(code,0,a.mkdir_proof,edges,out)
  report['resolved_dispatch']['edges_sha256']=sha(edges)
 if a.open_proof:
  report['open_call_targets']=open_edges(code,0,a.open_proof,edges,out)
  report['resolved_dispatch']['edges_sha256']=sha(edges)
 if a.vector_proof:
  report['vector_entries']=vector_seeds(code,0,a.vector_proof,seedfile,out)
  report['seeds']=len(seedfile.read_text().splitlines())
 if a.pointer_proof:
  report['pointer_entries']=pointer_seeds(code,0,a.pointer_proof,seedfile,out)
  report['seeds']=len(seedfile.read_text().splitlines())
 if a.lock_proof:
  report['lock_call_target']=lock_edge(code,0,a.lock_proof,edges,out)
  report['resolved_dispatch']['edges_sha256']=sha(edges)
 if a.server_proof:
  report['server_dispatch']=server_seeds(code,0,a.server_proof,seedfile,out)
  report['seeds']=len(seedfile.read_text().splitlines())
 if a.interrupt_stack_proof:report['interrupt_stack_model']=enable_interrupt_model(cmd,a.interrupt_stack_proof,out)
 if a.register_return_proof:
  assert a.interrupt_stack_proof
  report['register_return_model']=enable_register_contracts(cmd,a.register_return_proof,out,environment=False)
 if a.character_proof:
  assert a.register_return_proof
  report['character_register_model']=character_contracts(cmd,a.character_proof,out)
 if a.frame_proof:
  assert a.character_proof
  report['saved_frame_model']=frame_contracts(cmd,a.frame_proof,out)
 try:
  env=os.environ.copy();env['JAVA_TOOL_OPTIONS']='-Duser.home=/tmp/gpldos-ghidra-home'
  with (out/'console.log').open('w') as log:r=subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT)
  report['returncode']=r.returncode;assert r.returncode==0 and (out/'analysis/summary.txt').exists();summary=out/'analysis/summary.txt';original=summary.read_text();(out/'analysis/generic-export-summary.txt').write_text(original);summary.write_text(original.replace('Candidate code end is provisional, based on relocated decoder start.', bound_note));report['summary']=summary.read_text();report['status']='broad public-service seeded kernel export; semantic recovery remains open';print(report['summary'])
 except Exception as error:
  report.update(status='analysis failed; inspect retained console and partial artifacts',failure=repr(error));raise
 finally:(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
