# SPDX-License-Identifier: GPL-3.0-only
# Expandable JFT and up to 255 configured reference-counted SFT entries.
# SFT stride 32: refs(0), cluster(2), size32(4), position32(8), mode(12), kind(13),
# drive(14), directory LBA(16)/offset(18), attributes(20), last cluster index(22)/number(24).
# Byte 26 marks a disk handle stale after a removable-media change.
# Bytes 27/28 track timestamp/FCB publication; 29 is CON EOF, 30 IOCTL flags
# (disk bit6 is set on open and cleared by the write path).
# Byte 31 marks a character open whose JFT entry is not yet committed.
# Kind: disk=0, CON=1, NUL=2, unsupported standard device=3.
handles_init:
    mov di, 0x18
    mov cx, 20
    mov al, 0xff
    rep stosb
    mov byte ptr es:[0x18], 1
    mov byte ptr es:[0x19], 1
    mov byte ptr es:[0x1a], 1
    mov byte ptr es:[0x1b], 0
    mov byte ptr es:[0x1c], 2
    mov word ptr [sft], 1
    mov byte ptr [sft+12], 2
    mov byte ptr [sft+13], 3
    mov word ptr [sft+32], 3
    mov byte ptr [sft+32+12], 2
    mov byte ptr [sft+32+13], 1
    mov byte ptr [sft+32+30], 0xd3
    mov word ptr [sft+64], 1
    mov byte ptr [sft+64+12], 1
    mov byte ptr [sft+64+13], 3
    mov word ptr es:[0x32], 20
    mov word ptr es:[0x34], 0x18
    mov ax, es
    mov word ptr es:[0x36], ax
    ret

# ES=child PSP, parent is current_psp. Commit only after EXEC cannot fail.
handles_inherit:
    push es
    mov dx, es
    call handle_table
    cmp cx, 20
    jbe handles_inherit_count
    mov cx, 20
handles_inherit_count:
    mov word ptr [inherit_count], cx
    xor bx, bx
handles_inherit_next:
    xor ax, ax
    mov al, byte ptr es:[bx+si]
    mov cl, 0xff
    cmp al, SFT_COUNT
    jae handles_inherit_store
    mov di, ax
    shl di, 5
    add di, offset sft
    cmp word ptr [di], 0
    je handles_inherit_store
    test byte ptr [di+12], 0x80
    jnz handles_inherit_store
    push ax
    mov al,13
    call driver_notify
    pop ax
    inc word ptr [di]
    mov cl, al
handles_inherit_store:
    push es
    mov es, dx
    mov byte ptr es:[bx+0x18], cl
    pop es
    inc bx
    cmp bx, word ptr [inherit_count]
    jb handles_inherit_next
    pop es
    ret

handles_close_all:
    call handle_table
    xor bx, bx
handles_close_next:
    xor ax, ax
    mov al, byte ptr es:[bx+si]
    mov byte ptr es:[bx+si], 0xff
    cmp ax, SFT_COUNT
    jae handles_close_skip
    mov di, ax
    shl di, 5
    add di, offset sft
    cmp word ptr [di], 0
    je handles_close_skip
    # Clock calls re-enter INT21 and import the public SFT. Publish preceding
    # decrements before each call so cleanup cannot resurrect references.
    call sft_public_export
    cmp byte ptr [di+13],4
    jne handles_close_regular
    dec word ptr [di]
    mov al,14
    call driver_notify
    jmp handles_close_skip
handles_close_regular:
    mov al,14
    call driver_notify
    call file_clock_close
    dec word ptr [di]
handles_close_skip:
    inc bx
    cmp bx, cx
    jb handles_close_next
    ret

# Return ES:SI=current JFT, CX=entry count; preserve AX, BX, DX, DI.
handle_table:
    cmp byte ptr cs:[fcb_bridge_active], 0
    jne fcb_handle_table
    push ax
    mov es, word ptr [current_psp]
    mov cx, word ptr es:[0x32]
    mov si, word ptr es:[0x34]
    mov ax, word ptr es:[0x36]
    mov es, ax
    pop ax
    ret

