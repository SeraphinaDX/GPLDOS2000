# SPDX-License-Identifier: GPL-3.0-only
"""Replay reviewed device getter sources against current main build and tests."""
import pathlib,shutil,subprocess,hashlib,json
ROOT=pathlib.Path(__file__).resolve().parents[2]
def main():
 source=ROOT/'build/candidates/device-getter-defaults-v2';target=ROOT/'build/candidates/device-integration';assert not target.exists();target.mkdir()
 for name in ['src','tools','tests']:shutil.copytree(ROOT/name,target/name)
 (target/'research').symlink_to(ROOT/'research',target_is_directory=True)
 shutil.copy2(ROOT/'Makefile',target/'Makefile');shutil.copy2(ROOT/'COPYING',target/'COPYING');(target/'images').symlink_to(ROOT/'images',target_is_directory=True)
 names=['disk.inc','fs.inc','handles.inc','kernel.s','process.inc','deviceparams.inc']
 for name in names:shutil.copy2(source/'src'/name,target/'src'/name)
 p=target/'src/fs.inc';s=p.read_text();s=s.replace('# All writes are synchronous. Disk reset discards read caches; PC/AT floppy\n# change-line checks also invalidate stale media state automatically.','# Sector primitives are synchronous; file publication can use shared buffers.\n# PC/AT floppy change-line checks invalidate stale media state automatically.');p.write_text(s)
 (target/'build').mkdir()
 with (target/'build/build.log').open('w') as log:subprocess.run(['make','all'],cwd=target,stdout=log,stderr=subprocess.STDOUT,check=True)
 def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
 assert sha(target/'build/kernel.bin')==sha(source/'build/kernel.bin')
 report={'scope':'Fresh current main tests/tools/Makefile with reviewed candidate source changes. Not promoted.','kernel_sha256':sha(target/'build/kernel.bin'),'source_files':{n:sha(target/'src'/n) for n in names},'makefile_sha256':sha(target/'Makefile')}
 (target/'build/integration-manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['kernel_sha256'])
if __name__=='__main__':main()
