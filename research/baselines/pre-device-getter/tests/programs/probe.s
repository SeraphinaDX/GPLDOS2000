# SPDX-License-Identifier: GPL-3.0-only
# Standalone COM probe of documented DOS process semantics; no kernel symbols.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    cmp sp, 0xfffe
    jne fail
    cmp word ptr [0xfffe], 0
    jne fail
    mov ax, cs
    mov bx, ds
    cmp ax, bx
    jne fail
    mov bx, es
    cmp ax, bx
    jne fail
    mov bx, ss
    cmp ax, bx
    jne fail
    cmp word ptr [0], 0x20cd
    jne fail
    add ax, 0x1000
    cmp word ptr [2], ax
    jb fail
    mov ah, 0x62
    stc
    int 0x21
    mov ax, cs
    cmp bx, ax
    jne fail
    mov es, word ptr [0x2c]
    push es
    mov ax, es
    dec ax
    mov es, ax
    cmp byte ptr es:[0], 'M'
    je env_owner
    cmp byte ptr es:[0], 'Z'
    jne fail
env_owner:
    mov ax, cs
    cmp word ptr es:[1], ax
    jne fail
    pop es
    xor si, si
    mov cx, 512
scan_env:
    cmp word ptr es:[si], 0x4150
    jne scan_env_end
    cmp word ptr es:[si+2], 0x4854
    jne scan_env_end
    cmp byte ptr es:[si+4], '='
    jne scan_env_end
    mov byte ptr [path_found], 1
scan_env_end:
    cmp word ptr es:[si], 0
    je environment_end
    inc si
    loop scan_env
    jmp fail
environment_end:
    cmp byte ptr [path_found], 1
    jne fail
    cmp word ptr es:[si+2], 1
    jne fail
    cmp byte ptr es:[si+4], 0
    je fail
    cmp byte ptr [0x80], 0
    je empty_tail
    cmp byte ptr [0x80], 6
    jne fail
    cmp word ptr [0x81], 0x6120
    jne fail
    cmp word ptr [0x83], 0x706c
    jne fail
    cmp word ptr [0x85], 0x6168
    jne fail
    cmp byte ptr [0x87], 13
    jne fail
    mov dx, offset arg_message
    mov ah, 9
    int 0x21
    jmp vectors
empty_tail:
    cmp byte ptr [0x81], 13
    jne fail
vectors:
    cmp byte ptr [0x5c], 0
    je fcb_done
    cmp byte ptr [0x5c], 1
    jne fail
    cmp word ptr [0x5d], 0x4554
    jne fail
    cmp word ptr [0x5f], 0x5453
    jne fail
    cmp word ptr [0x65], 0x4f43
    jne fail
    cmp byte ptr [0x67], 'M'
    jne fail
fcb_done:
    mov ax, 0x3560
    int 0x21
    mov word ptr [old_vector], bx
    mov word ptr [old_vector+2], es
    mov dx, offset handler
    mov ax, 0x2560
    int 0x21
    mov ax, 0x3560
    int 0x21
    cmp bx, offset handler
    jne fail
    mov ax, cs
    mov bx, es
    cmp bx, ax
    jne fail
    int 0x60
    cmp byte ptr [handled], 1
    jne fail
    push ds
    lds dx, dword ptr [old_vector]
    mov ax, 0x2560
    int 0x21
    pop ds
    mov dx, offset missing
    mov bx, offset params
    push cs
    pop es
    mov ax, cs
    mov word ptr [params+4], ax
    mov ax, 0x4b00
    int 0x21
    jnc fail
    cmp ax, 2
    jne fail
    mov dx, offset handler
    mov ax, 0x2523
    int 0x21
    mov dx, offset success_message
    mov ah, 9
    int 0x21
    mov si, offset pass_debug
    call debug
    mov ax, 0x4c2a
    int 0x21
fail:
    push cs
    pop ds
    mov si, offset fail_debug
    call debug
    mov dx, offset fail_message
    mov ah, 9
    int 0x21
    mov ax, 0x4cff
    int 0x21
handler:
    mov byte ptr cs:[handled], 1
    iret
debug:
    lodsb
    test al, al
    jz debug_done
    out 0xe9, al
    jmp debug
debug_done:
    ret
path_found: .byte 0
handled: .byte 0
old_vector: .long 0
params: .word 0, tail, 0, 0, 0, 0, 0
tail: .byte 0, 13
missing: .asciz "MISSING.COM"
success_message: .ascii "PROBE: PSP, environment, tail and vectors OK\r\n$"
arg_message: .ascii "PROBE: argument alpha OK\r\n$"
fail_message: .ascii "PROBE: FAILED\r\n$"
pass_debug: .asciz "PROBE PASS\r\n"
fail_debug: .asciz "PROBE FAIL\r\n"
# Executable bytes beyond a sector boundary test file loading, not just padding.
.space 600
