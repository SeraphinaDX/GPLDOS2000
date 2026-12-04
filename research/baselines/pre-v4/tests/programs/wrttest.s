# SPDX-License-Identifier: GPL-3.0-only
# Shared DOS create/write/seek/truncate/alias/read-only/timestamp probe.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov al, byte ptr [0x82]
    and al, 0xdf
    cmp al, 'A'
    jb drive_ready
    cmp al, 'B'
    ja drive_ready
    mov byte ptr [name], al
    mov byte ptr [other], al
drive_ready:
    mov byte ptr [stage], 'A'
    cmp byte ptr [0x80], 2
    jb do_write
    cmp byte ptr [0x82], 'v'
    je verify_persisted
    cmp byte ptr [0x80], 4
    jb do_write
    cmp byte ptr [0x84], 'v'
    je verify_persisted
do_write:
    mov dx, offset name
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jc fail
    mov word ptr [handle], ax
    # Fill a 4096-byte buffer with the same independent offset pattern as FILE.DAT.
    mov word ptr [iterations], 18
    mov dword ptr [position], 0
write_next:
    mov eax, dword ptr [position]
    mov di, offset buffer
    mov cx, 4096
fill:
    imul edx, eax, 37
    mov ebx, eax
    shr ebx, 8
    xor edx, ebx
    mov byte ptr [di], dl
    inc di
    inc eax
    loop fill
    mov bx, word ptr [handle]
    mov dx, offset buffer
    mov cx, 4096
    mov ah, 0x40
    int 0x21
    jc fail
    cmp ax, 4096
    jne fail
    add dword ptr [position], 4096
    dec word ptr [iterations]
    jnz write_next
    mov byte ptr [stage], 'B'
    mov bx, word ptr [handle]
    xor cx, cx
    xor dx, dx
    mov ax, 0x4202
    int 0x21
    jc fail
    cmp dx, 1
    jne fail
    cmp ax, 8192
    jne fail
    mov byte ptr [stage], 'C'
    # A duplicate shares position; an independent open sees current length/data.
    mov ah, 0x45
    int 0x21
    jc fail
    mov word ptr [alias], ax
    mov bx, ax
    xor cx, cx
    mov dx, 65530
    mov ax, 0x4200
    int 0x21
    jc fail
    mov bx, word ptr [handle]
    mov dx, offset buffer
    mov cx, 20
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp ax, 20
    jne fail
    mov eax, 65530
    mov si, offset buffer
    mov cx, 20
    call check_pattern
    jc fail
    mov dx, offset name
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov word ptr [reader], ax
    mov byte ptr [stage], 'D'
    # Zero-byte write truncates at a non-cluster-aligned size.
    mov bx, word ptr [alias]
    xor cx, cx
    mov dx, 3001
    mov ax, 0x4200
    int 0x21
    jc fail
    xor cx, cx
    mov ah, 0x40
    int 0x21
    jc fail
    test ax, ax
    jnz fail
    mov ah, 0x68
    int 0x21
    jc fail
    # Reopen the independent reader: DOS implementations may cache its old size.
    mov bx, word ptr [reader]
    mov ah, 0x3e
    int 0x21
    jc fail
    mov dx, offset name
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov word ptr [reader], ax
    mov bx, ax
    xor cx, cx
    xor dx, dx
    mov ax, 0x4202
    int 0x21
    jc fail
    cmp ax, 3001
    jne fail
    test dx, dx
    jnz fail
    mov byte ptr [stage], 'E'
    # Extend through a gap and overwrite bytes across a sector boundary.
    mov bx, word ptr [handle]
    xor cx, cx
    mov dx, 5000
    mov ax, 0x4200
    int 0x21
    jc fail
    mov dx, offset marker
    mov cx, 5
    mov ah, 0x40
    int 0x21
    jc fail
    cmp ax, 5
    jne fail
    xor cx, cx
    mov dx, 510
    mov ax, 0x4200
    int 0x21
    jc fail
    mov dx, offset marker
    mov cx, 5
    mov ah, 0x40
    int 0x21
    jc fail
    cmp ax, 5
    jne fail
    mov byte ptr [stage], 'F'
    mov cx, 0x645c
    mov dx, 0x5822
    mov ax, 0x5701
    int 0x21
    jc fail
    mov ax, 0x5700
    int 0x21
    jc fail
    cmp cx, 0x645c
    jne fail
    cmp dx, 0x5822
    jne fail
    mov ah, 0x68
    int 0x21
    jc fail
    mov bx, word ptr [reader]
    mov ah, 0x3e
    int 0x21
    jc fail
    mov bx, word ptr [alias]
    mov ah, 0x3e
    int 0x21
    jc fail
    mov bx, word ptr [handle]
    mov ah, 0x3e
    int 0x21
    jc fail
    mov byte ptr [stage], 'G'
    mov dx, offset name
    mov cx, 1
    mov ax, 0x4301
    int 0x21
    jc fail
    mov ax, 0x3d02
    int 0x21
    jnc fail
    cmp ax, 5
    jne fail
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jnc fail
    cmp ax, 5
    jne fail
    mov ax, 0x4301
    int 0x21
    jc fail
    mov byte ptr [stage], 'H'
    # Creating an existing second file releases its old chain and returns size 0.
    mov dx, offset other
    mov ah, 0x3c
    int 0x21
    jc fail
    mov bx, ax
    mov dx, offset marker
    mov cx, 5
    mov ah, 0x40
    int 0x21
    jc fail
    mov ah, 0x3e
    int 0x21
    jc fail
    mov dx, offset other
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jc fail
    mov bx, ax
    mov ah, 0x3e
    int 0x21
    jc fail
verify_persisted:
    mov byte ptr [stage], 'I'
    mov dx, offset name
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov word ptr [reader], ax
    mov bx, ax
    xor cx, cx
    xor dx, dx
    mov ax, 0x4202
    int 0x21
    jc fail
    cmp ax, 5005
    jne fail
    test dx, dx
    jnz fail
    xor cx, cx
    mov dx, 510
    mov ax, 0x4200
    int 0x21
    jc fail
    mov dx, offset buffer
    mov cx, 5
    mov ah, 0x3f
    int 0x21
    jc fail
    mov si, offset buffer
    mov di, offset marker
    mov cx, 5
compare_marker:
    mov al, byte ptr [si]
    cmp al, byte ptr [di]
    jne fail
    inc si
    inc di
    loop compare_marker
    mov bx, word ptr [reader]
    mov ah, 0x3e
    int 0x21
    jc fail
    mov si, offset passed
    xor bx, bx
    jmp emit
fail:
    mov word ptr [failed_ax], ax
    mov al, byte ptr [stage]
    out 0xe9, al
    mov dx, word ptr [failed_ax]
    call debug_word
    mov si, offset failed
    mov bx, 0xff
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
.include "tests/programs/check.inc"
stage: .byte 0
handle: .word 0
alias: .word 0
reader: .word 0
iterations: .word 0
position: .long 0
name: .asciz "C:\\WRITE.DAT"
other: .asciz "C:\\ZERO.DAT"
marker: .ascii "hello"
passed: .asciz "WRTTEST PASS\r\n"
failed: .asciz "WRTTEST FAIL\r\n"
buffer: .space 4096

failed_ax: .word 0
debug_word:
    mov al, dh
    shr al, 4
    call digit
    mov al, dh
    call digit
    mov al, dl
    shr al, 4
    call digit
    mov al, dl
digit:
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe digit_out
    add al, 7
digit_out:
    out 0xe9, al
    ret
