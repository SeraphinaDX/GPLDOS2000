# SPDX-License-Identifier: GPL-3.0-only
# Independent DOS API probe, shared without modification with the IBM reference.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov bx, 0x1000
    mov ah, 0x4a
    int 0x21
    jc fail
    mov dx, offset missing
    mov ax, 0x3d00
    int 0x21
    jnc fail
    cmp ax, 2
    jne fail
    mov dx, offset filename
    mov ax, 0x3d03
    int 0x21
    jnc fail
    cmp ax, 12
    jne fail
    mov dx, offset filename
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov word ptr [primary], ax
    mov bx, ax
    mov ax, 0x4400
    int 0x21
    jc fail
    test dl, 0x80
    jnz fail
    mov dx, offset buffer
    mov cx, 3
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp ax, 3
    jne fail
    xor eax, eax
    mov cx, 3
    mov si, offset buffer
    call check_pattern
    jc fail
    mov bx, word ptr [primary]
    mov ah, 0x45
    int 0x21
    jc fail
    mov word ptr [duplicate], ax
    mov bx, ax
    xor cx, cx
    xor dx, dx
    mov ax, 0x4201
    int 0x21
    jc fail
    cmp ax, 3
    jne fail
    test dx, dx
    jnz fail
    mov dx, offset buffer
    mov cx, 7
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp ax, 7
    jne fail
    mov eax, 3
    mov cx, 7
    mov si, offset buffer
    call check_pattern
    jc fail
    mov bx, word ptr [primary]
    mov cx, word ptr [duplicate]
    mov ah, 0x46
    int 0x21
    jc fail
    mov ah, 0x3e
    int 0x21
    jc fail
    mov bx, word ptr [duplicate]
    mov dx, offset buffer
    mov cx, 1
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp ax, 1
    jne fail
    cmp byte ptr [buffer], 114
    jne fail
    xor cx, cx
    mov dx, 65530
    mov ax, 0x4200
    int 0x21
    jc fail
    mov dx, offset buffer
    mov cx, 20
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp ax, 20
    jne fail
    mov eax, 65530
    mov cx, 20
    mov si, offset buffer
    call check_pattern
    jc fail
    mov bx, word ptr [duplicate]
    xor cx, cx
    xor dx, dx
    mov ax, 0x4201
    int 0x21
    jc fail
    cmp dx, 1
    jne fail
    cmp ax, 14
    jne fail
    xor cx, cx
    xor dx, dx
    mov ax, 0x4202
    int 0x21
    jc fail
    cmp dx, 1
    jne fail
    cmp ax, 4501
    jne fail
    mov cx, 0xffff
    mov dx, 0xfff9
    mov ax, 0x4202
    int 0x21
    jc fail
    mov byte ptr [buffer+7], 0x55
    mov dx, offset buffer
    mov cx, 20
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp ax, 7
    jne fail
    cmp byte ptr [buffer+7], 0x55
    jne fail
    mov eax, 70030
    mov cx, 7
    mov si, offset buffer
    call check_pattern
    jc fail
    mov bx, word ptr [duplicate]
    mov dx, offset buffer
    mov cx, 1
    mov ah, 0x3f
    int 0x21
    jc fail
    test ax, ax
    jnz fail
    mov cx, 0x8000
    xor dx, dx
    mov ax, 0x4200
    int 0x21
    jc fail
    test ax, ax
    jnz fail
    cmp dx, 0x8000
    jne fail
    mov dx, offset buffer
    mov cx, 1
    mov ah, 0x3f
    int 0x21
    jc fail
    test ax, ax
    jnz fail
    mov ax, 0x4203
    int 0x21
    jnc fail
    cmp ax, 1
    jne fail
    # A separately opened file has its own position.
    mov dx, offset filename
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov bx, ax
    mov dx, offset buffer
    mov cx, 1
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp byte ptr [buffer], 0
    jne fail
    mov ah, 0x3e
    int 0x21
    jc fail
    mov dx, offset filename
    mov ax, 0x3d80
    int 0x21
    jc fail
    mov byte ptr [tail+3], al
    mov bx, word ptr [duplicate]
    mov byte ptr [tail+2], bl
    mov ax, cs
    mov word ptr [params+4], ax
    call run_child
    jc fail
    call run_child
    jc fail
    # Zero-byte file and zero-length read.
    mov dx, offset emptyname
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov bx, ax
    mov dx, offset buffer
    mov cx, 1
    mov ah, 0x3f
    int 0x21
    jc fail
    test ax, ax
    jnz fail
    xor cx, cx
    mov ah, 0x3f
    int 0x21
    jc fail
    test ax, ax
    jnz fail
    mov ah, 0x3e
    int 0x21
    jc fail
    # NUL read/write, STDOUT device info, raw output (including a dollar sign).
    mov dx, offset nulname
    mov ax, 0x3d02
    int 0x21
    jc fail
    mov bx, ax
    mov word ptr [nulhandle], ax
    mov dx, offset buffer
    mov cx, 1
    mov ah, 0x3f
    int 0x21
    jc fail
    test ax, ax
    jnz fail
    mov ah, 0x40
    int 0x21
    jc fail
    cmp ax, 1
    jne fail
    mov bx, 1
    mov ax, 0x4400
    int 0x21
    jc fail
    test dl, 0x80
    jz fail
    mov ah, 0x45
    int 0x21
    jc fail
    mov word ptr [saved_stdout], ax
    mov bx, word ptr [nulhandle]
    mov cx, 1
    mov ah, 0x46
    int 0x21
    jc fail
    mov bx, 1
    mov dx, offset hidden
    mov cx, hidden_end-hidden
    mov ah, 0x40
    int 0x21
    jc fail
    cmp ax, hidden_end-hidden
    jne fail
    mov bx, word ptr [saved_stdout]
    mov cx, 1
    mov ah, 0x46
    int 0x21
    jc fail
    mov ah, 0x3e
    int 0x21
    jc fail
    mov bx, word ptr [nulhandle]
    mov ah, 0x3e
    int 0x21
    jc fail
    mov bx, 1
    mov dx, offset write_message
    mov cx, write_end-write_message
    mov ah, 0x40
    int 0x21
    jc fail
    cmp ax, write_end-write_message
    jne fail
    mov bx, 0xffff
    mov ah, 0x3e
    int 0x21
    jnc fail
    cmp ax, 6
    jne fail
    mov si, offset pass_debug
    xor bx, bx
    jmp finish
