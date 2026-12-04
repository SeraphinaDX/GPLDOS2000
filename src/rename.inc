# SPDX-License-Identifier: GPL-3.0-only
# File rename/move, same-parent directory rename, and file unlink on supported media.
file_mutation_source:
    mov es, word ptr ss:[bp+16]
    mov si, word ptr ss:[bp+10]
    call fs_name_from_path
    jc fm_return
    cmp byte ptr [fs_is_root], 0
    jne fm_denied
    call fs_lookup_attributes
    jc fm_return
    test byte ptr [fs_attributes], 0x10
    jnz fm_directory
    test byte ptr [fs_attributes], 1
    jz fm_check_closed
    # Native AH56 permits read-only file names; deletion remains protected.
    cmp byte ptr ss:[bp+15],0x56
    jne fm_denied
fm_check_closed:
    call file_check_closed
fm_return:
    ret
fm_directory:
    cmp byte ptr ss:[bp+15], 0x56
    jne fm_directory_delete
    test byte ptr [fs_attributes], 1
    jnz fm_denied
    mov si, word ptr [fs_cluster]
    cmp si, 2
    jb directory_ancestor_bad
    call file_validate_chain
    jc fm_return
    movzx bx, byte ptr [fs_path_drive]
    shl bx, 1
    cmp si, word ptr [cwd_clusters+bx]
    je rename_current_source
    mov ax, word ptr [cwd_clusters+bx]
    call directory_forbid_ancestor
    jnc fm_return
    cmp ax, 5
    jne fm_return
    # DOS permits active-directory renames, resetting this drive to its root.
    mov byte ptr [rename_reset_cwd], 1
    clc
    ret
fm_directory_delete:
    cmp byte ptr ss:[bp+15], 0x41
    jne fm_denied
    mov ax, 2
    stc
    ret
fm_denied:
    mov ax, 5
    stc
    ret

# Refuse destructive name operations on any matching active disk SFT.
file_check_closed:
    mov di, offset sft
    mov cx, SFT_COUNT
fcc_next:
    cmp word ptr [di], 0
    je fcc_advance
    cmp byte ptr [di+13], 0
    jne fcc_advance
    mov al, byte ptr [fs_path_drive]
    cmp byte ptr [di+14], al
    jne fcc_advance
    mov ax, word ptr [fs_entry_lba]
    cmp word ptr [di+16], ax
    jne fcc_advance
    mov ax, word ptr [fs_entry_offset]
    cmp word ptr [di+18], ax
    je fm_denied
fcc_advance:
    add di, 32
    loop fcc_next
    clc
    ret

file_delete:
    mov byte ptr [delete_fat_failed],0
    call file_mutation_source
    jc error
    mov si,word ptr [fs_cluster]
    call file_validate_chain
    jc error
    mov word ptr [unlink_cluster],si
    mov ax,word ptr [fs_entry_lba]
    mov word ptr [unlink_lba],ax
    mov ax,word ptr [fs_entry_offset]
    mov word ptr [unlink_offset],ax
    call delete_stage_directory
    jc delete_cached_error
    mov si,word ptr [unlink_cluster]
    call delete_free_cached
    jc delete_cached_error
    call delete_flush_fat
    mov ax,word ptr [unlink_lba]
    mov word ptr [data_buffer_lba],ax
    mov al,byte ptr [fs_drive]
    mov byte ptr [data_buffer_drive],al
    call data_buffer_flush_one
    jc delete_cached_error
    cmp byte ptr [delete_fat_failed],0
    je success
delete_cached_error:
    mov ax,2
    jmp error

# AX=LBA, BX=entry offset. No cluster/data changes here.
file_mark_deleted:
    mov word ptr [unlink_lba], ax
    mov word ptr [unlink_offset], bx
    push cs
    pop es
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    jc file_fault_read
    mov di, word ptr [unlink_offset]
    mov byte ptr [fs_sector+di], 0xe5
    mov ax, word ptr [unlink_lba]
    call fs_write
    jc file_fault_write
    clc
    ret


delete_stage_directory:
    mov ax,word ptr [unlink_lba]
    call data_buffer_prepare
    jc delete_stage_return
    push cs
    pop es
    mov bx,offset fs_sector
    call fs_read
    jc delete_stage_return
    mov di,word ptr [unlink_offset]
    mov byte ptr [fs_sector+di],0xe5
    call data_buffer_store
    jc delete_stage_return
    push es
    call buffer_pool_locate
    mov es,word ptr [buffer_pool_segment]
    mov byte ptr es:[bx+2],1
    pop es
    clc
delete_stage_return:
    ret
delete_free_cached:
    test si,si
    jz delete_stage_return
delete_free_next:
    call fq_prepare_entry
    jnc delete_prepare_done
    cmp byte ptr [data_metadata_kind],2
    jne delete_eviction_error
    mov byte ptr [delete_fat_failed],1
