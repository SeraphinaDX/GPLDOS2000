# SPDX-License-Identifier: GPL-3.0-only
# Directory creation on supported media; ordinary file writes are in fwrite.inc.
directory_create:
    mov es, word ptr ss:[bp+16]
    mov si, word ptr ss:[bp+10]
    call fs_name_from_path
    jc error
    cmp byte ptr [fs_is_root], 0
    jne file_access_denied
    call fs_lookup_attributes
    jnc file_access_denied
    cmp ax, 2
    jne error
    # Reuse a vacant slot, or extend a validated subdirectory chain.
    mov word ptr [write_index], 0
write_find_slot:
    mov ax, word ptr [write_index]
    call directory_write_sector
    jc error
    mov word ptr [write_parent_lba], ax
    push cs
    pop es
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    jc write_read_error
    mov di, word ptr [write_index]
    and di, 15
    shl di, 5
    mov word ptr [write_parent_offset], di
    add di, offset fs_sector
    cmp byte ptr [di], 0
    je write_find_cluster
    cmp byte ptr [di], 0xe5
    je write_find_cluster
    inc word ptr [write_index]
    jz write_no_slot
    jmp write_find_slot
write_find_cluster:
    mov si, 2
write_free_scan:
    call fs_fat_get
    test ax, ax
    jz write_cluster_found
    inc si
    cmp si, word ptr [fs_max_cluster]
    jbe write_free_scan
write_no_slot:
    mov ax, 5
    jmp error
write_cluster_found:
    mov byte ptr [mkdir_later_failed],0
    mov word ptr [write_cluster], si
    call mkdir_seed_parent
    jc error
    mov si, word ptr [write_cluster]
    mov ax, 0xfff
    cmp byte ptr [fs_fat_bits], 16
    jne write_set_eof
    mov ax, 0xffff
write_set_eof:
    call fs_fat_set
    call mkdir_flush_allocation
    jnc mkdir_allocation_done
    mov byte ptr [mkdir_later_failed],1
mkdir_allocation_done:
    # Parent entry and FAT exist before directory initialization.
    push cs
    pop es
    mov di, offset fs_sector
    xor ax, ax
    mov cx, 256
    rep stosw
    mov di, offset fs_sector
    mov si, offset write_dot_name
    mov cx, 11
    rep movsb
    mov byte ptr [fs_sector+11], 0x10
    mov ax, word ptr [write_cluster]
    mov word ptr [fs_sector+26], ax
    mov di, offset fs_sector+32
    mov si, offset write_parent_name
    mov cx, 11
    rep movsb
    mov byte ptr [fs_sector+32+11], 0x10
    mov ax, word ptr [fs_dir_cluster]
    mov word ptr [fs_sector+32+26], ax
    mov ax,word ptr [file_clock_time]
    mov word ptr [fs_sector+22],ax
    mov word ptr [fs_sector+54],ax
    mov ax,word ptr [file_clock_date]
    mov word ptr [fs_sector+24],ax
    mov word ptr [fs_sector+56],ax
    mov ax, word ptr [write_cluster]
    call fs_cluster_lba
    mov word ptr [write_cluster_lba], ax
    mov bx, offset fs_sector
    call mkdir_write_critical
    jnc mkdir_data_done
    mov byte ptr [mkdir_later_failed],1
mkdir_data_done:
    mov di, offset fs_sector
    xor ax, ax
    mov cx, 256
    rep stosw
    mov cx, word ptr [fs_spc]
    dec cx
    jcxz write_cluster_initialized
    mov ax, word ptr [write_cluster_lba]
write_zero_rest:
    inc ax
    call mkdir_write_critical
    jnc mkdir_zero_done
    mov byte ptr [mkdir_later_failed],1
mkdir_zero_done:
    loop write_zero_rest
