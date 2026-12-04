# SPDX-License-Identifier: GPL-3.0-only
# First-party default INT24 UI. BIOS output avoids redirected-handle recursion.
default_critical:
    pushad
    push ds
    push es
    mov bp,sp
    push cs
    pop ds
    cld
    mov si,offset critical_prefix
    call critical_print
    mov ax,word ptr ss:[bp+4]
    call hex_byte
    test byte ptr ss:[bp+33],1
    jnz critical_writing
    mov si,offset critical_reading
    jmp critical_operation
critical_writing:
    mov si,offset critical_writing_text
critical_operation:
    call critical_print
    test byte ptr ss:[bp+33],0x80
    jz critical_drive
    mov si,offset critical_device_text
    call critical_print
    mov es,word ptr ss:[bp+12]
    mov si,word ptr ss:[bp+8]
    add si,10
    mov cx,8
critical_name:
    mov al,byte ptr es:[si]
    inc si
    call putc
    loop critical_name
    jmp critical_question
critical_drive:
    mov si,offset critical_drive_text
    call critical_print
    mov al,byte ptr ss:[bp+32]
    cmp al,25
    jbe critical_drive_letter
    mov al,'?'-'A'
critical_drive_letter:
    add al,'A'
    call putc
critical_question:
    mov si,offset critical_abort_text
    call critical_print
    test byte ptr ss:[bp+33],0x10
    jz critical_no_retry
    mov si,offset critical_retry_text
    call critical_print
critical_no_retry:
    test byte ptr ss:[bp+33],0x20
    jz critical_no_ignore
    mov si,offset critical_ignore_text
    call critical_print
critical_no_ignore:
    test byte ptr ss:[bp+33],8
    jz critical_no_fail
    mov si,offset critical_fail_text
    call critical_print
critical_no_fail:
    mov al,'?'
    call putc
    # Discard typeahead only after the prompt is visible.
    pushf
    cli
    mov ax,0x40
    mov es,ax
    mov ax,word ptr es:[0x1c]
    mov word ptr es:[0x1a],ax
    popf
    mov byte ptr [console_scan],0
critical_choice:
    xor ah,ah
    int 0x16
    and al,0xdf
    cmp al,'A'
    je critical_abort_choice
    cmp al,'R'
    je critical_retry_choice
    cmp al,'I'
    je critical_ignore_choice
    cmp al,'F'
    je critical_fail_choice
critical_invalid_choice:
    mov al,7
    call putc
    jmp critical_choice
critical_abort_choice:
    mov al,2
    mov si,offset critical_abort_echo
    jmp critical_answer
critical_retry_choice:
    test byte ptr ss:[bp+33],0x10
    jz critical_invalid_choice
    mov al,1
    mov si,offset critical_retry_echo
    jmp critical_answer
critical_ignore_choice:
    test byte ptr ss:[bp+33],0x20
    jz critical_invalid_choice
    xor al,al
    mov si,offset critical_ignore_echo
    jmp critical_answer
critical_fail_choice:
    test byte ptr ss:[bp+33],8
    jz critical_invalid_choice
    mov al,3
    mov si,offset critical_fail_echo
critical_answer:
    mov byte ptr ss:[bp+32],al
    call critical_print
    # The prompt ends on a fresh line, including DOS's cooked-output column.
    mov word ptr [console_column],0
    pop es
    pop ds
    popad
    iret
critical_print:
    lodsb
    test al,al
    jz critical_print_done
    call putc
    jmp critical_print
critical_print_done:
    ret
critical_prefix: .asciz "\r\nDevice error "
critical_reading: .asciz " reading"
critical_writing_text: .asciz " writing"
critical_device_text: .asciz " device "
critical_drive_text: .asciz " drive "
critical_abort_text: .asciz "\r\nAbort"
critical_retry_text: .asciz ", Retry"
critical_ignore_text: .asciz ", Ignore"
critical_fail_text: .asciz ", Fail"
critical_abort_echo: .asciz " Abort\r\n"
critical_retry_echo: .asciz " Retry\r\n"
critical_ignore_echo: .asciz " Ignore\r\n"
critical_fail_echo: .asciz " Fail\r\n"
