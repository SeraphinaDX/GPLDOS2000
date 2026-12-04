# SPDX-License-Identifier: GPL-3.0-only
# CONFIG.SYS resident flat character-driver initialization.
# SI points at filename and arguments in the private CONFIG line buffer.
driver_load:
    push ds
    push es
    mov word ptr [driver_segment],0
    mov di,offset driver_tail
    mov bx,offset driver_filename
    xor dx,dx
    mov cx,127
driver_copy_tail:
    lodsb
    test al,al
    jz driver_tail_done
    cmp al,'a'
    jb driver_upper_done
    cmp al,'z'
    ja driver_upper_done
    sub al,32
driver_upper_done:
    mov byte ptr [di],al
    inc di
    cmp al,' '
    je driver_filename_done
    cmp al,9
    jne driver_filename_byte
driver_filename_done:
    mov dl,1
driver_filename_byte:
    test dl,dl
    jnz driver_copy_next
    mov byte ptr [bx],al
    inc bx
driver_copy_next:
    loop driver_copy_tail
driver_tail_done:
    mov byte ptr [bx],0
    mov byte ptr [di],13
    mov byte ptr [di+1],0
    cmp bx,offset driver_filename
    je driver_load_done
    mov dx,offset driver_filename
    mov ax,0x3d00
    int 0x21
    jc driver_load_done
    mov word ptr [driver_handle],ax
    mov bx,ax
    xor cx,cx
    xor dx,dx
    mov ax,0x4202
    int 0x21
    jc driver_close_bad
    test dx,dx
    jnz driver_close_bad
    cmp ax,18
    jb driver_close_bad
    cmp ax,0xfff0
    ja driver_close_bad
    mov word ptr [driver_size],ax
    mov bx,word ptr [driver_handle]
    xor cx,cx
    xor dx,dx
    mov ax,0x4200
    int 0x21
    jc driver_close_bad
    mov bx,0xffff
    mov dx,8
    call mem_alloc
    test bx,bx
    jz driver_close_bad
    mov word ptr [driver_paragraphs],bx
    mov dx,8
    call mem_alloc
    jc driver_close_bad
    mov word ptr [driver_segment],ax
    movzx ecx,word ptr [driver_size]
    add ecx,15
    shr ecx,4
    cmp cx,word ptr [driver_paragraphs]
    ja driver_close_bad
    mov bx,word ptr [driver_handle]
    mov cx,word ptr [driver_size]
    push ds
    mov ds,ax
    xor dx,dx
    mov ah,0x3f
    int 0x21
    pop ds
    jc driver_close_bad
    cmp ax,word ptr [driver_size]
    jne driver_close_bad
    mov bx,word ptr [driver_handle]
    mov ah,0x3e
    int 0x21
    mov es,word ptr [driver_segment]
    cmp dword ptr es:[0],0xffffffff
    jne driver_release
    test word ptr es:[4],0x8000
    jz driver_release
    # Block drivers and multiple-header images require separate initialization.
    mov ax,word ptr es:[6]
    cmp ax,word ptr [driver_size]
    jae driver_release
    mov ax,word ptr es:[8]
    cmp ax,word ptr [driver_size]
    jae driver_release
    push cs
    pop es
    mov di,offset driver_init_request
    mov cx,12
    xor ax,ax
    rep stosw
    mov byte ptr [driver_init_request],24
    mov ax,word ptr [driver_segment]
    add ax,word ptr [driver_paragraphs]
    mov word ptr [driver_init_request+16],ax
    mov word ptr [driver_init_request+18],offset driver_tail
    mov ax,cs
    mov word ptr [driver_init_request+20],ax
    mov al,byte ptr [fs_drive_count]
    mov byte ptr [driver_init_request+22],al
    xor ax,ax
    mov dx,word ptr [driver_segment]
    mov bx,offset driver_init_request
    call driver_call
    test word ptr [driver_init_request+3],0x8000
    jnz driver_release
    test word ptr [driver_init_request+3],0x0100
    jz driver_release
    movzx eax,word ptr [driver_init_request+16]
    movzx edx,word ptr [driver_segment]
    sub eax,edx
    jc driver_release
    shl eax,4
    movzx edx,word ptr [driver_init_request+14]
    add eax,edx
    cmp eax,18
    jb driver_release
    movzx ecx,word ptr [driver_paragraphs]
    shl ecx,4
    cmp eax,ecx
    ja driver_release
    mov es,word ptr [driver_segment]
    movzx edx,word ptr es:[6]
    cmp edx,eax
    jae driver_release
    movzx edx,word ptr es:[8]
    cmp edx,eax
    jae driver_release
    add eax,15
    shr eax,4
    mov bx,ax
    mov ax,word ptr [driver_segment]
    dec ax
    mov es,ax
    call mem_resize
    jc driver_release
    mov es,word ptr [driver_segment]
    mov eax,dword ptr [sysvars+0x22]
    mov dword ptr es:[0],eax
    mov word ptr [sysvars+0x22],0
    mov ax,es
    mov word ptr [sysvars+0x24],ax
    jmp driver_load_done