# BX=process handle; AX=SFT index, DI=SFT address, ES:SI=JFT.
handle_get:
    call handle_table
    cmp bx, cx
    jae handle_bad
    xor ax, ax
    mov al, byte ptr es:[bx+si]
    cmp ax, SFT_COUNT
    jae handle_bad
    mov di, ax
    shl di, 5
    add di, offset sft
    cmp word ptr [di], 0
    je handle_bad
    clc
    ret
handle_bad:
    mov ax, 6
    stc
    ret

handle_free_jft:
    call handle_table
    xor bx, bx
handle_find_jft:
    cmp byte ptr es:[bx+si], 0xff
    je handle_jft_found
    inc bx
    cmp bx, cx
    jb handle_find_jft
    mov ax, 4
    stc
    ret
handle_jft_found:
    clc
    ret

file_open:
    mov al, byte ptr ss:[bp+14]
    mov byte ptr [file_open_mode], al
    mov ah, al
    and ah, 7
    cmp ah, 2
    ja file_bad_mode
    test al, 8
    jnz file_bad_mode
    and al, 0x70
    cmp al, 0x40
    ja file_bad_mode
    mov es, word ptr ss:[bp+16]
    mov si, word ptr ss:[bp+10]
    call fs_name_from_path
    jc error
    cmp byte ptr [fs_is_root],0
    jne file_access_denied
    # Canonicalization removes a terminal separator. AH3D still distinguishes
    # that spelling from opening an ordinary directory name.
    push es
    mov es,word ptr ss:[bp+16]
    mov si,word ptr ss:[bp+10]
    xor ah,ah
file_open_path_tail:
    mov al,byte ptr es:[si]
    inc si
    test al,al
    jz file_open_path_tail_done
    mov ah,al
    jmp file_open_path_tail
file_open_path_tail_done:
    pop es
    cmp ah,'\\'
    jne file_open_name_ready
    mov ax,3
    jmp error
file_open_name_ready:
    mov byte ptr [file_open_kind], 0
    cmp dword ptr [fs_name], 0x204e4f43
    je file_open_con
    cmp dword ptr [fs_name], 0x204c554e
    je file_open_nul
    call driver_find
    jnc file_open_slot
    call fs_lookup_attributes
    jc error
    test byte ptr [fs_attributes],0x10
    jnz file_access_denied
    mov al, byte ptr [file_open_mode]
    and al, 7
    jz file_open_slot
    test byte ptr [fs_attributes], 1
    jnz file_access_denied
    jmp file_open_slot
file_open_con:
    mov byte ptr [file_open_kind], 1
    jmp file_open_slot
file_open_nul:
    mov byte ptr [file_open_kind], 2
    jmp file_open_slot
file_reserve_handle:
    call handle_free_jft
    jc file_reserve_return
    xor ax, ax
    mov di, offset sft
file_find_sft:
    cmp word ptr [di], 0
    je file_reserve_ok
    add di, 32
    inc ax
    cmp ax, word ptr [sft_limit]
    jb file_find_sft
    mov ax, 4
    stc
file_reserve_return:
    ret
file_reserve_ok:
    clc
    ret
file_open_slot:
    call file_reserve_handle
    jc error
file_found_sft:
    mov byte ptr es:[bx+si], al
    mov word ptr [di], 1
    mov dword ptr [di+22], 0
    mov byte ptr [di+26], 0
    mov byte ptr [di+27], 0
    mov byte ptr [di+28], 0
    mov byte ptr [di+29], 0
    mov byte ptr [di+31],0
    mov byte ptr [di+30], 0xd3
    cmp byte ptr ss:[bp+15], 0x3c
    je file_created_timestamp
    cmp byte ptr ss:[bp+15], 0x5b
    jne file_timestamp_ready
file_created_timestamp:
    mov byte ptr [di+27], 1
file_timestamp_ready:
    mov ax, word ptr [fs_cluster]
    mov word ptr [di+2], ax
    mov eax, dword ptr [fs_size]
    cmp byte ptr [file_open_kind], 0
    je file_open_size
    xor eax, eax
    mov word ptr [di+2], 0
