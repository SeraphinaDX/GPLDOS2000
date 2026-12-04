# SPDX-License-Identifier: GPL-3.0-only
"""Build original physical track writes from the reviewed original read path."""
import pathlib,shutil,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
def main():
 source=ROOT/'build/candidates/track-read-fixed-v2';target=ROOT/'build/candidates/track-write';assert not target.exists();target.mkdir()
 for n in ['src','tools','tests']:shutil.copytree(source/n,target/n)
 for n in ['Makefile','COPYING']:shutil.copy2(source/n,target/n)
 (target/'images').symlink_to(ROOT/'images',target_is_directory=True);(target/'build').mkdir()
 p=target/'src/deviceparams.inc';s=p.read_text();needle='    cmp word ptr ss:[bp+12],0x0861\n';assert s.count(needle)==1;s=s.replace(needle,'    cmp word ptr ss:[bp+12],0x0841\n    je track_write\n'+needle)
 s=s.replace('track_read:\n    push ds','track_write:\n    mov byte ptr [track_mode],3\n    jmp track_start\ntrack_read:\n    mov byte ptr [track_mode],2\ntrack_start:\n    push ds')
 s=s.replace('    xor bx,bx\n    mov cx,word ptr [track_chs]','    cmp byte ptr [track_mode],3\n    jne track_stage_ready\n    push ds\n    lds si,dword ptr [track_buffer]\n    xor di,di\n    mov cx,512\n    cld\n    rep movsb\n    pop ds\ntrack_stage_ready:\n    xor bx,bx\n    mov cx,word ptr [track_chs]')
 s=s.replace('    mov ax,0x0201\n','    mov ah,byte ptr [track_mode]\n    mov al,1\n')
 s=s.replace('    les di,dword ptr [track_buffer]\n','    cmp byte ptr [track_mode],3\n    je track_write_advance\n    les di,dword ptr [track_buffer]\n')
 s=s.replace('    mov word ptr [track_buffer],di\n    inc byte ptr [track_chs]','    mov word ptr [track_buffer],di\n    jmp track_step\ntrack_write_advance:\n    add word ptr [track_buffer],512\ntrack_step:\n    inc byte ptr [track_chs]')
 s+='\ntrack_mode: .byte 2\n';p.write_text(s)
 with (target/'build/build.log').open('w') as log:r=subprocess.run(['make','all'],cwd=target,stdout=log,stderr=subprocess.STDOUT)
 report={'exit_code':r.returncode,'scope':'Original0841 raw physical write prototype; per-sector0600 staging, default fixed one-sector transfer. Error/retry, VERIFY flag, cache coherence, buffer wrap and setter behavior remain unverified. Not promoted.'}
 if r.returncode==0:
  b=(target/'build/kernel.bin').read_bytes();report.update(kernel_bytes=len(b),headroom_bytes=57344-len(b),kernel_sha256=hashlib.sha256(b).hexdigest())
 (target/'build/manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
