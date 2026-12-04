# SPDX-License-Identifier: GPL-3.0-only
# Original eight-hex-digit temporary names; uniqueness comes from AH=5Bh.
file_temporary:
    call file_reserve_handle
    jc error
    mov es, word ptr ss:[bp+16]
    mov di, word ptr ss:[bp+10]
    mov si, di
    mov cx, 120
ft_scan:
    cmp di, 0xfff6
    ja ft_bad_path
    cmp byte ptr es:[di], 0
    je ft_prefix_end
    inc di
    loop ft_scan
ft_bad_path:
    mov ax, 3
    jmp error
ft_prefix_end:
    cmp di, si
    je ft_separator
    cmp byte ptr es:[di-1], '\\'
    je ft_prefix_ready
ft_separator:
    mov byte ptr es:[di], '\\'
    inc di
ft_prefix_ready:
    mov word ptr [ft_name_offset], di
    mov word ptr [ft_attempts], 0xffff
ft_retry:
    mov es, word ptr ss:[bp+16]
    mov di, word ptr [ft_name_offset]
    inc dword ptr [ft_sequence]
    mov eax, dword ptr [ft_sequence]
    mov cx, 8
ft_digit:
    rol eax, 4
    mov edx, eax
    and dl, 15
    add dl, '0'
    cmp dl, '9'
    jbe ft_store
    add dl, 'A'-'0'-10
ft_store:
    mov byte ptr es:[di], dl
    inc di
    loop ft_digit
    mov byte ptr es:[di], 0
    mov dx, word ptr ss:[bp+10]
    mov cx, word ptr ss:[bp+12]
    push ds
    push es
    pop ds
    mov ah, 0x5b
    int 0x21
    pop ds
    jnc ft_created
    cmp ax, 80
    jne error
    dec word ptr [ft_attempts]
    jnz ft_retry
    mov ax, 80
    jmp error
ft_created:
    mov word ptr ss:[bp+14], ax
    jmp success
ft_sequence: .long 0
ft_name_offset: .word 0
ft_attempts: .word 0