file_open_size:
    mov dword ptr [di+4], eax
    mov dword ptr [di+8], 0
    mov al, byte ptr [file_open_mode]
    mov byte ptr [di+12], al
    mov al, byte ptr [file_open_kind]
    mov byte ptr [di+13], al
    test al,al
    jnz file_open_character_flags
    mov byte ptr [di+30],0x40
file_open_character_flags:
    cmp al, 2
    jne file_open_device_flags_ready
    mov byte ptr [di+30], 0xc4
file_open_device_flags_ready:
    cmp byte ptr [di+13],4
    jne file_open_pointer_ready
    mov ax,word ptr [driver_open_offset]
    mov word ptr [di+2],ax
    mov ax,word ptr [driver_open_segment]
    mov word ptr [di+4],ax
    mov ax,word ptr [driver_open_attributes]
    mov word ptr [di+6],ax
    or al,0xc0
    mov byte ptr [di+30],al
file_open_pointer_ready:
    mov al, byte ptr [fs_path_drive]
    mov byte ptr [di+14], al
    mov ax, word ptr [fs_entry_lba]
    mov word ptr [di+16], ax
    mov ax, word ptr [fs_entry_offset]
    mov word ptr [di+18], ax
    mov al, byte ptr [fs_attributes]
    mov byte ptr [di+20], al
    call sft_public_open
    cmp byte ptr [di+13],4
    jne file_open_notify
    mov byte ptr es:[bx+si],0xff
    mov byte ptr [di+31],1
file_open_notify:
    mov al,13
    call driver_notify
    jnc file_open_notified
    mov byte ptr es:[bx+si],0xff
    mov word ptr [di],0
    mov byte ptr [di+31],0
    jmp error
file_open_notified:
    cmp byte ptr [di+13],4
    jne file_open_committed
    mov ax,di
    sub ax,offset sft
    shr ax,5
    mov byte ptr es:[bx+si],al
    mov byte ptr [di+31],0
file_open_committed:
    mov word ptr ss:[bp+14], bx
    jmp success
file_bad_mode:
    mov ax, 12
    jmp error
file_access_denied:
    mov ax, 5
    jmp error

file_close:
    mov bx, word ptr ss:[bp+8]
    call handle_get
    jc error
    mov al,byte ptr [di]
    mov byte ptr ss:[bp+14],al
    cmp byte ptr [di+13],4
    jne file_close_regular
    mov byte ptr es:[bx+si],0xff
    dec word ptr [di]
    mov al,14
    call driver_notify
    jmp success
file_close_regular:
    mov al,14
    call driver_notify
    call file_clock_close
    jnc file_close_metadata_done
    cmp ax,83
    jne error
    mov byte ptr es:[bx+si],0xff
    dec word ptr [di]
    jmp error
file_close_metadata_done:
    mov byte ptr es:[bx+si],0xff
    dec word ptr [di]
    jmp success

# Validate that a DS:DX/CX buffer does not wrap beyond its 64K segment.
file_check_buffer:
    mov ax, word ptr ss:[bp+10]
    add ax, word ptr ss:[bp+12]
    jnc file_buffer_ok
    test ax, ax
    jnz file_buffer_bad
file_buffer_ok:
    clc
    ret
file_buffer_bad:
    mov ax, 5
    stc
    ret

