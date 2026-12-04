# SPDX-License-Identifier: GPL-3.0-only
# Original BREAK/VERIFY implementation using public DOS flag services.
builtin_break:
    mov byte ptr [onoff_service],0
    jmp onoff_command
builtin_verify:
    mov byte ptr [onoff_service],1
onoff_command:
    # Help takes precedence over an ON/OFF operand.
    mov si,word ptr [arguments]
onoff_help_scan:
    lodsb
    test al,al
    jz onoff_parse
    cmp al,'/'
    jne onoff_help_scan
    cmp byte ptr [si],'?'
    je onoff_help
    jmp onoff_help_scan
onoff_parse:
    mov si,word ptr [arguments]
    call skip_space
    cmp byte ptr [si],'='
    jne onoff_argument
    inc si
    call skip_space
onoff_argument:
    cmp byte ptr [si],0
    je onoff_query
    lodsb
    call uppercase
    cmp al,'O'
    jne onoff_invalid
    lodsb
    call uppercase
    mov bl,1
    cmp al,'N'
    je onoff_end_word
    cmp al,'F'
    jne onoff_invalid
    lodsb
    call uppercase
    cmp al,'F'
    jne onoff_invalid
    xor bl,bl
onoff_end_word:
    call skip_space
    cmp byte ptr [si],','
    jne onoff_end_space
    inc si
onoff_end_space:
    call skip_space
    cmp byte ptr [si],0
    jne onoff_invalid
    cmp byte ptr [onoff_service],0
    jne onoff_verify_set
    mov dl,bl
    mov ax,0x3301
    int 0x21
    jmp onoff_done
onoff_verify_set:
    mov al,bl
    mov ah,0x2e
    int 0x21
    jmp onoff_done
onoff_query:
    cmp byte ptr [onoff_service],0
    jne onoff_verify_query
    mov ax,0x3300
    int 0x21
    mov bl,dl
    mov dx,offset break_state_text
    jmp onoff_show
onoff_verify_query:
    mov ah,0x54
    int 0x21
    mov bl,al
    mov dx,offset verify_state_text
onoff_show:
    call print
    mov dx,offset onoff_off_text
    test bl,bl
    jz onoff_show_value
    mov dx,offset onoff_on_text
onoff_show_value:
    call print
    jmp onoff_done
onoff_invalid:
    mov dx,offset onoff_error_text
    mov cx,onoff_error_length
    mov bx,2
    mov ah,0x40
    int 0x21
    jmp onoff_done
onoff_help:
    mov dx,offset break_help_text
    cmp byte ptr [onoff_service],0
    je onoff_help_show
    mov dx,offset verify_help_text
onoff_help_show:
    call print
onoff_done:
    # These builtins preserve the shell's prior ERRORLEVEL, including errors.
    clc
    ret
onoff_service: .byte 0
break_state_text: .asciz "BREAK is "
verify_state_text: .asciz "VERIFY is "
onoff_on_text: .asciz "on\r\n"
onoff_off_text: .asciz "off\r\n"
onoff_error_text: .asciz "Must specify ON or OFF\r\n"
.equ onoff_error_length, .-onoff_error_text-1
break_help_text: .asciz "Sets or clears extended CTRL+C checking.\r\n\r\nBREAK [ON | OFF]\r\n\r\nType BREAK without a parameter to display the current BREAK setting.\r\n"
verify_help_text: .asciz "Tells PC DOS whether to verify that your files are written correctly to a\r\ndisk.\r\n\r\nVERIFY [ON | OFF]\r\n\r\nType VERIFY without a parameter to display the current VERIFY setting.\r\n"
