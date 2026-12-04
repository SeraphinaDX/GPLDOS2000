# SPDX-License-Identifier: GPL-3.0-only
# Original terminal-device selection via public DOS handles and IOCTL.
builtin_ctty:
    pusha
    push es
    push cs
    pop es
    mov si,word ptr [arguments]
ctty_help_scan:
    lodsb
    test al,al
    jz ctty_parse
    cmp al,'/'
    jne ctty_help_scan
    cmp byte ptr [si],'?'
    jne ctty_help_scan
    mov dx,offset ctty_help
    jmp ctty_print_done
ctty_parse:
    mov si,word ptr [arguments]
    call if_skip_delimiters
    cmp byte ptr [si],0
    je ctty_invalid
    mov di,offset ctty_name
ctty_name_copy:
    lodsb
    test al,al
    jz ctty_name_done
    call if_delimiter
    je ctty_name_done
    stosb
    jmp ctty_name_copy
ctty_name_done:
    mov byte ptr [di],0
    dec si
    call if_skip_delimiters
    cmp byte ptr [si],0
    jne ctty_extra
    mov dx,offset ctty_name
    mov ax,0x3d02
    int 0x21
    jc ctty_invalid
    mov word ptr [ctty_handle],ax
    mov bx,ax
    mov ax,0x4400
    int 0x21
    jc ctty_close_invalid
    test dl,0x80
    jz ctty_close_invalid
    mov word ptr [ctty_device],dx
    mov dx,offset newline
    mov cx,2
    mov ah,0x40
    int 0x21
    jc ctty_close_invalid
    mov dx,word ptr [ctty_device]
    xor dh,dh
    or dl,3
    mov ax,0x4401
    int 0x21
    xor bx,bx
    mov cx,3
ctty_close_standard:
    mov ah,0x3e
    int 0x21
    inc bx
    loop ctty_close_standard
    mov bx,word ptr [ctty_handle]
    mov cx,3
ctty_duplicate:
    mov ah,0x45
    int 0x21
    loop ctty_duplicate
    mov ah,0x3e
    int 0x21
    jmp ctty_done
ctty_close_invalid:
    mov bx,word ptr [ctty_handle]
    mov ah,0x3e
    int 0x21
ctty_invalid:
    mov dx,offset ctty_invalid_text
    jmp ctty_print_done
ctty_extra:
    mov dx,offset ctty_extra_text
ctty_print_done:
    call print
ctty_done:
    pop es
    popa
    clc
    ret
ctty_handle: .word 0
ctty_device: .word 0
ctty_name: .space 128
ctty_invalid_text: .asciz "Invalid device\r\n"
ctty_extra_text: .asciz "Parse Error 1051\r\n\r\n"
ctty_help: .asciz "Changes the terminal device used to control your system.\r\n\r\nCTTY device\r\n\r\n  device   The terminal device you want to use, such as COM1.\r\n"
