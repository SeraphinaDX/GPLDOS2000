# SPDX-License-Identifier: GPL-3.0-only
# BIOS 80h volumes: preferred primary, logical chain, then other primaries.
fs_discover:
    pushad
    push es
    push cs
    pop es
    mov byte ptr [fs_drive_count], 2
    mov bx, 0x55aa
    mov dl, 0x80
    mov ah, 0x41
    int 0x13
    jc fs_discover_done
    cmp bx, 0xaa55
    jne fs_discover_done
    test cx, 1
    jz fs_discover_done
    mov byte ptr [fs_drive], 2
    mov dword ptr [fs_volume_base], 0
    xor ax, ax
    mov bx, offset fs_sector
    call fs_read
    jc fs_discover_done
    call fs_validate_bpb
    jc fs_discover_mbr
    mov byte ptr [fs_drive_count], 3
    jmp fs_discover_done
fs_discover_mbr:
    cmp word ptr [fs_sector+510], 0xaa55
    jne fs_discover_done
    mov si, offset fs_sector+446
    mov di, offset fs_primary_entries
    mov cx, 32
    rep movsw
    mov word ptr [fs_primary_preferred], 0
    mov si, offset fs_primary_entries
    mov cx, 4
fs_discover_prefer:
    call fs_primary_valid
    jc fs_discover_prefer_next
    cmp word ptr [fs_primary_preferred], 0
    jne fs_discover_prefer_active
    mov word ptr [fs_primary_preferred], si
fs_discover_prefer_active:
    cmp byte ptr [si], 0x80
    jne fs_discover_prefer_next
    mov word ptr [fs_primary_preferred], si
    jmp fs_discover_preferred
fs_discover_prefer_next:
    add si, 16
    loop fs_discover_prefer
fs_discover_preferred:
    mov si, word ptr [fs_primary_preferred]
    test si, si
    jz fs_discover_logicals
    call fs_discover_add
fs_discover_logicals:
    call fs_discover_extended
    mov si, offset fs_primary_entries
    mov cx, 4
fs_discover_other:
    cmp si, word ptr [fs_primary_preferred]
    je fs_discover_other_next
    call fs_primary_valid
    jc fs_discover_other_next
    call fs_discover_add
fs_discover_other_next:
    add si, 16
    loop fs_discover_other
fs_discover_done:
    mov al, byte ptr [current_drive]
    mov byte ptr [fs_drive], al
    mov byte ptr [fs_loaded_drive], 0xff
    mov word ptr [fs_cached_lba], 0xffff
    pop es
    popad
    ret
fs_discover_add:
    cmp byte ptr [fs_drive_count], FS_MAX_DRIVES
    jae fs_discover_add_done
    movzx bx, byte ptr [fs_drive_count]
    mov al, byte ptr [si+4]
    mov byte ptr [fs_volume_types+bx], al
    shl bx, 2
    mov eax, dword ptr [si+8]
    mov dword ptr [fs_volume_bases+bx], eax
    mov dword ptr [fs_volume_hidden+bx],eax
    mov eax, dword ptr [si+12]
    mov dword ptr [fs_volume_sizes+bx], eax
    inc byte ptr [fs_drive_count]
fs_discover_add_done:
    ret
fs_primary_valid:
    mov al, byte ptr [si+4]
    cmp al, 1
    je fs_primary_extent
    cmp al, 4
    je fs_primary_extent
    cmp al, 6
    jne fs_mount_bad
fs_primary_extent:
    test byte ptr [si], 0x7f
    jnz fs_mount_bad
    mov eax, dword ptr [si+8]
    test eax, eax
    jz fs_mount_bad
    mov edx, dword ptr [si+12]
    test edx, edx
    jz fs_mount_bad
    add eax, edx
    jc fs_mount_bad
    clc
    ret
fs_mount_bad:
    stc
    ret
fs_mount_validate:
    cmp byte ptr [fs_partition_type], 0
    je fs_mount_unpartitioned
    movzx eax, word ptr [fs_total_sectors]
    cmp eax, dword ptr [fs_partition_size]
    ja fs_mount_bad
    cmp byte ptr [fs_partition_type], 1
    jne fs_mount_fat16
    cmp byte ptr [fs_fat_bits], 12
    jne fs_mount_bad
    clc
    ret
fs_mount_fat16:
    cmp byte ptr [fs_fat_bits], 16
    jne fs_mount_bad
    clc
    ret
fs_mount_unpartitioned:
    clc
    ret
fs_volume_base: .long 0
fs_partition_size: .long 0
fs_partition_type: .byte 0
fs_volume_hidden: .space 4*FS_MAX_DRIVES
fs_volume_bases: .space 4*FS_MAX_DRIVES
fs_volume_sizes: .space 4*FS_MAX_DRIVES
fs_volume_types: .space FS_MAX_DRIVES
fs_primary_preferred: .word 0
fs_primary_entries: .space 64