driver_close_bad:
    mov bx,word ptr [driver_handle]
    mov ah,0x3e
    int 0x21
driver_release:
    mov ax,word ptr [driver_segment]
    test ax,ax
    jz driver_load_done
    dec ax
    mov es,ax
    mov word ptr es:[1],0
    call mem_merge
driver_load_done:
    pop es
    pop ds
    ret

# AX:DX = header offset:segment, BX = request offset in kernel CS.
# Keep targets on our stack so INIT can itself make DOS calls.
driver_call:
    pushad
    push ds
    push es
    sub sp,10
    mov bp,sp
    mov es,dx
    mov si,ax
    mov ax,word ptr es:[si+6]
    mov word ptr ss:[bp],ax
    mov word ptr ss:[bp+2],dx
    mov ax,word ptr es:[si+8]
    mov word ptr ss:[bp+4],ax
    mov word ptr ss:[bp+6],dx
    mov word ptr ss:[bp+8],bx
    push cs
    pop ds
    push cs
    pop es
    lcall ss:[bp]
    mov bp,sp
    push cs
    pop ds
    push cs
    pop es
    mov bx,word ptr ss:[bp+8]
    lcall ss:[bp+4]
    add sp,10
    pop es
    pop ds
    popad
    cld
    ret

driver_segment: .word 0
driver_paragraphs: .word 0
driver_size: .word 0
driver_handle: .word 0
driver_init_request: .space 24
driver_filename: .space 128
driver_tail: .space 130

# Find an installed character name (first eight DOS name bytes).
# Preserve caller registers; commit the pointer only on a match.
driver_find:
    pushad
    push es
    mov bx,word ptr [sysvars+0x22]
    mov es,word ptr [sysvars+0x24]
    mov cx,256
driver_find_next:
    cmp bx,0xffff
    je driver_find_missing
    test word ptr es:[bx+4],0x8000
    jz driver_find_advance
    mov eax,dword ptr [fs_name]
    cmp dword ptr es:[bx+10],eax
    jne driver_find_advance
    mov eax,dword ptr [fs_name+4]
    cmp dword ptr es:[bx+14],eax
    jne driver_find_advance
    mov word ptr [driver_open_offset],bx
    mov word ptr [driver_open_segment],es
    mov ax,word ptr es:[bx+4]
    mov word ptr [driver_open_attributes],ax
    mov byte ptr [file_open_kind],4
    pop es
    popad
    clc
    ret
driver_find_advance:
    les bx,dword ptr es:[bx]
    loop driver_find_next
driver_find_missing:
    pop es
    popad
    stc
    ret

# DI=SFT, AL=command, CX=count, DX=caller-buffer offset.
# Request and targets survive a driver clobbering general registers.
driver_transfer:
    push bx
    push cx
    push dx
    push si
    push es
    mov bl,al
    xor si,si
driver_transfer_request:
    mov byte ptr [driver_io_request+2],bl
    mov word ptr [driver_io_request+3],0
    mov word ptr [driver_io_request+14],dx
    mov ax,word ptr ss:[bp+16]
    mov word ptr [driver_io_request+16],ax
    mov word ptr [driver_io_request+18],cx
    call sft_public_export
    push bx
    push dx
    mov ax,word ptr [di+2]
    mov dx,word ptr [di+4]
    mov bx,offset driver_io_request
    call driver_call
    pop dx
    pop bx
    mov ax,word ptr [driver_io_request+3]
    test ax,0x8000
    jnz driver_transfer_critical
    test ax,0x0100
    jz driver_transfer_protocol_error
