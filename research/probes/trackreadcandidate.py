# SPDX-License-Identifier: GPL-3.0-only
"""Original experimental raw floppy IOCTL0861, independent of filesystem mount."""
import pathlib,shutil,subprocess,json,hashlib,argparse
ROOT=pathlib.Path(__file__).resolve().parents[2]
CODE='''
# Raw physical floppy reads. Fixed-disk addressing and fault policy remain open.
track_read:
    push ds
    dec bl
    cmp bl,2
    jb track_physical_ready
    mov bl,0x80
track_physical_ready:
    mov byte ptr [track_drive],bl
    mov dl,bl
    mov ah,8
    push bp
    int 0x13
    pop bp
    jc track_error
    mov es,word ptr ss:[bp+16]
    mov di,word ptr ss:[bp+10]
    xor ax,ax
    mov al,dh
    inc ax
    cmp word ptr es:[di+1],ax
    jae track_error
    mov al,cl
    and ax,63
    mov byte ptr [track_spt],al
    mov dx,word ptr es:[di+5]
    cmp dx,ax
    jae track_error
    mov bx,word ptr es:[di+7]
    test bx,bx
    jz track_error
    cmp byte ptr [track_drive],0x80
    jb track_count_ready
    mov bx,1
track_count_ready:
    mov word ptr [track_left],bx
    xor ax,ax
    mov al,ch
    shr cl,6
    mov ah,cl
    inc ax
    cmp word ptr es:[di+3],ax
    jae track_error
    mov ax,word ptr es:[di+3]
    mov ch,al
    ror ah,1
    ror ah,1
    mov cl,byte ptr es:[di+5]
    inc cl
    or cl,ah
    mov word ptr [track_chs],cx
    mov al,byte ptr es:[di+1]
    mov byte ptr [track_head],al
    mov eax,dword ptr es:[di+9]
    mov dword ptr [track_buffer],eax
track_read_next:
    mov ax,offset FS_VERIFY_SEGMENT
    mov es,ax
    xor bx,bx
    mov cx,word ptr [track_chs]
    mov al,cl
    and al,63
    jz track_error
    cmp al,byte ptr [track_spt]
    ja track_error
    mov dh,byte ptr [track_head]
    mov dl,byte ptr [track_drive]
    mov ax,0x0201
    push bp
    int 0x13
    pop bp
    jc track_error
    les di,dword ptr [track_buffer]
    push ds
    mov ax,offset FS_VERIFY_SEGMENT
    mov ds,ax
    xor si,si
    mov cx,512
    cld
    rep movsb
    pop ds
    mov word ptr [track_buffer],di
    inc byte ptr [track_chs]
    dec word ptr [track_left]
    jnz track_read_next
    jmp device_default_done
track_error:
    pop ds
    mov ax,5
    jmp error
track_unsupported:
    pop ds
    jmp file_invalid_function
track_spt: .byte 0
track_drive: .byte 0
track_head: .byte 0
track_chs: .word 0
track_left: .word 0
track_buffer: .long 0
'''
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--target',default='track-read-fixed-v2');args=parser.parse_args()
 source=ROOT/'build/candidates/device-bpb-segment';target=ROOT/'build/candidates'/args.target;assert not target.exists();target.mkdir()
 for n in ['src','tools','tests']:shutil.copytree(source/n,target/n)
 for n in ['Makefile','COPYING']:shutil.copy2(source/n,target/n)
 (target/'images').symlink_to(ROOT/'images',target_is_directory=True);(target/'build').mkdir()
 p=target/'src/deviceparams.inc';s=p.read_text();needle='    cmp word ptr ss:[bp+12],0x0860\n';assert s.count(needle)==1;s=s.replace(needle,'    cmp word ptr ss:[bp+12],0x0861\n    je track_read\n'+needle);p.write_text(s+CODE)
 with (target/'build/build.log').open('w') as log:r=subprocess.run(['make','all'],cwd=target,stdout=log,stderr=subprocess.STDOUT)
 report={'exit_code':r.returncode,'scope':'Original experimental physical0861 for BIOS floppies and native BIOS80 fixed disk. No filesystem mount. Media variants, buffer wrap, cache coherence and faults unverified. Count0 rejected5 rather than reproducing vendor overwrite. Not promoted.'}
 if r.returncode==0:
  b=(target/'build/kernel.bin').read_bytes();report.update(kernel_bytes=len(b),headroom_bytes=57344-len(b),kernel_sha256=hashlib.sha256(b).hexdigest())
 (target/'build/manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
