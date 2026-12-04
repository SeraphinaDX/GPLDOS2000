# SPDX-License-Identifier: GPL-3.0-only
"""Build and run isolated candidate regressions with explicit exclusions."""
import argparse,pathlib,shutil,subprocess,json,hashlib,datetime,time
ROOT=pathlib.Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('candidate',type=pathlib.Path);parser.add_argument('output',type=pathlib.Path);parser.add_argument('--tag',required=True);args=parser.parse_args();candidate=args.candidate.resolve();work=args.output.resolve()
 work.mkdir(parents=True,exist_ok=True)
 if any(work.iterdir()):raise SystemExit('Output must be empty: '+str(work))
 for name in ['src','tests','tools']:shutil.copytree(candidate/'src' if name=='src' else ROOT/name,work/name,ignore=shutil.ignore_patterns('__pycache__'))
 shutil.copyfile(ROOT/'Makefile',work/'Makefile')
 for name in ['images','compiler']:(work/name).symlink_to(ROOT/name,target_is_directory=True)
 shutil.copyfile(ROOT/'research/probes'/('media-buffered.s' if (candidate/'src/databuffer.inc').exists() else 'media-critical.s'),work/'tests/programs/media.s');shutil.copyfile(ROOT/'research/probes/verifycritical.py',work/'tests/verifyfaults.py')
 p=work/'Makefile';s=p.read_text().replace('src/kernel.s src/critical.inc','src/kernel.s src/critical.inc src/blockcritical.inc src/readrun.inc'+(' src/databuffer.inc' if (candidate/'src/databuffer.inc').exists() else '')+(' src/bufferpool.inc' if (candidate/'src/bufferpool.inc').exists() else '')+(' src/fatqueue.inc' if (candidate/'src/fatqueue.inc').exists() else ''),1);p.write_text(s);(work/'build').mkdir()
 logpath=work/'build/integration.log';results=[];excluded=['tests/floppywrites.py'];expected=sha(candidate/'build/kernel.bin')
 def hashes():
  paths=[work/'Makefile',*sorted((work/'src').rglob('*')),*sorted((work/'tests').rglob('*')),*sorted((work/'tools').rglob('*')),*[work/'build'/n for n in ['boot.bin','kernel.bin','gpldos.img']]]
  return {str(p.relative_to(work)):sha(p) for p in paths if p.is_file() and '__pycache__' not in str(p)}
 def save(status,**extra):
  body={'status':status,'worktree':str(work),'kernel_sha256':expected,'results':results,'excluded':excluded,'scope':'Known protected-floppy fixture remains unresolved. Selected checks cannot establish full-suite pass. Media and verify fixtures are staged critical-handler variants.','updated_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),**extra}
  for p in [work/'build/integration.json',ROOT/'build'/(args.tag+'-integration.json')]:p.write_text(json.dumps(body,indent=2)+'\n')
 with logpath.open('w') as log:
  rc=subprocess.run(['make','-j2','all','build/fcbdel.com'],cwd=work,stdout=log,stderr=subprocess.STDOUT).returncode
  if rc:save('build failed',returncode=rc);raise SystemExit(rc)
  assert sha(work/'build/kernel.bin')==expected
  start=hashes();(work/'build/integration-start.json').write_text(json.dumps(start,indent=2)+'\n')
  body=(work/'Makefile').read_text().split('test: all build/fcbdel.com\n',1)[1].split('\nreference-test:',1)[0]
  commands=[line.strip().split() for line in body.splitlines() if line.startswith('\tpython3 tests/') and line.strip().split()[1] not in excluded]
  for cmd in commands:
   save('running',current_command=cmd,expected_selected_count=len(commands));log.write(' '.join(cmd)+'\n');log.flush();t=time.monotonic();rc=subprocess.run(cmd,cwd=work,stdout=log,stderr=subprocess.STDOUT).returncode;results.append({'command':cmd,'returncode':rc,'seconds':round(time.monotonic()-t,3)})
   if rc:break
 end=hashes();changed=[p for p in start.keys()|end.keys() if start.get(p)!=end.get(p)]
 save('selected checks passed; full suite incomplete' if not rc and not changed else 'failed',returncode=rc,changed_inputs=changed,expected_selected_count=len(commands),log_sha256=sha(logpath));print('Terminal',rc,'completed',len(results),'changed',changed,flush=True)
 raise SystemExit(rc or bool(changed))
if __name__=='__main__':main()
