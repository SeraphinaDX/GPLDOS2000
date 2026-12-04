# SPDX-License-Identifier: GPL-3.0-only
# Shared command lookup and public INT21 EXEC calls.
shell_exec_command:
    mov si, offset shell_line
shell_skip_space:
    lodsb
    cmp al, ' '
    je shell_skip_space
    cmp al, 9
    je shell_skip_space
    dec si
    mov di, offset exec_filename
    xor cx, cx
    xor dx, dx
shell_name:
    lodsb
    test al, al
    jz shell_name_end
    cmp al, ' '
    je shell_name_end
    cmp al, 9
    je shell_name_end
    cmp cx, 63
    jae shell_exec_bad
    cmp al, '\\'
    je shell_name_component
    cmp al, ':'
    jne shell_name_dot
shell_name_component:
    xor dl, dl
shell_name_dot:
    cmp al, '.'
    jne shell_name_store
    mov dl, 1
shell_name_store:
    mov byte ptr [di], al
    inc di
    inc cx
    jmp shell_name
shell_name_end:
    dec si
    test cx, cx
    jz shell_exec_bad
    mov byte ptr [shell_implicit_extension], 0
    test dl, dl
    jnz shell_name_done
    cmp cx, 59
    ja shell_exec_bad
    mov byte ptr [shell_implicit_extension], 1
    mov word ptr [shell_suffix], di
    mov word ptr [di], 0x432e
    mov word ptr [di+2], 0x4d4f
    add di, 4
shell_name_done:
    mov byte ptr [di], 0
    mov di, offset exec_tail+1
    xor cx, cx
shell_tail:
    lodsb
    test al, al
    jz shell_tail_done
    mov byte ptr [di], al
    inc di
    inc cx
    jmp shell_tail
shell_tail_done:
    mov byte ptr [di], 13
    mov byte ptr [exec_tail], cl
    push cs
    pop es
    mov ax, cs
    mov word ptr [exec_params+4], ax
    call shell_exec_prepare_fcbs
    call shell_exec_check
    jnc shell_exec_found
    cmp byte ptr [shell_implicit_extension], 0
    je shell_exec_failed
    cmp ax, 2
    je shell_exec_exe
    cmp ax, 3
    jne shell_exec_failed
shell_exec_exe:
    mov di, word ptr [shell_suffix]
    mov word ptr [di], 0x452e
    mov word ptr [di+2], 0x4558
    call shell_exec_check
.ifdef COMMAND_BUILD
    jc shell_exec_failed
.else
    jc shell_exec_return
.endif
shell_exec_found:
.ifdef COMMAND_BUILD
    call command_batch_is_name
    jc shell_exec_batch
.endif
    call shell_redirect_attach
    jc shell_exec_return
    call shell_exec_attempt
    ret
.ifdef COMMAND_BUILD
shell_exec_batch:
    cmp byte ptr [loadhigh_active],0
    jne shell_exec_loadhigh_batch
    call shell_redirect_attach
    jc shell_exec_return
    call command_batch_open
    ret
shell_exec_loadhigh_batch:
    mov ax,0xffff
    stc
    ret
.endif
shell_exec_failed:
.ifdef COMMAND_BUILD
    call command_path_lookup
    jnc shell_exec_found
.endif
    stc
shell_exec_return:
    ret
shell_exec_check:
    mov dx, offset exec_filename
    mov ax, 0x4300
    int 0x21
    ret
shell_exec_attempt:
    push cs
    pop es
    mov dx, offset exec_filename
    mov bx, offset exec_params
    mov ax, 0x4b00
    int 0x21
    ret
shell_exec_bad:
    stc
    ret


# Original argument-FCB preparation. Pick whole argument boundaries before
# calling DOS's parser, which can stop inside an argument's path.
shell_exec_prepare_fcbs:
    push cs
    pop es
    mov di,offset exec_fcb_first
    xor ax,ax
    mov cx,16
    cld
    rep stosw
    mov di,offset exec_fcb_first
    mov si,offset exec_tail+1
    mov cx,2
shell_fcb_argument:
    mov al,byte ptr [si]
    call shell_fcb_delimiter
    jne shell_fcb_begin
    inc si
    jmp shell_fcb_argument
shell_fcb_begin:
    cmp al,'/'
    jne shell_fcb_drive
    inc si
shell_fcb_drive:
    cmp byte ptr [si+1],':'
    jne shell_fcb_boundary
    mov al,byte ptr [si]
    and al,0xdf
    sub al,'A'-1
    cmp al,1
    jb shell_fcb_boundary
    cmp al,26
    ja shell_fcb_boundary
    mov byte ptr es:[di],al
shell_fcb_boundary:
    mov bx,si
shell_fcb_scan:
    mov al,byte ptr [bx]
    cmp al,13
    je shell_fcb_parse
    call shell_fcb_delimiter
    je shell_fcb_parse
    inc bx
    jmp shell_fcb_scan
shell_fcb_parse:
    push cx
    push bx
    push di
    mov ax,0x2901
    int 0x21
    pop di
    pop si
    pop cx
    add di,16
    loop shell_fcb_argument
    ret
shell_fcb_delimiter:
    cmp al,' '
    je shell_fcb_delimiter_done
    cmp al,9
    je shell_fcb_delimiter_done
    cmp al,','
    je shell_fcb_delimiter_done
    cmp al,';'
    je shell_fcb_delimiter_done
    cmp al,'='
    je shell_fcb_delimiter_done
    cmp al,10
shell_fcb_delimiter_done:
    ret
