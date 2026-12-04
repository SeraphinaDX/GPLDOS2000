# SPDX-License-Identifier: GPL-3.0-only
"""Original experimental single-floppy-track BIOS format and verify."""
import pathlib,shutil,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
CODE='''
track_format:
    test byte ptr es:[di],2
    jnz track_error
    mov dl,bl
    dec dl
    cmp dl,2
    jae track_unsupported
    mov byte ptr [format_drive],dl
    push es
    push di
    push bp
    mov ah,8
    int 0x13
    pop bp
    pop di
    pop es
    jc track_error
    xor ax,ax
    mov al,dh
    inc ax
    cmp word ptr es:[di+1],ax
    jae track_error
    xor ax,ax
    mov al,ch
    shr cl,6
    mov ah,cl
    inc ax
    cmp word ptr es:[di+3],ax
    jae track_error
    mov ax,word ptr es:[di+3]
    mov ch,al
    mov cl,ah
    shl cl,6
    or cl,1
    mov word ptr [format_cx],cx
    mov ah,byte ptr es:[di+1]
    mov word ptr [format_ch],ax
    mov dh,ah
    mov dl,byte ptr [format_drive]
    mov word ptr [format_dx],dx
    mov ax,offset FS_VERIFY_SEGMENT
    mov es,ax
    push ds
    mov ax,offset DEVICE_LAYOUT_SEGMENT
    mov ds,ax
    mov cx,word ptr [252]
    test cx,cx
    jz format_table_error
    cmp cx,63
    ja format_table_error
    mov word ptr cs:[format_count],cx
    xor si,si
    xor di,di
    mov bx,word ptr cs:[format_ch]
format_table_next:
    mov ax,bx
    stosw
    mov al,byte ptr [si]
    mov ah,byte ptr [si+3]
    cmp ah,2
    jbe format_table_size
    mov ah,3
format_table_size:
    stosw
    add si,4
    loop format_table_next
    pop ds
    mov byte ptr [format_attempts],5
format_try:
    mov ax,offset FS_VERIFY_SEGMENT
    mov es,ax
    xor bx,bx
    mov cx,word ptr [format_cx]
    mov dx,word ptr [format_dx]
    mov al,byte ptr [format_count]
    mov ah,5
    # Native first format attempt carries CL low bits5; verify starts at1.
    and cl,0xc0
    or cl,byte ptr [format_attempts]
    push bp
    int 0x13
    pop bp
    jc format_failed
    mov cx,word ptr [format_cx]
    mov dx,word ptr [format_dx]
    mov al,byte ptr [format_count]
    mov ah,4
    push bp
    int 0x13
    pop bp
    jc format_failed
    jmp device_default_done
format_failed:
    mov dx,word ptr [format_dx]
    mov ax,1
    push bp
    int 0x13
    pop bp
    dec byte ptr [format_attempts]
    jnz format_try
    jmp track_error
format_table_error:
    pop ds
    jmp track_error
format_attempts: .byte 0
format_drive: .byte 0
format_cx: .word 0
format_dx: .word 0
format_ch: .word 0
format_count: .word 0
'''
def main():
 source=ROOT/'build/candidates/ebr-scratch-v2';target=ROOT/'build/candidates/track-format-v4';assert not target.exists();target.mkdir()
 for n in ['src','tools','tests']:shutil.copytree(source/n,target/n)
 for n in ['Makefile','COPYING']:shutil.copy2(source/n,target/n)
 (target/'images').symlink_to(ROOT/'images',target_is_directory=True);(target/'build').mkdir()
 p=target/'src/deviceparams.inc';s=p.read_text();needle='    test byte ptr es:[di],1\n    jz track_unsupported\n';assert s.count(needle)==1;s=s.replace(needle,'    test byte ptr es:[di],1\n    jz track_format\n');p.write_text(s+CODE)
 with (target/'build/build.log').open('w') as log:r=subprocess.run(['make','all'],cwd=target,stdout=log,stderr=subprocess.STDOUT)
 report={'exit_code':r.returncode,'scope':'Original single-track0842 BIOS05/04 prototype. Physical floppy geometry and stored layout; fixed/multitrack, five attempts with BIOS reset; media setup, special fault policy and cache invalidation incomplete. Not promoted.'}
 if r.returncode==0:
  b=(target/'build/kernel.bin').read_bytes();report.update(kernel_bytes=len(b),headroom_bytes=57344-len(b),kernel_sha256=hashlib.sha256(b).hexdigest())
 (target/'build/manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