file_read:
    mov bx, word ptr ss:[bp+8]
    call handle_get
    jc error
    mov al, byte ptr [di+12]
    and al, 7
    cmp al, 1
    je file_access_denied
    call file_refresh
    jc error
    mov cx, word ptr ss:[bp+12]
    test cx, cx
    jz file_read_zero
    cmp byte ptr [di+13], 2
    je file_read_nul
    cmp byte ptr [di+13], 1
    je file_console_read
    cmp byte ptr [di+13], 4
    je driver_read
    cmp byte ptr [di+13], 0
    jne file_device_unsupported
    call file_check_buffer
    jc error
    mov al, byte ptr [di+14]
    call fs_select_drive
    jc error
    mov word ptr [file_sft], di
    mov eax, dword ptr [di+8]
    mov edx, dword ptr [di+4]
    mov si, word ptr [di+2]
    mov es, word ptr ss:[bp+16]
    mov di, word ptr ss:[bp+10]
    call fs_read_range
    jc error
    mov di, word ptr [file_sft]
    movzx edx, ax
    add dword ptr [di+8], edx
    test ax, ax
    jz file_read_cache_done
    mov word ptr [di+24], si
    push eax
    mov eax, dword ptr [di+8]
    dec eax
    shr eax, 9
    mov cl, byte ptr [fs_cluster_shift]
    shr eax, cl
    mov word ptr [di+22], ax
    pop eax
file_read_cache_done:
    mov word ptr ss:[bp+14], ax
    jmp success
file_read_zero:
    mov word ptr ss:[bp+14], 0
    jmp success
file_read_nul:
    test byte ptr [di+30], 4
    jnz file_device_read_eof
    test byte ptr [di+30], 0x40
    jz file_read_zero
    mov ax, word ptr ss:[bp+12]
    mov word ptr ss:[bp+14], ax
    jmp success
file_device_read_eof:
    and byte ptr [di+30], 0xbf
    mov byte ptr [di+29], 1
    jmp file_read_zero

file_seek:
    mov al, byte ptr ss:[bp+14]
    cmp al, 2
    ja file_invalid_function
    mov byte ptr [file_seek_mode], al
    mov bx, word ptr ss:[bp+8]
    call handle_get
    jc error
    call file_refresh
    jc error
    movzx eax, word ptr ss:[bp+12]
    shl eax, 16
    mov ax, word ptr ss:[bp+10]
    cmp byte ptr [di+13],4
    je file_seek_store
    cmp byte ptr [file_seek_mode], 0
    je file_seek_store
    cmp byte ptr [file_seek_mode], 1
    jne file_seek_end
    add eax, dword ptr [di+8]
    jmp file_seek_store
file_seek_end:
    add eax, dword ptr [di+4]
file_seek_store:
    mov dword ptr [di+8], eax
    mov word ptr ss:[bp+14], ax
    shr eax, 16
    mov word ptr ss:[bp+10], ax
    jmp success

file_dup:
    mov bx, word ptr ss:[bp+8]
    call handle_get
    jc error
    mov dx, ax
    call handle_free_jft
    jc error
    mov al,13
    call driver_notify
    jc error
    mov byte ptr es:[bx+si], dl
    inc word ptr [di]
    mov word ptr ss:[bp+14], bx
    jmp success

file_force_dup:
    mov bx, word ptr ss:[bp+8]
    call handle_get
    jc error
    mov dx, ax
    mov word ptr [dup_sft], di
    mov ax, word ptr ss:[bp+12]
    cmp ax, cx
    jae file_invalid_handle
    mov cx, ax
    cmp cx, bx
    je success
    mov bx, cx
    xor ax, ax
    mov al, byte ptr es:[bx+si]
    cmp al, 0xff
    je file_force_store
    cmp al, SFT_COUNT
    jae file_invalid_handle
    mov di, ax
    shl di, 5
    add di, offset sft
    cmp word ptr [di], 0
    je file_invalid_handle
    cmp byte ptr [di+13],4
    jne file_force_close_regular
    mov byte ptr es:[bx+si],0xff
    dec word ptr [di]
    mov al,14
    call driver_notify
    jmp file_force_store
file_force_close_regular:
    mov al,14
    call driver_notify
    call file_clock_close
    jc error
    dec word ptr [di]
file_force_store:
    mov byte ptr es:[bx+si],0xff
    mov di, word ptr [dup_sft]
    mov al,13
    call driver_notify
    jc error
    mov byte ptr es:[bx+si],dl
    inc word ptr [di]
    jmp success

file_write:
    mov bx, word ptr ss:[bp+8]
    call handle_get
    jc error
    cmp byte ptr [di+13],4
    jne file_write_context_ready
    mov byte ptr [extended_locus],4