run_child:
    mov bx, word ptr [duplicate]
    xor cx, cx
    mov dx, 65530
    mov ax, 0x4200
    int 0x21
    jc run_done
    push cs
    pop es
    mov bx, offset params
    mov dx, offset childname
    mov ax, 0x4b00
    int 0x21
    jc run_done
    mov ah, 0x4d
    int 0x21
    test ax, ax
    jnz run_bad
    mov bx, word ptr [duplicate]
    xor cx, cx
    xor dx, dx
    mov ax, 0x4201
    int 0x21
    jc run_done
    cmp dx, 1
    jne run_bad
    cmp ax, 3
    jne run_bad
    clc
run_done:
    ret
run_bad:
    stc
    ret
fail:
    mov si, offset fail_debug
    mov bx, 0xff
finish:
    lodsb
    test al, al
    jz exit
    out 0xe9, al
    jmp finish
exit:
    mov al, bl
    mov ah, 0x4c
    int 0x21
.include "tests/programs/check.inc"
primary: .word 0
duplicate: .word 0
nulhandle: .word 0
saved_stdout: .word 0
params: .word 0, tail, 0, 0, 0, 0, 0
tail: .byte 3, ' ', 0, 0, 13
filename: .asciz "a:\\FILE.DAT"
missing: .asciz "MISSING.DAT"
emptyname: .asciz "EMPTY.DAT"
nulname: .asciz "NUL"
childname: .asciz "FHCHILD.COM"
pass_debug: .asciz "FILEIO PASS\r\n"
fail_debug: .asciz "FILEIO FAIL\r\n"
hidden: .ascii "THIS MUST NOT APPEAR"
hidden_end:
write_message: .ascii "FILEIO raw $ output OK\r\n"
write_end:
buffer: .space 512
