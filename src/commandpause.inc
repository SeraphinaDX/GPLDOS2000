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
    jne pause_single_setup
    # Keep primary cancellation on the interpreter's normal call stack.
    # Raw console input reports Ctrl-C as data, so the shell can ask Y/N without
    # terminating its process. Other redirected/device cases retain DOS input.
    xor bx,bx
    mov ax,0x4400
    int 0x21
    jc pause_read
    and dx,0x90
    cmp dx,0x90
    jne pause_read
    mov bx,1
    mov ax,0x4400
    int 0x21
    jc pause_read
    and dx,0x90
    cmp dx,0x90
    jne pause_read
    mov dl,0xff
    mov ax,0x0c06
    int 0x21
    jnz pause_primary_key
pause_primary_poll:
    mov dl,0xff
    mov ah,6
    int 0x21
    jz pause_primary_poll
pause_primary_key:
    cmp al,3
    jne pause_primary_ordinary
    cmp byte ptr [batch_active],0
    jne pause_primary_batch_break
    mov dx,offset pause_direct_break
    call print
    jmp pause_primary_finish
pause_primary_batch_break:
    mov dx,offset pause_break_prompt
    call print
pause_primary_answer:
    mov dl,0xff
    mov ah,6
    int 0x21
    jz pause_primary_answer
    mov byte ptr [pause_answer],al
    call uppercase
    cmp al,'Y'
    je pause_primary_yes
    cmp al,'N'
    jne pause_primary_invalid
    jmp pause_primary_echo
pause_primary_yes:
    mov byte ptr [batch_cancelled],1
pause_primary_echo:
    mov dl,byte ptr [pause_answer]
    mov ah,2
    int 0x21
    cmp byte ptr [batch_cancelled],0
    je pause_primary_finish
    mov dx,offset newline
    call print
    jmp pause_primary_finish
pause_primary_invalid:
    mov dl,byte ptr [pause_answer]
    mov ah,2
    int 0x21
    mov dx,offset newline
    call print
    mov dx,offset pause_question
    call print
    jmp pause_primary_answer
pause_primary_ordinary:
    cmp byte ptr [batch_active],0
    jne pause_primary_finish
    mov dx,offset newline
    call print
pause_primary_finish:
    mov ax,0x0c00
    int 0x21
    jmp pause_newline
pause_single_setup:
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
pause_direct_break: .asciz "^C\r\n"
pause_break_prompt: .asciz "^C\r\n\r\nTerminate batch job (Y/N)?"
pause_question: .asciz "Terminate batch job (Y/N)?"
pause_answer: .byte 0
pause_prompt: .asciz "Press any key to continue . . .\r\n"
pause_help: .asciz "Suspends processing of a batch program and displays the message \"Press any\r\nkey to continue....\"\r\n\r\nPAUSE\r\n"