file_write_context_ready:
    mov al, byte ptr [di+12]
    and al, 7
    jz file_access_denied
    cmp byte ptr [di+13], 0
    je file_disk_write
    cmp byte ptr [di+13], 2
    je file_write_done
    cmp byte ptr [di+13], 4
    je driver_write
    cmp byte ptr [di+13], 1
    jne file_device_unsupported
    call file_check_buffer
    jc error
    mov es, word ptr ss:[bp+16]
    mov si, word ptr ss:[bp+10]
    mov cx, word ptr ss:[bp+12]
    jcxz file_write_done
    cmp byte ptr [console_write_literal], 0
    jne file_write_next
    test byte ptr [di+30], 0x20
    jz file_write_con_cooked
file_write_next:
    mov al, byte ptr es:[si]
    inc si
    call putc
    loop file_write_next
    jmp file_write_done
file_write_con_cooked:
    xor bx, bx
file_write_con_cooked_next:
    mov al, byte ptr es:[si]
    cmp al, 0x1a
    je file_write_con_cooked_done
    inc si
    inc byte ptr [console_raw_direct]
    call console_output_cooked
    dec byte ptr [console_raw_direct]
    inc bx
    loop file_write_con_cooked_next
file_write_con_cooked_done:
    mov word ptr ss:[bp+14], bx
    jmp success
file_write_done:
    mov ax, word ptr ss:[bp+12]
    mov word ptr ss:[bp+14], ax
    jmp success

file_ioctl:
    cmp byte ptr ss:[bp+14],13
    je device_generic
    cmp byte ptr ss:[bp+14], 6
    je file_ioctl_status
    cmp byte ptr ss:[bp+14], 7
    je file_ioctl_status
    cmp byte ptr ss:[bp+14], 8
    je file_ioctl_drive_type
    cmp byte ptr ss:[bp+14], 9
    je file_ioctl_drive_local
    cmp byte ptr ss:[bp+14], 1
    je file_ioctl_set
    cmp byte ptr ss:[bp+14], 0
    jne file_invalid_function
    mov bx, word ptr ss:[bp+8]
    call handle_get
    jc error
    xor dx, dx
    cmp byte ptr [di+13], 0
    jne file_ioctl_character
    movzx dx,byte ptr [di+14]
    or dl,byte ptr [di+30]
    mov word ptr ss:[bp+14],dx
    jmp file_ioctl_done
file_ioctl_character:
    mov dx, 0x80c0
    cmp byte ptr [di+13], 1
    jne file_ioctl_nul
    movzx dx, byte ptr [di+30]
    or dx, 0x8000
    jmp file_ioctl_done
file_ioctl_nul:
    cmp byte ptr [di+13],4
    jne file_ioctl_builtin_nul
    mov dx,word ptr [di+6]
    mov dl,byte ptr [di+30]
    jmp file_ioctl_done
file_ioctl_builtin_nul:
    cmp byte ptr [di+13], 2
    jne file_ioctl_done
    movzx dx, byte ptr [di+30]
    or dx, 0x8000
file_ioctl_done:
    mov word ptr ss:[bp+10], dx
    jmp success
file_ioctl_set:
    mov bx, word ptr ss:[bp+8]
    call handle_get
    jc error
    cmp byte ptr [di+13], 0
    je file_invalid_function
    cmp byte ptr ss:[bp+11], 0
    jne file_ioctl_bad_data
    cmp byte ptr [di+13], 1
    je file_ioctl_set_device
    cmp byte ptr [di+13], 4
    je file_ioctl_set_device
    cmp byte ptr [di+13], 2
    jne file_invalid_function
file_ioctl_set_device:
    mov al, byte ptr [di+30]
    mov byte ptr ss:[bp+14], al
    mov al, byte ptr ss:[bp+10]
    or al, 0x80
    mov byte ptr [di+30], al
    mov byte ptr [di+29], 0
    test al, 0x40
    jnz success
    mov byte ptr [di+29], 1
    jmp success
