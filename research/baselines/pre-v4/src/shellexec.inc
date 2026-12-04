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
    jc shell_exec_return
shell_exec_found:
    call shell_redirect_attach
    jc shell_exec_return
    call shell_exec_attempt
    ret
shell_exec_failed:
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

