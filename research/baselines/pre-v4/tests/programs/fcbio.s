# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov al, byte ptr [0x82]
    and al, 0xdf
    cmp al, 'V'
    je verify
    mov byte ptr [stage], 'A'
    mov dx, offset input_fcb
    mov byte ptr [input_fcb+32], 1
    mov dword ptr [input_fcb+33], 0x11223344
    mov ah, 0x0f
    int 0x21
    test al, al
    jnz fail
    cmp byte ptr [input_fcb], 1
    jne fail
    cmp word ptr [input_fcb+12], 0
    jne fail
    cmp word ptr [input_fcb+14], 128
    jne fail
    cmp dword ptr [input_fcb+16], 259
    jne fail
    cmp byte ptr [input_fcb+32], 1
    jne fail
    cmp dword ptr [input_fcb+33], 0x11223344
    jne fail
    mov byte ptr [input_fcb+32], 0
    mov dx, offset buffer
    mov ah, 0x1a
    int 0x21
    mov byte ptr [stage], 'B'
    mov dx, offset input_fcb
    mov ah, 0x14
    int 0x21
    test al, al
    jnz fail
    cmp byte ptr [input_fcb+32], 1
    jne fail
    mov si, offset buffer
    mov cx, 128
    xor al, al
    call pattern
    mov ah, 0x14
    int 0x21
    test al, al
    jnz fail
    mov si, offset buffer
    mov cx, 128
    mov al, 128
    call pattern
    mov byte ptr [stage], 'C'
    mov ah, 0x14
    int 0x21
    cmp al, 3
    jne fail
    cmp byte ptr [input_fcb+32], 3
    jne fail
    cmp word ptr [buffer], 0x0100
    jne fail
    cmp byte ptr [buffer+2], 2
    jne fail
    mov si, offset buffer+3
    mov cx, 125
zero_tail:
    cmp byte ptr [si], 0
    jne fail
    inc si
    loop zero_tail
    mov ah, 0x14
    int 0x21
    cmp al, 1
    jne fail
    cmp byte ptr [input_fcb+32], 3
    jne fail
    mov byte ptr [stage], 'D'
    mov dword ptr [input_fcb+33], 1
    mov ah, 0x21
    int 0x21
    test al, al
    jnz fail
    cmp byte ptr [input_fcb+32], 1
    jne fail
    cmp dword ptr [input_fcb+33], 1
    jne fail
    mov si, offset buffer
    mov cx, 128
    mov al, 128
    call pattern
    mov word ptr [input_fcb+14], 2
    mov dword ptr [input_fcb+33], 129
    mov ah, 0x21
    int 0x21
    cmp al, 3
    jne fail
    cmp word ptr [buffer], 2
    jne fail
    cmp word ptr [input_fcb+12], 1
    jne fail
    cmp byte ptr [input_fcb+32], 1
    jne fail
    mov byte ptr [stage], 'E'
    mov word ptr [input_fcb+12], 2
    mov byte ptr [input_fcb+32], 5
    mov ah, 0x24
    int 0x21
    cmp dword ptr [input_fcb+33], 261
    jne fail
    mov ah, 0x10
    int 0x21
    test al, al
    jnz fail
    mov dx, offset size_fcb
    mov word ptr [size_fcb+14], 128
    mov ah, 0x23
    int 0x21
    test al, al
    jnz fail
    cmp dword ptr [size_fcb+33], 3
    jne fail
    mov word ptr [size_fcb+14], 1
    mov ah, 0x23
    int 0x21
    test al, al
    jnz fail
    cmp dword ptr [size_fcb+33], 259
    jne fail
    mov dx, offset missing_fcb
    mov ah, 0x0f
    int 0x21
    cmp al, 0xff
    jne fail
    # FCB opens must not consume an application JFT entry.
    mov byte ptr [stage], 'J'
    mov di, offset handles
    mov word ptr [handle_count], 0
fill_handles:
    mov dx, offset nul_name
    mov ax, 0x3d00
    int 0x21
    jc handles_full
    stosw
    inc word ptr [handle_count]
    cmp word ptr [handle_count], 32
    jae fail
    jmp fill_handles
handles_full:
    cmp ax, 4
    jne fail
    mov dx, offset input_fcb
    mov ah, 0x0f
    int 0x21
    test al, al
    jnz fail
    mov ah, 0x10
    int 0x21
    test al, al
    jnz fail
    mov si, offset handles
