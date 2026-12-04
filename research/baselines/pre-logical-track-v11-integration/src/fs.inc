# SPDX-License-Identifier: GPL-3.0-only
# FAT12 floppy / FAT16 destination filesystem; BIOS enforces media protection.
# Internal routines require DS=CS; all disk buffers belong to the kernel.
# Sector primitives are synchronous; file publication can use shared buffers.
# PC/AT floppy change-line checks invalidate stale media state automatically.
fs_reset:
    call fs_save_fat_owner
    cmp byte ptr [data_buffer_dirty],0
    je fs_reset_data_ready
    mov al,byte ptr [fs_floppy_first_dirty]
    cmp al,2
    jae fs_reset_flush_data
    cmp al,byte ptr [data_buffer_drive]
    jne fs_reset_data_ready
fs_reset_flush_data:
    call data_buffer_flush
fs_reset_data_ready:
    cmp byte ptr [fs_drive],2
    jb fs_reset_inactive_start
    cmp byte ptr [file_fat_dirty],0
    je fs_reset_inactive_start
    call write_flush_fat_close
fs_reset_inactive_start:
    mov al,byte ptr [fs_floppy_first_dirty]
    cmp al,2
    jae fs_reset_inactive_done
    mov byte ptr [fs_reset_first_drive],al
    xor si,si
fs_reset_inactive_next:
    mov ax,si
    xor al,byte ptr [fs_reset_first_drive]
    movzx bx,al
    cmp byte ptr [fs_floppy_fat_dirty+bx],0
    je fs_reset_inactive_advance
    call fs_reset_select_drive
    jc fs_reset_inactive_advance
    cmp byte ptr [data_buffer_dirty],0
    je fs_reset_volume_data_ready
    mov al,byte ptr [data_buffer_drive]
    cmp al,byte ptr [fs_drive]
    jne fs_reset_volume_data_ready
    call data_buffer_flush
fs_reset_volume_data_ready:
    call write_flush_fat_close
    movzx bx,byte ptr [fs_drive]
    mov byte ptr [fs_floppy_fat_dirty+bx],0
fs_reset_inactive_advance:
    inc si
    cmp si,2
    jb fs_reset_inactive_next
    mov byte ptr [fs_floppy_first_dirty],0xff
fs_reset_inactive_done:
    cmp byte ptr [data_buffer_dirty],0
    je fs_reset_data_done
    mov al,byte ptr [data_buffer_drive]
    call fs_reset_select_drive
    jc fs_reset_data_done
    call data_buffer_flush
fs_reset_data_done:
    call buffer_pool_purge_clean
    # Disk reset preserves caller carry and retains hardware extended state.
    mov byte ptr [fs_loaded_drive],0xff
    mov word ptr [fs_cached_lba],0xffff
    mov byte ptr [extended_locus],1
    mov byte ptr ss:[bp+14],0xff
    jmp restore

fs_init:
    mov byte ptr [current_drive], dl
    mov byte ptr [fs_loaded_drive], 0xff
    mov al, dl
    jmp fs_select_drive

# AL=DOS drive index; select volume geometry/FAT, preserve registers except AX on error.
fs_select_drive:
    cmp byte ptr [data_buffer_dirty],0
    je fs_select_buffer_ready
    cmp al,byte ptr [data_buffer_drive]
    je fs_select_buffer_ready
    push ax
    call data_buffer_flush
    jc fs_select_buffer_error
    pop ax
    jmp fs_select_buffer_ready
fs_select_buffer_error:
    pop ax
    mov ax,83
    stc
    ret
fs_select_buffer_ready:
    cmp al, byte ptr [fs_drive_count]
    jae fs_select_invalid
    push bx
    movzx bx,al
    cmp byte ptr [device_access_flags+bx],0
    pop bx
    je fs_select_inaccessible
    call fs_save_fat_owner
    call fs_media_check
    cmp al, byte ptr [fs_loaded_drive]
    je fs_select_ready
    push es
    pusha
    mov byte ptr [fs_drive],al
    mov byte ptr [fs_reload_active],1
    mov byte ptr [file_fat_dirty],0
    call fs_floppy_geometry
    mov byte ptr [fs_loaded_drive], 0xff
    mov word ptr [fs_cached_lba], 0xffff
    push cs
    pop es
    # Step off track zero to clear the PC/AT change latch. Reading only the
    # BPB/FAT can leave it asserted when the head was already on cylinder zero.
    movzx di, byte ptr [fs_drive]
    cmp byte ptr [fs_media_seek+di], 0
    je fs_select_boot
    mov ax, 36
    mov bx, offset fs_sector
    call fs_read
    jc fs_select_io
    mov byte ptr [fs_media_seek+di], 0