driver_transfer_count:
    mov ax,word ptr [driver_io_request+18]
    cmp ax,cx
    ja driver_transfer_protocol_error
    add ax,si
driver_transfer_success:
    clc
    jmp driver_transfer_return
driver_transfer_critical:
    mov ah,0xbe
    cmp bl,4
    je driver_transfer_dispatch
    inc ah
driver_transfer_dispatch:
    call driver_character_critical
    cmp al,1
    je driver_transfer_retry
    cmp al,2
    je driver_transfer_abort
    test al,al
    jnz driver_transfer_failed
    test byte ptr [di+30],0x20
    jnz driver_transfer_count
    mov ax,1
    jmp driver_transfer_success
driver_transfer_retry:
    test byte ptr [di+30],0x20
    jz driver_transfer_request
    mov ax,word ptr [driver_io_request+18]
    cmp ax,cx
    ja driver_transfer_protocol_error
    sub cx,ax
    add dx,ax
    cmp bl,4
    jne driver_transfer_request
    add si,ax
    jmp driver_transfer_request
driver_transfer_abort:
    cmp word ptr [process_depth],0
    je driver_transfer_protocol_error
    mov ax,0x0200
    jmp terminate_status
driver_transfer_failed:
    mov ax,83
    stc
    jmp driver_transfer_return
driver_transfer_protocol_error:
    mov ax,13
    stc
driver_transfer_return:
    pop es
    pop si
    pop dx
    pop cx
    pop bx
    ret
driver_transfer_error:
    xor ah,ah
    add ax,19
    stc
    ret
driver_transfer_bad:
    mov ax,13
    stc
    ret

driver_read:
    mov byte ptr [extended_locus],4
    call file_check_buffer
    jc error
    mov dx,word ptr ss:[bp+10]
    mov cx,word ptr ss:[bp+12]
    test byte ptr [di+30],0x20
    jnz driver_read_binary
    test byte ptr [di+30],0x40
    jz file_read_zero
    mov si,cx
    xor bx,bx
    mov cx,1
driver_read_cooked:
    mov al,4
    call driver_transfer
    jc error
    test ax,ax
    jz driver_cooked_done
    mov es,word ptr ss:[bp+16]
    push si
    mov si,dx
    mov al,byte ptr es:[si]
    pop si
    inc dx
    inc bx
    cmp al,0x1a
    je driver_read_eof
    cmp al,13
    je driver_cooked_done
    dec si
    jnz driver_read_cooked
    jmp driver_cooked_done
driver_read_eof:
    and byte ptr [di+30],0xbf
    mov byte ptr [di+29],1
driver_cooked_done:
    movzx edx,bx
    add dword ptr [di+8],edx
    mov word ptr ss:[bp+14],bx
    jmp success
driver_read_binary:
    mov al,4
    call driver_transfer
    jc error
    movzx edx,ax
    add dword ptr [di+8],edx
    mov word ptr ss:[bp+14],ax
    jmp success

driver_write:
    call file_check_buffer
    jc error
    mov dx,word ptr ss:[bp+10]
    mov cx,word ptr ss:[bp+12]
    jcxz driver_write_zero
    test byte ptr [di+30],0x20
    jnz driver_write_binary
    mov si,cx
    xor bx,bx
    mov cx,1
driver_write_cooked:
    mov es,word ptr ss:[bp+16]
    push si
    mov si,dx
    mov al,byte ptr es:[si]
    pop si
    cmp al,0x1a
    je driver_cooked_done
    mov al,8
    call driver_transfer
    jc error
    test ax,ax
    jz driver_cooked_done
    inc dx
    inc bx
    dec si
    jnz driver_write_cooked
    jmp driver_cooked_done
driver_write_binary:
    mov al,8
    call driver_transfer
    jc error
    movzx edx,ax
    add dword ptr [di+8],edx
    mov word ptr ss:[bp+14],ax
    jmp success
driver_write_zero:
    jmp file_read_zero

driver_open_offset: .word 0
driver_open_segment: .word 0
driver_open_attributes: .word 0
driver_io_request: .byte 20
    .space 19

