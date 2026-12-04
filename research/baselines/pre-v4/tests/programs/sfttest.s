# SPDX-License-Identifier: GPL-3.0-only
# DOS-visible structures only; no imports of implementation symbols.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov bx, 0x1000
    mov ah, 0x4a
    int 0x21
    jc fail
    cmp byte ptr [0x80], 2
    jb normal
    mov al, byte ptr [0x82]
    and al, 0xdf
    cmp al, 'C'
    je child
    cmp al, 'H'
    je capacity
normal:
    mov ah, 0x30
    int 0x21
    cmp al, 4
    jb version_ready
    mov word ptr [stride], 0x3b
version_ready:
    mov byte ptr [stage], 'A'
    mov dx, offset filename
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov word ptr [handle], ax
    mov bx, ax
    call record
    jc fail
    cmp word ptr es:[di], 1
    jne fail
    cmp dword ptr es:[di+32], 0x20544653
    jne fail
    test word ptr es:[di+5], 0x80
    jnz fail
    cmp dword ptr es:[di+17], 64
    jne fail
    cmp dword ptr es:[di+21], 0
    jne fail
    mov ax, es
    mov word ptr [entry+2], ax
    mov word ptr [entry], di
    mov bx, word ptr [handle]
    mov ax, 0x5700
    int 0x21
    jc fail
    les di, dword ptr [entry]
    cmp cx, word ptr es:[di+13]
    jne fail
    cmp dx, word ptr es:[di+15]
    jne fail
    mov byte ptr [stage], 'B' 
    mov bx, word ptr [handle]
    mov ah, 0x45
    int 0x21
    jc fail
    mov word ptr [alias], ax
    les di, dword ptr [entry]
    cmp word ptr es:[di], 2
    jne fail
    mov bx, ax
    call record
    jc fail
    cmp di, word ptr [entry]
    jne fail
    mov al, byte ptr [handle]
    mov byte ptr [child_tail+3], al
    mov ax, cs
    mov word ptr [params+4], ax
    mov es, ax
    mov dx, offset executable
    mov bx, offset params
    mov ax, 0x4b00
    int 0x21
    jc fail
    mov ah, 0x4d
    int 0x21
    test ax, ax
    jnz fail
    les di, dword ptr [entry]
    cmp word ptr es:[di], 2
    jne fail
    mov byte ptr [stage], 'C' 
    mov bx, word ptr [handle]
    xor cx, cx
    mov dx, 17
    mov ax, 0x4200
    int 0x21
    jc fail
    les di, dword ptr [entry]
    cmp dword ptr es:[di+21], 17
    jne fail
    mov bx, word ptr [alias]
    mov dx, offset buffer
    mov cx, 1
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp byte ptr [buffer], 17
    jne fail
    les di, dword ptr [entry]
    cmp dword ptr es:[di+21], 18
    jne fail
    mov byte ptr [stage], 'D'
    # Direct SFT positioning must affect DOS I/O, as on the reference.
    mov dword ptr es:[di+21], 31
    mov bx, word ptr [handle]
    mov dx, offset buffer
    mov cx, 1
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp byte ptr [buffer], 31
    jne fail
    mov byte ptr [stage], 'E'
    mov bx, word ptr [alias]
    mov ah, 0x3e
    int 0x21
    jc fail
    les di, dword ptr [entry]
    cmp word ptr es:[di], 1
    jne fail
    mov bx, word ptr [handle]
    mov ah, 0x3e
    int 0x21
    jc fail
    les di, dword ptr [entry]
    cmp word ptr es:[di], 0
    jne fail
    mov byte ptr [stage], 'F'
    mov dx, offset nul_name
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov word ptr [handle], ax
    mov bx, ax
    call record
    jc fail
    test word ptr es:[di+5], 0x80
    jz fail
    mov byte ptr [stage], 'H'
    les di, dword ptr es:[di+7]
    cmp dword ptr es:[di+10], 0x204c554e
    jne fail
    call driver_cache
    mov byte ptr [packet+2], 4
    mov word ptr [packet+18], 1
    call driver_request
    mov byte ptr [stage], 'I'
    test word ptr [packet+3], 0x8000
    jnz fail
    test word ptr [packet+3], 0x0100
    jz fail
    mov byte ptr [stage], 'J'
    cmp word ptr [packet+18], 1
    jne fail
    mov bx, word ptr [handle]
    mov ah, 0x3e
    int 0x21
    jc fail
    mov byte ptr [stage], 'G'
    xor bx, bx
    call record
    jc fail
    les di, dword ptr es:[di+7]
    cmp dword ptr es:[di+10], 0x204e4f43
    jne fail
    call driver_cache
    mov byte ptr [packet+2], 8
    mov word ptr [packet+18], 1
    mov byte ptr [buffer], '.'
    call driver_request
    test word ptr [packet+3], 0x8000
    jnz fail
    test word ptr [packet+3], 0x0100
    jz fail
    cmp word ptr [packet+18], 1
    jne fail
    mov si, offset passed
    xor bx, bx
    jmp emit