fs_select_boot:
    # Validate every selected medium before interpreting or modifying its FAT.
    cmp byte ptr [fs_drive], 2
    jb fs_select_boot_read
    movzx bx, byte ptr [fs_drive]
    mov al, byte ptr [fs_volume_types+bx]
    mov byte ptr [fs_partition_type], al
    shl bx, 2
    mov eax, dword ptr [fs_volume_bases+bx]
    mov dword ptr [fs_volume_base], eax
    mov eax, dword ptr [fs_volume_sizes+bx]
    mov dword ptr [fs_partition_size], eax
fs_select_boot_read:
    xor ax, ax
    mov bx, offset fs_sector
    call fs_read
    jc fs_select_io
    call fs_validate_bpb
    jc fs_select_io
    cmp byte ptr [fs_drive], 2
    jb fs_select_fat
    call fs_mount_validate
    jc fs_select_io
fs_select_fat:
    movzx bx,byte ptr [fs_drive]
    cmp bx,2
    jae fs_select_fat_read
    cmp byte ptr [fs_floppy_fat_dirty+bx],0
    je fs_select_fat_read
    mov byte ptr [file_fat_dirty],1
    jmp fs_select_fat_loaded
fs_select_fat_read:
    mov ax, 1
    mov bx, word ptr [fs_fat_offset]
    mov es, word ptr [fs_fat_segment]
    mov di, word ptr [fs_fat_sectors]
fs_init_next:
    call fs_read
    jnc fs_init_sector_ready
    # Read the corresponding sector of the mirror before escalating.
    push ax
    add ax,word ptr [fs_fat_sectors]
    call fs_read
    pop ax
    jc fs_select_io
fs_init_sector_ready:
    inc ax
    add bx, 512
    dec di
    jnz fs_init_next
fs_select_fat_loaded:
    call device_remember_filesystem
    mov al, byte ptr [fs_drive]
    mov byte ptr [fs_loaded_drive],al
    mov byte ptr [fs_reload_active],0
    popa
    pop es
fs_select_ready:
    clc
    ret
fs_select_io:
    mov byte ptr [fs_reload_active],0
    popa
    pop es
    mov ax, 30
    stc
    ret
# DOS metadata requests surface inaccessible media through INT24. Raw INT25/26
# are checked separately and return error7 without invoking this callback.
fs_select_inaccessible:
    push es
    pusha
    call fs_save_fat_owner
    mov byte ptr [fs_drive],al
    mov byte ptr [fs_loaded_drive],0xff
    mov ah,0x1c
    cmp byte ptr ss:[bp+15],0x36
    je fs_access_fat_area
    cmp byte ptr ss:[bp+15],0x32
    jne fs_access_prompt
fs_access_fat_area:
    mov ah,0x1a
fs_access_prompt:
    call block_access_critical
    cmp al,1
    popa
    pop es
    je fs_select_buffer_ready
    mov ax,30
    cmp byte ptr ss:[bp+15],0x4e
    jne fs_access_failed
    mov ax,18
fs_access_failed:
    stc
    ret
fs_select_invalid:
    mov ax, 15
    stc
    ret

# PC/AT controller change line. BIOS AH=16 is not usable on SeaBIOS,
# which returns changed unconditionally. Preserve the selected drive/motors.
# A successful BIOS read below seeks/recalibrates and clears the change latch.
fs_media_check:
    cmp al, 2
    jae fs_media_done
    pusha
    mov bl, al
    mov dx, 0x3f2
    in al, dx
    mov bh, al
    and al, 0xfc
    or al, bl
    out dx, al
    # Allow controller drive selection to settle before sampling DIR.
    in al, dx
    in al, dx
    mov dx, 0x3f7
    in al, dx
    mov cl, al
    mov dx, 0x3f2
    mov al, bh
    out dx, al
    test cl, 0x80
    jz fs_media_restore
    call buffer_pool_purge_clean
    mov byte ptr [fs_loaded_drive], 0xff
    mov word ptr [fs_cached_lba], 0xffff
    xor bh, bh
    mov si, bx
    shl si, 1
    inc word ptr [fs_media_generation+si]
    mov byte ptr [disk_media_pending+bx], 1
    mov byte ptr [fs_media_seek+bx], 1
    imul di, bx, 32
    mov word ptr [di+disk_dpb_a+0x1e], 0xffff
    mov word ptr [cwd_clusters+si], 0
    call path_drive_addresses
    mov byte ptr [si], 0
    mov word ptr [di+0x49], 0
    mov byte ptr [di+3], 0
    # Keep old JFT/SFT references closable, but prohibit access to a new disk.
    mov di, offset sft
    mov cx, OFFSET SFT_COUNT  # forward equate: force immediate, not DS:[0080h]
fs_media_handles:
    cmp byte ptr [di+13], 0
    jne fs_media_next
    cmp byte ptr [di+14], bl
    jne fs_media_next
    mov byte ptr [di+26], 1
