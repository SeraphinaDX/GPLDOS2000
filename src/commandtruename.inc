# SPDX-License-Identifier: GPL-3.0-only
# Original TRUENAME frontend. Reuse shared diagnostic emitters without changing
# the preceding command status; DOS AH60 supplies lexical path conversion.
builtin_truename:
    pusha
    push es
    push cs
    pop es
    mov si,word ptr [arguments]
truename_help_scan:
    lodsb
    test al,al
    jz truename_parse
    cmp al,'/'
    jne truename_help_scan
    cmp byte ptr [si],'?'
    jne truename_help_scan
    mov dx,offset truename_help
    call print
    jmp cd_done
truename_parse:
    mov si,word ptr [arguments]
    call skip_space
    mov word ptr [cd_detail],si
    cmp byte ptr [si],0
    je truename_default
    cmp byte ptr [si],'='
    je cd_keyword
    cmp byte ptr [si],'"'
    je cd_format
    cmp byte ptr [si],'/'
    je cd_switch
    mov di,offset dir_argument
    xor cx,cx
truename_copy:
    lodsb
    test al,al
    jz truename_copy_end
    cmp al,' '
    je truename_copy_end
    cmp al,9
    je truename_copy_end
    cmp al,'"'
    je cd_format
    cmp al,'='
    je cd_keyword
    cmp al,'/'
    je truename_embedded_switch
    cmp cx,125
    jae truename_path_error
    stosb
    inc cx
    jmp truename_copy
truename_embedded_switch:
    dec si
    mov word ptr [cd_detail],si
    mov dx,offset truename_switch_text
    jmp cd_detail_message
truename_copy_end:
    dec si
    mov byte ptr [di],0
    call skip_space
    cmp byte ptr [si],0
    jne cd_extra
    cmp cx,2
    jne truename_drive_check
    cmp byte ptr [dir_argument+1],':'
    jne truename_drive_check
    mov word ptr [di],0x002e
    jmp truename_drive_check
truename_default:
    mov word ptr [dir_argument],0x002e
truename_drive_check:
    cmp byte ptr [dir_argument+1],':'
    jne truename_invoke
    mov al,byte ptr [dir_argument]
    call uppercase
    sub al,'A'-1
    mov dl,al
    mov si,offset cwd_text+3
    mov ah,0x47
    int 0x21
    jc cd_drive_error
truename_invoke:
    mov si,offset dir_argument
    mov di,offset truename_result
    mov ax,0x6000
    int 0x21
    jc truename_error
    mov dx,offset newline
    call print
    mov dx,offset truename_result
    call print
    mov dx,offset newline
    call print
    jmp cd_done
truename_error:
    cmp ax,3
    je truename_path_error
    mov dx,offset truename_file_text
    jmp truename_error_detail
truename_path_error:
    mov dx,offset truename_path_text
truename_error_detail:
    call directory_print_error
    mov dx,offset dir_argument
    call directory_print_error
    mov dx,offset newline
    jmp cd_message
truename_switch_text: .asciz "Invalid switch - "
truename_file_text: .asciz "File not found - "
truename_path_text: .asciz "Path not found - "
truename_help: .asciz "Returns a fully qualified filename.\r\n\r\nTRUENAME [drive:][path]filename\r\n"
truename_result: .space 134
