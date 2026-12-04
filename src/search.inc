# SPDX-License-Identifier: GPL-3.0-only
# Root FAT12 searches. Private DTA bytes: magic(2), drive(1), attr(1),
# 8.3 pattern(11), next root index(2), reserved(4). Public result starts at 21.
search_dta:
    mov es, word ptr [dta+2]
    mov di, word ptr [dta]
    cmp di, 0xffd5
    ja search_bad_buffer
    clc
    ret
search_bad_buffer:
    mov ax, 5
    stc
    ret
file_find_first:
    call search_dta
    jc error
    mov es, word ptr ss:[bp+16]
    mov si, word ptr ss:[bp+10]
    call fs_pattern_from_path
    jnc search_path_ready
    cmp ax,15
    jne error
    mov ax,3
    jmp error
search_path_ready:
    test byte ptr ss:[bp+12],8
    jnz search_regular
    mov eax,dword ptr [fs_name]
    cmp eax,0x204c554e
    je search_nul
    cmp eax,0x314d4f43
    jne search_try_lpt
    mov eax,0x20585541
    jmp search_alias
search_try_lpt:
    cmp eax,0x3154504c
    jne search_driver
    mov eax,0x204e5250
search_alias:
    push dword ptr [fs_name]
    mov dword ptr [fs_name],eax
    call driver_find
    pop dword ptr [fs_name]
    jmp search_device_checked
search_driver:
    call driver_find
search_device_checked:
    jc search_regular
    jmp search_device
search_nul:
    mov word ptr [driver_open_offset],offset sysvars+0x22
    mov word ptr [driver_open_segment],cs
search_device:
    call file_clock_stamp
    call search_dta
    mov word ptr es:[di],0
    mov byte ptr es:[di+21],0x40
    mov word ptr es:[di+22],cx
    mov word ptr es:[di+24],dx
    mov ax,word ptr [driver_open_segment]
    mov word ptr es:[di+26],ax
    mov word ptr es:[di+28],0
    add di,30
    mov si,offset fs_name
    mov cx,8
    call search_copy_field
search_device_terminated:
    mov byte ptr es:[di],0
    jmp search_return_success
search_regular:
    # Mount/recalibrate before snapshotting the enumeration generation. On a
    # cold floppy, selection clears the change latch and advances generation;
    # a DTA snapshot taken before that step invalidates its own first search.
    mov al,byte ptr [fs_path_drive]
    call fs_select_drive
    jc error
    # Volume labels belong to the drive root even for a relative search from
    # a subdirectory. The FCB wrapper shares this AH4E search path.
    test byte ptr ss:[bp+12],8
    jz search_directory_ready
    mov word ptr [fs_dir_cluster],0
search_directory_ready:
    call search_dta
    mov word ptr es:[di], 0x5347
    mov al, byte ptr [fs_path_drive]
    mov byte ptr es:[di+2], al
    mov al, byte ptr ss:[bp+12]
    mov byte ptr es:[di+3], al
    mov word ptr es:[di+15], 0
    mov ax, word ptr [fs_dir_cluster]
    mov word ptr es:[di+17], ax
    movzx bx, byte ptr [fs_path_drive]
    shl bx, 1
    mov ax, word ptr [fs_media_generation+bx]
    mov word ptr es:[di+19], ax
    add di, 4
    mov si, offset fs_name
    mov cx, 11
    rep movsb
file_find_next:
    call search_dta
    jc error
    cmp word ptr es:[di], 0x5347
    jne search_no_more
    mov ax, word ptr es:[di+17]
    mov word ptr [search_parent], ax
    mov ax, word ptr es:[di+15]
    mov word ptr [search_index], ax
    mov al, byte ptr es:[di+3]
    mov byte ptr [search_attributes], al
    mov al, byte ptr es:[di+2]
    mov byte ptr [search_drive], al
    mov si, di
    add si, 4
    mov di, offset search_pattern
    mov cx, 11
search_copy_pattern:
    mov al, byte ptr es:[si]
    inc si
    mov byte ptr [di], al
    inc di
    loop search_copy_pattern
    mov al, byte ptr [search_drive]
    call fs_select_drive
    jc error
    call search_dta
    movzx bx, byte ptr [search_drive]
    shl bx, 1
    mov ax, word ptr [fs_media_generation+bx]
    cmp ax, word ptr es:[di+19]
    jne search_no_more
search_scan:
    mov ax, word ptr [search_index]
    cmp ax, 0xffff
    jae search_exhausted
    mov bx, ax
    and bx, 15
    shl bx, 5
    mov word ptr [search_entry], bx
    mov dx, word ptr [search_parent]
    mov word ptr [fs_dir_cluster], dx
    call directory_sector
    jc search_exhausted
    push cs
    pop es
    mov bx, offset fs_sector
    cmp ax, word ptr [fs_cached_lba]
    je search_sector_ready
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    jc search_disk_error
    mov word ptr [fs_cached_lba], ax
search_sector_ready:
    mov di, word ptr [search_entry]
    add di, offset fs_sector
    cmp byte ptr [di], 0
    je search_exhausted
    inc word ptr [search_index]
    cmp byte ptr [di], 0xe5
    je search_scan
    mov al, byte ptr [di+11]
    test byte ptr [search_attributes], 8
    jnz search_label
    test al, 8
    jnz search_scan
    and al, 0x16                   # hidden, system, directory require opt-in
    mov ah, byte ptr [search_attributes]
    not ah
    test al, ah
    jnz search_scan
    jmp search_match
search_label:
    test al, 8
    jz search_scan
search_match:
    push di
    mov si, offset search_pattern
    mov cx, 11
search_match_byte:
    lodsb
    cmp al, '?'
    je search_match_any
    cmp al, byte ptr [di]
    jne search_mismatch
search_match_any:
    inc di
    loop search_match_byte
    pop si                         # DS:SI = matching on-disk root entry
    call search_dta
    mov ax, word ptr [search_index]
    mov word ptr es:[di+15], ax
    # Copy attributes, time/date, and 32-bit size to the public DOS DTA fields.
    mov al, byte ptr [si+11]
    mov byte ptr es:[di+21], al
    mov eax, dword ptr [si+22]
    mov dword ptr es:[di+22], eax
    mov eax, dword ptr [si+28]
    mov dword ptr es:[di+26], eax
    add di, 30
    mov cx, 8
search_basename:
    call search_copy_field
search_extension:
    cmp word ptr [si],0x2020
    jne search_have_extension
    cmp byte ptr [si+2],' '
    je search_name_end
search_have_extension:
    mov al, '.'
    stosb
    mov cx, 3
search_extension_next:
    call search_copy_field
search_name_end:
    xor al, al
    stosb
search_return_success:
    mov word ptr ss:[bp+14],0
    jmp success
# Retain interior/leading spaces, trimming only the padded end of a field.
search_copy_field:
    mov dx,di
    rep movsb
search_trim_field:
    cmp di,dx
    je search_field_done
    cmp byte ptr es:[di-1],' '
    jne search_field_done
    dec di
    jmp search_trim_field
search_field_done:
    ret
search_mismatch:
    pop di
    jmp search_scan
search_exhausted:
    call search_dta
    mov word ptr es:[di+15], 0xffff
search_no_more:
    mov ax, 18
    jmp error
search_disk_error:
    mov ax, 30
    jmp error
search_pattern: .space 11
search_index: .word 0
search_entry: .word 0
search_attributes: .byte 0
search_drive: .byte 0

search_parent: .word 0
