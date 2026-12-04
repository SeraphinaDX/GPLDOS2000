# SPDX-License-Identifier: GPL-3.0-only
# External-command file redirection; restore standard handles on every exit.
shell_exec:
    mov word ptr [shell_saved_in], 0xffff
    mov word ptr [shell_saved_out], 0xffff
    call shell_redirect_parse
    jc shell_redirect_return
    call shell_exec_command
shell_redirect_cleanup:
    pushf
    push ax
    mov bx, word ptr [shell_saved_in]
    xor cx, cx
    call shell_redirect_restore
    mov bx, word ptr [shell_saved_out]
    mov cx, 1
    call shell_redirect_restore
    pop ax
    popf
shell_redirect_return:
    ret
shell_redirect_restore:
    cmp bx, 0xffff
    je shell_redirect_restored
    mov ah, 0x46
    int 0x21
    mov ah, 0x3e
    int 0x21
shell_redirect_restored:
    ret
shell_redirect_parse:
.ifdef COMMAND_BUILD
    mov word ptr [command_gap_count],0
.endif
    push cs
    pop es
    mov byte ptr [shell_input], 0
    mov byte ptr [shell_output], 0
    mov byte ptr [shell_append], 0
    mov byte ptr [shell_quoted], 0
    mov si, offset line
    mov di, offset shell_line
shell_redirect_char:
    lodsb
    test al, al
    jz shell_redirect_end
    cmp al, '"'
    jne shell_redirect_operator
    xor byte ptr [shell_quoted], 1
shell_redirect_operator:
    cmp byte ptr [shell_quoted], 0
    jne shell_redirect_copy
    cmp al, '<'
    je shell_redirect_input
    cmp al, '>'
    je shell_redirect_output
shell_redirect_copy:
    stosb
    jmp shell_redirect_char
shell_redirect_input:
    mov bx, offset shell_input
    jmp shell_redirect_filename
shell_redirect_output:
    mov bx, offset shell_output
    cmp byte ptr [si], '>'
    jne shell_redirect_filename
    inc si
    mov byte ptr [shell_append], 1
shell_redirect_filename:
    cmp byte ptr [bx], 0
    jne shell_redirect_bad
shell_redirect_spaces:
    lodsb
    cmp al, ' '
    je shell_redirect_spaces
    cmp al, 9
    je shell_redirect_spaces
    test al, al
    jz shell_redirect_bad
    mov dx, bx
shell_redirect_name:
    cmp al, ' '
    je shell_redirect_name_end
    cmp al, 9
    je shell_redirect_name_end
    cmp al, '<'
    je shell_redirect_name_end
    cmp al, '>'
    je shell_redirect_name_end
    test al, al
    jz shell_redirect_name_end
    cmp al, '"'
    je shell_redirect_bad
    mov byte ptr [bx], al
    inc bx
    lodsb
    jmp shell_redirect_name
shell_redirect_name_end:
    cmp bx, dx
    je shell_redirect_bad
    mov byte ptr [bx], 0
    dec si
.ifdef COMMAND_BUILD
    push bx
    mov bx,word ptr [command_gap_count]
    shl bx,1
    mov word ptr [command_gaps+bx],di
    inc word ptr [command_gap_count]
    pop bx
.endif
    mov al, ' '
    stosb
    jmp shell_redirect_char
shell_redirect_end:
    stosb
    clc
    ret
shell_redirect_bad:
    stc
    ret
shell_redirect_attach:
    cmp byte ptr [shell_input], 0
    je shell_redirect_open_output
    xor bx, bx
    mov ah, 0x45
    int 0x21
    jc shell_redirect_return
    mov word ptr [shell_saved_in], ax
    mov dx, offset shell_input
    mov ax, 0x3d00
    int 0x21
    jc shell_redirect_return
    xor cx, cx
    call shell_redirect_install
    jc shell_redirect_return
shell_redirect_open_output:
    cmp byte ptr [shell_output], 0
    je shell_redirect_attached
    mov bx, 1
    mov ah, 0x45
    int 0x21
    jc shell_redirect_return
    mov word ptr [shell_saved_out], ax
    mov dx, offset shell_output
    cmp byte ptr [shell_append], 0
    je shell_redirect_create
    mov ax, 0x3d01
    int 0x21
    jnc shell_redirect_seek
    cmp ax, 2
    jne shell_redirect_bad
shell_redirect_create:
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jc shell_redirect_return
    jmp shell_redirect_dup_out
shell_redirect_seek:
    mov bx, ax
    xor cx, cx
    xor dx, dx
    mov ax, 0x4202
    int 0x21
    jnc shell_redirect_seeked
    pushf
    mov ah, 0x3e
    int 0x21
    popf
    ret
shell_redirect_seeked:
    mov ax, bx
shell_redirect_dup_out:
    mov cx, 1
    call shell_redirect_install
    ret
shell_redirect_attached:
    clc
    ret
shell_redirect_install:
    mov bx, ax
    mov ah, 0x46
    int 0x21
    pushf
    mov ah, 0x3e
    int 0x21
    popf
    ret
shell_line: .space 80
shell_input: .space 80
shell_output: .space 80
shell_saved_in: .word 0xffff
shell_saved_out: .word 0xffff
shell_append: .byte 0
shell_quoted: .byte 0