delete_prepare_done:
    call fs_fat_get
    mov word ptr [ff_next_cluster],ax
    xor ax,ax
    mov byte ptr [delete_queue_mode],1
    call fs_fat_set
    jc delete_stage_return
    mov byte ptr [file_fat_dirty],1
    mov ax,word ptr [ff_next_cluster]
    call file_is_eof
    jnc delete_free_done
    mov si,ax
    jmp delete_free_next
delete_free_done:
    mov word ptr [file_alloc_hint],2
    clc
    ret
delete_queue_fat:
    pushad
    call buffer_pool_fat_position
    add ax,cx
    dec ax
delete_queue_next:
    push ax
    call data_buffer_prepare
    pop ax
    jnc delete_queue_ready
    cmp byte ptr [data_metadata_kind],2
    jne delete_queue_failed
    mov byte ptr [delete_fat_failed],1
delete_queue_ready:
    call fq_store_sector
    dec ax
    loop delete_queue_next
    popad
    clc
    ret
delete_queue_failed:
    popad
    stc
    ret
delete_queue_mode: .byte 0

delete_write_return:
    ret
delete_flush_fat:
    pusha
    push es
    cmp byte ptr [file_fat_dirty],0
    je delete_fat_complete
    cmp word ptr [buffer_pool_segment],0
    je delete_fat_fallback
    movzx bx,byte ptr [fs_drive]
    cmp byte ptr [fq_fallback+bx],0
    jne delete_fat_fallback
delete_fat_scan:
    mov es,word ptr [buffer_pool_segment]
    xor bx,bx
    mov cx,word ptr [config_buffers_setting]
    mov dl,byte ptr [fs_drive]
delete_fat_next:
    cmp dl,byte ptr es:[bx]
    jne delete_fat_advance
    cmp byte ptr es:[bx+2],2
    jne delete_fat_advance
    test byte ptr es:[bx+1],2
    jnz delete_fat_found
delete_fat_advance:
    add bx,528
    loop delete_fat_next
    jmp delete_fat_complete
delete_fat_found:
    mov ax,word ptr es:[bx+4]
    mov word ptr [data_buffer_lba],ax
    mov byte ptr [data_buffer_drive],dl
    call fq_flush_active
    jnc delete_fat_scan
    mov byte ptr [delete_fat_failed],1
    jmp delete_fat_scan
delete_fat_fallback:
    call write_flush_fat_close
    jnc delete_fat_complete
    mov byte ptr [delete_fat_failed],1
delete_fat_complete:
    call disk_invalidate_free
    pop es
    popa
    cmp byte ptr [delete_fat_failed],0
    je delete_write_return
    stc
    ret
delete_fat_failed: .byte 0

rename_mark_deleted:
    mov word ptr [unlink_lba], ax
    mov word ptr [unlink_offset], bx
    push cs
    pop es
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    jc file_fault_read
    mov di, word ptr [unlink_offset]
    mov byte ptr [fs_sector+di], 0xe5
    mov ax, word ptr [unlink_lba]
    call rename_write_critical
    ret

# Metadata Ignore is not offered. Retry repeats the unchanged staged write;
# Fail returns the measured rename error, leaving caller rollback in control.
rename_write_critical:
    call fs_write
    jnc rename_write_return
    push ax
    call block_directory_write_critical
    cmp al,1
    pop ax
    je rename_write_critical
    # Preserve critical Fail as the extended error. AH56 maps its public AX
    # separately, after the common error path records the extended status.
    mov ax,83
    stc
rename_write_return:
    ret

file_rename:
    mov byte ptr [rename_source_current], 0
    mov byte ptr [rename_reset_cwd], 0
    call file_mutation_source
    jc error
    mov al, byte ptr [fs_path_drive]
    mov byte ptr [rename_drive], al
    mov ax, word ptr [fs_entry_lba]
    mov word ptr [rename_old_lba], ax
    mov ax, word ptr [fs_entry_offset]
    mov word ptr [rename_old_offset], ax
    mov ax, word ptr [fs_dir_cluster]
    mov word ptr [rename_old_parent], ax
    # Directory guards may read ancestry sectors; reload the source record.
    push cs
    pop es
    mov ax, word ptr [rename_old_lba]
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    jc write_read_error
    mov si, word ptr [fs_entry_offset]
    add si, offset fs_sector
    mov di, offset rename_entry
    mov cx, 32
    rep movsb
    mov es, word ptr ss:[bp+18]
    mov si, word ptr ss:[bp]
    call fs_name_from_path
    jc error
    cmp byte ptr [fs_is_root], 0
    jne file_access_denied
    # Character device names cannot become disk directory entries.
    cmp dword ptr [fs_name],0x204c554e
    je file_access_denied
    # Native minimal-profile reserved ports: COM1..4 and LPT1..3.
    # Require padding after the fourth byte so COM10 remains an ordinary name.
    cmp dword ptr [fs_name+4],0x20202020
    jne rename_clock_name
    mov eax,dword ptr [fs_name]
    mov dl,byte ptr [fs_name+3]
    and eax,0x00ffffff
    cmp dl,'1'
    jb rename_clock_name
    cmp eax,0x004d4f43
    jne rename_lpt_name
    cmp dl,'4'
    jbe file_access_denied
