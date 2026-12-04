# SPDX-License-Identifier: GPL-3.0-only
# Original experimental generic IOCTL getter. No recovered vendor code.
device_generic:
    call file_ioctl_drive
    jc error
    mov ax,word ptr ss:[bp+12]
    cmp ax,0x0866
    je media_identifier_read
    cmp ax,0x0867
    je device_access_get
    cmp ax,0x0847
    je device_access_set
    cmp ax,0x0842
    je format_query
    cmp ax,0x0840
    je device_set
    cmp ax,0x0841
    je track_write
    cmp ax,0x0861
    je track_read
    cmp ax,0x0860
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
    call device_remember_geometry
    mov ax,FS_VERIFY_SEGMENT
    mov ds,ax
    jmp device_current_copy
device_fixed:
    mov ax,offset DISK_BPB_SEGMENT
    mov ds,ax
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
    cmp word ptr ss:[bp+12],0x0860
    jne device_state_return
    call device_state_overlay
device_state_return:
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
    mov ah,byte ptr [track_mode]
    mov al,1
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

# Original volume-access state; get/set touch memory, not the medium.
device_access_get:
    movzx bx,bl
    mov al,byte ptr [device_access_flags+bx-1]
    mov es,word ptr ss:[bp+16]
    mov di,word ptr ss:[bp+10]
    mov byte ptr es:[di+1],al
    jmp success
device_access_set:
    movzx bx,bl
    mov es,word ptr ss:[bp+16]
    mov di,word ptr ss:[bp+10]
    xor ax,ax
    cmp byte ptr es:[di+1],0
    setne al
    mov byte ptr [device_access_flags+bx-1],al
    jmp success
device_access_flags: .byte 1,1
    .fill FS_MAX_DRIVES-2,1,0

# ES:SI boot sector. 0=synthesized legacy geometry,1=stored BPB,
# 2=unsupported old .0 identifier. No vendor implementation code.
device_bpb_version:
    cmp word ptr es:[si+8],0x2e32
    jne device_version_other
    cmp byte ptr es:[si+10],'0'
    je device_version_current
device_version_other:
    cmp word ptr es:[si+8],0x2e30
    jne device_version_later
    mov al,byte ptr es:[si+7]
    sub al,'1'
    and al,0xfe
    jz device_version_current
    mov al,2
    ret
device_version_later:
    cmp word ptr es:[si+8],0x2e33
    jb device_version_legacy
    ja device_version_current
    cmp byte ptr es:[si+10],'1'
    jb device_version_legacy
device_version_current:
    mov al,1
    ret
device_version_legacy:
    xor al,al
    ret

# Startup-only fixed-volume BPB snapshot. Existing25-byte slots avoid new data.
device_bpb_ready: .byte 0
device_cache_fixed:
    pushad
    push es
    mov ax,offset DEVICE_LAYOUT_SEGMENT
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
    mov ax,offset DEVICE_STATE_SEGMENT
    mov es,ax
    xor ax,ax
    xor di,di
    mov cx,32*FS_MAX_DRIVES
    cld
    rep stosw
    mov word ptr es:[58],18
    mov word ptr es:[122],9
    mov ax,offset DISK_BPB_SEGMENT
    mov es,ax
    xor ax,ax
    xor di,di
    mov cx,(25*FS_MAX_DRIVES)/2
    cld
    rep stosw
    mov word ptr [device_access_flags],0x0101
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
    mov byte ptr [device_access_flags+bx],1
    cmp byte ptr [fs_volume_types+bx],0
    je device_cache_copy
    xor si,si
    call device_bpb_version
    cmp al,1
    je device_cache_copy
    cmp al,2
    jne device_cache_defaults
    mov byte ptr [device_access_flags+bx],0
    jmp device_cache_defaults
device_cache_copy:
    pop es
    imul di,bx,25
    add di,offset disk_bpbs
    push ds
    mov ax,offset FS_VERIFY_SEGMENT
    mov ds,ax
    mov ax,offset DISK_BPB_SEGMENT
    mov es,ax
    mov si,11
    mov cx,25
    cld
    rep movsb
    pop ds
    push bx
    shl bx,2
    mov eax,dword ptr [fs_volume_hidden+bx]
    pop bx
    mov dword ptr es:[di-8],eax
    jmp device_cache_advance
device_cache_defaults:
    pop es
    call device_synthesize
device_cache_advance:
    inc bx
    jmp device_cache_next
