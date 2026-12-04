# SPDX-License-Identifier: GPL-3.0-only
"""Initialize original layout descriptors, retaining tails after short setters."""
import pathlib,shutil,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
def main():
 source=ROOT/'build/candidates/track-layout';target=ROOT/'build/candidates/track-layout-init-v3';assert not target.exists();target.mkdir()
 for n in ['src','tools','tests']:shutil.copytree(source/n,target/n)
 for n in ['Makefile','COPYING']:shutil.copy2(source/n,target/n)
 (target/'images').symlink_to(ROOT/'images',target_is_directory=True);(target/'build').mkdir()
 p=target/'src/deviceparams.inc';s=p.read_text();needle='device_cache_fixed:\n    pushad\n    push es\n';assert s.count(needle)==1;s=s.replace(needle,needle+'''    mov ax,offset DEVICE_LAYOUT_SEGMENT
    mov es,ax
    xor di,di
    mov dx,1
    mov cx,36
 device_layout_initialize:
    mov ax,dx
    stosw
    mov ax,512
    stosw
    inc dx
    loop device_layout_initialize
    mov word ptr es:[252],36
''');s=s.replace('device_set_invalid:\n    pop ds\n    mov ax,12','device_set_invalid:\n    pop ds\n    mov ax,5');p.write_text(s)
 with (target/'build/build.log').open('w') as log:r=subprocess.run(['make','all'],cwd=target,stdout=log,stderr=subprocess.STDOUT)
 report={'exit_code':r.returncode,'scope':'Original initialization of36 shared512-byte descriptors; short/empty setters retain remaining slots. Other open layout/transfer limits unchanged. Not promoted.'}
 if r.returncode==0:
  b=(target/'build/kernel.bin').read_bytes();report.update(kernel_bytes=len(b),headroom_bytes=57344-len(b),kernel_sha256=hashlib.sha256(b).hexdigest())
 (target/'build/manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
