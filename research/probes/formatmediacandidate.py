# SPDX-License-Identifier: GPL-3.0-only
"""Original format media initialization, shared with the query result helper."""
import pathlib,shutil,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
PREP='''
# Preserve transfer registers while applying BIOS media setup.
format_prepare:
    pushad
    push es
    mov bl,byte ptr [format_drive]
    inc bl
    call format_initialize
    cmp al,2
    jae format_prepare_error
    test al,al
    jz format_prepare_done
    # Current native1.44MB class uses the legacy type1 fallback.
    push ds
    xor ax,ax
    mov ds,ax
    lds si,dword ptr [0x78]
    mov byte ptr [si+9],0x0f
    pop ds
    mov dl,byte ptr [format_drive]
    mov ax,0x1701
    push bp
    int 0x13
    pop bp
format_prepare_done:
    pop es
    popad
    clc
    ret
format_prepare_error:
    pop es
    popad
    stc
    ret
'''
def main():
 source=ROOT/'build/candidates/track-format-v4';target=ROOT/'build/candidates/format-media';assert not target.exists();target.mkdir()
 for n in ['src','tools','tests']:shutil.copytree(source/n,target/n)
 for n in ['Makefile','COPYING']:shutil.copy2(source/n,target/n)
 (target/'images').symlink_to(ROOT/'images',target_is_directory=True);(target/'build').mkdir()
 p=target/'src/deviceparams.inc';s=p.read_text();start=s.index('format_query:\n');end=s.index('format_ready: .byte 0',start);part=s[start:end];needle='    xor ax,ax\n    cmp byte ptr [format_ready],al';assert part.count(needle)==1;part=part.replace(needle,'    call format_initialize\n    jmp format_query_store\nformat_initialize:\n'+needle);part=part.replace('    jne format_query_store\n','    jne format_initialize_done\n');part=part.replace('    pop es\nformat_query_store:', '    pop es\nformat_initialize_done:\n    ret\nformat_query_store:');s=s[:start]+part+s[end:]
 s=s.replace('    mov byte ptr [format_attempts],5\n','    call format_prepare\n    jc track_error\n    mov byte ptr [format_attempts],5\n',1)
 needle='    dec byte ptr [format_attempts]\n';assert s.count(needle)==1;s=s.replace(needle,'    mov byte ptr [format_ready],0\n    call format_prepare\n    jc track_error\n'+needle);p.write_text(s+PREP)
 with (target/'build/build.log').open('w') as log:r=subprocess.run(['make','all'],cwd=target,stdout=log,stderr=subprocess.STDOUT)
 report={'exit_code':r.returncode,'scope':'Original shared BIOS18 setup/query and native1.44MB BIOS17 fallback, initially and after failure/reset. Other drive-class fallbacks, setter geometry, special errors/restoration/cache remain open. Not promoted.'}
 if r.returncode==0:
  b=(target/'build/kernel.bin').read_bytes();report.update(kernel_bytes=len(b),headroom_bytes=57344-len(b),kernel_sha256=hashlib.sha256(b).hexdigest())
 (target/'build/manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