write_cluster_initialized:
    # Only publish the parent entry after the directory and FAT exist.
    mov ax, word ptr [write_parent_lba]
    mov bx, offset fs_sector
    call fs_read
    jc write_invalidate_read_error
    mov di, word ptr [write_parent_offset]
    add di, offset fs_sector
    add di,11
    mov ax, word ptr [write_cluster]
    mov word ptr es:[di+15], ax
    mov ax, word ptr [write_parent_lba]
    mov bx, offset fs_sector
    call mkdir_write_critical
    jc error
    mov word ptr [fs_cached_lba], 0xffff
    call disk_invalidate_free
    cmp byte ptr [mkdir_later_failed],0
    je success
    mov ax,5
    jmp error

mkdir_seed_parent:
    push cs
    pop es
    mov ax,word ptr [write_parent_lba]
    mov bx,offset fs_sector
    call fs_read
    jc mkdir_failed
    mov di,word ptr [write_parent_offset]
    add di,offset fs_sector
    push di
    xor ax,ax
    mov cx,16
    rep stosw
    pop di
    mov si,offset fs_name
    mov cx,11
    rep movsb
    mov byte ptr es:[di],0x10
    push di
    call file_clock_stamp
    pop di
    mov word ptr es:[di+11],cx
    mov word ptr es:[di+13],dx
    mov ax,word ptr [write_parent_lba]
    mov bx,offset fs_sector
mkdir_write_critical:
    call fs_write
    jnc mkdir_write_return
    push ax
    call block_directory_write_critical
    cmp al,1
    pop ax
    je mkdir_write_critical
mkdir_failed:
    mov ax,5
    stc
mkdir_write_return:
    ret
mkdir_flush_allocation:
    cmp word ptr [buffer_pool_segment],0
    je mkdir_flush_fallback
    movzx bx,byte ptr [fs_drive]
    cmp byte ptr [fq_fallback+bx],0
    jne mkdir_flush_fallback
    mov si,word ptr [write_cluster]
    call buffer_pool_fat_position
mkdir_flush_next:
    mov word ptr [data_buffer_lba],ax
    mov dl,byte ptr [fs_drive]
    mov byte ptr [data_buffer_drive],dl
    push ax
    call buffer_pool_locate
    cmp bx,0xffff
    pop ax
    je mkdir_flush_fallback
    call fq_flush_active
    jc mkdir_write_return
    inc ax
    loop mkdir_flush_next
    clc
    ret
mkdir_flush_fallback:
    call write_flush_fat_critical
    ret
write_invalidate_read_error:
    mov byte ptr [fs_loaded_drive], 0xff
write_read_error:
    mov ax, 30
    jmp error
write_invalidate_error:
    mov byte ptr [fs_loaded_drive], 0xff
write_io_error:
    mov word ptr [fs_cached_lba], 0xffff
    mov ax, 29
    cmp byte ptr [fs_io_status], 3
    jne error
    mov ax, 19
    jmp error

# AX=entry index -> AX=LBA for fs_dir_cluster; carry when out of entries.
directory_sector:
    shr ax, 4
    cmp word ptr [fs_dir_cluster], 0
    jne directory_chain_sector
    cmp ax, word ptr [fs_root_sectors]
    jae directory_sector_end
    add ax, word ptr [fs_root_start]
    clc
    ret
directory_chain_sector:
    mov cx, word ptr [fs_spc]
    dec cx
    and cx, ax
    mov word ptr [directory_within_cluster], cx
    mov cl, byte ptr [fs_cluster_shift]
    shr ax, cl
    cmp ax, word ptr [fs_max_cluster]
    jae directory_sector_end
    mov cx, ax
    mov si, word ptr [fs_dir_cluster]
    jcxz directory_sector_found
directory_sector_skip:
    call fs_fat_get
    cmp ax, 2
    jb directory_sector_end
    cmp ax, word ptr [fs_max_cluster]
    ja directory_sector_end
    mov si, ax
    loop directory_sector_skip
directory_sector_found:
    mov ax, si
    call fs_cluster_lba
    add ax, word ptr [directory_within_cluster]
    clc
    ret