fs_media_next:
    add di, 32
    loop fs_media_handles
fs_media_restore:
    popa
fs_media_done:
    ret
fs_media_generation: .space 2*FS_MAX_DRIVES
fs_media_seek: .space FS_MAX_DRIVES

# Resolve ES:SI ASCIIZ path and parse its final 8.3 component.
fs_name_from_path:
    mov byte ptr [path_wildcards], 0
    jmp path_resolve
fs_pattern_from_path:
    mov byte ptr [path_wildcards], 1
    jmp path_resolve
# ES:SI = single component, no drive or directory prefix.
fs_component_parse:
    push di
    push cx
    mov di, offset fs_name
    mov cx, 11
    mov al, ' '
fs_name_clear:
    mov byte ptr [di], al
    inc di
    loop fs_name_clear
    mov di, offset fs_name
    xor cx, cx
fs_name_char:
    mov al, byte ptr es:[si]
    inc si
    test al, al
    jz fs_name_finish
    cmp al, '.'
    je fs_name_dot
    cmp al, ' '
    jbe fs_name_bad
    cmp al, 127
    jae fs_name_bad
    cmp al, '\\'
    je fs_name_bad
    cmp al, '/'
    je fs_name_bad
    cmp al, ':'
    je fs_name_bad
    cmp al, '*'
    je fs_name_star
    cmp al, '?'
    jne fs_name_length
    cmp byte ptr [fs_pattern_mode], 0
    je fs_name_bad
fs_name_length:
    cmp cx, 8
    je fs_name_bad
    cmp cx, 12
    jae fs_name_bad
    cmp al, 'a'
    jb fs_name_store
    cmp al, 'z'
    ja fs_name_store
    sub al, 32
fs_name_store:
    mov byte ptr [di], al
    inc di
    inc cx
    jmp fs_name_char
fs_name_star:
    cmp byte ptr [fs_pattern_mode], 0
    je fs_name_bad
    mov al, '?'
fs_name_star_fill:
    cmp cx, 8
    je fs_name_star_skip
    cmp cx, 12
    jae fs_name_star_skip
    mov byte ptr [di], al
    inc di
    inc cx
    jmp fs_name_star_fill
fs_name_star_skip:
    mov al, byte ptr es:[si]
    test al, al
    jz fs_name_finish
    cmp al, '.'
    je fs_name_char
    cmp al, '\\'
    je fs_name_bad
    cmp al, '/'
    je fs_name_bad
    inc si
    jmp fs_name_star_skip
fs_name_dot:
    test cx, cx
    jz fs_name_bad
    cmp cx, 8
    ja fs_name_bad
    mov cx, 9
    mov di, offset fs_name+8
    jmp fs_name_char
fs_name_finish:
    test cx, cx
    jz fs_name_bad
    cmp cx, 9
    je fs_name_bad
    pop cx
    pop di
    clc
    ret
fs_name_drive_bad:
    pop cx
    pop di
    mov ax, 15
    stc
    ret
fs_name_bad:
    pop cx
    pop di
    mov ax, 2
    stc
    ret

# Locate fs_name. Return fs_cluster/fs_size; AX=error and carry on failure.
fs_lookup:
    mov byte ptr [fs_lookup_mask], 0x18
    jmp fs_lookup_start
fs_lookup_attributes:
    mov byte ptr [fs_lookup_mask], 0x08
fs_lookup_start:
    mov al, byte ptr [fs_path_drive]
    call fs_select_drive
    jc fs_lookup_select_error
    push es
    push bp
    push cs
    pop es
    mov bp, word ptr [fs_root_start]
    mov ax, word ptr [fs_dir_cluster]
    mov word ptr [fs_walk_cluster], ax
    mov ax, word ptr [fs_total_sectors]
    mov word ptr [fs_walk_left], ax
    mov ax, word ptr [fs_dir_cluster]
    test ax, ax
    jz fs_root_sector
    call fs_cluster_lba
    mov bp, ax
fs_root_sector:
    mov ax, bp
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    jc fs_lookup_io
    mov di, offset fs_sector
    mov dx, 16
fs_root_entry:
    cmp byte ptr [di], 0
    je fs_lookup_missing
    cmp byte ptr [di], 0xe5
    je fs_root_next
    mov al, byte ptr [fs_lookup_mask]
    test byte ptr [di+11], al
    jnz fs_root_next
    push di
    mov si, offset fs_name
    mov cx, 11
    repe cmpsb
    pop di
    je fs_lookup_found
fs_root_next:
    add di, 32
    dec dx
    jnz fs_root_entry
    cmp word ptr [fs_dir_cluster], 0
    jne fs_lookup_next_directory
    inc bp
    mov ax, word ptr [fs_root_start]
    add ax, word ptr [fs_root_sectors]
    cmp bp, ax
    jb fs_root_sector
    jmp fs_lookup_missing
