# SPDX-License-Identifier: GPL-3.0-only
"""Reuse private verification scratch for boot-only EBR cycle detection."""
import pathlib,shutil,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
def main():
 source=ROOT/'build/candidates/format-query';target=ROOT/'build/candidates/ebr-scratch-v2';assert not target.exists();target.mkdir()
 for n in ['src','tools','tests']:shutil.copytree(source/n,target/n)
 for n in ['Makefile','COPYING']:shutil.copy2(source/n,target/n)
 (target/'images').symlink_to(ROOT/'images',target_is_directory=True);(target/'build').mkdir()
 p=target/'src/ebr.inc';s=p.read_text();assert s.count('    ret\n')==2;s=s.replace('fs_discover_extended:\n','fs_discover_extended:\n    push es\n',1);s=s.replace('    ret\nfs_extended_found:', '    jmp fs_extended_done\nfs_extended_found:',1)
 s=s.replace('    mov cx, word ptr [fs_extended_seen_count]\n', '''    # Boot discovery runs before verification/raw-query scratch consumers.
    # Re-establish ES each iteration rather than relying on BIOS preservation.
    push ax
    mov ax,offset FS_VERIFY_SEGMENT
    mov es,ax
    pop ax
    mov cx, word ptr [fs_extended_seen_count]
''',1)
 s=s.replace('cmp eax, dword ptr [di]','cmp eax, dword ptr es:[di]').replace('mov dword ptr [di], eax','mov dword ptr es:[di], eax');s=s.replace('    mov dword ptr es:[di], eax\n', '    mov dword ptr es:[di], eax\n    push cs\n    pop es\n');s=s.replace('fs_extended_done:\n    ret','fs_extended_done:\n    pop es\n    ret');s=s.replace('fs_extended_seen: .space 128*4','.equ fs_extended_seen,0');p.write_text(s)
 with (target/'build/build.log').open('w') as log:r=subprocess.run(['make','all'],cwd=target,stdout=log,stderr=subprocess.STDOUT)
 report={'exit_code':r.returncode,'scope':'Boot-only EBR visited-LBA list reuses private physical6000..61FF; all consumers remain original. ES preserved on every discovery exit. Count128 preserved; no stack-boundary change. Not promoted.'}
 if r.returncode==0:
  b=(target/'build/kernel.bin').read_bytes();report.update(kernel_bytes=len(b),headroom_bytes=57344-len(b),kernel_sha256=hashlib.sha256(b).hexdigest())
 (target/'build/manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
