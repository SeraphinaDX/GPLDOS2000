# SPDX-License-Identifier: GPL-3.0-only
"""Refresh original internal current geometry after a successful filesystem mount."""
import pathlib,shutil,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
def main():
 source=ROOT/'build/candidates/format-media-arguments-v2';target=ROOT/'build/candidates/filesystem-geometry';assert not target.exists();target.mkdir()
 for n in ['src','tools','tests']:shutil.copytree(source/n,target/n)
 for n in ['Makefile','COPYING']:shutil.copy2(source/n,target/n)
 (target/'images').symlink_to(ROOT/'images',target_is_directory=True);(target/'build').mkdir()
 p=target/'src/deviceparams.inc';s=p.read_text();needle='    mov cx,word ptr es:[24]\n    mov ax,offset DEVICE_STATE_SEGMENT\n';assert s.count(needle)==1;s=s.replace(needle,'''    mov cx,word ptr es:[24]
    jmp device_store_geometry
device_remember_filesystem:
    pushad
    push es
    movzx si,byte ptr [fs_drive]
    mov cx,word ptr [fs_sector+24]
device_store_geometry:
    mov ax,offset DEVICE_STATE_SEGMENT
''');p.write_text(s)
 p=target/'src/fs.inc';s=p.read_text();needle='fs_select_fat_loaded:\n';assert s.count(needle)==1;s=s.replace(needle,needle+'    call device_remember_filesystem\n');p.write_text(s)
 with (target/'build/build.log').open('w') as log:r=subprocess.run(['make','all'],cwd=target,stdout=log,stderr=subprocess.STDOUT)
 report={'exit_code':r.returncode,'scope':'Original currentSPT refresh after successful filesystem mount, sharing getter refresh store. State invalidation/media classes and other limits unchanged. Not promoted.'}
 if r.returncode==0:
  b=(target/'build/kernel.bin').read_bytes();report.update(kernel_bytes=len(b),headroom_bytes=57344-len(b),kernel_sha256=hashlib.sha256(b).hexdigest())
 (target/'build/manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