fs_lookup_next_directory:
    dec word ptr [fs_walk_left]
    jz fs_lookup_io
    mov ax, word ptr [fs_walk_cluster]
    call fs_cluster_lba
    add ax, word ptr [fs_spc]
    inc bp
    cmp bp, ax
    jb fs_root_sector
    mov si, word ptr [fs_walk_cluster]
    call fs_fat_get
    cmp ax, 2
    jb fs_lookup_io
    cmp ax, word ptr [fs_max_cluster]
    ja fs_lookup_missing
    mov word ptr [fs_walk_cluster], ax
    call fs_cluster_lba
    mov bp, ax
    jmp fs_root_sector
fs_lookup_missing:
    mov ax, 2
    jmp fs_lookup_fail
fs_lookup_io:
    mov ax, 30
    jmp fs_lookup_fail
fs_lookup_found:
    mov word ptr [fs_entry_lba], bp
    mov ax, di
    sub ax, offset fs_sector
    mov word ptr [fs_entry_offset], ax
    mov al, byte ptr [di+11]
    mov byte ptr [fs_attributes], al
    mov eax, dword ptr [di+28]
    mov dword ptr [fs_size], eax
    mov ax, word ptr [di+26]
    mov word ptr [fs_cluster], ax
    pop bp
    pop es
    clc
    ret
fs_lookup_select_error:
    ret
fs_lookup_format:
    mov ax, 11
fs_lookup_fail:
    pop bp
    pop es
    stc
    ret

# Read the located file to ES:BX, at most FE00h bytes, following the FAT.
fs_load:
    cmp dword ptr [fs_size], 0
    je fs_load_invalid
    cmp dword ptr [fs_size], 0xfe00
    ja fs_load_invalid
    mov cx, word ptr [fs_size]
    mov edx, dword ptr [fs_size]
    xor eax, eax
    mov si, word ptr [fs_cluster]
    mov di, bx
    jmp fs_read_range
fs_load_invalid:
    mov ax, 11
    stc
    ret

# AX=LBA, ES:BX=destination. Registers preserved; carry reports disk failure.
fs_read:
    push bx
    call buffer_pool_locate
    cmp bx,0xffff
    pop bx
    jne data_buffer_read
    cmp word ptr [buffer_pool_segment],0
    jne fs_read_optional_root
    cmp byte ptr [data_buffer_dirty],0
    je fs_read_optional_root
    cmp ax,word ptr [data_buffer_lba]
    jne fs_read_optional_root
    push ax
    mov al,byte ptr [fs_drive]
    cmp al,byte ptr [data_buffer_drive]
    pop ax
    je data_buffer_read
fs_read_optional_root:
    call fs_read_uncached
    jc fs_read_optional_return
    cmp word ptr [buffer_pool_segment],0
    je fs_read_optional_ok
    cmp ax,word ptr [fs_root_start]
    jb fs_read_optional_ok
    cmp ax,word ptr [fs_data_start]
    jae fs_read_optional_ok
    call buffer_pool_save_clean_root
fs_read_optional_ok:
    clc
fs_read_optional_return:
    ret
fs_read_uncached:
    cmp byte ptr [fs_drive], 2
    jae fs_edd_read
    mov byte ptr [fs_chs_command], 2
fs_chs_io:
    pusha
    mov si,ax
    mov word ptr [fs_io_lba],ax
    mov al,byte ptr [fs_reload_active]
    mov byte ptr [fs_io_reload],al
    mov bp,5
fs_read_retry:
    mov ax, si
    xor dx, dx
    mov cx, 18
    div cx
    inc dl
    mov cl, dl
    xor dx, dx
    mov di, 2
    div di
    mov ch, al
    mov dh, dl
    mov dl, byte ptr [fs_drive]
    mov ah, byte ptr [fs_chs_command]
    mov al, 1
    cmp byte ptr [absolute_io_policy],0
    je fs_chs_issue
    mov al,byte ptr [absolute_transfer_count]
fs_chs_issue:
    int 0x13
    jnc fs_read_ok
    mov byte ptr [fs_io_status], ah
    # Buffered requests exhaust retries before the critical-error callback.
    # Raw requests retain their independently measured early-error policy.
    cmp ah,0x80
    je fs_chs_failed
    cmp byte ptr [absolute_io_policy],0
    je fs_chs_reset_retry
    cmp ah,3
    je fs_chs_failed
fs_chs_reset_retry:
    xor ax, ax
    int 0x13
    dec bp
    jnz fs_read_retry
fs_chs_failed:
    mov byte ptr [fs_loaded_drive], 0xff
    mov word ptr [fs_cached_lba], 0xffff
    popa
    stc
    ret
fs_read_ok:
    mov byte ptr [fs_io_status], 0
    popa
    clc
    ret
