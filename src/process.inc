# SPDX-License-Identifier: GPL-3.0-only
# COM/MZ process lifecycle, up to four nested contexts using MCB allocation.
process_init:
    push es
    mov ax, INITIAL_ENV_SEGMENT
    mov es, ax
    xor di, di
    mov si, offset initial_env
    mov cx, initial_env_end-initial_env
    rep movsb
    mov ax, 0x0800
    mov es, ax
    xor di, di
    xor ax, ax
    mov cx, 128
    rep stosw
    mov word ptr es:[0], 0x20cd
    mov word ptr es:[0x2c], INITIAL_ENV_SEGMENT
    mov word ptr [current_psp], 0x0800
    call handles_init
    pop es
    ret

exec_program:
    mov word ptr [exec_segment], 0
    mov word ptr [exec_env_segment], 0
    test al, al
    jnz exec_bad_function
    cmp word ptr [process_depth], 5
    jae exec_no_memory
    # Native EXEC opens the image through the caller's file tables before
    # resolving it. A full JFT/SFT returns error4 even for a missing pathname.
    call file_reserve_handle
    jc error
    mov es, word ptr ss:[bp+16]
    mov si, word ptr ss:[bp+10]
    call fs_name_from_path
    jc error
    call fs_lookup
    jc error
    call exe_prepare
    jc error
    mov es, word ptr ss:[bp+18]
    mov bx, word ptr ss:[bp+8]
    mov ax, word ptr es:[bx]
    test ax, ax
    jnz exec_have_env
    push es
    mov es, word ptr [current_psp]
    mov ax, word ptr es:[0x2c]
    pop es
exec_have_env:
    mov word ptr [exec_env_source], ax
    mov ax, word ptr es:[bx+2]
    mov word ptr [exec_tail_source], ax
    mov ax, word ptr es:[bx+4]
    mov word ptr [exec_tail_source+2], ax
    mov si, bx
    add si, 6
    mov di, offset exec_fcbs
    mov cx, 8
exec_save_fcbs:
    mov al, byte ptr es:[si]
    mov byte ptr [di], al
    inc si
    inc di
    loop exec_save_fcbs
    # Validate strings before allocating; bound matches measured native scan.
    push es
    mov es,word ptr [exec_env_source]
    xor di,di
    mov cx,0x8000
    xor al,al
exec_env_measure:
    repne scasb
    jne exec_env_invalid
    dec cx
    js exec_env_invalid
    scasb
    jne exec_env_measure
    mov word ptr [exec_env_bytes],di
    pop es
    # Strings + trailer word + drive prefix + canonical path + NUL, rounded.
    mov bx,di
    add bx,21
    mov si,offset path_canonical
exec_env_path_measure:
    cmp byte ptr [si],0
    je exec_env_allocate
    inc bx
    inc si
    jmp exec_env_path_measure
exec_env_invalid:
    pop es
    mov ax,10
    jmp error
