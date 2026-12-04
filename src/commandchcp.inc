# SPDX-License-Identifier: GPL-3.0-only
# Original CHCP frontend using DOS code-page services and NLS installation query.
builtin_chcp:
    pusha
    push es
    mov si,word ptr [arguments]
chcp_help_scan:
    lodsb
    test al,al
    jz chcp_parse
    cmp al,'/'
    jne chcp_help_scan
    cmp byte ptr [si],'?'
    jne chcp_help_scan
    mov dx,offset chcp_help
    call print
    jmp cd_done
chcp_parse:
    mov si,word ptr [arguments]
    call skip_space
    mov word ptr [cd_detail],si
    cmp byte ptr [si],0
    je chcp_query
    cmp byte ptr [si],'='
    je chcp_keyword_first
    cmp byte ptr [si],','
    je chcp_empty_first
    cmp byte ptr [si],'/'
    je cd_switch
    xor ax,ax
    mov byte ptr [chcp_overflow],0
chcp_digit:
    movzx dx,byte ptr [si]
    test dl,dl
    jz chcp_number_ready
    cmp dl,' '
    je chcp_number_ready
    cmp dl,9
    je chcp_number_ready
    cmp dl,','
    je chcp_number_ready
    cmp dl,'/'
    je chcp_number_ready
    cmp dl,'='
    je chcp_keyword_first
    cmp dl,'0'
    jb chcp_format
    cmp dl,'9'
    ja chcp_format
    inc si
    cmp byte ptr [chcp_overflow],0
    jne chcp_digit
    imul ax,ax,10
    sub dl,'0'
    add ax,dx
    cmp ax,999
    jbe chcp_digit
    mov byte ptr [chcp_overflow],1
    jmp chcp_digit
chcp_number_ready:
    cmp byte ptr [chcp_overflow],0
    jne chcp_range
    cmp ax,100
    jb chcp_range
    mov word ptr [chcp_value],ax
    call skip_space
    cmp byte ptr [si],','
    jne chcp_extra_plain
    inc si
    mov word ptr [chcp_detail],si
    call skip_space
    jmp chcp_extra_ready
chcp_extra_plain:
    mov word ptr [chcp_detail],si
chcp_extra_ready:
    cmp byte ptr [si],0
    je chcp_set
    cmp byte ptr [si],'/'
    je chcp_switch_tail
    mov si,word ptr [chcp_detail]
    jmp chcp_extra
chcp_set:
    mov ax,0x1400
    int 0x2f
    cmp al,0xff
    jne chcp_no_nls
    mov bx,word ptr [chcp_value]
    mov ax,0x6602
    int 0x21
    jnc cd_done
    # Native CHCP queries the extended error before choosing its diagnostic.
    mov ah,0x59
    xor bx,bx
    int 0x21
    cmp ax,2
    je chcp_country_error
    mov word ptr [chcp_error],ax
    mov dx,offset chcp_code_text
    call directory_print_error
    call chcp_number_string
    call directory_print_error
    mov dx,offset chcp_system_text
    cmp word ptr [chcp_error],65
    jne cd_message
    mov dx,offset chcp_devices_text
    jmp cd_message
chcp_range:
    mov dx,offset chcp_range_text
    mov si,word ptr [cd_detail]
    jmp chcp_detail_message
chcp_format:
    mov dx,offset directory_format_text
    mov si,word ptr [cd_detail]
    jmp chcp_detail_message
chcp_empty_first:
    inc si
chcp_extra:
    mov dx,offset directory_extra_text
    jmp chcp_detail_message
chcp_switch_tail:
    mov dx,offset truename_switch_text
    jmp chcp_detail_message
chcp_keyword_first:
    mov si,word ptr [cd_detail]
    mov dx,offset cd_keyword_text
    cmp byte ptr [si-1],'P'
    je chcp_keyword_compact
    cmp byte ptr [si-1],'p'
    jne chcp_detail_message
chcp_keyword_compact:
    mov dx,offset vol_keyword_text
chcp_detail_message:
    call directory_print_error
    mov dx,si
    cmp byte ptr [si],','
    je chcp_detail_comma
    call skip_space
chcp_detail_scan:
    cmp byte ptr [si],0
    je chcp_detail_emit
    mov al,byte ptr [si]
    inc si
    cmp al,' '
    je chcp_detail_emit
    cmp al,9
    jne chcp_detail_scan
    jmp chcp_detail_emit
chcp_detail_comma:
    inc si
chcp_detail_emit:
    mov cx,si
    sub cx,dx
    mov bx,2
    mov ah,0x40
    int 0x21
    mov dx,offset newline
    jmp cd_message
chcp_country_error:
    mov dx,offset chcp_country_text
    jmp cd_message
chcp_no_nls:
    mov dx,offset chcp_no_nls_text
    jmp cd_message
chcp_query:
    mov ax,0x6601
    int 0x21
    mov word ptr [chcp_value],bx
    mov dx,offset chcp_active_text
    call print
    call chcp_number_string
    call print
    mov dx,offset newline
    call print
    jmp cd_done
chcp_number_string:
    mov ax,word ptr [chcp_value]
    mov bx,10
    mov di,offset chcp_number_text+5
    mov byte ptr [di],0
chcp_number_divide:
    xor dx,dx
    div bx
    add dl,'0'
    dec di
    mov byte ptr [di],dl
    test ax,ax
    jnz chcp_number_divide
    mov dx,di
    ret
chcp_value: .word 0
chcp_detail: .word 0
chcp_error: .word 0
chcp_overflow: .byte 0
chcp_number_text: .space 6
chcp_active_text: .asciz "Active code page: "
chcp_no_nls_text: .asciz "NLSFUNC not installed\r\n"
chcp_country_text: .asciz "Cannot open specified country information file\r\n"
chcp_code_text: .asciz "Code page "
chcp_system_text: .asciz " not prepared for system\r\n"
chcp_devices_text: .asciz " not prepared for all devices\r\n"
chcp_range_text: .asciz "Parameter value not in allowed range -  "
chcp_help: .asciz "Displays or sets the active code page number.\r\n\r\nCHCP [nnn]\r\n\r\n  nnn   Specifies a code page number.\r\n\r\nType CHCP without a parameter to display the active code page number.\r\n"