fs_chs_command: .byte 2
fs_drive: .byte 0
fs_loaded_drive: .byte 0xff
fs_path_drive: .byte 0
current_drive: .byte 0
fs_name: .space 11
fs_cluster: .word 0
fs_size: .long 0
fs_fat: .space 4608
fs_sector: .space 512

# SI=cluster -> next valid data cluster; CX/BX preserved. EOF mid-read is an error.
fs_next_cluster:
    push bx
    push cx
    cmp si, 2
    jb fs_next_bad
    cmp si, word ptr [fs_max_cluster]
    ja fs_next_bad
    call fs_fat_get
    cmp ax, 2
    jb fs_next_bad
    cmp ax, word ptr [fs_max_cluster]
    ja fs_next_bad
    mov si, ax
    pop cx
    pop bx
    clc
    ret
fs_next_bad:
    pop cx
    pop bx
    mov ax, 30
    stc
    ret

# EAX=position, EDX=file size, CX=requested bytes, SI=first cluster,
# ES:DI=destination. Return AX=count/CF clear, or AX=read error/CF set.
fs_read_range:
    mov word ptr [fs_range_read], 0
    cmp eax, edx
    jae fs_range_done
    movzx ecx, cx
    sub edx, eax
    cmp ecx, edx
    jbe fs_range_count
    mov cx, dx
fs_range_count:
    mov word ptr [fs_range_left], cx
    test cx, cx
    jz fs_range_done
    mov dx, ax
    and dx, 511
    mov word ptr [fs_range_offset], dx
    shr eax, 9
    mov bx, word ptr [fs_spc]
    dec bx
    and bx, ax
    mov word ptr [fs_range_cluster_sector], bx
    mov cl, byte ptr [fs_cluster_shift]
    shr ax, cl
    mov cx, ax
    jcxz fs_range_sector
fs_range_skip:
    call fs_next_cluster
    jc fs_range_error
    loop fs_range_skip
fs_range_sector:
    cmp si, 2
    jb fs_range_bad
    cmp si, word ptr [fs_max_cluster]
    ja fs_range_bad
    cmp word ptr [fs_range_offset],0
    jne fs_range_small_read
    cmp word ptr [fs_range_left],512
    jb fs_range_small_read
    cmp byte ptr [data_buffer_dirty],0
    jne fs_range_small_read
    call read_run_plan
    cmp word ptr [read_run_count],0
    je fs_range_small_read
    call read_run_transfer
    jc fs_range_error
    add di,ax
    add word ptr [fs_range_read],ax
    sub word ptr [fs_range_left],ax
    mov si,word ptr [read_run_last_cluster]
    mov ax,word ptr [read_run_last_sector]
    mov word ptr [fs_range_cluster_sector],ax
    jmp fs_range_advance
fs_range_small_read:
    push es
    push di
    push cs
    pop es
    mov bx, offset fs_sector
    mov ax, si
    call fs_cluster_lba
    add ax, word ptr [fs_range_cluster_sector]
    cmp ax, word ptr [fs_cached_lba]
    je fs_range_cached
    mov word ptr [fs_cached_lba], 0xffff
fs_range_data_retry:
    call fs_read
    jnc fs_range_data_loaded
    push ax
    call block_read_critical
    cmp al,1
    je fs_range_data_again
    test al,al
    jz fs_range_data_ignore
    pop ax
    pop di
    pop es
    mov ax,83
    stc
    ret
fs_range_data_again:
    pop ax
    jmp fs_range_data_retry
fs_range_data_ignore:
    pop ax
    pop di
    pop es
    mov ax,word ptr [fs_range_left]
    add word ptr [fs_range_read],ax
    mov word ptr [fs_range_left],0
    jmp fs_range_done
fs_range_data_loaded:
    mov word ptr [fs_cached_lba], ax
fs_range_cached:
    clc
fs_range_cache_error:
    pop di
    pop es
    jc fs_range_io
    push si
    mov si, offset fs_sector
    add si, word ptr [fs_range_offset]
    mov cx, 512
    sub cx, word ptr [fs_range_offset]
    cmp cx, word ptr [fs_range_left]
    jbe fs_range_copy
    mov cx, word ptr [fs_range_left]
fs_range_copy:
    sub word ptr [fs_range_left], cx
    add word ptr [fs_range_read], cx
    rep movsb
    pop si
fs_range_advance:
    cmp word ptr [fs_range_left], 0
    je fs_range_done
    mov word ptr [fs_range_offset], 0
    inc word ptr [fs_range_cluster_sector]
    mov ax, word ptr [fs_range_cluster_sector]
    cmp ax, word ptr [fs_spc]
    jb fs_range_sector
    mov word ptr [fs_range_cluster_sector], 0
    call fs_next_cluster
    jnc fs_range_sector
fs_range_io:
    mov ax, 30
fs_range_error:
    stc
    ret
