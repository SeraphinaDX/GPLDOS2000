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
    mov byte ptr [shell_redirect_stage],0
    mov word ptr [command_gap_count],0
    mov word ptr [shell_input_source],0
    mov word ptr [shell_output_source],0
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
.ifdef COMMAND_BUILD
    call shell_record_source
.endif
    stosb
    jmp shell_redirect_char
shell_redirect_input:
.ifdef COMMAND_BUILD
    lea dx,[si-1]
    mov word ptr [shell_input_source],dx
.endif
    mov bx, offset shell_input
    jmp shell_redirect_filename
shell_redirect_output:
.ifdef COMMAND_BUILD
    lea dx,[si-1]
    mov word ptr [shell_output_source],dx
.endif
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
.ifdef COMMAND_BUILD
    call shell_record_source
.endif
    stosb
    clc
    ret
shell_redirect_bad:
    stc
    ret
shell_redirect_attach:
    cmp byte ptr [shell_input], 0
    je shell_redirect_open_output
.ifdef COMMAND_BUILD
    mov byte ptr [shell_redirect_stage],1
.endif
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
.ifdef COMMAND_BUILD
    mov byte ptr [shell_redirect_stage],2
.endif
    mov bx, 1
    mov ah, 0x45
    int 0x21
    jc shell_redirect_return
    mov word ptr [shell_saved_out], ax
    mov dx, offset shell_output
    cmp byte ptr [shell_append], 0
    je shell_redirect_create
.ifdef COMMAND_BUILD
    mov byte ptr [shell_redirect_stage],3
    mov ax,0x3d02
.else
    mov ax, 0x3d01
.endif
    int 0x21
    jnc shell_redirect_seek
.ifdef COMMAND_BUILD
    cmp ax,5
    je shell_redirect_bad
.else
    cmp ax, 2
    jne shell_redirect_bad
.endif
shell_redirect_create:
.ifdef COMMAND_BUILD
    mov byte ptr [shell_redirect_stage],2
    mov dx,offset shell_output
.endif
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jc shell_redirect_return
    jmp shell_redirect_dup_out
shell_redirect_seek:
    mov bx, ax
.ifdef COMMAND_BUILD
    # Character streams have no trailing disk byte to inspect.
    mov ax,0x4400
    int 0x21
    jc shell_redirect_seek_error
    test dl,0x80
    jnz shell_redirect_seeked
    mov cx,0xffff
    mov dx,0xffff
    mov ax,0x4202
    int 0x21
    jc shell_redirect_seek_error
    mov cx,1
    mov dx,offset shell_append_byte
    mov ah,0x3f
    int 0x21
    jc shell_redirect_seek_error
    test ax,ax
    jz shell_redirect_seek_start
    cmp byte ptr [shell_append_byte],0x1a
    jne shell_redirect_seeked
    mov cx,0xffff
    mov dx,0xffff
    mov ax,0x4201
    int 0x21
    jnc shell_redirect_seeked
    jmp shell_redirect_seek_error
shell_redirect_seek_start:
    xor cx,cx
    xor dx,dx
    mov ax,0x4200
    int 0x21
    jnc shell_redirect_seeked
.else
    xor cx, cx
    xor dx, dx
    mov ax, 0x4202
    int 0x21
    jnc shell_redirect_seeked
.endif
shell_redirect_seek_error:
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
    jc shell_redirect_return
shell_redirect_attached:
.ifdef COMMAND_BUILD
    mov byte ptr [shell_redirect_stage],0
.endif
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
.ifdef COMMAND_BUILD
shell_redirect_stage: .byte 0
shell_append_byte: .byte 0
shell_record_source:
    push bx
    push dx
    mov bx,di
    sub bx,offset shell_line
    shl bx,1
    lea dx,[si-1]
    mov word ptr [shell_sources+bx],dx
    pop dx
    pop bx
    ret
shell_sources: .space 256
shell_input_source: .word 0
shell_output_source: .word 0
shell_line: .space 128
shell_input: .space 128
shell_output: .space 128
.else
shell_line: .space 80
shell_input: .space 80
shell_output: .space 80
.endif
shell_saved_in: .word 0xffff
shell_saved_out: .word 0xffff
shell_append: .byte 0
shell_quoted: .byte 0