directory_sector_end:
    stc
    ret

# SI=cluster, AX=new FAT entry; FAT12 preserves its adjacent packed entry.
fs_fat_set:
    call buffer_pool_invalidate_fat_entry
    push bx
    push dx
    push es
    mov es, word ptr [fs_fat_segment]
    mov bx, si
    cmp byte ptr [fs_fat_bits], 16
    je fs_fat_set_16
    shr bx, 1
    add bx, si
    add bx, word ptr [fs_fat_offset]
    mov dx, word ptr es:[bx]
    test si, 1
    jz fs_fat_set_even
    and dx, 0x000f
    shl ax, 4
    jmp fs_fat_set_store
fs_fat_set_even:
    and dx, 0xf000
fs_fat_set_store:
    or ax, dx
    mov word ptr es:[bx], ax
    jmp fs_fat_set_done
fs_fat_set_16:
    shl bx, 1
    mov word ptr es:[bx], ax
fs_fat_set_done:
    call buffer_pool_fat_changed
    pop es
    pop dx
    pop bx
    ret
write_flush_fat:
    push es
    mov es, word ptr [fs_fat_segment]
    mov ax, 1
    mov di, 2
write_fat_copy:
    mov bx, word ptr [fs_fat_offset]
    mov cx, word ptr [fs_fat_sectors]
write_fat_sector:
    call fs_write
    jc write_fat_done
    inc ax
    add bx, 512
    loop write_fat_sector
    dec di
    jnz write_fat_copy
    clc
write_fat_done:
    pop es
    ret
write_flush_fat_critical:
    mov byte ptr [fat_creation_flush],0
    jmp write_fat_critical_start
write_flush_fat_creation:
    mov byte ptr [fat_creation_flush],1
write_fat_critical_start:
    mov byte ptr [fat_creation_failed],0
    mov byte ptr [fat_primary_complete],0
    push es
    mov es, word ptr [fs_fat_segment]
    mov ax, 1
    mov di, 2
write_fat_copy_critical:
    cmp di,1
    jne write_fat_copy_state_ready
    cmp byte ptr [fat_creation_failed],0
    jne write_fat_copy_state_ready
    mov byte ptr [fat_primary_complete],1
write_fat_copy_state_ready:
    mov bx, word ptr [fs_fat_offset]
    mov cx, word ptr [fs_fat_sectors]
write_fat_sector_critical:
    call fs_write
    jnc write_fat_accepted_critical
    push ax
    mov ah,0x1b
    call block_data_critical
    cmp al,1
    je write_fat_retry_critical
    pop ax
    cmp byte ptr [fat_creation_flush],0
    je write_fat_stop_failed
    mov byte ptr [fat_creation_failed],1
    cmp di,2
    jne write_fat_creation_advance
    # A primary-copy failure must not publish the speculative released chain
    # into the mirror or leave it available to subsequent allocations.
    call write_creation_reload_fat
    jc write_fat_stop_failed
write_fat_creation_advance:
    add ax,cx
    jmp write_fat_next_copy_critical
write_fat_stop_failed:
    mov ax,83
    stc
    jmp write_fat_done_critical
write_fat_retry_critical:
    pop ax
    jmp write_fat_sector_critical
write_fat_accepted_critical:
    inc ax
    add bx, 512
    loop write_fat_sector_critical
write_fat_next_copy_critical:
    dec di
    jnz write_fat_copy_critical
    cmp byte ptr [fat_creation_failed],0
    jne write_fat_stop_failed
    clc
write_fat_done_critical:
    pop es
    ret
write_creation_reload_fat:
    pushad
    mov ax,1
    mov bx,word ptr [fs_fat_offset]
    mov cx,word ptr [fs_fat_sectors]
write_creation_reload_next:
    mov word ptr [fs_cached_lba],0xffff
    call fs_read
    jc write_creation_reload_failed
    inc ax
    add bx,512
    loop write_creation_reload_next
    popad
    clc
    ret
