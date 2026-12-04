# SPDX-License-Identifier: GPL-3.0-only
# IOCTL input readiness peeks without advancing the shared handle position.
file_ioctl_status:
    mov bx, word ptr ss:[bp+8]
    call handle_get
    jc error
    cmp byte ptr [di+13],4
    je driver_ioctl_status
    cmp byte ptr ss:[bp+14], 7
    je file_ioctl_output_ready
    cmp byte ptr [di+13], 0
    je file_ioctl_disk_status
    cmp byte ptr [di+13], 2
    je file_ioctl_nul_ready
    cmp byte ptr [di+13], 1
    jne file_invalid_function
    mov al, byte ptr [console_scan]
    test al, al
    jnz file_ioctl_input_ready
    mov ah, 1
    int 0x16
    jnz file_ioctl_input_ready
    xor ax, ax
    jmp file_ioctl_status_done
file_ioctl_disk_status:
    mov al, byte ptr [di+12]
    and al, 7
    cmp al, 1
    je file_ioctl_disk_eof
    call file_refresh
    jc error
    mov eax, dword ptr [di+8]
    mov edx, dword ptr [di+4]
    mov si, word ptr [di+2]
    mov cx, 1
    push cs
    pop es
    mov di, offset ioctl_status_byte
    call fs_read_range
    jc error
    test ax, ax
    jz file_ioctl_disk_eof
    mov al, byte ptr [ioctl_status_byte]
file_ioctl_input_ready:
    mov ah, al
    mov al, 0xff
    jmp file_ioctl_status_done
file_ioctl_disk_eof:
    mov ax, 0x1a00
    jmp file_ioctl_status_done
file_ioctl_nul_ready:
    mov ax, 0x00ff
    jmp file_ioctl_status_done
file_ioctl_output_ready:
    mov ax, 0x01ff
file_ioctl_status_done:
    mov word ptr ss:[bp+14], ax
    jmp success
ioctl_status_byte: .byte 0
