# SPDX-License-Identifier: GPL-3.0-only
"""Run an explicitly selected integration tail without overwriting prior evidence."""
import pathlib,argparse,hashlib,json,subprocess,time,datetime
ROOT=pathlib.Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('worktree',type=pathlib.Path);p.add_argument('--start',required=True);p.add_argument('--tag',required=True);a=p.parse_args();work=a.worktree.resolve();logpath=work/'build'/(a.tag+'.log');report=work/'build'/(a.tag+'.json')
 if logpath.exists() or report.exists():raise SystemExit('Use a fresh tag to preserve prior results')
 def hashes():
  paths=[work/'Makefile',*sorted((work/'src').rglob('*')),*sorted((work/'tests').rglob('*')),*sorted((work/'tools').rglob('*')),*[work/'build'/n for n in ['boot.bin','kernel.bin','gpldos.img','media.com']]]
  return {str(p.relative_to(work)):sha(p) for p in paths if p.is_file() and '__pycache__' not in str(p)}
 body=(work/'Makefile').read_text().split('test: all build/fcbdel.com\n',1)[1].split('\nreference-test:',1)[0];commands=[line.strip().split() for line in body.splitlines() if line.startswith('\tpython3 tests/')];commands=commands[commands.index(['python3',a.start]):];results=[];start=hashes();(work/'build'/(a.tag+'-start.json')).write_text(json.dumps(start,indent=2)+'\n')
 def save(status,**extra):
  r={'status':status,'results':results,'worktree':str(work),'expected_selected_count':len(commands),'kernel_sha256':start['build/kernel.bin'],'scope':'Selected tail only; prior failed integration and focused media validation are separate. Protected floppy remains excluded/unresolved in overall integration.','updated_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),**extra}
  for path in [report,ROOT/'build'/(a.tag+'.json')]:path.write_text(json.dumps(r,indent=2)+'\n')
 with logpath.open('w') as log:
  for cmd in commands:
   save('running',current_command=cmd);log.write(' '.join(cmd)+'\n');log.flush();t=time.monotonic();rc=subprocess.run(cmd,cwd=work,stdout=log,stderr=subprocess.STDOUT).returncode;results.append({'command':cmd,'returncode':rc,'seconds':round(time.monotonic()-t,3)})
   if rc:break
 end=hashes();changed=[p for p in start.keys()|end.keys() if start.get(p)!=end.get(p)];save('selected tail passed' if not rc and not changed else 'failed',returncode=rc,changed_inputs=changed,log_sha256=sha(logpath));print('Terminal',rc,'completed',len(results),'changed',changed,flush=True);raise SystemExit(rc or bool(changed))
if __name__=='__main__':main()
