# SPDX-License-Identifier: GPL-3.0-only
# AH=29 filename parsing; record file access lives in fcbio.inc.
fcb_parse:
    mov ds, word ptr ss:[bp+16]
    mov es, word ptr ss:[bp+18]
    mov si, word ptr ss:[bp+2]
    mov di, word ptr ss:[bp]
    mov dl, byte ptr ss:[bp+14]
    xor dh, dh
    test dl, 1
    jz fcb_drive
fcb_skip:
    mov al, byte ptr [si]
    cmp al, ' '
    je fcb_skip_one
    cmp al, 9
    je fcb_skip_one
    cmp al, ','
    je fcb_skip_one
    cmp al, ';'
    je fcb_skip_one
    cmp al, '='
    jne fcb_drive
fcb_skip_one:
    inc si
    jmp fcb_skip
fcb_drive:
    mov al,byte ptr [si]
    call fcb_terminator
    jc fcb_default_drive
    cmp byte ptr [si+1], ':'
    jne fcb_default_drive
    mov al, byte ptr [si]
    cmp al,'a'
    jb fcb_drive_upper
    cmp al,'z'
    ja fcb_drive_upper
    sub al,32
fcb_drive_upper:
    sub al, 'A'-1
    mov byte ptr es:[di],al
    cmp al, 1
    jb fcb_bad_drive
    cmp al, byte ptr cs:[fs_drive_count]
    ja fcb_bad_drive
    add si, 2
    jmp fcb_name
fcb_bad_drive:
    mov dh, 0xff
    add si, 2
    jmp fcb_name
fcb_default_drive:
    test dl, 2
    jnz fcb_name
    mov byte ptr es:[di], 0
fcb_name:
    inc di
    mov cx, 8
    test dl, 4
    jz fcb_clear_name
    mov al, byte ptr [si]
    call fcb_terminator
    jc fcb_keep_name
    cmp al, '.'
    je fcb_keep_name
fcb_clear_name:
    push di
    mov al, ' '
    rep stosb
    pop di
fcb_keep_name:
    mov cx, 8
    call fcb_component
    add di, cx
    cmp byte ptr [si], '.'
    je fcb_dot
    test dl, 8
    jnz fcb_finish
    mov cx, 3
    mov al, ' '
    rep stosb
    jmp fcb_finish
fcb_dot:
    inc si
    push di
    mov cx, 3
    mov al, ' '
    rep stosb
    pop di
    mov cx, 3
    call fcb_component
fcb_finish:
    # DOS initializes current block and record size in the unopened FCB.
    mov di, word ptr ss:[bp]
    mov word ptr es:[di+12], 0
    mov word ptr es:[di+14], 0
    mov word ptr ss:[bp+2], si
    mov byte ptr ss:[bp+14], dh
    jmp success
fcb_component:
    mov al, byte ptr [si]
    cmp al, '.'
    je fcb_component_done
    call fcb_terminator
    jc fcb_component_done
    inc si
    cmp al, '*'
    je fcb_star
    cmp al, '?'
    jne fcb_upper
    cmp dh, 0xff
    je fcb_upper
    mov dh, 1
fcb_upper:
    cmp al, 'a'
    jb fcb_store
    cmp al, 'z'
    ja fcb_store
    sub al, 32
fcb_store:
    jcxz fcb_component
    stosb
    dec cx
    jmp fcb_component
fcb_star:
    cmp dh, 0xff
    je fcb_star_fill
    mov dh, 1
fcb_star_fill:
    mov al, '?'
    rep stosb
    jmp fcb_component
fcb_component_done:
    ret
fcb_terminator:
    cmp al, ' '
    jbe fcb_term_yes
    push di
    push cx
    mov di, offset fcb_terms
    mov cx, 13
fcb_term_scan:
    cmp al, byte ptr cs:[di]
    je fcb_term_found
    inc di
    loop fcb_term_scan
    pop cx
    pop di
    clc
    ret
fcb_term_found:
    pop cx
    pop di
fcb_term_yes:
    stc
    ret
fcb_terms: .ascii ":;,=+<>|/\\"

    .byte 34,91,93
