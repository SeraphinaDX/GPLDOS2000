# SPDX-License-Identifier: GPL-3.0-only
"""Original0842 query prototype from measured BIOS result/cache behavior."""
import pathlib,shutil,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
CODE='''
format_query:
    push ds
    mov es,word ptr ss:[bp+16]
    mov di,word ptr ss:[bp+10]
    test byte ptr es:[di],1
    jz track_unsupported
    xor ax,ax
    cmp byte ptr [format_ready],al
    jne format_query_store
    dec bl
    mov dl,bl
    cmp dl,2
    jb format_query_drive
    mov dl,0x80
format_query_drive:
    push es
    push di
    push bp
    push dx
    mov ah,8
    int 0x13
    pop dx
    mov ah,0x18
    int 0x13
    jc format_query_failed
    # Successful BIOS18 supplies the parameter table for INT1E.
    xor ax,ax
    mov ds,ax
    mov word ptr [0x78],di
    mov word ptr [0x7a],es
    push cs
    pop ds
    inc byte ptr [format_ready]
    jmp format_query_restore
format_query_failed:
    mov al,1
    cmp ah,0x0c
    jne format_query_timeout
    inc ax
format_query_timeout:
    cmp ah,0x80
    jne format_query_restore
    mov al,3
format_query_restore:
    pop bp
    pop di
    pop es
format_query_store:
    mov byte ptr es:[di],al
    jmp device_default_done
format_ready: .byte 0
'''
def main():
 source=ROOT/'build/candidates/track-layout-init-v3';target=ROOT/'build/candidates/format-query';assert not target.exists();target.mkdir()
 for n in ['src','tools','tests']:shutil.copytree(source/n,target/n)
 for n in ['Makefile','COPYING']:shutil.copy2(source/n,target/n)
 (target/'images').symlink_to(ROOT/'images',target_is_directory=True);(target/'build').mkdir()
 p=target/'src/deviceparams.inc';s=p.read_text();start=s.index('device_generic:\n');end=s.index('    push ds\n',start);part=s[start:end];part=part.replace('    cmp word ptr ss:[bp+12],','    cmp ax,');part=part.replace('    jc error\n','    jc error\n    mov ax,word ptr ss:[bp+12]\n    cmp ax,0x0842\n    je format_query\n');s=s[:start]+part+s[end:];p.write_text(s+CODE)
 with (target/'build/build.log').open('w') as log:r=subprocess.run(['make','all'],cwd=target,stdout=log,stderr=subprocess.STDOUT)
 report={'exit_code':r.returncode,'scope':'Original0842 query result0/1/2/3, global success cache and BIOS INT1E table. Uses physical BIOS08 geometry; explicit setter geometry/media-type and restoration semantics remain open. Format mutation unimplemented. Not promoted.'}
 if r.returncode==0:
  b=(target/'build/kernel.bin').read_bytes();report.update(kernel_bytes=len(b),headroom_bytes=57344-len(b),kernel_sha256=hashlib.sha256(b).hexdigest())
 (target/'build/manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
