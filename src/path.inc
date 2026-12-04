# SPDX-License-Identifier: GPL-3.0-only
# Canonical 8.3 paths, per-drive cwd, bounded directory-chain lookup.
path_resolve:
    mov byte ptr [fs_is_root], 0
    mov al, byte ptr [current_drive]
    cmp byte ptr es:[si+1], ':'
    jne path_drive_ready
    mov al, byte ptr es:[si]
    and al, 0xdf
    sub al, 'A'
    add si, 2
path_drive_ready:
    cmp al, byte ptr [fs_drive_count]
    jae path_bad_drive
    call fs_media_check
    mov byte ptr [fs_path_drive], al
    mov di, offset path_canonical
    cmp byte ptr es:[si], '\\'
    je path_absolute
    movzx bx, al
    shl bx, 6
    add bx, offset cwd_paths
path_copy_cwd:
    mov al, byte ptr [bx]
    inc bx
    test al, al
    jz path_input
    mov byte ptr [di], al
    inc di
    jmp path_copy_cwd
path_absolute:
    inc si
path_input:
    mov word ptr [path_input_left], 64
path_next_component:
    mov bx, offset path_component
    xor cx, cx
path_component_char:
    dec word ptr [path_input_left]
    js path_bad
    mov al, byte ptr es:[si]
    inc si
    test al, al
    jz path_component_end
    cmp al, '\\'
    je path_component_end
    cmp cx, 12
    jae path_bad
    cmp al, 'a'
    jb path_component_store
    cmp al, 'z'
    ja path_component_store
    sub al, 32
path_component_store:
    mov byte ptr [bx], al
    inc bx
    inc cx
    jmp path_component_char
path_component_end:
    mov byte ptr [bx], 0
    mov byte ptr [path_separator], al
    test cx, cx
    jz path_component_done
    cmp byte ptr [path_component], '.'
    jne path_append
    cmp cx, 1
    je path_component_done
    cmp cx, 2
    jne path_append
    cmp byte ptr [path_component+1], '.'
    jne path_append
path_pop:
    cmp di, offset path_canonical
    je path_bad
path_pop_scan:
    dec di
    cmp byte ptr [di], '\\'
    je path_component_done
    cmp di, offset path_canonical
    jne path_pop_scan
    jmp path_component_done
path_append:
    cmp di, offset path_canonical
    je path_append_name
    cmp di, offset path_canonical+63
    jae path_bad
    mov byte ptr [di], '\\'
    inc di
path_append_name:
    mov bx, offset path_component
path_append_char:
    mov al, byte ptr [bx]
    inc bx
    test al, al
    jz path_component_done
    cmp di, offset path_canonical+63
    jae path_bad
    mov byte ptr [di], al
    inc di
    jmp path_append_char
path_component_done:
    cmp byte ptr [path_separator], 0
    jne path_next_component
    mov byte ptr [di], 0
    mov word ptr [fs_dir_cluster], 0
    mov word ptr [path_cursor], offset path_canonical
    cmp di, offset path_canonical
    jne path_walk
    mov byte ptr [fs_is_root], 1
    mov di, offset fs_name
    mov cx, 11
path_root_name:
    mov byte ptr [di], ' '
    inc di
    loop path_root_name
    clc
    ret
path_walk:
    mov si, word ptr [path_cursor]
    mov di, offset path_component
path_walk_copy:
    lodsb
    test al, al
    jz path_walk_component
    cmp al, '\\'
    je path_walk_component
    mov byte ptr [di], al
    inc di
    jmp path_walk_copy
path_walk_component:
    mov byte ptr [di], 0
    mov word ptr [path_cursor], si
    mov byte ptr [path_separator], al
    mov byte ptr [fs_pattern_mode], 0
    test al, al
    jnz path_walk_parse
    mov al, byte ptr [path_wildcards]
    mov byte ptr [fs_pattern_mode], al
path_walk_parse:
    push cs
    pop es
    mov si, offset path_component
    call fs_component_parse
    jc path_walk_error
    cmp byte ptr [path_separator], 0
    je path_done
    call fs_lookup_attributes
    jc path_parent_error
    test byte ptr [fs_attributes], 0x10
    jz path_parent_error
    mov ax, word ptr [fs_cluster]
    cmp ax, 2
    jb path_parent_error
    cmp ax, word ptr [fs_max_cluster]
    ja path_parent_error
    mov word ptr [fs_dir_cluster], ax
    jmp path_walk
path_walk_error:
    cmp byte ptr [path_separator], 0
    jne path_parent_error
    ret
path_parent_error:
    mov ax, 3
    stc
    ret
path_done:
    clc
    ret
path_bad_drive:
    mov ax, 15
    stc
    ret
path_bad:
    mov ax, 3
    stc
    ret

# Resolve a path to a directory, yielding AX=cluster (0=root).
path_directory:
    call fs_name_from_path
    jc path_directory_done
    cmp byte ptr [fs_is_root], 0
    jne path_directory_root
    call fs_lookup_attributes
    jc path_parent_error
    test byte ptr [fs_attributes], 0x10
    jz path_parent_error
    mov ax, word ptr [fs_cluster]
    clc
path_directory_done:
    ret
path_directory_root:
    mov al, byte ptr [fs_path_drive]
    call fs_select_drive
    jc path_directory_done
    xor ax, ax
    ret

# AH3B spelling constraints that canonicalization would otherwise erase.
# ES:SI input is unchanged; root/drive-root and terminal parent separators are
# valid, while empty/drive-only and ordinary terminal separators fail with3.
path_validate_chdir:
    mov di,si
    xor cx,cx
path_chdir_tail:
    mov al,byte ptr es:[di]
    test al,al
    jz path_chdir_tail_ready
    inc di
    inc cx
    cmp cx,128
    jae path_bad
    jmp path_chdir_tail
path_chdir_tail_ready:
    jcxz path_bad
    cmp cx,2
    jne path_chdir_separator
    cmp byte ptr es:[si+1],':'
    je path_bad
path_chdir_separator:
    cmp byte ptr es:[di-1],'\\'
    jne path_chdir_valid
    cmp cx,1
    je path_chdir_valid
    cmp cx,3
    jne path_chdir_parent
    cmp byte ptr es:[si+1],':'
    je path_chdir_valid
path_chdir_parent:
    cmp cx,3
    jb path_bad
    cmp word ptr es:[di-3],0x2e2e
    jne path_bad
    cmp cx,3
    je path_chdir_valid
    cmp byte ptr es:[di-4],'\\'
    je path_chdir_valid
    cmp byte ptr es:[di-4],':'
    jne path_bad
path_chdir_valid:
    clc
    ret

# BX=drive index -> SI=cwd path; DI=CDS record; AX/BX scratch.
path_drive_addresses:
    mov si, bx
    shl si, 6
    add si, offset cwd_paths
    imul di, bx, 81
    add di, offset sysvars_cds
    ret
cwd_paths: .space 64*FS_MAX_DRIVES
cwd_clusters: .space 2*FS_MAX_DRIVES
fs_is_root: .byte 0
path_wildcards: .byte 0
path_separator: .byte 0
path_input_left: .word 0
path_cursor: .word 0
path_component: .space 14
path_canonical: .space 64
