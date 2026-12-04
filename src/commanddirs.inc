# SPDX-License-Identifier: GPL-3.0-only
# Original directory builtins using public DOS services. See COMMAND.md evidence.
builtin_md:
    mov byte ptr [directory_action],0x39
    jmp directory_command
builtin_rd:
    mov byte ptr [directory_action],0x3a
directory_command:
    mov si,word ptr [arguments]
    cmp byte ptr [si],0
    je directory_missing
    mov word ptr [directory_path],si
directory_scan:
    mov al,byte ptr [si]
    test al,al
    jz directory_invoke
    cmp al,'"'
    je directory_format
    cmp al,' '
    je directory_separator
    cmp al,9
    je directory_separator
    inc si
    jmp directory_scan
directory_separator:
    mov di,si
    call skip_space
    cmp byte ptr [si],0
    jne directory_extra
    mov byte ptr [di],0
directory_invoke:
    mov dx,word ptr [directory_path]
    mov ah,byte ptr [directory_action]
    int 0x21
    jnc directory_done
    cmp byte ptr [directory_action],0x39
    jne directory_remove_error
    mov dx,word ptr [directory_path]
    mov ax,0x4300
    int 0x21
    jc directory_create_error
    test cx,0x10
    jz directory_create_error
    mov dx,offset directory_exists_text
    jmp directory_message
directory_create_error:
    mov dx,offset directory_create_text
    jmp directory_message
directory_remove_error:
    mov dx,offset directory_remove_text
    jmp directory_message
directory_missing:
    mov dx,offset directory_missing_text
    jmp directory_message
directory_extra:
    mov word ptr [directory_detail],si
    mov dx,offset directory_extra_text
    jmp directory_detail_message
directory_format:
    mov ax,word ptr [directory_path]
    mov word ptr [directory_detail],ax
    mov dx,offset directory_format_text
directory_detail_message:
    call directory_print_error
    mov dx,word ptr [directory_detail]
    call directory_print_error
    mov dx,offset newline
directory_message:
    call directory_print_error
directory_done:
    clc
    ret
directory_print_error:
    pusha
    mov si,dx
    xor cx,cx
directory_error_length:
    cmp byte ptr [si],0
    je directory_error_write
    inc si
    inc cx
    jmp directory_error_length
directory_error_write:
    mov bx,2
    mov ah,0x40
    int 0x21
    popa
    ret
directory_action: .byte 0
directory_path: .word 0
directory_detail: .word 0
directory_missing_text: .asciz "Required parameter missing\r\n"
directory_exists_text: .asciz "Directory already exists\r\n"
directory_create_text: .asciz "Unable to create directory\r\n"
directory_remove_text: .asciz "Invalid path, not directory,\r\nor directory not empty\r\n"
directory_extra_text: .asciz "Too many parameters - "
directory_format_text: .asciz "Parameter format not correct -  "
