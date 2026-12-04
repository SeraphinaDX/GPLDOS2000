# SPDX-License-Identifier: GPL-3.0-only
# Original experimental generic IOCTL getter. No recovered vendor code.
device_generic:
    call file_ioctl_drive
    jc error
    cmp word ptr ss:[bp+12],0x0860
    jne file_invalid_function
    push ds
    dec bl
    movzx si,bl
    mov es,word ptr ss:[bp+16]
    mov di,word ptr ss:[bp+10]
    cmp si,2
    jae device_fixed
    # Query physical drive class independently of the inserted BPB.
    push es
    push di
    push si
    mov dx,si
    mov ah,8
    int 0x13
    pop si
    pop di
    pop es
    mov al,7
    cmp bl,4
    je device_type_ready
    mov al,1
    cmp bl,2
    je device_type_ready
    mov al,9
    cmp bl,5
    jne device_unsupported
device_type_ready:
    mov byte ptr es:[di+1],al
    push di
    add di,2
    cld
    xor ax,ax
    stosw
    mov al,80
    stosw
    xor al,al
    stosb
    pop di
    test byte ptr es:[di],1
    jnz device_floppy_current
    mov si,offset device_default_bpb
    jmp device_copy_bpb
device_floppy_current:
    mov ax,si
    call device_read_boot
    jc device_get_error
    mov ax,FS_VERIFY_SEGMENT
    mov ds,ax
    jmp device_current_copy
device_fixed:
    imul si,si,25
    add si,offset disk_bpbs
    cmp word ptr [si],512
    jne device_get_error
    # Candidate geometry derives from the volume BPB, not physical disk size.
    mov ax,word ptr [si+13]
    mul word ptr [si+15]
    test dx,dx
    jnz device_get_error
    test ax,ax
    jz device_get_error
    movzx ecx,ax
    movzx eax,word ptr [si+8]
    test eax,eax
    jnz device_total_ready
    mov eax,dword ptr [si+21]
device_total_ready:
    add eax,ecx
    dec eax
    xor edx,edx
    div ecx
    push di
    inc di
    push ax
    cld
    mov al,5
    stosb
    mov ax,1
    stosw
    pop ax
    stosw
    xor al,al
    stosb
    pop di
    jmp device_copy_bpb
device_current_copy:
    mov si,offset fs_verify_buffer+11
device_copy_bpb:
    add di,7
    mov cx,25
    cld
    rep movsb
    # Change the template only for default queries, never current-media BPBs.
    cmp si,offset device_default_bpb+25
    jne device_default_done
    cmp byte ptr es:[di-31],1
    jne device_default_2880
    mov word ptr es:[di-17],2400
    mov byte ptr es:[di-15],0xf9
    mov word ptr es:[di-14],7
    mov word ptr es:[di-12],15
    jmp device_default_done
device_default_2880:
    cmp byte ptr es:[di-31],9
    jne device_default_done
    mov byte ptr es:[di-23],2
    mov word ptr es:[di-19],240
    mov word ptr es:[di-17],5760
    mov word ptr es:[di-12],36
device_default_done:
    pop ds
    # PC DOS's generic return reads a packet word spanning the device-header
    # high byte and buffer-offset low byte. Built-in header006B has high byte0.
    mov ah,byte ptr ss:[bp+10]
    xor al,al
    mov word ptr ss:[bp+14],ax
    jmp success
device_unsupported:
    pop ds
    jmp file_invalid_function
device_get_error:
    pop ds
    mov ax,5
    jmp error

# AX=logical drive index. Dedicated scratch avoids filesystem/cache mutation.
# Experimental read retry policy; BIOS traces/error variants remain gates.
device_read_boot:
    pushad
    push es
    mov dx,ax
    mov ax,offset FS_VERIFY_SEGMENT
    mov es,ax
    mov bp,5
    cmp dl,2
    jb device_read_floppy
    movzx bx,dl
    shl bx,2
    mov eax,dword ptr [fs_volume_bases+bx]
    mov dword ptr [fs_dap+8],eax
    xor eax,eax
    mov dword ptr [fs_dap+12],eax
    mov word ptr [fs_dap+4],offset fs_verify_buffer
    mov word ptr [fs_dap+6],FS_VERIFY_SEGMENT
