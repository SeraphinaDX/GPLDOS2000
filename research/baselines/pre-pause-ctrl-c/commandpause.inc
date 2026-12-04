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
    mov ax,0x0c08
    int 0x21
    mov ax,0x0c00
    int 0x21
    mov dx,offset newline
    call print
    clc
    ret
pause_prompt: .asciz "Press any key to continue . . .\r\n"
pause_help: .asciz "Suspends processing of a batch program and displays the message \"Press any\r\nkey to continue....\"\r\n\r\nPAUSE\r\n"