# Command 13/14 notifications apply to each reference, including DUP/EXEC.
# Preserve AX on success so callers can retain their SFT index.
driver_notify:
    cmp byte ptr [di+13],4
    jne driver_notify_skip
    mov byte ptr [extended_locus],1
    test word ptr [di+6],0x0800
    jz driver_notify_skip
    push word ptr [di]
    mov word ptr [di],0xffff
    pushad
    mov byte ptr [driver_notify_request+2],al
driver_notify_retry:
    mov word ptr [driver_notify_request+3],0
    call sft_public_export
    mov ax,word ptr [di+2]
    mov dx,word ptr [di+4]
    mov bx,offset driver_notify_request
    call driver_call
    mov ax,word ptr [driver_notify_request+3]
    test ax,0x8000
    jnz driver_notify_error
    test ax,0x0100
    jz driver_notify_bad
driver_notify_accepted:
    popad
    pop word ptr [di]
driver_notify_skip:
    clc
    ret
driver_notify_error:
    mov ah,0xbe
    call driver_character_critical
    cmp al,1
    je driver_notify_retry
    cmp al,2
    jne driver_notify_accepted
    cmp word ptr [process_depth],0
    je driver_notify_bad
    popad
    pop word ptr [di]
    cmp byte ptr [di+31],1
    jne driver_notify_abort_ready
    mov word ptr [di],0
    mov byte ptr [di+31],0
driver_notify_abort_ready:
    mov ax,0x0200
    jmp terminate_status
driver_notify_bad:
    popad
    pop word ptr [di]
    mov ax,13
    stc
    ret
driver_notify_request: .byte 13
    .space 12

# IOCTL readiness: input is a nondestructive command-5 peek; output command 10.
driver_ioctl_status:
    mov byte ptr [extended_locus],1
driver_status_retry:
    push cs
    pop es
    push di
    mov di,offset driver_status_request
    xor ax,ax
    mov cx,7
    rep stosw
    pop di
    mov byte ptr [driver_status_request],14
    mov byte ptr [driver_status_request+2],5
    cmp byte ptr ss:[bp+14],7
    jne driver_status_call
    mov byte ptr [driver_status_request],13
    mov byte ptr [driver_status_request+2],10
driver_status_call:
    call sft_public_export
    mov ax,word ptr [di+2]
    mov dx,word ptr [di+4]
    mov bx,offset driver_status_request
    call driver_call
    mov ax,word ptr [driver_status_request+3]
    test ax,0x8000
    jnz driver_status_error
    test ax,0x0100
    jz driver_status_bad
driver_status_accepted:
    mov dx,ax
    mov ax,0x01ff
    cmp byte ptr ss:[bp+14],7
    je driver_status_busy
    mov ah,byte ptr [driver_status_request+13]
driver_status_busy:
    test dx,0x0200
    jz driver_status_done
    xor al,al
driver_status_done:
    mov word ptr ss:[bp+14],ax
    jmp success
driver_status_error:
    mov ah,0xbe
    cmp byte ptr [driver_status_request+2],10
    jne driver_status_critical
    inc ah
driver_status_critical:
    call driver_character_critical
    cmp al,1
    je driver_status_retry
    cmp al,2
    je driver_critical_abort
    mov ax,word ptr [driver_status_request+3]
    and ax,0xfdff
    test ax,0x0100
    jz driver_status_bad
    jmp driver_status_accepted

driver_status_bad:
    mov ax,13
    jmp error
driver_status_request: .space 14

# AH=critical flags (BE read, BF write), AL=driver error, DI=private SFT.
# INT24 receives BP:SI=device header, DI=error, DS=device segment, AL=1Fh.
# Return the handler's action in AL; restore all other caller registers.
driver_character_critical:
    call system_record_device_error
    push word ptr [system_critical_error]
    pushad
    push ds
    push es
    mov si,word ptr [di+2]
    mov bp,word ptr [di+4]
    movzx di,al
    cmp di,12
    jbe driver_critical_code_ready
    mov di,12
driver_critical_code_ready:
    push bp
    pop ds
    mov al,0x1f
    mov word ptr cs:[system_critical_error],1
    int 0x24
    mov bp,sp
    mov byte ptr ss:[bp+32],al
    pop es
    pop ds
    popad
    pop word ptr [system_critical_error]
    ret
driver_critical_abort:
    cmp word ptr [process_depth],0
    je driver_status_bad
    mov ax,0x0200
    jmp terminate_status