rename_lpt_name:
    cmp eax,0x0054504c
    jne rename_clock_name
    cmp dl,'3'
    jbe file_access_denied
rename_clock_name:
    cmp dword ptr [fs_name],0x434f4c43
    jne rename_driver_name
    cmp dword ptr [fs_name+4],0x2020244b
    je file_access_denied
rename_driver_name:
    call driver_find
    jnc file_access_denied
    mov al, byte ptr [fs_path_drive]
    cmp al, byte ptr [rename_drive]
    jne rename_cross_drive
    call fs_lookup_attributes
    jnc file_access_denied
    cmp ax, 2
    jne error
    mov ax, word ptr [fs_dir_cluster]
    cmp ax, word ptr [rename_old_parent]
    je rename_same_parent
    test byte ptr [rename_entry+11], 0x10
    jnz file_access_denied
    jmp rename_move
rename_same_parent:
    cmp byte ptr [rename_source_current], 0
    je rename_parent_allowed
    mov ax, 16
    jmp error
rename_parent_allowed:
    # Same-directory rename modifies only the name, preserving entry identity.
    push cs
    pop es
    mov ax, word ptr [rename_old_lba]
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    jc write_read_error
    mov di, word ptr [rename_old_offset]
    add di, offset fs_sector
    mov si, offset fs_name
    mov cx, 11
    rep movsb
    mov ax, word ptr [rename_old_lba]
    call rename_write_critical
    jc error
    jmp rename_committed
rename_move:
    call file_empty_slot
    jc error
    mov ax, word ptr [fs_entry_lba]
    mov word ptr [rename_new_lba], ax
    mov ax, word ptr [fs_entry_offset]
    mov word ptr [rename_new_offset], ax
    push cs
    pop es
    mov ax, word ptr [rename_new_lba]
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    jc write_read_error
    mov di, word ptr [rename_new_offset]
    add di, offset fs_sector
    push di
    mov si, offset rename_entry
    mov cx, 32
    rep movsb
    pop di
    mov si, offset fs_name
    mov cx, 11
    rep movsb
    mov ax, word ptr [rename_new_lba]
    call rename_write_critical
    jc error
    mov ax, word ptr [rename_old_lba]
    mov bx, word ptr [rename_old_offset]
    call rename_mark_deleted
    jc rename_move_failed
rename_committed:
    cmp byte ptr [rename_reset_cwd], 0
    je rename_success
    movzx bx, byte ptr [rename_drive]
    mov si, bx
    shl si, 1
    mov word ptr [cwd_clusters+si], 0
    call path_drive_addresses
    mov byte ptr [si], 0
    mov word ptr [di+0x49], 0
    mov byte ptr [di+3], 0
rename_success:
    # Native file/move/directory success observations return AX=0012h.
    mov word ptr ss:[bp+14],18
    jmp success
rename_move_failed:
    # Best-effort rollback if removing the original entry fails. Power-loss
    # atomicity and failed rollback still require filesystem recovery support.
    push ax
    mov ax, word ptr [rename_new_lba]
    mov bx, word ptr [rename_new_offset]
    call rename_mark_deleted
    pop ax
    jmp error
rename_cross_drive:
    mov ax, 17
    jmp error

unlink_cluster: .word 0
unlink_lba: .word 0
unlink_offset: .word 0
rename_drive: .byte 0
rename_old_lba: .word 0
rename_old_offset: .word 0
rename_old_parent: .word 0
rename_new_lba: .word 0
rename_new_offset: .word 0
rename_entry: .space 32


# AX=starting directory, SI=forbidden ancestor. CF/error 5 if it contains SI;
# error 30 for corrupt ancestry. Root terminates the bounded parent walk.
directory_forbid_ancestor:
    mov cx, word ptr [fs_max_cluster]
directory_ancestor_next:
    test ax, ax
    jz directory_ancestor_ok
    cmp ax, si
    je fm_denied
    cmp ax, 2
    jb directory_ancestor_bad
    cmp ax, word ptr [fs_max_cluster]
    ja directory_ancestor_bad
    call fs_cluster_lba
    push cs
    pop es
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    jc file_fault_read
    cmp word ptr [fs_sector+32], 0x2e2e
    jne directory_ancestor_bad
    cmp byte ptr [fs_sector+34], ' '
    jne directory_ancestor_bad
    test byte ptr [fs_sector+43], 0x10
    jz directory_ancestor_bad
    mov ax, word ptr [fs_sector+58]
    loop directory_ancestor_next
directory_ancestor_bad:
    mov ax, 30
    stc
    ret
directory_ancestor_ok:
    clc
    ret

rename_reset_cwd: .byte 0

rename_source_current: .byte 0
rename_current_source:
    mov byte ptr [rename_source_current], 1
    clc
    ret

delete_eviction_error:
    stc
    ret
