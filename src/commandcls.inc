# SPDX-License-Identifier: GPL-3.0-only
# Original CLS using observed parser/output behavior and public device/BIOS APIs.
builtin_cls:
    pusha
    push ds
    push es
    mov si,word ptr [arguments]
    xor bx,bx
cls_scan:
    lodsb
    test al,al
    jz cls_scanned
    cmp al,'/'
    jne cls_scan
    cmp byte ptr [si],'?'
    je cls_help
    mov bl,1
    jmp cls_scan
cls_scanned:
    test bl,bl
    jnz cls_switch_error
    mov ax,0x1a00
    int 0x2f
    cmp al,0xff
    je cls_escape
    mov bx,1
    mov cx,0x037f
    mov dx,offset cls_window
    mov ax,0x440c
    int 0x21
    jc cls_device
    mov dl,byte ptr [cls_window+14]
    mov dh,byte ptr [cls_window+16]
    dec dl
    dec dh
    jmp cls_text
cls_device:
    mov bx,1
    mov ax,0x4400
    int 0x21
    jc cls_escape
    test dl,0x80
    jz cls_escape
    test dl,0x10
    jz cls_escape
    mov ah,0x0f
    int 0x10
    cmp al,3
    jbe cls_dimensions
    cmp al,7
    je cls_dimensions
    xor ah,ah
    int 0x10
    jmp cls_done
cls_dimensions:
    push ds
    mov ax,0x40
    mov ds,ax
    mov dx,word ptr [0x4a]
    dec dl
    mov dh,byte ptr [0x84]
    pop ds
    test dh,dh
    jnz cls_text
    mov dh,25
cls_text:
    push dx
    xor bx,bx
    mov ah,0x0b
    int 0x10
    pop dx
    xor cx,cx
    mov bx,0x0700
    mov ax,0x0600
    int 0x10
    mov ah,0x0f
    int 0x10
    xor dx,dx
    mov ah,2
    int 0x10
    jmp cls_done
cls_escape:
    mov si,offset cls_escape_bytes
    mov cx,4
cls_escape_next:
    lodsb
    mov dl,al
    mov ah,6
    int 0x21
    loop cls_escape_next
    jmp cls_done
cls_help:
    mov dx,offset cls_help_text
    call print
    jmp cls_done
cls_switch_error:
    mov dx,offset cls_switch_text
    call directory_print_error
cls_done:
    pop es
    pop ds
    popa
    clc
    ret
cls_window: .space 22
cls_escape_bytes: .byte 27,'[','2','J'
cls_help_text: .asciz "Clears the screen.\r\n\r\nCLS\r\n"
cls_switch_text: .asciz "Invalid switch\r\n"