device_cache_done:
    mov byte ptr [device_bpb_ready],1
    pop es
    popad
    ret

# Original BPB synthesis from partition size and BIOS geometry.
device_synthesize:
    pushad
    push es
    mov ax,offset DISK_BPB_SEGMENT
    mov es,ax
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
    mov edx,dword ptr [fs_volume_hidden+bx]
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

# Original BIOS track transfers; logical fixed units add their EBR cylinder origin.
track_write:
    mov byte ptr [track_mode],3
    jmp track_start
track_read:
    mov byte ptr [track_mode],2
track_start:
    push ds
    dec bl
    mov byte ptr [track_unit],bl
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
    mov word ptr [track_heads],ax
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
    push es
    mov ax,offset DEVICE_STATE_SEGMENT
    mov es,ax
    movzx si,byte ptr [track_unit]
    shl si,6
    test byte ptr es:[si],8
    pop es
    jnz track_count_ready
    mov bx,1
track_count_ready:
    mov word ptr [track_left],bx
    xor ax,ax
    mov al,ch
    shr cl,6
    mov ah,cl
    inc ax
    mov dx,word ptr es:[di+3]
    cmp byte ptr [track_drive],0x80
    jae track_fixed_cylinder
    cmp dx,ax
    jae track_error
    jmp track_cylinder_ready
track_fixed_cylinder:
    # Fixed transfers use BIOS I/O for cylinder errors; AH08 can reserve a
    # terminal physical cylinder that remains addressable through this API.
    # A logical track origin is the EBR, not the data boot sector. Primary
    # volumes have equal base/hidden values and therefore a zero origin.
    pushad
    movzx si,byte ptr [track_unit]
    shl si,2
    mov eax,dword ptr [fs_volume_bases+si]
    sub eax,dword ptr [fs_volume_hidden+si]
    movzx ecx,byte ptr [track_spt]
    movzx edx,word ptr [track_heads]
    imul ecx,edx
    xor edx,edx
    div ecx
    movzx edx,word ptr es:[di+3]
    add eax,edx
    mov word ptr [track_cylinder],ax
    popad
    mov dx,word ptr [track_cylinder]
track_cylinder_ready:
    mov ax,dx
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
    cmp byte ptr [track_mode],3
    jne track_stage_ready
    push ds
    lds si,dword ptr [track_buffer]
    xor di,di
    mov cx,512
    cld
    rep movsb
    pop ds
track_stage_ready:
    xor bx,bx
    mov cx,word ptr [track_chs]
    mov al,cl
    and al,63
    jz track_error
    cmp al,byte ptr [track_spt]
    ja track_error
    call track_layout_map
    mov dh,byte ptr [track_head]
    mov dl,byte ptr [track_drive]
    mov ah,byte ptr [track_mode]
    mov al,1
    push bp
    int 0x13
    pop bp
    jc track_error
    cmp byte ptr [track_mode],3
    je track_write_advance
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
    jmp track_step
track_write_advance:
    add word ptr [track_buffer],512
track_step:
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
track_heads: .word 0
track_cylinder: .word 0
track_spt: .byte 0
track_drive: .byte 0
track_head: .byte 0
track_chs: .word 0
track_left: .word 0
track_buffer: .long 0

track_mode: .byte 2

.equ DEVICE_STATE_SEGMENT,0x0660
.equ DEVICE_LAYOUT_SEGMENT,0x06d0
# Each64-byte slot: valid bits, six-byte header, pad, default25,current25.
device_set:
    push ds
    dec bl
    movzx bx,bl
    shl bx,6
    mov ax,offset DEVICE_STATE_SEGMENT
    mov es,ax
    mov ds,word ptr ss:[bp+16]
    mov si,word ptr ss:[bp+10]
    test byte ptr [si],2
    jnz device_set_layout
    or byte ptr es:[bx],4
    mov di,bx
    inc di
    push si
    inc si
    mov cx,6
    cld
    rep movsb
    pop si
    mov di,bx
    add di,8
    mov al,1
    test byte ptr [si],1
    jz device_set_bpb
    add di,25
    mov al,2
device_set_bpb:
    or byte ptr es:[bx],al
    add si,7
    mov cx,25
    rep movsb
    mov si,word ptr ss:[bp+10]
device_set_layout:
    and byte ptr es:[bx],0xf7
    test byte ptr [si],4
    jz device_set_count
    or byte ptr es:[bx],8
