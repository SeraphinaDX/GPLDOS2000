# SPDX-License-Identifier: GPL-3.0-only
# Original environment editing, staged before committing to an owned DOS block.
# Staging and owned storage leave14 bytes for environment metadata.
.equ ENVIRONMENT_STRING_LIMIT,2034
.equ ENVIRONMENT_BLOCK_PARAGRAPHS,128
.equ ENVIRONMENT_STAGE_BYTES,2048
builtin_set:
    mov byte ptr [environment_force_empty],0
environment_set:
    mov si,word ptr [arguments]
    cmp byte ptr [si],0
    je environment_list
    mov word ptr [environment_assignment],si
    xor bx,bx
    xor cx,cx
environment_parse:
    mov al,byte ptr [si]
    test al,al
    jz environment_parsed
    cmp al,'='
    jne environment_parse_next
    inc bl
    mov word ptr [environment_equals],si
    mov word ptr [environment_name_length],cx
environment_parse_next:
    inc si
    inc cx
    jmp environment_parse
environment_parsed:
    cmp bl,1
    jne environment_syntax
    cmp word ptr [environment_name_length],0
    je environment_syntax
environment_assign_ready:
    mov si,word ptr [environment_assignment]
    mov cx,word ptr [environment_name_length]
environment_uppercase:
    mov al,byte ptr [si]
    call uppercase
    mov byte ptr [si],al
    inc si
    loop environment_uppercase
    mov ax,word ptr [0x2c]
    test ax,ax
    jz environment_space
    mov es,ax
    xor bx,bx
    mov di,offset environment_stage
environment_next:
    cmp bx,0x8000
    jae environment_space
    cmp byte ptr es:[bx],0
    je environment_append
    mov si,bx
environment_find_end:
    cmp si,0x8000
    jae environment_space
    cmp byte ptr es:[si],0
    je environment_entry_end
    inc si
    jmp environment_find_end
environment_entry_end:
    inc si
    mov word ptr [environment_next_offset],si
    push di
    mov di,word ptr [environment_assignment]
    mov si,bx
    mov cx,word ptr [environment_name_length]
environment_compare:
    mov al,byte ptr es:[si]
    call uppercase
    cmp al,byte ptr [di]
    jne environment_keep
    inc si
    inc di
    loop environment_compare
    cmp byte ptr es:[si],'='
    jne environment_keep
    pop di
    jmp environment_advance
environment_keep:
    pop di
    mov si,bx
environment_copy_entry:
    cmp di,offset environment_stage+ENVIRONMENT_STRING_LIMIT-2
    jae environment_space
    mov al,byte ptr es:[si]
    inc si
    mov byte ptr [di],al
    inc di
    test al,al
    jnz environment_copy_entry
environment_advance:
    mov bx,word ptr [environment_next_offset]
    jmp environment_next
environment_append:
    mov si,word ptr [environment_equals]
    cmp byte ptr [si+1],0
    jne environment_append_value
    cmp byte ptr [environment_force_empty],0
    je environment_terminate
environment_append_value:
    mov si,word ptr [environment_assignment]
environment_copy_assignment:
    cmp di,offset environment_stage+ENVIRONMENT_STRING_LIMIT-1
    jae environment_space
    lodsb
    mov byte ptr [di],al
    inc di
    test al,al
    jnz environment_copy_assignment
environment_terminate:
    cmp di,offset environment_stage
    jne environment_extra_zero
    mov byte ptr [di],0
    inc di
environment_extra_zero:
    mov byte ptr [di],0
    inc di
    # Retain a conventional trailer; child EXEC builds its own full pathname.
    mov word ptr [di],1
    add di,2
    mov si,offset environment_shell_name
environment_copy_trailer:
    lodsb
    mov byte ptr [di],al
    inc di
    test al,al
    jnz environment_copy_trailer
    sub di,offset environment_stage
    mov word ptr [environment_bytes],di
    mov ax,word ptr [environment_owned]
    test ax,ax
    jnz environment_commit
    mov bx,ENVIRONMENT_BLOCK_PARAGRAPHS
    mov ah,0x48
    int 0x21
    jc environment_space
    mov word ptr [environment_owned],ax
environment_commit:
    mov es,ax
    xor di,di
    mov si,offset environment_stage
    mov cx,word ptr [environment_bytes]
    rep movsb
    mov ax,es
    mov word ptr [0x2c],ax
    mov byte ptr [environment_force_empty],0
    push cs
    pop es
    clc
    ret
environment_list:
    mov ax,word ptr [0x2c]
    test ax,ax
    jz environment_done
    mov es,ax
    xor di,di
environment_list_next:
    cmp di,0x8000
    jae environment_done
    cmp byte ptr es:[di],0
    je environment_done
    mov dx,di
environment_list_end:
    cmp di,0x8000
    jae environment_done
    cmp byte ptr es:[di],0
    je environment_list_print
    inc di
    jmp environment_list_end
environment_list_print:
    push ds
    push es
    pop ds
    call print
    pop ds
    mov dx,offset newline
    call print
    inc di
    jmp environment_list_next
environment_syntax:
    mov dx,offset environment_syntax_text
    jmp environment_error
environment_space:
    mov dx,offset environment_space_text
environment_error:
    call directory_print_error
environment_done:
    mov byte ptr [environment_force_empty],0
    push cs
    pop es
    clc
    ret
environment_force_empty: .byte 0
environment_owned: .word 0
environment_assignment: .word 0
environment_equals: .word 0
environment_name_length: .word 0
environment_next_offset: .word 0
environment_bytes: .word 0
environment_syntax_text: .asciz "Syntax error\r\n"
environment_space_text: .asciz "Out of environment space\r\n"
environment_shell_name: .asciz "COMMAND.COM"
environment_stage: .space ENVIRONMENT_STAGE_BYTES
