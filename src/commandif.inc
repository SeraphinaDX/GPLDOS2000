# SPDX-License-Identifier: GPL-3.0-only
# Original IF parser and public DOS predicates. See native oracle in COMMAND.md.
builtin_if:
    call shell_redirect_cleanup
    mov word ptr [shell_saved_in],0xffff
    mov word ptr [shell_saved_out],0xffff
    mov byte ptr [if_negate],0
    mov si,word ptr [arguments]
if_condition:
    call if_skip_delimiters
    cmp byte ptr [si],0
    je if_syntax
    mov di,offset if_not_word
    call if_keyword
    jc if_check_errorlevel
    xor byte ptr [if_negate],1
    jmp if_condition
if_check_errorlevel:
    mov di,offset if_errorlevel_word
    call if_keyword
    jnc if_errorlevel
    mov di,offset if_exist_word
    call if_keyword
    jnc if_exist
    # The left operand ends at a DOS delimiter; quotes remain literal bytes.
    mov bx,si
    xor cx,cx
if_left_scan:
    mov al,byte ptr [si]
    test al,al
    jz if_syntax
    call if_delimiter
    je if_equals_scan
    inc si
    inc cx
    jmp if_left_scan
if_equals_scan:
    mov al,byte ptr [si]
    test al,al
    jz if_syntax
    inc si
    cmp al,'='
    jne if_equals_scan
    cmp byte ptr [si],'='
    jne if_syntax
    inc si
    call if_skip_delimiters
    cmp byte ptr [si],0
    je if_syntax
    mov byte ptr [if_result],1
    mov di,si
if_right_scan:
    mov al,byte ptr [si]
    test al,al
    jz if_syntax
    call if_delimiter
    je if_right_end
    inc si
    jmp if_right_scan
if_right_end:
    mov dx,si
    sub dx,di
    cmp dx,cx
    jne if_string_false
    jcxz if_string_false
if_string_compare:
    mov al,byte ptr [bx]
    cmp al,byte ptr [di]
    jne if_string_false
    inc bx
    inc di
    loop if_string_compare
    jmp if_ready
if_string_false:
    mov byte ptr [if_result],0
    jmp if_ready
if_errorlevel:
    cmp byte ptr [si],0
    je if_syntax
    xor cx,cx
if_number:
    lodsb
    test al,al
    jz if_syntax
    call if_delimiter
    je if_number_end
    # PC DOS converts the complete token modulo 256, including nondigits.
    sub al,'0'
    mov dl,al
    mov al,cl
    mov bl,10
    mul bl
    add al,dl
    mov cl,al
    jmp if_number
if_number_end:
    mov byte ptr [if_result],0
    cmp byte ptr [command_status],cl
    jb if_ready
    mov byte ptr [if_result],1
    jmp if_ready
if_exist:
    cmp byte ptr [si],0
    je if_syntax
    mov di,offset if_filename
if_file_copy:
    mov al,byte ptr [si]
    test al,al
    jz if_syntax
    call if_delimiter
    je if_file_end
    mov byte ptr [di],al
    inc di
    inc si
    jmp if_file_copy
if_file_end:
    mov byte ptr [di],0
    push si
    mov ah,0x2f
    int 0x21
    mov word ptr [if_saved_dta],bx
    mov word ptr [if_saved_dta+2],es
    mov dx,offset if_dta
    mov ah,0x1a
    int 0x21
    mov dx,offset if_filename
    mov cx,6
    mov ah,0x4e
    int 0x21
    mov byte ptr [if_result],0
    jc if_restore_dta
    mov byte ptr [if_result],1
if_restore_dta:
    push ds
    lds dx,dword ptr [if_saved_dta]
    mov ah,0x1a
    int 0x21
    pop ds
    push cs
    pop es
    pop si
if_ready:
    call if_skip_delimiters
    cmp byte ptr [si],0
    je if_syntax
    mov al,byte ptr [if_result]
    xor al,byte ptr [if_negate]
    test al,al
    jz if_done
    # Reprocess the original suffix so its redirection operators survive IF.
    mov bx,si
    sub bx,offset shell_line
    shl bx,1
    mov si,word ptr [shell_sources+bx]
    mov word ptr [if_command_source],si
    mov di,offset line
if_copy_command:
    lodsb
    stosb
    test al,al
    jnz if_copy_command
    dec di
    mov ax,word ptr [shell_input_source]
    test ax,ax
    jz if_append_output
    cmp ax,word ptr [if_command_source]
    jae if_append_output
    mov al,'<'
    stosb
    mov si,offset shell_input
    call if_append_filename
if_append_output:
    mov ax,word ptr [shell_output_source]
    test ax,ax
    jz if_command_ready
    cmp ax,word ptr [if_command_source]
    jae if_command_ready
    mov al,'>'
    stosb
    cmp byte ptr [shell_append],0
    je if_append_output_name
    stosb
if_append_output_name:
    mov si,offset shell_output
    call if_append_filename
if_command_ready:
    mov byte ptr [di],0
    push word ptr [shell_saved_in]
    push word ptr [shell_saved_out]
    call command_execute
    pop word ptr [shell_saved_out]
    pop word ptr [shell_saved_in]
if_done:
    clc
    ret
if_append_filename:
    lodsb
    test al,al
    jz if_filename_done
    stosb
    jmp if_append_filename
if_filename_done:
    ret
if_syntax:
    mov dx,offset if_syntax_text
    call directory_print_error
    jmp if_done
# Match a complete keyword and leave SI at the following operand on success.
if_keyword:
    push si
if_keyword_next:
    mov al,byte ptr [di]
    test al,al
    jz if_keyword_end
    mov ah,al
    lodsb
    call uppercase
    cmp al,ah
    jne if_keyword_failed
    inc di
    jmp if_keyword_next
if_keyword_end:
    mov al,byte ptr [si]
    test al,al
    jz if_keyword_matched
    call if_delimiter
    jne if_keyword_failed
if_keyword_matched:
    pop ax
    call if_skip_delimiters
    clc
    ret
if_keyword_failed:
    pop si
    stc
    ret
if_skip_delimiters:
    mov al,byte ptr [si]
    call if_delimiter
    jne if_delimiters_done
    inc si
    jmp if_skip_delimiters
if_delimiters_done:
    ret
if_delimiter:
    cmp al,' '
    je if_delimiter_done
    cmp al,9
    je if_delimiter_done
    cmp al,10
    je if_delimiter_done
    cmp al,'='
    je if_delimiter_done
    cmp al,','
    je if_delimiter_done
    cmp al,';'
if_delimiter_done:
    ret
if_negate: .byte 0
if_result: .byte 0
if_not_word: .asciz "NOT"
if_errorlevel_word: .asciz "ERRORLEVEL"
if_exist_word: .asciz "EXIST"
if_syntax_text: .asciz "Syntax error\r\n"
if_saved_dta: .long 0
if_command_source: .word 0
if_filename: .space 128
if_dta: .space 128
