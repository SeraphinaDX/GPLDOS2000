# SPDX-License-Identifier: GPL-3.0-only
# Public DOS 3.3 SFT entries (53 bytes) and private I/O records (32 bytes).
# The DOS view is imported on INT21 entry and published on return/EXEC transfer.
# This permits documented direct position/refcount changes without a stale copy.
sft_public_import:
    cmp byte ptr cs:[public_sft_ready], 0
    je sft_import_done
    pushf
    pushad
    push ds
    push es
    push cs
    pop ds
    mov ax, PUBLIC_SFT_SEGMENT
    mov es, ax
    mov si, offset public_sft+6
    mov di, offset sft
    mov cx, word ptr [sft_limit]
sft_import_next:
    mov ax, word ptr es:[si]
    mov word ptr [di], ax
    mov al, byte ptr es:[si+2]
    mov byte ptr [di+12], al
    mov al, byte ptr es:[si+4]
    mov byte ptr [di+20], al
    cmp byte ptr [di+13],0
    jne sft_import_flags_ready
    mov al,byte ptr es:[si+5]
    and al,0x40
    mov byte ptr [di+30],al
sft_import_flags_ready:
    cmp byte ptr [di+13],4
    je sft_import_device
    mov ax, word ptr es:[si+11]
    mov word ptr [di+2], ax
    mov eax, dword ptr es:[si+17]
    mov dword ptr [di+4], eax
sft_import_device:
    mov eax, dword ptr es:[si+21]
    mov dword ptr [di+8], eax
    mov eax, dword ptr es:[si+25]
    mov dword ptr [di+22], eax
    add si, 53
    add di, 32
    loop sft_import_next
    pop es
    pop ds
    popad
    popf
sft_import_done:
    ret

sft_public_export:
    pushf
    pushad
    push ds
    push es
    push cs
    pop ds
    mov ax, PUBLIC_SFT_SEGMENT
    mov es, ax
    cmp byte ptr [public_sft_ready], 0
    jne sft_export_initialized
    xor di, di
    xor ax, ax
    mov cx, (SFT_COUNT*53+6)/2
    rep stosw
    stosb
    mov si, offset sft_standard_names
    mov di, offset public_sft+6+32
    mov bx, 3
sft_standard_name:
    mov cx, 11
sft_standard_char:
    lodsb
    mov byte ptr es:[di], al
    inc di
    loop sft_standard_char
    add di, 42
    dec bx
    jnz sft_standard_name
sft_export_initialized:
    mov dword ptr es:[public_sft], 0xffffffff
    mov ax, word ptr [sft_limit]
    mov word ptr es:[public_sft+4], ax
    mov si, offset sft
    mov di, offset public_sft+6
    mov cx, word ptr [sft_limit]
sft_export_next:
    mov ax, word ptr [si]
    mov word ptr es:[di], ax
    movzx ax, byte ptr [si+12]
    mov word ptr es:[di+2], ax
    mov al, byte ptr [si+20]
    mov byte ptr es:[di+4], al
    movzx ax, byte ptr [si+14]
    mov dx, ax
    shl dx, 5
    add dx, offset disk_dpb_a
sft_export_dpb:
    cmp byte ptr [si+13], 0
    je sft_export_info
    mov ax, 0x00c0
    mov dx, offset sysvars+0x22
    cmp byte ptr [si+13], 2
    jne sft_export_not_nul
    movzx ax, byte ptr [si+30]
    jmp sft_export_info
sft_export_not_nul:
    mov dx, offset con_header
    mov ax, 0x80d3
    cmp byte ptr [si+13], 1
    jne sft_export_other_device
    movzx ax, byte ptr [si+30]
sft_export_other_device:
    cmp byte ptr [si+13], 3
    jne sft_export_info
    mov ax, 0x00c0
    mov dx, offset aux_header
    cmp si, offset sft
    je sft_export_info
    mov dx, offset prn_header
sft_export_info:
    cmp byte ptr [si+13],0
    jne sft_export_disk_flags_ready
    or al,byte ptr [si+30]
sft_export_disk_flags_ready:
    cmp byte ptr [si+13],4
    jne sft_export_info_ready
    movzx ax,byte ptr [si+30]
    mov dx,word ptr [si+2]
sft_export_info_ready:
    test byte ptr [si+12], 0x80
    jz sft_export_inherit
    or ax, 0x1000
sft_export_inherit:
    mov word ptr es:[di+5], ax
    mov word ptr es:[di+7], dx
    mov ax, cs
    cmp byte ptr [si+13],4
    jne sft_export_segment_ready
    mov ax,word ptr [si+4]
