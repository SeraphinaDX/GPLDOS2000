# SPDX-License-Identifier: GPL-3.0-only
"""Bind comparator call annotations to native observations and mechanism checks."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def enable_comparator_contracts(command,proof_path,output,annotate=False):
 proof=json.loads(proof_path.read_text());assert proof['status']=='comparator call mechanism and native observations verified'
 assert proof['source_sha256']==sha(ROOT/'COMMAND.COM')
 for label,r in proof['evidence'].items():
  p=ROOT/r['path'];assert sha(p)==r['sha256'];d=json.loads(p.read_text())
  if label=='native':
   assert len(d['cases'])==10 and d['status']=='ten native DIR comparator return observations matched byte-derived CF/ZF'
   for case in d['cases']:
    for register in ('ebx','ebp','ds','es','ss','esp'):assert case['before'][register]==case['after'][register]
  else:
   assert d['indirect'] and d['native_cases']==4
   assert d['status']=='Custom register return storage matched native cases and compiled authored pseudocode'
   assert sha(p.parent/'register-state-compiler.cspec')==proof['compiler_sha256']==d['indirect_compiler_sha256']
   assert sha(p.parent/'custom/analysis/caller.c')==d['passes'][1]['caller_sha256']
   assert sha(p.parent/'host-results.txt')==d['host_results_sha256']
 compiler=ROOT/'research/ghidra/captured-dos-language/data/languages/x86-16-dos-register-state.cspec';assert sha(compiler)==proof['compiler_sha256']
 shutil.copyfile(compiler,output/'register-state-compiler.cspec');shutil.copyfile(proof_path,output/'comparator-proof.json');shutil.copyfile(Path(__file__),output/'comparator-contract-analysis.py')
 command[command.index('-cspec')+1]='dos-register-state'
 if annotate:
  start=command.index('DosWholeProgram.java')+1
  while len(command)-start<14:command.append('-')
  command.append('comparator-registers')
 return dict(proof_sha256=sha(proof_path),compiler_sha256=sha(compiler),annotations=annotate,scope='Selected comparator outputs and preserved registers; SF/OF/PF/AF and whole-program semantics remain open')