fs_range_bad:
    mov ax, 30
    stc
    ret
fs_range_done:
    mov ax, word ptr [fs_range_read]
    clc
    ret
fs_range_read: .word 0
fs_range_left: .word 0
fs_range_offset: .word 0
fs_cached_lba: .word 0xffff

fs_pattern_mode: .byte 0
fs_lookup_mask: .byte 0x18
fs_attributes: .byte 0

fs_drive_count: .byte 2
fs_dir_cluster: .word 0
fs_walk_cluster: .word 0
fs_walk_left: .word 0
fs_entry_lba: .word 0
fs_entry_offset: .word 0

# SI=cluster -> AX=FAT12/FAT16 entry; BX and ES preserved.
fs_fat_get:
    call buffer_pool_fat_read
    push bx
    push es
    mov es, word ptr [fs_fat_segment]
    mov bx, si
    cmp byte ptr [fs_fat_bits], 16
    je fs_fat_get_16
    shr bx, 1
    add bx, si
    add bx, word ptr [fs_fat_offset]
    mov ax, word ptr es:[bx]
    test si, 1
    jz fs_fat_get_even
    shr ax, 4
fs_fat_get_even:
    and ax, 0xfff
    jmp fs_fat_get_done
fs_fat_get_16:
    shl bx, 1
    mov ax, word ptr es:[bx]
fs_fat_get_done:
    pop es
    pop bx
    ret

# AX=cluster -> AX=first sector; preserve CX.
fs_cluster_lba:
    push cx
    sub ax, 2
    mov cl, byte ptr [fs_cluster_shift]
    shl ax, cl
    add ax, word ptr [fs_data_start]
    pop cx
    ret

fs_floppy_geometry:
    mov word ptr [fs_spc], 1
    mov byte ptr [fs_cluster_shift], 0
    mov word ptr [fs_total_sectors], 2880
    mov word ptr [fs_max_cluster], 2848
    mov word ptr [fs_root_start], 19
    mov word ptr [fs_root_sectors], 14
    mov word ptr [fs_data_start], 33
    mov word ptr [fs_fat_sectors], 9
    mov byte ptr [fs_fat_bits], 12
    mov word ptr [fs_fat_offset], offset fs_fat
    cmp byte ptr [fs_drive],1
    jne fs_floppy_fat_selected
    mov word ptr [fs_fat_offset],offset fs_floppy_b_fat
fs_floppy_fat_selected:
    push ax
    mov ax, cs
    mov word ptr [fs_fat_segment], ax
    pop ax
    ret
fs_spc: .word 1
fs_cluster_shift: .byte 0
fs_total_sectors: .word 2880
fs_max_cluster: .word 2848
fs_root_start: .word 19
fs_root_sectors: .word 14
fs_data_start: .word 33
fs_fat_sectors: .word 9
fs_fat_bits: .byte 12
fs_fat_offset: .word fs_fat
fs_fat_segment: .word 0
fs_range_cluster_sector: .word 0

# C: volume-relative I/O on BIOS 80h, with an optional primary partition base.
# AX=LBA, ES:BX=buffer. All general registers are preserved.
fs_edd_read:
    push dx
    mov dx, 0x4200
    jmp fs_edd_io
fs_write:
    call buffer_pool_invalidate_clean
    call fs_write_raw
    jc fs_verify_return
    cmp byte ptr [verify_flag], 0
    je fs_verify_return
    pusha
    push es
    mov di, bx
    push es
    push ax
    mov ax,offset FS_VERIFY_SEGMENT
    mov es,ax
    pop ax
    mov bx,offset fs_verify_buffer
    call fs_read_uncached
    pop es
    jc fs_verify_failed
    push ds
    mov ax,offset FS_VERIFY_SEGMENT
    mov ds,ax
    mov si,offset fs_verify_buffer
    mov cx,512
    repe cmpsb
    pop ds
    je fs_verify_ok
    mov byte ptr [fs_io_status], 0x10
    mov byte ptr [fs_loaded_drive], 0xff
    mov word ptr [fs_cached_lba], 0xffff
fs_verify_failed:
    pop es
    popa
    stc
    ret
fs_verify_ok:
    pop es
    popa
    clc
fs_verify_return:
    ret
# Private512-byte scratch at physical6000..61FF, above public SFT54D1
# and below root environment7000. Every consumer fills it before reading.
.equ FS_VERIFY_SEGMENT,0x0600
.equ fs_verify_buffer,0
fs_write_raw:
    cmp byte ptr [fs_drive], 2
    jae fs_write_edd
    mov byte ptr [fs_chs_command], 3
    jmp fs_chs_io
fs_write_edd:
    push dx
    mov dx, 0x4300