child:
    mov ah, 0x30
    int 0x21
    cmp al, 4
    jb child_version
    mov word ptr [stride], 0x3b
child_version:
    movzx bx, byte ptr [0x83]
    call record
    jc child_failed
    cmp word ptr es:[di], 4
    jne child_failed
    mov ax, 0x4c00
    int 0x21
child_failed:
    mov ax, 0x4c01
    int 0x21
capacity:
    mov byte ptr [stage], 'H'
    mov bx, 128
    mov ah, 0x67
    int 0x21
    jc fail
    mov si, offset handles
    mov word ptr [opened], 0
capacity_open:
    mov dx, offset filename
    mov ax, 0x3d00
    int 0x21
    jc capacity_full
    mov word ptr [si], ax
    add si, 2
    inc word ptr [opened]
    cmp word ptr [opened], 128
    jb capacity_open
    jmp fail
capacity_full:
    cmp ax, 4
    jne fail
    cmp word ptr [opened], 110
    jb fail
    mov si, offset handles
    mov cx, word ptr [opened]
capacity_close:
    mov bx, word ptr [si]
    mov ah, 0x3e
    int 0x21
    jc fail
    add si, 2
    loop capacity_close
    mov si, offset capacity_passed
    xor bx, bx
    jmp emit
record:
    mov ax, cs
    mov es, ax
    mov si, word ptr es:[0x34]
    mov ax, word ptr es:[0x36]
    mov es, ax
    movzx ax, byte ptr es:[bx+si]
    mov word ptr [index], ax
    mov ah, 0x52
    int 0x21
    les di, dword ptr es:[bx+4]
    mov cx, 64
record_next:
    cmp di, 0xffff
    je record_bad
    mov ax, word ptr [index]
    cmp ax, word ptr es:[di+4]
    jb record_found
    sub ax, word ptr es:[di+4]
    mov word ptr [index], ax
    les di, dword ptr es:[di]
    loop record_next
record_bad:
    stc
    ret
record_found:
    mul word ptr [stride]
    add di, 6
    add di, ax
    clc
    ret
fail:
    mov dx, word ptr [packet+3]
    call debug_word
    mov dx, word ptr [packet+18]
    call debug_word
    mov al, byte ptr [stage]
    out 0xe9, al
    mov si, offset failed
    mov bx, 1
emit:
    lodsb
    test al, al
    jz exit
    out 0xe9, al
    jmp emit
exit:
    mov al, bl
    mov ah, 0x4c
    int 0x21
filename: .asciz "SFT.DAT"
stage: .byte '?'
stride: .word 0x35
handle: .word 0
alias: .word 0
entry: .long 0
index: .word 0
buffer: .byte 0
passed: .asciz "SFTTEST PASS\r\n"
failed: .asciz "SFTTEST FAIL\r\n"

handles: .space 256
opened: .word 0

capacity_passed: .asciz "SFTCAP PASS\r\n"

driver_cache:
    mov ax, es
    mov word ptr [strategy+2], ax
    mov word ptr [interrupt+2], ax
    mov ax, word ptr es:[di+6]
    mov word ptr [strategy], ax
    mov ax, word ptr es:[di+8]
    mov word ptr [interrupt], ax
    ret
driver_request:
    mov ax, cs
    mov es, ax
    mov word ptr [packet+16], ax
    mov word ptr [packet+14], offset buffer
    mov bx, offset packet
    mov word ptr [packet+3], 0
    lcall [strategy]
    lcall [interrupt]
    ret
nul_name: .asciz "NUL"
strategy: .long 0
interrupt: .long 0
packet: .byte 26, 0, 0
    .space 23

debug_word:
    mov cx, 4
debug_digit:
    rol dx, 4
    mov al, dl
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe debug_output
    add al, 7
debug_output:
    out 0xe9, al
    loop debug_digit
    ret

executable: .asciz "SFTTEST.COM"
params: .word 0, child_tail, 0, 0, 0, 0, 0
child_tail: .byte 3
    .ascii " C"
    .byte 0, 13
