# SPDX-License-Identifier: GPL-3.0-only
"""Reconstruct isolated disk candidates from main source and saved patches."""
import argparse,hashlib,json,pathlib,shutil,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('variant',choices=['fatcache','databuffer','bufferverify','bufferreset','bufferabort','bufferraw','directorycache','buffercommit','commitclock','commitstate','commitread','commitclean','sfthandoff','truncatecache','truncateclose','truncatereset','floppyfatowner','floppyfatreset','floppyfatorder','partialextend','resetdataorder','alloczerocache','writelocus','bufferpool','poollookup','poolmulti','poolrecency','rootcache','fatreadcache','fatqueue','fatallocorder','fatlinkdirty']);parser.add_argument('output',type=pathlib.Path);args=parser.parse_args()
 work=args.output.resolve();work.mkdir(parents=True,exist_ok=True)
 if any(work.iterdir()):raise SystemExit('Output must be empty: '+str(work))
 shutil.copytree(ROOT/'src',work/'src');(work/'build').mkdir()
 history=json.loads((ROOT/'build/fatcache-replay-v2.json').read_text());patches=[]
 for row in history['patches']:
  p=ROOT/row['patch'];assert sha(p)==row['sha256'];patches.append(p)
 for variant,name in [('databuffer','databuffer'),('bufferverify','bufferverify'),('bufferreset','bufferreset'),('bufferabort','bufferabort'),('bufferraw','bufferraw'),('directorycache','directorycache'),('buffercommit','buffercommit'),('commitclock','commitclock'),('commitstate','commitstate'),('commitread','commitread'),('commitclean','commitclean'),('sfthandoff','sfthandoff'),('truncatecache','truncatecache'),('truncateclose','truncateclose'),('truncatereset','truncatereset'),('floppyfatowner','floppyfatowner'),('floppyfatreset','floppyfatreset'),('floppyfatorder','floppyfatorder'),('partialextend','partialextend'),('resetdataorder','resetdataorder'),('alloczerocache','alloczerocache'),('writelocus','writelocus'),('bufferpool','bufferpool'),('poollookup','poollookup'),('poolmulti','poolmulti'),('poolrecency','poolrecency'),('rootcache','rootcache'),('fatreadcache','fatreadcache'),('fatqueue','fatqueue'),('fatallocorder','fatallocorder'),('fatlinkdirty','fatlinkdirty')]:
  if args.variant=='fatcache':break
  patches.append(ROOT/'research/probes'/f'{name}-candidate.patch')
  if args.variant==variant:break
 applied=[]
 for p in patches:
  level=1 if p.read_text().startswith('--- a/') else 0
  r=subprocess.run(['patch','--batch','--fuzz=0','-p'+str(level),'-i',str(p)],cwd=work,text=True,capture_output=True)
  applied.append({'patch':str(p.relative_to(ROOT)),'sha256':sha(p),'strip':level,'returncode':r.returncode,'output':r.stdout+r.stderr})
  if r.returncode:
   (work/'build/replay-failure.json').write_text(json.dumps(applied,indent=2)+'\n');raise SystemExit(r.stdout+r.stderr)
 subprocess.run(['as','--32','-o','build/kernel.o','src/kernel.s'],cwd=work,check=True)
 subprocess.run(['ld','-T','src/kernel.ld','-o','build/kernel.bin','build/kernel.o'],cwd=work,check=True)
 expected={'fatcache':'6627af8a23e6dbbaaa1a42afe74760278adb0a52f657e8ab5c18ee91a0386a92','databuffer':'a841b1ad13367cbee7f584016e94b2dfa6867e01ead590b53900a0c71991828e','bufferverify':'9b193509d5284951434e2de27b6c074ad35996bda92da218c3709abe8b236ab3'}
 kernel=sha(work/'build/kernel.bin')
 if args.variant in expected:assert kernel==expected[args.variant],(kernel,expected[args.variant])
 for name in ['tests','tools','images']:(work/name).symlink_to(ROOT/name,target_is_directory=True)
 # Build inputs are read-only links; reports and kernel/image outputs are owned here.
 for p in (ROOT/'build').iterdir():
  q=work/'build'/p.name
  if p.is_file() and p.suffix not in ['.json','.log','.txt'] and p.name not in ['kernel.bin','kernel.o','gpldos.img'] and not q.exists():q.symlink_to(p)
 subprocess.run([str(ROOT/'build/mkimage'),'@'+str(ROOT/'tools/image.lst')],cwd=work/'build',check=True)
 manifest={'variant':args.variant,'kernel_sha256':kernel,'kernel_bytes':(work/'build/kernel.bin').stat().st_size,'patches':applied,'source_hashes':{str(p.relative_to(work)):sha(p) for p in sorted((work/'src').rglob('*')) if p.is_file()},'image_sha256':sha(work/'build/gpldos.img'),'scope':'Isolated research candidate; does not modify main source/setup or prove compatibility. Do not run make with linked build inputs.'}
 (work/'build/replay.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps({k:manifest[k] for k in ['variant','kernel_sha256','kernel_bytes']}))
if __name__=='__main__':main()
