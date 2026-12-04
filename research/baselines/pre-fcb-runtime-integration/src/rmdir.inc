# SPDX-License-Identifier: GPL-3.0-only
# Remove an empty subdirectory, preserving all failure cases before unlink.
directory_remove:
    mov es, word ptr ss:[bp+16]
    mov si, word ptr ss:[bp+10]
    cmp byte ptr es:[si], 0
    je rmdir_not_directory
    call fs_name_from_path
    jc error
    cmp byte ptr [fs_is_root], 0
    je rmdir_named
    movzx bx, byte ptr [fs_path_drive]
    shl bx, 1
    cmp word ptr [cwd_clusters+bx], 0
    je rmdir_current
    jmp file_access_denied
rmdir_named:
    call fs_lookup_attributes
    jnc rmdir_found
    cmp ax, 2
    jne error
rmdir_not_directory:
    mov ax, 3
    jmp error
rmdir_found:
    test byte ptr [fs_attributes], 0x10
    jz file_access_denied
    mov ax, word ptr [fs_cluster]
    movzx bx, byte ptr [fs_path_drive]
    shl bx, 1
    cmp ax, word ptr [cwd_clusters+bx]
    je rmdir_current
    mov word ptr [rmdir_cluster], ax
    mov si, ax
    call file_validate_chain
    jc error
    mov ax, word ptr [fs_entry_lba]
    mov word ptr [rmdir_lba], ax
    mov ax, word ptr [fs_entry_offset]
    mov word ptr [rmdir_offset], ax
    mov ax, word ptr [rmdir_cluster]
    mov word ptr [fs_dir_cluster], ax
    mov word ptr [rmdir_index], 0
rmdir_scan:
    mov ax, word ptr [rmdir_index]
    call directory_sector
    jc rmdir_empty
    push cs
    pop es
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    jc write_read_error
    mov di, word ptr [rmdir_index]
    and di, 15
    shl di, 5
    add di, offset fs_sector
    cmp byte ptr [di], 0
    je rmdir_empty
    cmp byte ptr [di], 0xe5
    je rmdir_next
    # Only actual dot entries are exempt, not arbitrary dot-prefixed data.
    push di
    mov si, offset write_dot_name
    mov cx, 11
    repe cmpsb
    pop di
    je rmdir_next
    push di
    mov si, offset write_parent_name
    mov cx, 11
    repe cmpsb
    pop di
    jne file_access_denied
rmdir_next:
    inc word ptr [rmdir_index]
    jnz rmdir_scan
    jmp file_access_denied
rmdir_empty:
    mov ax, word ptr [rmdir_lba]
    mov bx, word ptr [rmdir_offset]
    call file_mark_deleted
    jc error
    mov si, word ptr [rmdir_cluster]
    call file_free_chain
    jc error
    call file_flush_fat
    jc write_invalidate_error
    jmp success
rmdir_current:
    mov ax, 16
    jmp error
rmdir_cluster: .word 0
rmdir_lba: .word 0
rmdir_offset: .word 0
rmdir_index: .word 0