close_handles:
    lodsw
    mov bx, ax
    mov ah, 0x3e
    int 0x21
    jc fail
    dec word ptr [handle_count]
    jnz close_handles
    mov byte ptr [stage], 'F' 
    mov dx, offset output_fcb
    mov ah, 0x16
    int 0x21
    test al, al
    jnz fail
    cmp word ptr [output_fcb+7+14], 128
    jne fail
    mov word ptr [output_fcb+7+14], 16
    mov byte ptr [iteration], 0
write_records:
    mov al, byte ptr [iteration]
    mov di, offset buffer
    mov cx, 16
    rep stosb
    mov dx, offset output_fcb
    mov ah, 0x15
    int 0x21
    test al, al
    jnz fail
    inc byte ptr [iteration]
    cmp byte ptr [iteration], 129
    jne write_records
    mov byte ptr [stage], 'G'
    cmp word ptr [output_fcb+7+12], 1
    jne fail
    cmp byte ptr [output_fcb+7+32], 1
    jne fail
    cmp dword ptr [output_fcb+7+16], 2064
    jne fail
    mov dword ptr [output_fcb+7+33], 200
    mov di, offset buffer
    mov cx, 16
    mov al, 'Z'
    rep stosb
    mov ah, 0x22
    int 0x21
    test al, al
    jnz fail
    cmp word ptr [output_fcb+7+12], 1
    jne fail
    cmp byte ptr [output_fcb+7+32], 72
    jne fail
    cmp dword ptr [output_fcb+7+33], 200
    jne fail
    cmp dword ptr [output_fcb+7+16], 3216
    jne fail
    mov byte ptr [stage], 'H'
    mov dx, 0xfff8
    mov ah, 0x1a
    int 0x21
    mov dx, offset output_fcb
    mov ah, 0x15
    int 0x21
    cmp al, 2
    jne fail
    cmp byte ptr [output_fcb+7+32], 72
    jne fail
    mov dx, offset buffer
    mov ah, 0x1a
    int 0x21
    mov dx, offset output_fcb
    mov ah, 0x10
    int 0x21
    test al, al
    jnz fail
    mov dx, offset passed
    call emit
    mov ax, 0x4c00
    int 0x21
verify:
    mov byte ptr [stage], 'V'
    mov dx, offset output_fcb
    mov ah, 0x0f
    int 0x21
    test al, al
    jnz fail
    cmp dword ptr [output_fcb+7+16], 3216
    jne fail
    mov word ptr [output_fcb+7+14], 16
    mov dx, offset buffer
    mov ah, 0x1a
    int 0x21
    mov byte ptr [iteration], 0
verify_records:
    mov dx, offset output_fcb
    mov ah, 0x14
    int 0x21
    test al, al
    jnz fail
    mov si, offset buffer
    mov cx, 16
    mov al, byte ptr [iteration]
verify_bytes:
    cmp byte ptr [si], al
    jne fail
    inc si
    loop verify_bytes
    inc byte ptr [iteration]
    cmp byte ptr [iteration], 129
    jne verify_records
    mov dword ptr [output_fcb+7+33], 200
    mov ah, 0x21
    int 0x21
    test al, al
    jnz fail
    mov si, offset buffer
    mov cx, 16
verify_last:
    cmp byte ptr [si], 'Z'
    jne fail
    inc si
    loop verify_last
    mov ah, 0x10
    int 0x21
    test al, al
    jnz fail
    mov dx, offset verified
    call emit
    mov ax, 0x4c00
    int 0x21
pattern:
    cmp byte ptr [si], al
    jne fail
    inc si
    inc al
    loop pattern
    ret
fail:
    mov al, byte ptr [stage]
    out 0xe9, al
    mov dx, offset failed
    call emit
    mov ax, 0x4c01
    int 0x21
emit:
    mov si, dx
emit_next:
    lodsb
    test al, al
    jz emit_done
    out 0xe9, al
    jmp emit_next
emit_done:
    ret
stage: .byte '?'
iteration: .byte 0
input_fcb: .byte 0
    .ascii "FCBIN   DAT"
    .space 25
size_fcb: .byte 0
    .ascii "FCBIN   DAT"
    .space 25
missing_fcb: .byte 0
    .ascii "NOFILE  DAT"
    .space 25
output_fcb: .byte 0xff
    .space 5
    .byte 2
    .byte 0
    .ascii "FCBOUT  BIN"
    .space 25
buffer: .space 256, 0xcc
passed: .asciz "FCBIO PASS\r\n"
failed: .asciz " FCBIO FAIL\r\n"

verified: .asciz "FCBVERIFY PASS\r\n"
nul_name: .asciz "NUL"
handle_count: .word 0
handles: .space 64
