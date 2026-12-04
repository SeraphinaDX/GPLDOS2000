# SPDX-License-Identifier: GPL-3.0-only
# Original REN/RENAME handler using the public FCB rename service.
builtin_rename:
    push bp
    push es
    push cs
    pop es
    mov byte ptr [rename_restore],0
    mov byte ptr [rename_count],0
    mov si,word ptr [arguments]
rename_help_scan:
    lodsb
    test al,al
    jz rename_parse_start
    cmp al,'/'
    jne rename_help_scan
    cmp byte ptr [si],'?'
    jne rename_help_scan
    mov dx,offset rename_help_text
    call print
    jmp rename_done
rename_parse_start:
    mov si,word ptr [arguments]
rename_parse:
    call skip_space
    cmp byte ptr [si],0
    je rename_parsed
    mov word ptr [rename_detail],si
    cmp byte ptr [si],','
    je rename_spaced_separator
    cmp byte ptr [si],';'
    je rename_quote
    cmp byte ptr [si],'/'
    je rename_switch
    cmp byte ptr [rename_count],2
    jae rename_extra
    mov di,offset dir_argument
    cmp byte ptr [rename_count],0
    je rename_copy_start
    mov di,offset rename_target
rename_copy_start:
    xor cx,cx
rename_copy:
    lodsb
    test al,al
    jz rename_copy_end
    cmp al,' '
    je rename_copy_end
    cmp al,9
    je rename_copy_end
    cmp al,'/'
    je rename_copy_end
    cmp al,','
    je rename_separator_end
    cmp al,';'
    je rename_separator_end
    cmp al,'='
    je rename_keyword
    cmp al,'"'
    je rename_quote
    cmp cx,125
    jae rename_bad_name
    call uppercase
    stosb
    inc cx
    jmp rename_copy
rename_spaced_separator:
    cmp byte ptr [rename_count],1
    jne rename_missing
    cmp byte ptr [si-1],' '
    je rename_skip_separator
    cmp byte ptr [si-1],9
    jne rename_missing
rename_skip_separator:
    inc si
    jmp rename_parse
rename_copy_end:
    dec si
rename_separator_end:
    mov byte ptr [di],0
    inc byte ptr [rename_count]
    jmp rename_parse
rename_parsed:
    cmp byte ptr [rename_count],2
    jne rename_missing
    cmp byte ptr [rename_target+1],':'
    je rename_invalid_parameter
    mov si,offset rename_target
rename_target_scan:
    lodsb
    test al,al
    jz rename_source_check
    cmp al,'\\'
    je rename_bad_name
    jmp rename_target_scan
rename_source_check:
    mov dx,offset dir_argument
    mov ax,0x4300
    int 0x21
    jc rename_resolve
    test cx,0x10
    jnz rename_directory
rename_resolve:
    call dir_resolve
    jc rename_done
    mov al,byte ptr [dir_drive]
    add al,'A'
    mov byte ptr [rename_old_cwd],al
    mov word ptr [rename_old_cwd+1],0x5c3a
    mov dl,byte ptr [dir_drive]
    inc dl
    mov si,offset rename_old_cwd+3
    mov ah,0x47
    int 0x21
    jc rename_api_error
    mov dx,offset dir_path
    mov ah,0x3b
    int 0x21
    jc rename_api_error
    mov byte ptr [rename_restore],1
    mov di,offset rename_fcb
    mov cx,37
    xor al,al
    rep stosb
    mov si,offset dir_mask
    mov di,offset rename_fcb
    mov ax,0x2901
    int 0x21
    mov al,byte ptr [dir_drive]
    inc al
    mov byte ptr [rename_fcb],al
    mov si,offset rename_target
    mov di,offset rename_fcb+16
    mov ax,0x2901
    int 0x21
    cmp byte ptr [rename_fcb+17],' '
    je rename_blank_target
    mov dx,offset rename_fcb
    mov ah,0x17
    int 0x21
    cmp al,0xff
    jne rename_done
    call erase_get_error
rename_api_error:
    cmp ax,2
    je rename_duplicate
    cmp ax,5
    je rename_duplicate
    cmp ax,18
    je rename_duplicate
    call erase_report_error
    jmp rename_done
rename_blank_target:
    mov dx,offset erase_path_text
    jmp rename_message
rename_duplicate:
    mov dx,offset rename_duplicate_text
    jmp rename_message
rename_directory:
    mov dx,offset rename_directory_text
    jmp rename_message
rename_invalid_parameter:
    mov dx,offset rename_parameter_text
    jmp rename_message
rename_bad_name:
    mov dx,offset rename_filename_text
    jmp rename_message
rename_missing:
    mov dx,offset directory_missing_text
    jmp rename_message
rename_extra:
    mov dx,offset directory_extra_text
    jmp rename_detail_message
rename_switch:
    mov dx,offset erase_switch_text
    cmp byte ptr [rename_count],0
    je rename_token_message
    mov dx,offset rename_switch_text
    jmp rename_token_message
rename_detail_message:
    call directory_print_error
    mov dx,word ptr [rename_detail]
    call directory_print_error
    mov dx,offset newline
    jmp rename_message
rename_quote:
    # Preserve the token's original case and spelling in parser diagnostics.
    mov dx,offset directory_format_text
    cmp byte ptr [rename_count],0
    je rename_quote_prefix
    mov dx,offset rename_format_text
rename_quote_prefix:
    jmp rename_token_message
rename_keyword:
    mov dx,offset rename_keyword_text
    cmp byte ptr [rename_count],0
    je rename_token_message
    mov dx,offset rename_keyword_single_text
rename_token_message:
    call directory_print_error
    mov si,word ptr [rename_detail]
    mov di,offset rename_target
rename_quote_copy:
    lodsb
    test al,al
    jz rename_quote_end
    cmp al,' '
    je rename_quote_end
    cmp al,9
    je rename_quote_end
    stosb
    jmp rename_quote_copy
rename_quote_end:
    test al,al
    jz rename_quote_terminate
    mov al,' '
    stosb
rename_quote_terminate:
    mov byte ptr [di],0
    mov dx,offset rename_target
    call directory_print_error
    mov dx,offset newline
rename_message:
    call directory_print_error
rename_done:
    cmp byte ptr [rename_restore],0
    je rename_return
    mov dx,offset rename_old_cwd
    mov ah,0x3b
    int 0x21
rename_return:
    pop es
    pop bp
    clc
    ret
rename_count: .byte 0
rename_restore: .byte 0
rename_detail: .word 0
rename_fcb: .space 37
rename_target: .space 128
rename_old_cwd: .space 128
rename_duplicate_text: .asciz "Duplicate file name or file not found\r\n"
rename_directory_text: .asciz "Invalid path or file name\r\n"
rename_parameter_text: .asciz "Invalid parameter\r\n"
rename_filename_text: .asciz "Invalid filename or file not found\r\n"
rename_format_text: .asciz "Parameter format not correct - "
rename_keyword_text: .asciz "Invalid keyword -  "
rename_keyword_single_text: .asciz "Invalid keyword - "
rename_switch_text: .asciz "Invalid switch - "
rename_help_text: .asciz "Renames a file or files.\r\n\r\nRENAME [drive:][path]filename1 filename2\r\nREN [drive:][path]filename1 filename2\r\n\r\nNote that you cannot specify a new drive or path for your destination file.\r\n\r\nUse MOVE to move files from one directory to another, or to rename a directory.\r\n"
