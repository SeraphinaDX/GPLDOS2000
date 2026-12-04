# SPDX-License-Identifier: GPL-3.0-only
# Original FOR controller using public DOS search services.
builtin_for:
    cmp byte ptr [for_active],0
    jne for_nested
    call shell_redirect_cleanup
    mov word ptr [shell_saved_in],0xffff
    mov word ptr [shell_saved_out],0xffff
    mov si,word ptr [arguments]
    mov bx,si
for_help_scan:
    lodsb
    test al,al
    jz for_parse
    cmp al,'/'
    jne for_help_scan
    cmp byte ptr [si],'?'
    jne for_help_scan
    mov dx,offset for_help
    call print
    clc
    ret
for_parse:
    mov si,bx
    call if_skip_delimiters
    lodsb
    cmp al,'%'
    jne for_syntax
    lodsb
    test al,al
    jz for_syntax
    mov byte ptr [for_variable],al
    mov al,byte ptr [si]
    call if_delimiter
    jne for_syntax
    call if_skip_delimiters
    mov di,offset for_in
    call if_keyword
    jc for_syntax
    lodsb
    cmp al,'('
    jne for_syntax
    mov di,offset for_list
for_copy_list:
    lodsb
    test al,al
    jz for_syntax
    cmp al,')'
    je for_list_ready
    stosb
    jmp for_copy_list
for_list_ready:
    mov byte ptr [di],0
    cmp byte ptr [for_list],0
    je for_empty_done
    mov al,byte ptr [si]
    call if_delimiter
    jne for_syntax
    call if_skip_delimiters
    mov di,offset for_do
    call if_keyword
    jc for_syntax
    cmp byte ptr [si],0
    je for_syntax
    # Copy the original body, retaining redirection for each iteration.
    mov bx,si
    sub bx,offset shell_line
    shl bx,1
    mov si,word ptr [shell_sources+bx]
    mov di,offset for_body
for_copy_body:
    lodsb
    stosb
    test al,al
    jnz for_copy_body
    mov byte ptr [for_active],1
    mov byte ptr [for_abort],0
    mov word ptr [for_next],offset for_list
    mov ah,0x2f
    int 0x21
    mov word ptr [for_saved_dta],bx
    mov word ptr [for_saved_dta+2],es
for_next_item:
    push cs
    pop es
    mov si,word ptr [for_next]
    call if_skip_delimiters
    cmp byte ptr [si],0
    je for_finish
    mov di,offset for_item
    mov byte ptr [for_wild],0
    mov word ptr [for_prefix_length],0
for_copy_item:
    lodsb
    test al,al
    jz for_item_end
    call if_delimiter
    je for_item_end
    stosb
    cmp al,'*'
    je for_is_wild
    cmp al,'?'
    jne for_path_separator
for_is_wild:
    mov byte ptr [for_wild],1
for_path_separator:
    cmp al,'\\'
    je for_prefix
    cmp al,':'
    jne for_copy_item
for_prefix:
    mov ax,di
    sub ax,offset for_item
    mov word ptr [for_prefix_length],ax
    jmp for_copy_item
for_item_end:
    dec si
    mov word ptr [for_next],si
    mov byte ptr [di],0
    cmp byte ptr [for_wild],0
    jne for_find_first
    mov si,offset for_item
    mov di,offset for_value
for_literal_copy:
    lodsb
    stosb
    test al,al
    jnz for_literal_copy
    call for_execute_body
    cmp byte ptr [for_abort],0
    jne for_finish
    cmp byte ptr [goto_scanning],0
    jne for_finish
    cmp byte ptr [quit],0
    jne for_finish
    jmp for_next_item
for_find_first:
    call for_set_dta
    mov dx,offset for_item
    xor cx,cx
    mov ah,0x4e
    int 0x21
    jc for_next_item
for_found:
    push cs
    pop es
    mov si,offset for_item
    mov di,offset for_value
    mov cx,word ptr [for_prefix_length]
    rep movsb
    mov si,offset for_dta+30
