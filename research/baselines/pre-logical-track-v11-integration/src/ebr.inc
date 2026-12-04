# SPDX-License-Identifier: GPL-3.0-only
# Type-05 extended container. Data offsets use the current EBR; links use its base.
fs_discover_extended:
    push es
    mov si, offset fs_primary_entries
    mov cx, 4
fs_extended_find:
    cmp byte ptr [si+4], 5
    jne fs_extended_find_next
    call fs_primary_extent
    jnc fs_extended_found
fs_extended_find_next:
    add si, 16
    loop fs_extended_find
    jmp fs_extended_done
fs_extended_found:
    mov eax, dword ptr [si+8]
    mov dword ptr [fs_extended_start], eax
    mov dword ptr [fs_extended_current], eax
    add eax, dword ptr [si+12]
    mov dword ptr [fs_extended_end], eax
    mov word ptr [fs_extended_seen_count], 0
fs_extended_loop:
    cmp byte ptr [fs_drive_count], FS_MAX_DRIVES
    jae fs_extended_done
    cmp word ptr [fs_extended_seen_count], 128
    jae fs_extended_done
    mov eax, dword ptr [fs_extended_current]
    cmp eax, dword ptr [fs_extended_start]
    jb fs_extended_done
    cmp eax, dword ptr [fs_extended_end]
    jae fs_extended_done
    # Boot discovery runs before verification/raw-query scratch consumers.
    # Re-establish ES each iteration rather than relying on BIOS preservation.
    push ax
    mov ax,offset FS_VERIFY_SEGMENT
    mov es,ax
    pop ax
    mov cx, word ptr [fs_extended_seen_count]
    mov di, offset fs_extended_seen
    jcxz fs_extended_remember
fs_extended_visit:
    cmp eax, dword ptr es:[di]
    je fs_extended_done
    add di, 4
    loop fs_extended_visit
fs_extended_remember:
    mov dword ptr es:[di], eax
    push cs
    pop es
    inc word ptr [fs_extended_seen_count]
    mov dword ptr [fs_volume_base], eax
    xor ax, ax
    mov bx, offset fs_sector
    call fs_read
    jc fs_extended_done
    cmp word ptr [fs_sector+510], 0xaa55
    jne fs_extended_done
    mov dword ptr [fs_extended_next], 0
    mov si, offset fs_sector+462
    cmp byte ptr [si+4], 5
    jne fs_extended_data
    call fs_primary_extent
    jc fs_extended_data
    mov eax, dword ptr [si+8]
    add eax, dword ptr [fs_extended_start]
    jc fs_extended_data
    cmp eax, dword ptr [fs_extended_start]
    jb fs_extended_data
    cmp eax, dword ptr [fs_extended_end]
    jae fs_extended_data
    mov edx, eax
    add edx, dword ptr [si+12]
    jc fs_extended_data
    cmp edx, dword ptr [fs_extended_end]
    ja fs_extended_data
    mov dword ptr [fs_extended_next], eax
fs_extended_data:
    mov si, offset fs_sector+446
    call fs_primary_valid
    jc fs_extended_advance
    mov eax, dword ptr [si+8]
    add eax, dword ptr [fs_extended_current]
    jc fs_extended_done
    cmp eax, dword ptr [fs_extended_start]
    jb fs_extended_done
    mov edx, eax
    add edx, dword ptr [si+12]
    jc fs_extended_done
    cmp edx, dword ptr [fs_extended_end]
    ja fs_extended_done
    mov ebx, dword ptr [fs_extended_next]
    cmp ebx, eax
    jb fs_extended_add
    cmp ebx, edx
    jb fs_extended_done
fs_extended_add:
    push dword ptr [si+8]
    mov dword ptr [si+8], eax
    call fs_discover_add
    pop eax
    mov dword ptr [fs_volume_hidden+bx],eax
fs_extended_advance:
    mov eax, dword ptr [fs_extended_next]
    test eax, eax
    jz fs_extended_done
    mov dword ptr [fs_extended_current], eax
    jmp fs_extended_loop
fs_extended_done:
    pop es
    ret
fs_extended_start: .long 0
fs_extended_end: .long 0
fs_extended_current: .long 0
fs_extended_next: .long 0
fs_extended_seen_count: .word 0
.equ fs_extended_seen,0