exec_env_allocate:
    shr bx,4
    mov dx, word ptr [current_psp]
    call mem_alloc
    jc error
    mov word ptr [exec_env_segment], ax
    call exe_allocate
    jc exec_cleanup
    mov word ptr [exec_segment], ax
    dec ax
    mov es, ax
    inc ax
    mov word ptr es:[1], ax
    push ax
    mov ax, word ptr [exec_env_segment]
    dec ax
    mov es, ax
    mov ax, word ptr [exec_segment]
    mov word ptr es:[1], ax
    pop ax
    mov es, ax
    call exe_load
    jc exec_cleanup
    mov es, word ptr [exec_segment]
    # Build PSP with saved termination/control-break/critical-error vectors.
    xor di, di
    xor ax, ax
    mov cx, 128
    rep stosw
    mov word ptr es:[0], 0x20cd
    mov ax, es
    add ax, word ptr [exe_allocation]
    mov word ptr es:[2], ax
    push ds
    xor ax, ax
    mov ds, ax
    mov si, 0x88
    mov di, 0x0a
    mov cx, 6
    rep movsw
    pop ds
    mov ax, word ptr [current_psp]
    mov word ptr es:[0x16], ax
    mov di, 0x18
    mov cx, 20
    mov al, 0xff
    rep stosb
    mov word ptr es:[0x32], 20
    mov word ptr es:[0x34], 0x18
    mov ax, es
    mov word ptr es:[0x36], ax
    mov word ptr es:[0x50], 0x21cd
    mov byte ptr es:[0x52], 0xcb
    mov di, 0x5d
    mov al, ' '
    mov cx, 11
    rep stosb
    mov di, 0x6d
    mov cx, 11
    rep stosb
    # Copy the two unopened FCB prefixes and reset their trailing words.
    mov si, offset exec_fcbs
    mov di, 0x5c
    call exec_copy_fcb
    mov si, offset exec_fcbs+4
    mov di, 0x6c
    call exec_copy_fcb
    # AL/AH report invalid default-FCB drive numbers at child entry.
    push ax
    push dx
    xor ax,ax
    mov dl,byte ptr es:[0x5c]
    cmp dl,byte ptr [fs_drive_count]
    jbe exec_first_fcb_valid
    mov al,0xff
exec_first_fcb_valid:
    mov dl,byte ptr es:[0x6c]
    cmp dl,byte ptr [fs_drive_count]
    jbe exec_second_fcb_valid
    mov ah,0xff
exec_second_fcb_valid:
    mov word ptr [exec_initial_ax],ax
    pop dx
    pop ax
    # Validate and copy the command tail from the parent's parameter block.
    push ds
    lds si, dword ptr [exec_tail_source]
    xor cx, cx
    mov cl, byte ptr [si]
    cmp cl, 126
    ja exec_tail_invalid
    inc cx
    mov di, 0x80
    rep movsb
    mov al, 13
    stosb
    pop ds
    # Each environment is an MCB block owned by the child PSP.
    mov ax, word ptr [exec_env_segment]
    mov word ptr es:[0x2c], ax
    mov es, ax
    xor di, di
    push ds
    mov ds, word ptr [exec_env_source]
    xor si, si
    mov cx,word ptr cs:[exec_env_bytes]
    rep movsb
    pop ds
    mov ax, 1
    stosw
    mov al, byte ptr [fs_path_drive]
    add al, 'A'
    stosb
    mov al, ':'
    stosb
    mov al, '\\'
    stosb
    # The environment trailer identifies the full executed pathname, including
    # subdirectories. Loaders use it to locate sibling runtime files.
    mov si, offset path_canonical
exec_env_path_copy:
    lodsb
    test al, al
    jz exec_env_path_done
    stosb
    jmp exec_env_path_copy
exec_env_path_done:
    xor al, al
    stosb
    mov es, word ptr [exec_segment]
    call handles_inherit
    mov word ptr [dta], 0x80
    mov ax, word ptr [exec_segment]
    mov word ptr [dta+2], ax
    # Save the suspended caller's interrupt frame and start child at PSP:0100.
    mov bx, word ptr [process_depth]
    shl bx, 1
    shl bx, 1
    shl bx, 1
    mov ax, ss
    mov word ptr [process_frames+bx], ax
    mov word ptr [process_frames+bx+2], bp
    mov ax, word ptr [current_psp]
    mov word ptr [process_frames+bx+4], ax
    mov word ptr ss:[bp+14], 0
    and word ptr ss:[bp+24], 0xfffe
    inc word ptr [process_depth]
    mov ax, word ptr [exec_segment]
    mov word ptr [current_psp], ax
    call sft_public_export
    dec byte ptr [system_indos]
    mov ds, ax
    mov es, ax
    mov dx, word ptr cs:[exe_stack+2]
    mov cx, word ptr cs:[exe_stack]
    cli
    mov ss, dx
    mov sp, cx
    mov ax,word ptr cs:[exec_initial_ax]
    xor bx, bx
    xor cx, cx
    xor dx, dx
    xor si, si
    xor di, di
    xor bp, bp
    sti
    ljmp cs:[exe_entry]