fs_edd_io:
    pushad
    mov word ptr [fs_edd_function],dx
    mov word ptr [fs_io_lba],ax
    mov cl,byte ptr [fs_reload_active]
    mov byte ptr [fs_io_reload],cl
    mov word ptr [fs_dap+4],bx
    mov word ptr [fs_dap+6], es
    movzx eax, ax
    add eax, dword ptr [fs_volume_base]
    jc fs_edd_address_bad
    mov dword ptr [fs_dap+8], eax
    mov dword ptr [fs_dap+12], 0
    mov bp,1
    cmp byte ptr [absolute_io_policy],0
    jne fs_edd_retry
    cmp dh,0x43
    jne fs_edd_retry
    inc bp
fs_edd_retry:
    mov word ptr [fs_dap+2],1
    mov si,offset fs_dap
    mov ax,word ptr [fs_edd_function]
    mov dl, 0x80
    int 0x13
    jnc fs_edd_ok
    dec bp
    jnz fs_edd_retry
    mov byte ptr [fs_io_status], ah
    mov byte ptr [fs_loaded_drive], 0xff
    mov word ptr [fs_cached_lba], 0xffff
    popad
    pop dx
    stc
    ret
fs_edd_ok:
    mov byte ptr [fs_io_status], 0
    popad
    pop dx
    clc
    ret
fs_edd_address_bad:
    mov byte ptr [fs_io_status], 4
    popad
    pop dx
    stc
    ret
    .balign 4
fs_dap: .byte 16, 0
    .word 1, 0, 0
    .quad 0
fs_io_status: .byte 0
fs_io_lba: .word 0
fs_io_reload: .byte 0
fs_reload_active: .byte 0

fs_validate_bpb:
    cmp word ptr [fs_sector+11], 512
    jne fs_bpb_invalid
    cmp word ptr [fs_sector+14], 1
    jne fs_bpb_invalid
    cmp byte ptr [fs_sector+16], 2
    jne fs_bpb_invalid
    cmp word ptr [fs_sector+510], 0xaa55
    jne fs_bpb_invalid
    cmp byte ptr [fs_drive], 2
    jb fs_validate_floppy
    cmp byte ptr [device_bpb_ready],0
    je fs_fixed_stored_bpb
    push es
    push si
    push cs
    pop es
    mov si,offset fs_sector
    call device_bpb_version
    pop si
    pop es
    cmp al,2
    je fs_bpb_invalid
    test al,al
    jnz fs_fixed_stored_bpb
    # Legacy version fields use the startup-synthesized fixed-volume BPB.
    # Only the in-memory interpretation changes; raw sector bytes stay on disk.
    push ds
    push es
    push si
    push di
    movzx si,byte ptr [fs_drive]
    imul si,si,25
    mov ax,offset DISK_BPB_SEGMENT
    push cs
    pop es
    mov ds,ax
    mov di,offset fs_sector+11
    mov cx,25
    cld
    rep movsb
    pop di
    pop si
    pop es
    pop ds
fs_fixed_stored_bpb:
    cmp word ptr [fs_sector+19],2880
    je fs_validate_floppy
    cmp byte ptr [fs_sector+21],0xf8
    jne fs_bpb_invalid
    mov ax,word ptr [fs_sector+17]
    test ax,ax
    jz fs_bpb_invalid
    cmp ax,512
    ja fs_bpb_invalid
    test al,15
    jnz fs_bpb_invalid
    shr ax,4
    mov word ptr [fs_root_sectors],ax
    mov ax,word ptr [fs_sector+19]
    test ax,ax
    jnz fs_fixed_total_ready
    cmp word ptr [fs_sector+34],0
    jne fs_bpb_invalid
    mov ax,word ptr [fs_sector+32]
fs_fixed_total_ready:
    mov word ptr [fs_total_sectors],ax
    movzx ax,byte ptr [fs_sector+13]
    test ax,ax
    jz fs_bpb_invalid
    mov cx,ax
    dec cx
    test ax,cx
    jnz fs_bpb_invalid
    mov word ptr [fs_spc],ax
    bsf cx,ax
    mov byte ptr [fs_cluster_shift],cl
    mov ax,word ptr [fs_sector+22]
    test ax,ax
    jz fs_bpb_invalid
    # Current full-FAT scratch occupies physical9000..FFFF; wider FATs need
    # a separately allocated buffer before this bound can safely increase.
    cmp ax,56
    ja fs_bpb_invalid
    mov word ptr [fs_fat_sectors],ax
    shl ax,1
    inc ax
    mov word ptr [fs_root_start],ax
    add ax,word ptr [fs_root_sectors]
    mov word ptr [fs_data_start],ax
    cmp ax,word ptr [fs_total_sectors]
    jae fs_bpb_invalid
    mov dx,word ptr [fs_total_sectors]
    sub dx,ax
    mov ax,dx
    xor dx,dx
    div word ptr [fs_spc]
    cmp ax,4086
    jb fs_bpb_invalid
    inc ax
    mov word ptr [fs_max_cluster],ax
    inc ax
    mov cx,word ptr [fs_fat_sectors]
    shl cx,8
    cmp ax,cx
    ja fs_bpb_invalid
    mov byte ptr [fs_fat_bits],16
    mov word ptr [fs_fat_offset],0
    mov word ptr [fs_fat_segment],0x0900
    call disk_current_dpb
    mov al,byte ptr [fs_spc]
    dec al
    mov byte ptr [bx+4],al
    mov al,byte ptr [fs_cluster_shift]
    mov byte ptr [bx+5],al
    mov ax,word ptr [fs_sector+17]
    mov word ptr [bx+9],ax
    mov ax,word ptr [fs_data_start]
    mov word ptr [bx+11],ax
    mov ax,word ptr [fs_max_cluster]
    mov word ptr [bx+13],ax
    mov al,byte ptr [fs_fat_sectors]
    mov byte ptr [bx+15],al
    mov ax,word ptr [fs_root_start]
    mov word ptr [bx+16],ax
    mov byte ptr [bx+22],0xf8
    clc
    ret