file_ioctl_bad_data:
    mov ax, 13
    jmp error
file_invalid_handle:
    mov ax, 6
    jmp error
file_device_unsupported:
file_invalid_function:
    mov ax, 1
    jmp error

file_open_mode: .byte 0
file_open_kind: .byte 0
file_seek_mode: .byte 0
file_sft: .word 0
sft_limit: .word 8
sft: .space SFT_COUNT*32

# AH=67h grows the JFT in an owner-tagged MCB. Existing handles survive;
# requests at or below the current capacity are successful no-ops.
file_set_count:
    call handle_table
    mov bx, word ptr ss:[bp+8]
    cmp bx, cx
    jbe success
    mov word ptr [jft_new_count], bx
    mov word ptr [jft_old_count], cx
    mov word ptr [jft_old_offset], si
    mov ax, es
    mov word ptr [jft_old_segment], ax
    # ceil(count / 16), without overflowing a 16-bit byte count.
    dec bx
    shr bx, 4
    inc bx
    mov dx, word ptr [current_psp]
    call mem_alloc
    jc error
    mov word ptr [jft_new_segment], ax
    mov es, ax
    xor di, di
    mov cx, word ptr [jft_new_count]
    mov al, 0xff
    rep stosb
    push ds
    mov si, word ptr [jft_old_offset]
    mov cx, word ptr [jft_old_count]
    mov ds, word ptr [jft_old_segment]
    xor di, di
    rep movsb
    pop ds
    mov es, word ptr [current_psp]
    mov ax, word ptr [jft_new_count]
    mov word ptr es:[0x32], ax
    mov word ptr es:[0x34], 0
    mov ax, word ptr [jft_new_segment]
    mov word ptr es:[0x36], ax
    mov ax, word ptr [jft_old_segment]
    cmp ax, word ptr [current_psp]
    je success
    cmp word ptr [jft_old_offset], 0
    jne success
    call mem_find
    jc success
    mov ax, word ptr [current_psp]
    cmp word ptr es:[1], ax
    jne success
    mov word ptr es:[1], 0
    call mem_merge
    jmp success

inherit_count: .word 0
dup_sft: .word 0
jft_new_count: .word 0
jft_old_count: .word 0
jft_old_offset: .word 0
jft_old_segment: .word 0
jft_new_segment: .word 0

# BL=0 default, 1=A:, 2=B:. These BIOS floppies are removable/local.
file_ioctl_drive:
    mov bx, word ptr ss:[bp+8]
    test bl, bl
    jnz file_ioctl_drive_explicit
    mov bl, byte ptr [current_drive]
    inc bl
file_ioctl_drive_explicit:
    cmp bl, byte ptr [fs_drive_count]
    ja file_ioctl_bad_drive
    clc
    ret
file_ioctl_bad_drive:
    mov ax, 15
    stc
    ret
file_ioctl_drive_type:
    call file_ioctl_drive
    jc error
    xor ax, ax
    cmp bl, 3
    jb file_ioctl_type_return
    inc ax
file_ioctl_type_return:
    mov word ptr ss:[bp+14], ax
    jmp success
file_ioctl_drive_local:
    call file_ioctl_drive
    jc error
    mov word ptr ss:[bp+10], 0
    jmp success

file_attributes:
    cmp byte ptr ss:[bp+14], 0
    jne file_attributes_set
    mov es, word ptr ss:[bp+16]
    mov si, word ptr ss:[bp+10]
    call fs_name_from_path
    jc error
    cmp byte ptr [fs_is_root], 0
    je file_attributes_entry
    mov al, byte ptr [fs_path_drive]
    call fs_select_drive
    jc error
    mov word ptr ss:[bp+12], 0x10
    jmp success
file_attributes_entry:
    call fs_lookup_attributes
    jc error
    movzx ax, byte ptr [fs_attributes]
    mov word ptr ss:[bp+12], ax
    jmp success
file_attributes_set:
    cmp byte ptr ss:[bp+14], 1
    jne file_invalid_function
    jmp file_set_attributes
