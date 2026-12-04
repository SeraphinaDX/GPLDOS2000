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
    # PC DOS FCB rename permits read-only files; handle rename stays separate.
    cmp byte ptr [fcb_rename_active], 0
    je fm_denied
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
    call file_mutation_source
    jc error
    mov si, word ptr [fs_cluster]
    call file_validate_chain
    jc error
    mov word ptr [unlink_cluster], si
    mov ax, word ptr [fs_entry_lba]
    mov bx, word ptr [fs_entry_offset]
    call file_mark_deleted
    jc error
    mov si, word ptr [unlink_cluster]
    call file_free_chain
    jc error
    call file_flush_fat
    jc write_invalidate_error
    jmp success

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
    call fs_write
    jc write_io_error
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
    call fs_write
    jc write_io_error
    mov ax, word ptr [rename_old_lba]
    mov bx, word ptr [rename_old_offset]
    call file_mark_deleted
    jc rename_move_failed
rename_committed:
    cmp byte ptr [rename_reset_cwd], 0
    je success
    movzx bx, byte ptr [rename_drive]
    mov si, bx
    shl si, 1
    mov word ptr [cwd_clusters+si], 0
    call path_drive_addresses
    mov byte ptr [si], 0
    mov word ptr [di+0x49], 0
    mov byte ptr [di+3], 0
    jmp success
rename_move_failed:
    # Best-effort rollback if removing the original entry fails. Power-loss
    # atomicity and failed rollback still require filesystem recovery support.
    push ax
    mov ax, word ptr [rename_new_lba]
    mov bx, word ptr [rename_new_offset]
    call file_mark_deleted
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