write_creation_reload_failed:
    popad
    stc
    ret
# Close-time FAT publication attempts each copy even if the other failed.
write_flush_fat_close:
    call fq_discard_volume
    push es
    push di
    mov byte ptr [fat_close_failed],0
    mov es,word ptr [fs_fat_segment]
    mov ax,1
    mov di,2
fat_close_copy:
    mov bx,word ptr [fs_fat_offset]
    mov cx,word ptr [fs_fat_sectors]
fat_close_sector:
    call fs_write
    jnc fat_close_accepted
    push ax
    mov ah,0x1b
    call block_data_critical
    cmp al,1
    pop ax
    je fat_close_sector
    mov byte ptr [fat_close_failed],1
    # Skip the failed copy's remainder, then attempt the next copy.
    add ax,cx
    jmp fat_close_next
fat_close_accepted:
    inc ax
    add bx,512
    loop fat_close_sector
fat_close_next:
    dec di
    jnz fat_close_copy
    pop di
    pop es
    mov byte ptr [file_fat_dirty],0
    call disk_invalidate_free
    cmp byte ptr [fat_close_failed],0
    jne fat_close_error
    clc
    ret
fat_close_error:
    mov ax,83
    stc
    ret
fat_close_failed: .byte 0
fat_creation_flush: .byte 0
fat_creation_failed: .byte 0
write_cluster_lba: .word 0
directory_within_cluster: .word 0
write_index: .word 0
write_parent_lba: .word 0
write_parent_offset: .word 0
write_cluster: .word 0
write_dot_name: .ascii ".          "
write_parent_name: .ascii "..         "

# Writable slot mapping. Grow a valid subdirectory by one zeroed cluster when
# an immediately following cluster is needed; the fixed root never grows.
directory_write_sector:
    push ax
    call directory_sector
    pop dx
    jnc directory_write_return
    cmp word ptr [fs_dir_cluster], 0
    je directory_write_full
    mov si, word ptr [fs_dir_cluster]
    call file_validate_chain
    jc directory_write_return
    mov ax, dx
    shr ax, 4
    mov cl, byte ptr [fs_cluster_shift]
    shr ax, cl
    mov cx, ax
    jcxz directory_write_bad
    mov si, word ptr [fs_dir_cluster]
directory_write_walk:
    call fs_fat_get
    call file_is_eof
    jnc directory_write_end
    mov si, ax
    loop directory_write_walk
    jmp directory_write_bad
directory_write_end:
    cmp cx, 1
    jne directory_write_bad
    mov word ptr [directory_growth_tail], si
    # MKDIR needs a second cluster for the child. Check before changing FAT.
    cmp byte ptr ss:[bp+15], 0x39
    jne directory_write_allocate
    mov si, 2
    xor bx, bx
directory_write_free:
    call fs_fat_get
    test ax, ax
    jnz directory_write_used
    inc bx
    cmp bx, 2
    jae directory_write_allocate
directory_write_used:
    inc si
    cmp si, word ptr [fs_max_cluster]
    jbe directory_write_free
    jmp directory_write_full
directory_write_allocate:
    call file_alloc_cluster
    jc directory_write_return
    test ax, ax
    jz directory_write_full
    mov word ptr [directory_growth_cluster], ax
    mov si, word ptr [directory_growth_tail]
    call fs_fat_set
    call file_flush_fat
    jc directory_write_return
    mov word ptr [fs_cached_lba], 0xffff
    mov ax, word ptr [directory_growth_cluster]
    call fs_cluster_lba
    # The first new entry is at the first sector of the new cluster.
    clc
directory_write_return:
    ret
directory_write_full:
    mov ax, 5
    stc
    ret
directory_write_bad:
    mov ax, 30
    stc
    ret
directory_growth_tail: .word 0
directory_growth_cluster: .word 0

fat_primary_complete: .byte 0

mkdir_later_failed: .byte 0
