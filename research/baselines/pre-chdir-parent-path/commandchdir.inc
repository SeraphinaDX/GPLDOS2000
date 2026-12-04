# SPDX-License-Identifier: GPL-3.0-only
# Original shared CD/CHDIR handler; preserved status and measured parser messages.
builtin_cd:
    pusha
    push es
    push cs
    pop es
    mov si,word ptr [arguments]
cd_help_scan:
    lodsb
    test al,al
    jz cd_parse
    cmp al,'/'
    jne cd_help_scan
    cmp byte ptr [si],'?'
    jne cd_help_scan
    mov dx,offset cd_help
    call print
    jmp cd_done
cd_parse:
    mov si,word ptr [arguments]
    call skip_space
    mov word ptr [cd_detail],si
    cmp byte ptr [si],0
    je cd_query_current
    cmp byte ptr [si],'='
    je cd_keyword
    cmp byte ptr [si],'"'
    je cd_format
    cmp byte ptr [si],'/'
    je cd_switch
    mov di,offset dir_argument
    xor cx,cx
cd_copy:
    lodsb
    test al,al
    jz cd_copy_end
    cmp al,' '
    je cd_copy_end
    cmp al,9
    je cd_copy_end
    cmp al,'"'
    je cd_format
    cmp al,'='
    je cd_keyword
    cmp al,'/'
    je cd_switch
    cmp cx,126
    jae cd_invalid
    stosb
    inc cx
    jmp cd_copy
cd_copy_end:
    dec si
    mov byte ptr [di],0
    mov word ptr [cd_length],cx
    call skip_space
    cmp byte ptr [si],0
    jne cd_extra
    cmp cx,2
    jne cd_check_path
    cmp byte ptr [dir_argument+1],':'
    jne cd_parent
    mov al,byte ptr [dir_argument]
    call uppercase
    mov byte ptr [cwd_text],al
    sub al,'A'-1
    mov dl,al
    jmp cd_query
cd_parent:
    cmp word ptr [dir_argument],0x2e2e
    jne cd_check_path
    xor dl,dl
    mov si,offset cwd_text+3
    mov ah,0x47
    int 0x21
    jc cd_invalid
    cmp byte ptr [cwd_text+3],0
    je cd_invalid
cd_check_path:
    mov bx,word ptr [cd_length]
    cmp byte ptr [dir_argument+bx-1],'\\'
    jne cd_invoke
    cmp bx,1
    je cd_invoke
    cmp bx,3
    jne cd_invalid
    cmp byte ptr [dir_argument+1],':'
    jne cd_invalid
cd_invoke:
    mov dx,offset dir_argument
    mov ah,0x3b
    int 0x21
    jnc cd_done
    cmp ax,15
    je cd_drive_error
cd_invalid:
    mov dx,offset cd_invalid_text
    jmp cd_message
cd_query_current:
    mov ah,0x19
    int 0x21
    add al,'A'
    mov byte ptr [cwd_text],al
    xor dl,dl
cd_query:
    mov si,offset cwd_text+3
    mov ah,0x47
    int 0x21
    jc cd_drive_error
    mov dx,offset cwd_text
    call print
    mov dx,offset newline
    call print
    jmp cd_done
cd_drive_error:
    mov dx,offset erase_drive_text
    jmp cd_message
cd_extra:
    mov word ptr [cd_detail],si
    mov dx,offset directory_extra_text
    jmp cd_detail_message
cd_format:
    mov dx,offset directory_format_text
    jmp cd_detail_message
cd_switch:
    mov dx,offset cd_switch_text
    jmp cd_detail_message
cd_keyword:
    mov dx,offset cd_keyword_text
    call directory_print_error
    mov dx,offset cd_equal_text
    jmp cd_message
cd_detail_message:
    call directory_print_error
    mov dx,word ptr [cd_detail]
    mov si,dx
    xor cx,cx
cd_detail_length:
    cmp byte ptr [si],0
    je cd_detail_emit
    cmp byte ptr [si],' '
    je cd_detail_emit
    cmp byte ptr [si],9
    je cd_detail_emit
    inc si
    inc cx
    jmp cd_detail_length
cd_detail_emit:
    mov bx,2
    mov ah,0x40
    int 0x21
    mov dx,offset newline
cd_message:
    call directory_print_error
cd_done:
    pop es
    popa
    clc
    ret
cd_detail: .word 0
cd_length: .word 0
cd_invalid_text: .asciz "Invalid directory\r\n"
cd_switch_text: .asciz "Invalid switch -  "
cd_keyword_text: .asciz "Invalid keyword -  "
cd_equal_text: .asciz "= \r\n"
cd_help: .asciz "Displays the name of or changes the current directory.\r\n\r\nCHDIR [drive:][path]\r\nCHDIR[..]\r\nCD [drive:][path]\r\nCD[..]\r\n\r\n  ..   Specifies that you want to change to the parent directory.\r\n\r\nType CD drive: to display the current directory in the specified drive.\r\nType CD without parameters to display the current drive and directory.\r\n"
