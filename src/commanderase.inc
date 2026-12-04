# SPDX-License-Identifier: GPL-3.0-only
# Original ERASE implementation. Mutations use the public FCB delete API.
builtin_erase:
    push bp
    push es
    push cs
    pop es
    mov byte ptr [erase_prompt],0
    mov byte ptr [erase_have_path],0
    mov byte ptr [erase_restore_cwd],0
    mov byte ptr [erase_restore_dta],0
    mov byte ptr [erase_reparse],0
    mov si,word ptr [arguments]
erase_help_scan:
    lodsb
    test al,al
    jz erase_initial_fcb
    cmp al,'/'
    jne erase_help_scan
    cmp byte ptr [si],'?'
    jne erase_help_scan
    mov dx,offset erase_help_text
    call print
    jmp erase_done
erase_initial_fcb:
    mov di,offset erase_fcb
    mov cx,37
    xor al,al
    rep stosb
    mov si,word ptr [arguments]
    call skip_space
    cmp byte ptr [si],'/'
    jne erase_first_name
    inc si
erase_first_name:
    mov di,offset erase_fcb
    mov ax,0x2901
    int 0x21
    mov si,word ptr [arguments]
erase_parse:
    call skip_space
    cmp byte ptr [si],0
    je erase_parse_done
    mov word ptr [erase_detail],si
    cmp byte ptr [si],'/'
    je erase_switch
    cmp byte ptr [erase_have_path],0
    jne erase_extra
    mov byte ptr [erase_have_path],1
    mov di,offset dir_argument
    xor cx,cx
erase_path_copy:
    lodsb
    test al,al
    jz erase_path_end
    cmp al,' '
    je erase_path_end
    cmp al,9
    je erase_path_end
    cmp al,'/'
    je erase_path_end
    cmp al,'"'
    je erase_format
    cmp al,'\\'
    jne erase_path_byte
    mov byte ptr [erase_reparse],1
erase_path_byte:
    cmp cx,125
    jae erase_format
    call uppercase
    stosb
    inc cx
    jmp erase_path_copy
erase_path_end:
    mov byte ptr [di],0
    dec si
    jmp erase_parse
erase_switch:
    inc si
    lodsb
    call uppercase
    cmp al,'P'
    jne erase_bad_switch
    cmp byte ptr [erase_prompt],0
    jne erase_bad_switch
    mov byte ptr [erase_prompt],1
    cmp byte ptr [si],0
    je erase_parse
    cmp byte ptr [si],' '
    je erase_parse
    cmp byte ptr [si],9
    je erase_parse
    jmp erase_bad_switch
erase_parse_done:
    cmp byte ptr [erase_have_path],0
    je erase_missing
    cmp byte ptr [dir_argument+1],':'
    jne erase_resolve
    cmp byte ptr [dir_argument+2],0
    je erase_not_found
erase_resolve:
    call dir_resolve
    jc erase_done
    mov al,byte ptr [dir_drive]
    add al,'A'
    mov byte ptr [erase_old_cwd],al
    mov word ptr [erase_old_cwd+1],0x5c3a
    mov dl,byte ptr [dir_drive]
    inc dl
    mov si,offset erase_old_cwd+3
    mov ah,0x47
    int 0x21
    jc erase_path_error
    mov byte ptr [erase_restore_cwd],1
    mov dx,offset dir_path
    mov ah,0x3b
    int 0x21
    jc erase_path_error
    cmp dword ptr [dir_mask],0x002a2e2a
    jne erase_maybe_reparse
    mov byte ptr [erase_reparse],1
erase_maybe_reparse:
    cmp byte ptr [erase_reparse],0
    je erase_ready
    mov al,byte ptr [dir_drive]
    inc al
    mov byte ptr [erase_fcb],al
    mov si,offset dir_mask
    mov di,offset erase_fcb
    mov ax,0x2902
    int 0x21
erase_ready:
    cmp byte ptr [erase_prompt],0
    jne erase_find_start
    mov si,offset erase_fcb+1
    mov cx,11
erase_all_test:
    lodsb
    cmp al,'?'
    jne erase_delete_pattern
    loop erase_all_test
erase_all_prompt:
    mov dx,offset erase_all_text
    call print
    mov word ptr [erase_line],120
    mov dx,offset erase_line
    mov ax,0x0c0a
    int 0x21
    cmp byte ptr [erase_line+1],0
    je erase_all_prompt
    mov al,byte ptr [erase_line+2]
    call uppercase
    cmp al,'N'
    je erase_done
    push ax
    mov dx,offset newline
    call print
    pop ax
    cmp al,'Y'
    jne erase_all_prompt
erase_delete_pattern:
    mov dx,offset erase_fcb
    mov ah,0x13
    int 0x21
    cmp al,0xff
    je erase_fcb_error
    jmp erase_done
erase_find_start:
    mov ah,0x2f
    int 0x21
    mov word ptr [erase_old_dta],bx
    mov word ptr [erase_old_dta+2],es
    push cs
    pop es
    mov byte ptr [erase_restore_dta],1
    mov dx,offset erase_dta
    mov ah,0x1a
    int 0x21
    mov dx,offset erase_fcb
    mov ah,0x11
    int 0x21
    cmp al,0xff
    je erase_fcb_error
    mov dx,offset newline
    call print