device_read_fixed:
    mov word ptr [fs_dap+2],1
    mov si,offset fs_dap
    mov dl,0x80
    mov ah,0x42
    int 0x13
    jnc device_read_done
    dec bp
    jnz device_read_fixed
    stc
    jmp device_read_done
device_read_floppy:
    mov bx,offset fs_verify_buffer
    mov ax,0x0201
    mov cx,1
    xor dh,dh
    int 0x13
    jnc device_read_done
    xor ax,ax
    int 0x13
    dec bp
    jnz device_read_floppy
    stc
device_read_done:
    pop es
    popad
    ret
device_default_bpb:
    .word 512
    .byte 1
    .word 1
    .byte 2
    .word 224,2880
    .byte 0xf0
    .word 9,18,2
    .long 0,0

# Startup-only fixed-volume BPB snapshot. Existing25-byte slots avoid new data.
device_cache_fixed:
    pushad
    push es
    mov bx,2
device_cache_next:
    cmp bl,byte ptr [fs_drive_count]
    jae device_cache_done
    mov ax,bx
    call device_read_boot
    jc device_cache_advance
    push es
    mov ax,offset FS_VERIFY_SEGMENT
    mov es,ax
    cmp word ptr es:[11],512
    jne device_cache_defaults
    cmp byte ptr es:[0],0xe9
    je device_cache_valid
    cmp byte ptr es:[0],0xeb
    jne device_cache_defaults
    cmp byte ptr es:[2],0x90
    jne device_cache_defaults
device_cache_valid:
    mov al,byte ptr es:[21]
    and al,0xf0
    cmp al,0xf0
    jne device_cache_defaults
    mov al,byte ptr es:[13]
    test al,al
    jz device_cache_defaults
    mov ah,al
    dec ah
    test al,ah
    jnz device_cache_defaults
    pop es
    imul di,bx,25
    add di,offset disk_bpbs
    push ds
    mov ax,offset FS_VERIFY_SEGMENT
    mov ds,ax
    push cs
    pop es
    mov si,11
    mov cx,25
    cld
    rep movsb
    pop ds
    jmp device_cache_advance
device_cache_defaults:
    pop es
    call device_synthesize
device_cache_advance:
    inc bx
    jmp device_cache_next
device_cache_done:
    pop es
    popad
    ret

# Original BPB synthesis from partition size and BIOS geometry.
device_synthesize:
    pushad
    push es
    push cs
    pop es
    imul di,bx,25
    add di,offset disk_bpbs
    mov ax,512
    stosw
    mov ax,0x0100
    stosw
    mov ax,0x0200
    stosw
    mov ax,512
    stosw
    shl bx,2
    mov eax,dword ptr [fs_volume_sizes+bx]
    mov edx,dword ptr [fs_volume_bases+bx]
    mov dword ptr es:[di+9],edx
    mov dword ptr es:[di+13],0
    mov word ptr es:[di],ax
    add edx,eax
    cmp edx,65536
    jb device_default_small
    mov word ptr es:[di],0
    mov dword ptr es:[di+13],eax
device_default_small:
    mov byte ptr es:[di+2],0xf8
    mov ecx,8
    cmp eax,32680
    jbe device_default_fat12
    mov ecx,4
    mov edx,262144
device_default_cluster:
    cmp eax,edx
    jbe device_default_fat16
    shl ecx,1
    shl edx,1
    cmp ecx,128
    jb device_default_cluster
device_default_fat16:
    mov byte ptr es:[di-6],cl
    sub eax,33
    shl ecx,8
    add ecx,2
    add eax,ecx
    dec eax
    xor edx,edx
    div ecx
    jmp device_default_fat_ready
device_default_fat12:
    mov byte ptr es:[di-6],cl
    add eax,7
    shr eax,3
    inc eax
    and al,0xfe
    mov edx,eax
    shr eax,1
    add eax,edx
    add eax,511
    shr eax,9
device_default_fat_ready:
    mov word ptr es:[di+3],ax
    mov dl,0x80
    mov ah,8
    push di
    int 0x13
    pop di
    xor ax,ax
    mov al,cl
    and al,63
    mov word ptr es:[di+5],ax
    mov al,dh
    inc ax
    mov word ptr es:[di+7],ax
    pop es
    popad
    ret
