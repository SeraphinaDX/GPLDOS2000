# SPDX-License-Identifier: GPL-3.0-only
# Original batch argument storage and expansion; no recovered vendor code.
batch_arguments_build:
    push cs
    pop es
    mov word ptr [batch_argument_shift],0
    mov word ptr [batch_argument_count],1
    mov si,offset shell_line
    call skip_space
    cmp byte ptr [si],0
    jne batch_argument_name
    mov si,offset exec_filename
batch_argument_name:
    mov di,offset batch_argument_zero
    mov cx,63
batch_argument_name_copy:
    lodsb
    cmp al,' '
    jbe batch_argument_name_end
    stosb
    loop batch_argument_name_copy
batch_argument_name_end:
    mov byte ptr [di],0
    mov word ptr [batch_argument_vector],offset batch_argument_zero
    mov si,offset exec_tail+1
    mov di,offset batch_argument_text
    movzx cx,byte ptr [exec_tail]
    cmp cx,127
    jbe batch_argument_tail_copy
    mov cx,127
batch_argument_tail_copy:
    rep movsb
    mov byte ptr [di],0
    mov si,offset batch_argument_text
batch_argument_next:
    mov al,byte ptr [si]
    test al,al
    jz batch_arguments_done
    call batch_argument_delimiter
    jne batch_argument_begin
    inc si
    jmp batch_argument_next
batch_argument_begin:
    mov bx,word ptr [batch_argument_count]
    cmp bx,65
    jae batch_arguments_done
    shl bx,1
    mov word ptr [batch_argument_vector+bx],si
    inc word ptr [batch_argument_count]
batch_argument_scan:
    mov al,byte ptr [si]
    test al,al
    jz batch_arguments_done
    call batch_argument_delimiter
    je batch_argument_end
    inc si
    jmp batch_argument_scan
batch_argument_end:
    mov byte ptr [si],0
    inc si
    jmp batch_argument_next
batch_arguments_done:
    ret
batch_argument_delimiter:
    cmp al,' '
    je batch_argument_delimiter_done
    cmp al,9
    je batch_argument_delimiter_done
    cmp al,','
    je batch_argument_delimiter_done
    cmp al,';'
    je batch_argument_delimiter_done
    cmp al,'='
batch_argument_delimiter_done:
    ret
builtin_shift:
    cmp byte ptr [batch_active],0
    je batch_shift_done
    mov ax,word ptr [batch_argument_shift]
    cmp ax,word ptr [batch_argument_count]
    jae batch_shift_done
    inc word ptr [batch_argument_shift]
batch_shift_done:
    clc
    ret
batch_expand:
    push cs
    pop es
    mov si,offset line
    mov di,offset batch_expanded
batch_expand_next:
    lodsb
    test al,al
    jz batch_expand_done
    cmp al,'%'
    jne batch_expand_literal
    lodsb
    test al,al
    jz batch_expand_done
    cmp al,'%'
    je batch_expand_literal
    cmp al,'0'
    jb batch_expand_environment
    cmp al,'9'
    ja batch_expand_environment
    sub al,'0'
    xor ah,ah
    add ax,word ptr [batch_argument_shift]
    cmp ax,word ptr [batch_argument_count]
    jae batch_expand_next
    mov bx,ax
    shl bx,1
    mov bx,word ptr [batch_argument_vector+bx]
batch_expand_argument:
    mov al,byte ptr [bx]
    test al,al
    jz batch_expand_next
    call batch_expand_put
    jc batch_expand_failed
    inc bx
    jmp batch_expand_argument
batch_expand_literal:
    call batch_expand_put
    jc batch_expand_failed
    jmp batch_expand_next
batch_expand_environment:
    dec si
    mov word ptr [batch_expand_name],si
    xor cx,cx
batch_expand_name_scan:
    lodsb
    test al,al
    jz batch_expand_unclosed
    cmp al,'%'
    je batch_expand_name_ready
    inc cx
    jmp batch_expand_name_scan
batch_expand_unclosed:
    dec si
    # An unpaired percent removes itself; preserve the following text.
    mov bx,word ptr [batch_expand_name]
    jmp batch_expand_argument
batch_expand_name_ready:
    push si
    push di
    mov ax,word ptr [0x2c]
    test ax,ax
    jz batch_expand_env_absent
    mov es,ax
    xor bx,bx
batch_expand_env_next:
    cmp bx,0x8000
    jae batch_expand_env_absent
    cmp byte ptr es:[bx],0
    je batch_expand_env_absent
    push bx
    push cx
    mov si,word ptr [batch_expand_name]
batch_expand_env_compare:
    cmp bx,0x7fff
    jae batch_expand_env_mismatch
    mov al,byte ptr es:[bx]
    call uppercase
    mov ah,al
    lodsb
    call uppercase
    cmp al,ah
    jne batch_expand_env_mismatch
    inc bx
    loop batch_expand_env_compare
    cmp byte ptr es:[bx],'='
    jne batch_expand_env_mismatch
    inc bx
    pop cx
    pop ax
    pop di
batch_expand_env_value:
    cmp bx,0x8000
    jae batch_expand_env_value_done
    mov al,byte ptr es:[bx]
    test al,al
    jz batch_expand_env_value_done
    call batch_expand_put
    jc batch_expand_env_full
    inc bx
    jmp batch_expand_env_value
batch_expand_env_value_done:
    pop si
    push cs
    pop es
    jmp batch_expand_next
batch_expand_env_full:
    pop si
    jmp batch_expand_failed
batch_expand_env_mismatch:
    pop cx
    pop bx
batch_expand_env_skip:
    cmp bx,0x8000
    jae batch_expand_env_absent
    cmp byte ptr es:[bx],0
    je batch_expand_env_advance
    inc bx
    jmp batch_expand_env_skip
batch_expand_env_advance:
    inc bx
    jmp batch_expand_env_next
batch_expand_env_absent:
    pop di
    pop si
    push cs
    pop es
    jmp batch_expand_next
batch_expand_put:
    cmp di,offset batch_expanded+127
    jae batch_expand_put_full
    mov byte ptr [di],al
    inc di
    clc
    ret
batch_expand_put_full:
    stc
    ret
batch_expand_failed:
    push cs
    pop es
    stc
    ret
batch_expand_done:
    mov byte ptr [di],0
    mov cx,di
    sub cx,offset batch_expanded
    inc cx
    mov si,offset batch_expanded
    mov di,offset line
    rep movsb
    clc
    ret
batch_expanded: .space 128
batch_expand_name: .word 0
