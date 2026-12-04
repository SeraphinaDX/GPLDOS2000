# SPDX-License-Identifier: GPL-3.0-only
# Original PAUSE: measured message, flushed non-echoing input and trailing CRLF.
builtin_pause:
    mov si,word ptr [arguments]
pause_help_separator:
    call skip_space
    cmp byte ptr [si],'='
    je pause_help_skip
    cmp byte ptr [si],','
    je pause_help_skip
    cmp byte ptr [si],';'
    jne pause_help_argument
pause_help_skip:
    inc si
    jmp pause_help_separator
pause_help_argument:
    cmp byte ptr [si],'/'
    jne pause_wait
    cmp byte ptr [si+1],'?'
    jne pause_wait
    add si,2
    call skip_space
    cmp byte ptr [si],0
    jne pause_wait
    mov dx,offset pause_help
    call print
    clc
    ret
pause_wait:
    mov dx,offset pause_prompt
    call print
    cmp byte ptr [single_command],0
    je pause_read
    push es
    mov ax,0x3523
    int 0x21
    mov word ptr [pause_old_break],bx
    mov word ptr [pause_old_break+2],es
    pop es
    mov dx,offset pause_cancel_single
    mov ax,0x2523
    int 0x21
pause_read:
    mov ax,0x0c08
    int 0x21
    mov ax,0x0c00
    int 0x21
    cmp byte ptr [single_command],0
    je pause_newline
    push ds
    mov dx,word ptr [pause_old_break]
    mov ax,word ptr [pause_old_break+2]
    mov ds,ax
    mov ax,0x2523
    int 0x21
    pop ds
pause_newline:
    mov dx,offset newline
    call print
    clc
    ret
pause_cancel_single:
    # /C cancellation ends the interpreter normally with its preceding status.
    # DOS process exit restores the parent vectors and releases the batch state.
    push cs
    pop ds
    mov al,byte ptr [command_status]
    mov ah,0x4c
    int 0x21
    iret
pause_old_break: .long 0
pause_prompt: .asciz "Press any key to continue . . .\r\n"
pause_help: .asciz "Suspends processing of a batch program and displays the message \"Press any\r\nkey to continue....\"\r\n\r\nPAUSE\r\n"