device_set_count:
    mov cx,word ptr [si+38]
    cmp cx,63
    ja device_set_invalid
    or byte ptr es:[bx],16
    mov ax,offset DEVICE_LAYOUT_SEGMENT
    mov es,ax
    mov word ptr es:[252],cx
    xor di,di
    add si,40
    shl cx,2
    rep movsb
    jmp device_default_done
device_set_invalid:
    pop ds
    mov ax,5
    jmp error

# Overlay only fields explicitly replaced by0840; caller byte0 is preserved.
device_state_overlay:
    call file_ioctl_drive
    dec bl
    movzx bx,bl
    shl bx,6
    push ds
    mov ax,offset DEVICE_STATE_SEGMENT
    mov ds,ax
    mov es,word ptr ss:[bp+16]
    mov di,word ptr ss:[bp+10]
    test byte ptr [bx],4
    jz device_state_done
    mov si,bx
    inc si
    inc di
    mov cx,6
    cld
    rep movsb
    mov al,1
    mov si,bx
    add si,8
    test byte ptr es:[di-7],1
    jz device_state_bpb
    mov al,2
    add si,25
device_state_bpb:
    test byte ptr [bx],al
    jz device_state_done
    mov cx,25
    rep movsb
device_state_done:
    pop ds
    ret

track_layout_map:
    push es
    mov ax,offset DEVICE_STATE_SEGMENT
    mov es,ax
    movzx bx,byte ptr [track_unit]
    shl bx,6
    test byte ptr es:[bx],16
    jz track_layout_done
    mov ax,offset DEVICE_LAYOUT_SEGMENT
    mov es,ax
    movzx bx,cl
    and bx,63
    dec bx
    shl bx,2
    mov al,byte ptr es:[bx]
    and cl,0xc0
    or cl,al
track_layout_done:
    pop es
    xor bx,bx
    ret
track_unit: .byte 0

format_query:
    push ds
    mov es,word ptr ss:[bp+16]
    mov di,word ptr ss:[bp+10]
    test byte ptr es:[di],1
    jz track_format
    call format_initialize
    jmp format_query_store
format_initialize:
    push cx
    xor ax,ax
    cmp byte ptr [format_force],0
    je format_initialize_al
    mov al,byte ptr [format_failed_ax]
format_initialize_al:
    mov byte ptr [format_force],0
    cmp byte ptr [format_ready],0
    jne format_initialize_done
    dec bl
    movzx si,bl
    shl si,6
    mov dl,bl
    cmp dl,2
    jb format_query_drive
    mov dl,0x80
format_query_drive:
    push es
    push di
    push bp
    push dx
    push si
    push ax
    mov ah,8
    int 0x13
    pop ax
    pop si
    pop dx
    push es
    push ax
    mov ax,offset DEVICE_STATE_SEGMENT
    mov es,ax
    mov ax,word ptr es:[si+58]
    test byte ptr es:[si],2
    jz format_geometry_ready
    mov ax,word ptr es:[si+46]
format_geometry_ready:
    test ax,ax
    jz format_geometry_physical
    and cl,0xc0
    or cl,al
format_geometry_physical:
    pop ax
    pop es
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
format_initialize_done:
    pop cx
    ret
format_query_store:
    mov byte ptr es:[di],al
    jmp device_default_done
format_ready: .byte 0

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
    movzx cx,byte ptr [format_dx+1]
    call format_prepare
    jc track_error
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
    mov word ptr [format_failed_ax],ax
    mov dx,word ptr [format_dx]
    mov ax,1
    push bp
    int 0x13
    pop bp
    mov byte ptr [format_ready],0
    mov byte ptr [format_force],1
    movzx cx,byte ptr [format_attempts]
    call format_prepare
    jc track_error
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

# SI is the logical floppy index after a successful current-media boot read.
device_remember_geometry:
    pushad
    push es
    mov ax,offset FS_VERIFY_SEGMENT
    mov es,ax
    mov cx,word ptr es:[24]
    jmp device_store_geometry
device_remember_filesystem:
    pushad
    push es
    movzx si,byte ptr [fs_drive]
    mov cx,word ptr [fs_sector+24]
device_store_geometry:
    mov ax,offset DEVICE_STATE_SEGMENT
    mov es,ax
    imul di,si,64
    mov word ptr es:[di+58],cx
    pop es
    popad
    ret

format_force: .byte 0
format_failed_ax: .word 0