for_found_copy:
    lodsb
    stosb
    test al,al
    jnz for_found_copy
    call for_execute_body
    cmp byte ptr [for_abort],0
    jne for_finish
    cmp byte ptr [goto_scanning],0
    jne for_finish
    cmp byte ptr [quit],0
    jne for_finish
    call for_set_dta
    mov ah,0x4f
    int 0x21
    jnc for_found
    jmp for_next_item
for_finish:
    mov byte ptr [for_active],0
    push ds
    mov dx,word ptr [for_saved_dta]
    mov ds,word ptr [for_saved_dta+2]
    mov ah,0x1a
    int 0x21
    pop ds
    clc
    ret
for_set_dta:
    mov dx,offset for_dta
    mov ah,0x1a
    int 0x21
    ret
for_execute_body:
    push cs
    pop es
    mov si,offset for_body
    mov di,offset line
for_expand_next:
    lodsb
    test al,al
    jz for_expand_done
    cmp al,'%'
    jne for_expand_literal
    mov ah,byte ptr [for_variable]
    cmp byte ptr [si],ah
    jne for_expand_literal
    inc si
    push si
    mov si,offset for_value
for_expand_value:
    lodsb
    test al,al
    jz for_expand_value_done
    call for_put
    jc for_expand_overflow
    jmp for_expand_value
for_expand_value_done:
    pop si
    jmp for_expand_next
for_expand_literal:
    call for_put
    jc for_body_overflow
    jmp for_expand_next
for_expand_done:
    mov byte ptr [di],0
    push word ptr [shell_saved_in]
    push word ptr [shell_saved_out]
    call command_execute
    pop word ptr [shell_saved_out]
    pop word ptr [shell_saved_in]
    ret
for_expand_overflow:
    pop si
for_body_overflow:
    mov dx,offset batch_long_text
    call directory_print_error
    ret
for_put:
    cmp di,offset line+127
    jae for_put_full
    stosb
    clc
    ret
for_put_full:
    stc
    ret
for_syntax:
    mov dx,offset if_syntax_text
    call directory_print_error
for_empty_done:
    clc
    ret
for_nested:
    mov byte ptr [for_abort],1
    mov dx,offset for_nested_text
    call directory_print_error
    clc
    ret
# A called batch owns its own FOR state. Save an active caller in DOS memory,
# avoiding additional large frames on COMMAND's bounded stack.
for_suspend:
    xor ax,ax
    cmp byte ptr [for_active],0
    je for_suspend_done
    mov bx,(for_context_end-for_context+15)/16
    mov ah,0x48
    int 0x21
    jc for_suspend_failed
    mov es,ax
    xor di,di
    mov si,offset for_context
    mov cx,for_context_end-for_context
    rep movsb
    mov byte ptr [for_active],0
    push cs
    pop es
for_suspend_done:
    clc
    ret
for_suspend_failed:
    mov byte ptr [for_abort],1
    stc
    ret
for_resume:
    test ax,ax
    jz for_resume_done
    push ds
    push ax
    mov ds,ax
    push cs
    pop es
    xor si,si
    mov di,offset for_context
    mov cx,for_context_end-for_context
    rep movsb
    pop ax
    pop ds
    mov es,ax
    mov ah,0x49
    int 0x21
    push cs
    pop es
for_resume_done:
    ret
for_context:
for_active: .byte 0
for_abort: .byte 0
for_variable: .byte 0
for_wild: .byte 0
for_next: .word 0
for_prefix_length: .word 0
for_saved_dta: .long 0
for_in: .asciz "IN"
for_do: .asciz "DO"
for_nested_text: .asciz "FOR cannot be nested\r\n"
for_list: .space 128
for_body: .space 128
for_item: .space 128
for_value: .space 144
for_dta: .space 128
for_context_end:
for_help: .asciz "Runs a specified command for each file in a set of files.\r\n\r\nFOR %variable IN (set) DO command [command-parameters]\r\n\r\n  %variable  Specifies a replaceable parameter.\r\n  (set)      Specifies a set of one or more files.  Wildcards may be used.\r\n  command    Specifies the command to carry out for each file.\r\n  command-parameters\r\n             Specifies parameters or switches for the specified command.\r\n\r\nTo use the FOR command in a batch program, specify %%variable instead of\r\n%variable.\r\n"
