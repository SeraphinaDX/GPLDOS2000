# SPDX-License-Identifier: GPL-3.0-only
# FCB rename templates use '?' to retain a position of the matched 8.3 name.
fcb_rename:
    call fcb_patternname
    jc fcb_failed
    les si, dword ptr [fcb_user]
    add si, 17
    mov di, offset fcb_rename_template
    mov cx, 11
fcb_rename_copy_template:
    mov al, byte ptr es:[si]
    inc si
    mov byte ptr [di], al
    inc di
    loop fcb_rename_copy_template
    mov ax, word ptr [fcb_path]
    mov word ptr [fcb_rename_target], ax
    mov eax, dword ptr [dta]
    mov dword ptr [fcb_rename_dta], eax
    mov word ptr [dta], offset fcb_rename_search
    mov word ptr [dta+2], ds
    mov byte ptr [fcb_rename_count], 0
    mov dx, offset fcb_path
    movzx cx, byte ptr [fcb_attribute]
    mov ah, 0x4e
    int 0x21
    jc fcb_rename_finish
fcb_rename_match:
    test byte ptr [fcb_rename_search+21], 0x18
    jnz fcb_rename_next
    # Preserve the source's padded name before the mutation changes fs_sector.
    mov si, word ptr [search_entry]
    add si, offset fs_sector
    mov di, offset fcb_rename_raw
    mov bx, offset fcb_rename_template
    mov cx, 11
fcb_rename_substitute:
    mov al, byte ptr [bx]
    cmp al, '?'
    jne fcb_rename_literal
    mov al, byte ptr [si]
fcb_rename_literal:
    mov byte ptr [di], al
    inc si
    inc di
    inc bx
    loop fcb_rename_substitute
    push ds
    pop es
    mov si, offset fcb_rename_raw
    mov bx, offset fcb_rename_target+2
    mov cx, 8
    call fcb_path_component
    jc fcb_rename_next
    cmp bx, offset fcb_rename_target+2
    je fcb_rename_next
    mov byte ptr [bx], '.'
    inc bx
    mov cx, 3
    call fcb_path_component
    jc fcb_rename_next
    cmp byte ptr [bx-1], '.'
    jne fcb_rename_terminate
    dec bx
fcb_rename_terminate:
    mov byte ptr [bx], 0
    mov si, offset fcb_rename_search+30
    mov di, offset fcb_path+2
fcb_rename_source:
    lodsb
    mov byte ptr [di], al
    inc di
    test al, al
    jnz fcb_rename_source
    push ds
    pop es
    mov dx, offset fcb_path
    mov di, offset fcb_rename_target
    mov ah, 0x56
    mov byte ptr [fcb_rename_active], 1
    int 0x21
    mov byte ptr [fcb_rename_active], 0
    jc fcb_rename_abort
    mov byte ptr [fcb_rename_count], 1
fcb_rename_next:
    mov ah, 0x4f
    int 0x21
    jnc fcb_rename_match
    jmp fcb_rename_finish
fcb_rename_abort:
    mov byte ptr [fcb_rename_count], 0
fcb_rename_finish:
    mov eax, dword ptr [fcb_rename_dta]
    mov dword ptr [dta], eax
    cmp byte ptr [fcb_rename_count], 0
    je fcb_failed
    jmp fcb_ok
fcb_rename_template: .space 11
fcb_rename_raw: .space 11
fcb_rename_target: .space 16
fcb_rename_search: .space 43
fcb_rename_dta: .long 0
fcb_rename_count: .byte 0
fcb_rename_active: .byte 0
