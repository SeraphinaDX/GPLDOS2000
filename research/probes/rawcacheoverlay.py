# SPDX-License-Identifier: GPL-3.0-only
"""Build an isolated physical-read/dirty-overlay experiment."""
import hashlib
import json
import pathlib
import shutil
import subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
DEST=ROOT/'build/candidates/primary-absolute-cache-overlay'
ROUTINE='''
# AX=LBA, ES:BX physical destination; preserve public transfer registers/flags.
absolute_read_physical:
    call fs_read_uncached
    jc absolute_read_physical_done
    call absolute_overlay
absolute_read_physical_done:
    ret
absolute_overlay:
    pushf
    pusha
    push ds
    push es
    mov di,bx
    mov ax,word ptr [absolute_lba]
    mov cx,word ptr [absolute_transfer_count]
absolute_overlay_next:
    push cx
    push di
    call buffer_pool_locate
    cmp bx,0xffff
    je absolute_overlay_legacy
    push es
    mov es,word ptr [buffer_pool_segment]
    test byte ptr es:[bx+1],2
    jz absolute_overlay_clean
    mov si,bx
    add si,16
    mov dx,es
    pop es
    push ds
    mov ds,dx
    mov cx,512
    rep movsb
    pop ds
    jmp absolute_overlay_advance
absolute_overlay_clean:
    pop es
    jmp absolute_overlay_advance
absolute_overlay_legacy:
    cmp word ptr [buffer_pool_segment],0
    jne absolute_overlay_advance
    cmp byte ptr [data_buffer_dirty],0
    je absolute_overlay_advance
    cmp ax,word ptr [data_buffer_lba]
    jne absolute_overlay_advance
    mov dl,byte ptr [fs_drive]
    cmp dl,byte ptr [data_buffer_drive]
    jne absolute_overlay_advance
    mov si,offset data_buffer_bytes
    mov cx,512
    rep movsb
absolute_overlay_advance:
    pop di
    pop cx
    add di,512
    jnc absolute_overlay_no_wrap
    cmp byte ptr [absolute_wrap_buffer],1
    je absolute_overlay_no_wrap
    mov dx,es
    add dx,0x1000
    mov es,dx
absolute_overlay_no_wrap:
    inc ax
    dec cx
    jnz absolute_overlay_next
    pop es
    pop ds
    popa
    popf
    ret
'''


def main():
    assert not DEST.exists(),'Preserve prior experiment'
    source=ROOT/'build/candidates/primary-absolute-cache-invalidate'
    shutil.copytree(source,DEST)
    p=DEST/'src/absolute.inc';text=p.read_text()
    assert text.count('    call fs_read\n')==2
    p.write_text(text.replace('    call fs_read\n','    call absolute_read_physical\n')+ROUTINE)
    subprocess.run(['as','--32','-o','build/kernel.o','src/kernel.s'],cwd=DEST,check=True)
    subprocess.run(['ld','-T','src/kernel.ld','-o','build/kernel.bin','build/kernel.o'],cwd=DEST,check=True)
    subprocess.run([str(ROOT/'build/mkimage'),'@'+str(ROOT/'tools/image.lst')],cwd=DEST/'build',check=True)
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    files=[pathlib.Path(__file__).resolve(),p,DEST/'build/kernel.bin',DEST/'build/gpldos.img']
    (DEST/'build/overlay-manifest.json').write_text(json.dumps({'status':'Physical read then dirty data overlay experiment; metadata/error cases unfinished','kernel_bytes':(DEST/'build/kernel.bin').stat().st_size,'source_kernel_sha256':sha(source/'build/kernel.bin'),'sha256':{str(f.relative_to(ROOT)):sha(f) for f in files}},indent=2)+'\n')


if __name__=='__main__':main()