exec_tail_invalid:
    pop ds
    mov ax, 10
    jmp exec_cleanup
exec_bad_function:
    mov ax, 1
    jmp error
exec_no_memory:
    mov ax, 8
    jmp error
exec_bad_format:
    mov ax, 11
exec_cleanup:
    push ax
    mov ax, word ptr [exec_segment]
    call mem_find
    jc exec_cleanup_done
    mov word ptr es:[1], 0
    call mem_merge
exec_cleanup_done:
    mov ax, word ptr [exec_env_segment]
    call mem_find
    jc exec_cleanup_env_done
    mov word ptr es:[1], 0
    call mem_merge
exec_cleanup_env_done:
    pop ax
    jmp error

# PC DOS dereferences explicit far pointers, including0000:0000; copy only
# the unopened12-byte prefix and reset the block/record-size fields.
exec_copy_fcb:
    push ds
    lds si, dword ptr [si]
    mov cx,12
    rep movsb
    push ax
    xor ax,ax
    stosw
    stosw
    pop ax
    pop ds
exec_fcb_done:
    ret

terminate_zero:
    xor al, al
terminate:
    cmp word ptr [process_depth], 0
    je exec_bad_function
    xor ah, ah
terminate_status:
    mov byte ptr [console_con_input], 0
    mov byte ptr [console_con_echo], 0
    mov byte ptr [console_raw_direct], 0
    mov byte ptr [console_write_literal], 0
    mov word ptr [last_status], ax
    call process_restore_vectors
    call handles_close_all
    call fcb_release_owner
    mov ax, word ptr [current_psp]
    call mem_release_owner
    jmp process_return
terminate_break:
    cmp word ptr [process_depth], 0
    je exec_bad_function
    mov ax, 0x0100
    jmp terminate_status

stay_resident:
    cmp word ptr [process_depth], 0
    je exec_bad_function
    mov ax, word ptr [current_psp]
    call mem_find
    jc error
    mov bx, word ptr ss:[bp+10]
    cmp bx, 0x10
    jae resident_size
    mov bx, 0x10
resident_size:
    call mem_resize
    jc error
    mov ax, word ptr [current_psp]
    mov es, ax
    add ax, bx
    mov word ptr es:[2], ax
    mov al, byte ptr ss:[bp+14]
    mov ah, 3
    mov word ptr [last_status], ax
    # Other owned blocks and open handles remain owned by the resident PSP.
    call process_restore_vectors
    jmp process_return

process_restore_vectors:
    push ds
    mov ds, word ptr [current_psp]
    xor ax, ax
    mov es, ax
    mov si, 0x0a
    mov di, 0x88
    mov cx, 6
    rep movsw
    pop ds
    ret

process_return:
    dec word ptr [process_depth]
    mov bx, word ptr [process_depth]
    shl bx, 1
    shl bx, 1
    shl bx, 1
    mov ax, word ptr [process_frames+bx+4]
    mov word ptr [current_psp], ax
    mov dx, word ptr [process_frames+bx]
    mov bx, word ptr [process_frames+bx+2]
    cli
    mov ss, dx
    mov sp, bx
    mov bp, sp
    # Abandon any nested DOS frames with the exiting child.
    mov byte ptr [system_critical_error],0
    mov byte ptr [system_indos],1
    jmp restore

current_psp: .word 0x0800
process_depth: .word 0
last_status: .word 0
process_frames: .space 40
exec_segment: .word 0
exec_env_segment: .word 0
exec_env_source: .word 0
exec_env_bytes: .word 0
exec_tail_source: .long 0
exec_fcbs: .space 8
initial_env:
    .ascii "PATH=A:\\\0COMSPEC=A:\\COMMAND.COM\0\0"
    .word 1
    .asciz "COMMAND.COM"
initial_env_end:
.if initial_env_end-initial_env > 256
.error "Initial environment exceeds reserved low-memory region"
.endif

set_psp:
    mov ax, word ptr ss:[bp+8]
    mov word ptr [current_psp], ax
    jmp success

exec_initial_ax: .word 0
