# SPDX-License-Identifier: GPL-3.0-only
# Original VOL frontend, extended FCB label query and AH69 serial formatting.
builtin_vol:
    pusha
    push es
    push cs
    pop es
    mov si,word ptr [arguments]
vol_help_scan:
    lodsb
    test al,al
    jz vol_parse
    cmp al,'/'
    jne vol_help_scan
    cmp byte ptr [si],'?'
    jne vol_help_scan
    mov dx,offset vol_help
    call print
    jmp cd_done
vol_parse:
    mov byte ptr [vol_fcb_drive],0
    mov si,word ptr [arguments]
    call skip_space
    mov word ptr [cd_detail],si
    cmp byte ptr [si],0
    je vol_current
    cmp byte ptr [si],'='
    je vol_keyword_first
    cmp byte ptr [si],','
    je vol_empty_first
    cmp byte ptr [si],';'
    je vol_format
    cmp byte ptr [si],'"'
    je vol_format
    cmp byte ptr [si],'/'
    je cd_switch
    mov di,offset dir_argument
    xor cx,cx
vol_copy:
    lodsb
    test al,al
    jz vol_copied
    cmp al,' '
    je vol_copied
    cmp al,9
    je vol_copied
    cmp al,','
    je vol_copied
    cmp al,';'
    je vol_copied
    cmp al,'/'
    je vol_copied
    cmp cx,126
    jae vol_format
    stosb
    inc cx
    jmp vol_copy
vol_copied:
    dec si
    mov byte ptr [di],0
    mov word ptr [vol_tail],si
    cmp cx,2
    jne vol_format
    cmp byte ptr [dir_argument+1],':'
    jne vol_format
    mov al,byte ptr [dir_argument]
    call uppercase
    sub al,'A'-1
    mov byte ptr [vol_fcb_drive],al
    mov dl,al
    mov si,offset cwd_text+3
    mov ah,0x47
    int 0x21
    jc cd_drive_error
    mov si,word ptr [vol_tail]
vol_skip_tail:
    mov al,byte ptr [si]
    test al,al
    jz vol_explicit_ready
    cmp al,' '
    je vol_skip_tail_one
    cmp al,9
    je vol_skip_tail_one
    cmp al,','
    je vol_skip_tail_one
    cmp al,';'
    je vol_skip_tail_one
    cmp al,'/'
    je vol_switch_tail
    cmp al,'='
    je vol_keyword_tail
    jmp vol_extra
vol_skip_tail_one:
    inc si
    jmp vol_skip_tail
vol_explicit_ready:
    mov al,byte ptr [vol_fcb_drive]
    dec al
    jmp vol_drive_ready
vol_current:
    mov ah,0x19
    int 0x21
vol_drive_ready:
    mov byte ptr [vol_drive],al
    mov dx,offset newline
    call print
    mov dx,offset dir_volume_text
    call print
    mov al,byte ptr [vol_drive]
    add al,'A'
    call output_byte
    mov ah,0x2f
    int 0x21
    mov word ptr [vol_old_dta],bx
    mov word ptr [vol_old_dta+2],es
    push cs
    pop es
    mov dx,offset vol_dta
    mov ah,0x1a
    int 0x21
    mov dx,offset vol_fcb
    mov ah,0x11
    int 0x21
    test al,al
    jnz vol_no_label
    mov dx,offset dir_label_text
    call print
    mov dx,offset vol_dta+8
    mov cx,11
    call write
    mov dx,offset newline
    call print
    jmp vol_serial
vol_no_label:
    mov dx,offset dir_no_label_text
    call print
vol_serial:
    mov bl,byte ptr [vol_drive]
    inc bl
    mov dx,offset dir_media
    mov ax,0x6900
    int 0x21
    jc vol_restore
    mov dx,offset dir_serial_text
    call print
    mov di,offset dir_row
    mov edx,dword ptr [dir_media+2]
    mov cx,8
vol_serial_digit:
    rol edx,4
    mov al,dl
    and al,15
    add al,'0'
    cmp al,'9'
    jbe vol_serial_store
    add al,7
vol_serial_store:
    stosb
    cmp cx,5
    jne vol_serial_next
    mov al,'-'
    stosb
vol_serial_next:
    loop vol_serial_digit
    mov byte ptr [di],0
    mov dx,offset dir_row
    call print
    mov dx,offset newline
    call print
vol_restore:
    push ds
    lds dx,dword ptr [vol_old_dta]
    mov ah,0x1a
    int 0x21
    pop ds
    jmp cd_done
vol_empty_first:
    inc si
    jmp vol_extra
vol_format:
    mov si,word ptr [cd_detail]
    mov dx,offset directory_format_text
    jmp vol_detail_message
vol_extra:
    mov dx,offset directory_extra_text
    jmp vol_detail_message
vol_switch_tail:
    mov dx,offset truename_switch_text
    jmp vol_detail_message
vol_keyword_first:
    mov dx,offset cd_keyword_text
    cmp byte ptr [si-1],'L'
    je vol_keyword_compact
    cmp byte ptr [si-1],'l'
    jne vol_detail_message
vol_keyword_compact:
    mov dx,offset vol_keyword_text
    jmp vol_detail_message
vol_keyword_tail:
    mov dx,offset vol_keyword_text
vol_detail_message:
    call directory_print_error
    mov dx,si
    xor cx,cx
vol_detail_length:
    mov al,byte ptr [si]
    test al,al
    jz vol_detail_emit
    inc si
    inc cx
    cmp al,' '
    je vol_detail_emit
    cmp al,9
    jne vol_detail_length
vol_detail_emit:
    mov bx,2
    mov ah,0x40
    int 0x21
    mov dx,offset newline
    jmp cd_message
vol_drive: .byte 0
vol_tail: .word 0
vol_old_dta: .long 0
vol_dta: .space 64
vol_fcb: .byte 0xff
    .space 5
    .byte 8
vol_fcb_drive: .byte 0
    .fill 11,1,'?'
    .space 25
vol_help: .asciz "Displays the disk volume label and serial number, if they exist.\r\n\r\nVOL [drive:]\r\n"
vol_keyword_text: .asciz "Invalid keyword - "
