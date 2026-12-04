# SPDX-License-Identifier: GPL-3.0-only
"""Retain the failed transfer AL across reset/media retry initialization."""
import pathlib,shutil,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
def main():
 source=ROOT/'build/candidates/format-current-geometry';target=ROOT/'build/candidates/format-media-arguments-v2';assert not target.exists();target.mkdir()
 for n in ['src','tools','tests']:shutil.copytree(source/n,target/n)
 for n in ['Makefile','COPYING']:shutil.copy2(source/n,target/n)
 (target/'images').symlink_to(ROOT/'images',target_is_directory=True);(target/'build').mkdir()
 p=target/'src/deviceparams.inc';s=p.read_text();s=s.replace('format_failed:\n','format_failed:\n    mov word ptr [format_failed_ax],ax\n',1);s=s.replace('    mov byte ptr [format_ready],0\n','    mov byte ptr [format_ready],0\n    mov byte ptr [format_force],1\n',1)
 start=s.index('format_initialize:\n');end=s.index('format_query_store:',start);part=s[start:end];part=part.replace('    xor ax,ax\n','    xor ax,ax\n    cmp byte ptr [format_force],0\n    je format_initialize_al\n    mov al,byte ptr [format_failed_ax]\nformat_initialize_al:\n    mov byte ptr [format_force],0\n',1)
 part=part.replace('    cmp byte ptr [format_ready],al','    cmp byte ptr [format_ready],0');part=part.replace('    push si\n    mov ah,8\n','    push si\n    push ax\n    mov ah,8\n',1).replace('    int 0x13\n    pop si\n','    int 0x13\n    pop ax\n    pop si\n',1)
 part=part.replace('    push es\n    mov ax,offset DEVICE_STATE_SEGMENT','    push es\n    push ax\n    mov ax,offset DEVICE_STATE_SEGMENT',1);part=part.replace('format_geometry_physical:\n    pop es\n    xor al,al','format_geometry_physical:\n    pop ax\n    pop es',1);s=s[:start]+part+s[end:];p.write_text(s+'\nformat_force: .byte 0\nformat_failed_ax: .word 0\n')
 with (target/'build/build.log').open('w') as log:r=subprocess.run(['make','all'],cwd=target,stdout=log,stderr=subprocess.STDOUT)
 report={'exit_code':r.returncode,'scope':'Original retained currentSPT and retry AL/caller-CX setup arguments. Other media classes, geometry and invalidation/restoration state incomplete. Not promoted.'}
 if r.returncode==0:
  b=(target/'build/kernel.bin').read_bytes();report.update(kernel_bytes=len(b),headroom_bytes=57344-len(b),kernel_sha256=hashlib.sha256(b).hexdigest())
 (target/'build/manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