erase_file_prompt:
    mov dx,offset dir_path
    call print
    mov si,dx
erase_parent_end:
    lodsb
    test al,al
    jnz erase_parent_end
    cmp byte ptr [si-2],'\\'
    je erase_print_name
    mov al,'\\'
    call output_byte
erase_print_name:
    mov si,offset erase_dta+1
    mov cx,8
erase_name_byte:
    lodsb
    cmp al,' '
    je erase_extension
    push cx
    push si
    call output_byte
    pop si
    pop cx
    loop erase_name_byte
erase_extension:
    mov si,offset erase_dta+9
    cmp byte ptr [si],' '
    je erase_question
    mov al,'.'
    call output_byte
    mov cx,3
erase_extension_byte:
    lodsb
    cmp al,' '
    je erase_question
    push cx
    push si
    call output_byte
    pop si
    pop cx
    loop erase_extension_byte
erase_question:
    mov dx,offset erase_question_text
    call print
    mov ax,0x0c01
    int 0x21
    push ax
    mov dx,offset newline
    call print
    pop ax
    call uppercase
    cmp al,'N'
    je erase_next
    cmp al,'Y'
    jne erase_file_prompt
    mov dx,offset erase_dta
    mov ah,0x13
    int 0x21
    cmp al,0xff
    jne erase_next
    call erase_get_error
    push ax
    mov dx,offset newline
    call print
    pop ax
    call erase_report_error
erase_next:
    mov dx,offset erase_dta
    mov ah,0x1a
    int 0x21
    mov dx,offset erase_fcb
    mov ah,0x12
    int 0x21
    cmp al,0xff
    jne erase_file_prompt
    mov ax,0x5900
    xor bx,bx
    int 0x21
    cmp ax,18
    je erase_done
    call erase_report_error
    jmp erase_done
erase_fcb_error:
    call erase_get_error
    call erase_report_error
    jmp erase_done
erase_get_error:
    mov ax,0x5900
    xor bx,bx
    int 0x21
    cmp ax,18
    jne erase_error_return
    mov ax,2
erase_error_return:
    ret
erase_report_error:
    mov dx,offset erase_not_found_text
    cmp ax,2
    je erase_error_write
    mov dx,offset erase_path_text
    cmp ax,3
    je erase_error_write
    mov dx,offset erase_denied_text
    cmp ax,5
    je erase_error_write
    mov dx,offset erase_drive_text
    cmp ax,15
    je erase_error_write
    mov dx,offset erase_general_text
erase_error_write:
    call directory_print_error
    ret
erase_missing:
    mov dx,offset directory_missing_text
    jmp erase_message
erase_not_found:
    mov dx,offset erase_not_found_text
    jmp erase_message
erase_path_error:
    call erase_report_error
    jmp erase_done
erase_extra:
    mov dx,offset directory_extra_text
    jmp erase_detail_message
erase_format:
    mov dx,offset directory_format_text
    jmp erase_detail_message
erase_bad_switch:
    mov dx,offset erase_switch_text
erase_detail_message:
    call directory_print_error
    mov dx,word ptr [erase_detail]
    call directory_print_error
    mov dx,offset newline
erase_message:
    call directory_print_error
erase_done:
    cmp byte ptr [erase_restore_dta],0
    je erase_restore_directory
    push ds
    lds dx,dword ptr [erase_old_dta]
    mov ah,0x1a
    int 0x21
    pop ds
erase_restore_directory:
    cmp byte ptr [erase_restore_cwd],0
    je erase_return
    mov dx,offset erase_old_cwd
    mov ah,0x3b
    int 0x21
erase_return:
    pop es
    pop bp
    clc
    ret
erase_prompt: .byte 0
erase_have_path: .byte 0
erase_restore_cwd: .byte 0
erase_restore_dta: .byte 0
erase_reparse: .byte 0
erase_detail: .word 0
erase_old_dta: .long 0
erase_fcb: .space 37
erase_dta: .space 43
erase_old_cwd: .space 128
erase_line: .space 122
erase_all_text: .asciz "All files in directory will be deleted!\r\nAre you sure (Y/N)?"
erase_question_text: .asciz ",    Delete (Y/N)?"
erase_not_found_text: .asciz "File not found\r\n"
erase_path_text: .asciz "Path not found\r\n"
erase_denied_text: .asciz "Access denied\r\n"
erase_drive_text: .asciz "Invalid drive specification\r\n"
erase_general_text: .asciz "General failure\r\n"
erase_switch_text: .asciz "Invalid switch -  "
erase_help_text: .asciz "Deletes one or more files.\r\n\r\nDEL [drive:][path]filename [/P]\r\nERASE [drive:][path]filename [/P]\r\n\r\n  [drive:][path]filename  Specifies the file(s) to delete.  Specify multiple\r\n                          files by using wildcards.\r\n  /P                      Prompts for confirmation before deleting each file.\r\n"