sft_export_segment_ready:
    mov word ptr es:[di+9], ax
    mov ax, word ptr [si+2]
    mov word ptr es:[di+11], ax
    mov eax, dword ptr [si+4]
    mov dword ptr es:[di+17], eax
    cmp byte ptr [si+13],4
    jne sft_export_size_ready
    mov word ptr es:[di+11],0
    mov dword ptr es:[di+17],0
sft_export_size_ready:
    mov eax, dword ptr [si+8]
    mov dword ptr es:[di+21], eax
    mov eax, dword ptr [si+22]
    mov dword ptr es:[di+25], eax
    mov ax, word ptr [si+16]
    mov word ptr es:[di+29], ax
    mov ax, word ptr [si+18]
    shr ax, 5
    mov byte ptr es:[di+31], al
    add si, 32
    add di, 53
    dec cx
    jnz sft_export_next
    mov byte ptr [public_sft_ready], 1
    pop es
    pop ds
    popad
    popf
    ret

# DI private SFT -> AX public record offset; preserves all other registers.
sft_public_address:
    mov ax, di
    sub ax, offset sft
    shr ax, 5
    imul ax, ax, 53
    add ax, offset public_sft+6
    ret

# Called when an open/create commits; preserve the caller's JFT result.
sft_public_open:
    pushad
    push es
    call sft_public_address
    mov dl, byte ptr [di+13]
    mov di, ax
    mov ax, PUBLIC_SFT_SEGMENT
    mov es, ax
    push di
    xor ax, ax
    mov cx, 53/2
    rep stosw
    stosb
    pop di
    mov ax, word ptr [current_psp]
    mov word ptr es:[di+49], ax
    test dl, dl
    jnz sft_open_name
    mov si, word ptr [fs_entry_offset]
    add si, offset fs_sector
    mov eax, dword ptr [si+22]
    mov dword ptr es:[di+13], eax
sft_open_name:
    mov si, offset fs_name
    add di, 32
    mov cx, 11
    rep movsb
    pop es
    popad
    ret

public_sft_ready: .byte 0
sft_standard_names: .ascii "AUX        CON        PRN        "

# SI=directory record, DI=private SFT; keep public packed timestamp current.
sft_public_time:
    test byte ptr [di+27],4
    jnz sft_public_time_pending
    push eax
    push bx
    push es
    call sft_public_address
    mov bx, ax
    mov ax, PUBLIC_SFT_SEGMENT
    mov es, ax
    mov eax, dword ptr [si+22]
    mov dword ptr es:[bx+13], eax
    pop es
    pop bx
    pop eax
sft_public_time_pending:
    ret

# Real device headers. AUX/PRN requests explicitly report unsupported command;
# handle I/O for these devices remains unsupported rather than silently discarded.
con_header:
    .word aux_header, 0, 0x8013, std_strategy, con_interrupt
    .ascii "CON     "
aux_header:
    .word prn_header, 0, 0x8000, std_strategy, std_unsupported
    .ascii "AUX     "
prn_header:
    .word disk_header, 0, 0x8000, std_strategy, std_unsupported
    .ascii "PRN     "
std_request: .long 0
std_strategy:
    mov word ptr cs:[std_request], bx
    mov word ptr cs:[std_request+2], es
    retf
std_unsupported:
    push es
    push bx
    les bx, dword ptr cs:[std_request]
    mov word ptr es:[bx+3], 0x8103
    pop bx
    pop es
    retf
con_interrupt:
    pushf
    cld
    pushad
    push ds
    push es
    les bx, dword ptr cs:[std_request]
    mov al, byte ptr es:[bx+2]
    cmp al, 8
    je con_request_write
    cmp al, 9
    je con_request_write
    cmp al, 4
    je con_request_read
    cmp al, 7
    je con_request_ok
    cmp al, 10
    je con_request_ok
    cmp al, 11
    je con_request_ok
    mov word ptr es:[bx+3], 0x8103
    jmp con_request_return
con_request_write:
    mov cx, word ptr es:[bx+18]
    lds si, dword ptr es:[bx+14]
con_write_next:
    jcxz con_request_ok
    lodsb
    call putc
    loop con_write_next
    jmp con_request_ok
con_request_read:
    mov cx, word ptr es:[bx+18]
    lds si, dword ptr es:[bx+14]
con_read_next:
    jcxz con_request_ok
    xor ax, ax
    int 0x16
    mov byte ptr [si], al
    inc si
    loop con_read_next
con_request_ok:
    mov word ptr es:[bx+3], 0x0100
con_request_return:
    pop es
    pop ds
    popad
    popf
    retf