fs_validate_floppy:
    cmp byte ptr [fs_sector+13], 1
    jne fs_bpb_invalid
    cmp word ptr [fs_sector+17], 224
    jne fs_bpb_invalid
    cmp word ptr [fs_sector+19], 2880
    jne fs_bpb_invalid
    cmp byte ptr [fs_sector+21], 0xf0
    je fs_validate_fat12_media_ready
    cmp byte ptr [fs_drive], 2
    jb fs_bpb_invalid
    cmp byte ptr [fs_sector+21], 0xf8
    jne fs_bpb_invalid
fs_validate_fat12_media_ready:
    cmp word ptr [fs_sector+22], 9
    jne fs_bpb_invalid
    cmp byte ptr [fs_drive], 2
    jae fs_validate_fat12_hard_geometry
    cmp word ptr [fs_sector+24], 18
    jne fs_bpb_invalid
    cmp word ptr [fs_sector+26], 2
    jne fs_bpb_invalid
    jmp fs_validate_fat12_geometry_ready
fs_validate_fat12_hard_geometry:
    cmp word ptr [fs_sector+24], 1
    jb fs_bpb_invalid
    cmp word ptr [fs_sector+24], 63
    ja fs_bpb_invalid
    cmp word ptr [fs_sector+26], 1
    jb fs_bpb_invalid
    cmp word ptr [fs_sector+26], 256
    ja fs_bpb_invalid
fs_validate_fat12_geometry_ready:
    call fs_floppy_geometry
    cmp byte ptr [fs_drive], 2
    jb fs_bpb_valid
    call disk_current_dpb
    mov byte ptr [bx+4], 0
    mov byte ptr [bx+5], 0
    mov word ptr [bx+9], 224
    mov word ptr [bx+11], 33
    mov word ptr [bx+13], 2848
    mov byte ptr [bx+15], 9
    mov word ptr [bx+16], 19
    mov al, byte ptr [fs_sector+21]
    mov byte ptr [bx+22], al
fs_bpb_valid:
    clc
    ret
fs_bpb_invalid:
    stc
    ret

fs_floppy_fat_dirty: .space 2
.align 2
fs_floppy_b_fat: .space 4608

# Remember the first pending floppy, independently of the currently selected one.
fs_save_fat_owner:
    push ax
    push bx
    movzx bx,byte ptr [fs_drive]
    cmp bx,2
    jae fs_save_owner_done
    mov al,byte ptr [file_fat_dirty]
    mov byte ptr [fs_floppy_fat_dirty+bx],al
    test al,al
    jz fs_save_owner_clean
    cmp byte ptr [fs_floppy_first_dirty],0xff
    jne fs_save_owner_done
    mov byte ptr [fs_floppy_first_dirty],bl
    jmp fs_save_owner_done
fs_save_owner_clean:
    cmp bl,byte ptr [fs_floppy_first_dirty]
    jne fs_save_owner_done
    xor bx,1
    mov byte ptr [fs_floppy_first_dirty],0xff
    cmp byte ptr [fs_floppy_fat_dirty+bx],0
    je fs_save_owner_done
    mov byte ptr [fs_floppy_first_dirty],bl
fs_save_owner_done:
    pop bx
    pop ax
    ret
fs_floppy_first_dirty: .byte 0xff
fs_reset_first_drive: .byte 0

# Reset traverses pending volumes in order. Selecting an older volume must
# not prematurely flush the cached data belonging to a later volume.
fs_reset_select_drive:
    push bx
    mov bl,byte ptr [data_buffer_dirty]
    mov byte ptr [data_buffer_dirty],0
    push bx
    call fs_select_drive
    pop bx
    mov byte ptr [data_buffer_dirty],bl
    pop bx
    ret

fs_edd_function: .word 0
