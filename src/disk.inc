# SPDX-License-Identifier: GPL-3.0-only
# DOS 3.x DPBs for FAT12 floppies and the FAT16 destination; original BIOS driver.
disk_init_links:
    mov ax, cs
    mov word ptr [con_header+2], ax
    mov word ptr [aux_header+2], ax
    mov word ptr [prn_header+2], ax
    mov word ptr [sysvars+0x0e], ax
    mov word ptr [sysvars+6], PUBLIC_SFT_SEGMENT
    mov word ptr [sysvars+2], ax
    mov word ptr [sysvars+0x18], ax
    mov word ptr [sysvars+0x24], ax
    call fs_discover
    call device_cache_fixed
    mov al, byte ptr [fs_drive_count]
    mov byte ptr [disk_header+10], al
    mov byte ptr [sysvars+0x20], al
    mov byte ptr [sysvars+0x21], al
    movzx cx, al
    mov bx, offset disk_dpb_a
    mov di, offset sysvars_cds
    mov ax, cs
 disk_init_volume:
    mov word ptr [bx+0x14], ax
    mov word ptr [di+0x47], ax
    mov dx, bx
    add dx, 32
    cmp cx, 1
    je disk_init_last_volume
    mov word ptr [bx+0x18], dx
    mov word ptr [bx+0x1a], ax
    jmp disk_init_next_volume
 disk_init_last_volume:
    mov dword ptr [bx+0x18], 0xffffffff
 disk_init_next_volume:
    add bx, 32
    add di, 81
    loop disk_init_volume
disk_init_done:
    ret

disk_get_default_dpb:
    mov al, byte ptr [current_drive]
    jmp disk_get_dpb_drive
disk_get_dpb:
    mov al, byte ptr ss:[bp+10]
    test al, al
    jz disk_get_default_dpb
    dec al
disk_get_dpb_drive:
    cmp al, byte ptr [fs_drive_count]
    jae disk_dpb_invalid
    mov byte ptr [disk_query_drive], al
    call fs_select_drive
    jc disk_dpb_invalid
    # Validate the actual boot BPB against the only supported geometry.
    push cs
    pop es
    xor ax, ax
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    jc disk_dpb_invalid
    call fs_validate_bpb
    jc disk_dpb_invalid
    movzx bx, byte ptr [disk_query_drive]
    shl bx, 5
    add bx, offset disk_dpb_a
disk_dpb_return:
    mov byte ptr [bx+0x17], 0
    mov word ptr ss:[bp+8], bx
    mov ax, cs
    mov word ptr ss:[bp+16], ax
    mov byte ptr ss:[bp+14], 0
    jmp restore                     # this interface returns AL, not DOS CF errors
disk_dpb_invalid:
    mov byte ptr [extended_locus],1
    mov byte ptr ss:[bp+14], 0xff
    jmp restore

# DOS 3.x DPBs (32 bytes); C: geometry is updated from its supported BPB profile.
disk_dpb_a:
    .set dpb_drive, 0
    .rept FS_MAX_DRIVES
    .byte dpb_drive, dpb_drive
    .word 512
    .byte 0, 0
    .word 1
    .byte 2
    .word 224, 33, 2848
    .byte 9
    .word 19
    .word disk_header, 0
    .byte 0xf0, 0xff
    .long 0xffffffff
    .word 2, 0xffff
    .set dpb_drive, dpb_drive+1
    .endr
    .set disk_dpb_b, disk_dpb_a+32
    .set disk_dpb_c, disk_dpb_a+64

# Selected volume's DOS 3.x DPB; preserves AX and all registers except BX.
disk_current_dpb:
    movzx bx, byte ptr [fs_drive]
    shl bx, 5
    add bx, offset disk_dpb_a
    ret
disk_invalidate_free:
    push bx
    call disk_current_dpb
    mov word ptr [bx+0x1e], 0xffff
    pop bx
    ret

disk_header:
    .long 0xffffffff
    .word 0                         # block device; no optional IOCTL advertised
    .word disk_strategy, disk_interrupt
    .byte 2                         # units A:/B:
    .space 7, 0

disk_strategy:
    mov word ptr cs:[disk_request], bx
    mov word ptr cs:[disk_request+2], es
    retf
disk_interrupt:
    pushf
    cld
    pusha
    push ds
    push es
    push cs
    pop ds
    les di, dword ptr [disk_request]
    mov word ptr [disk_done], 0
    cmp byte ptr es:[di], 13
    jb disk_request_length
    mov al, byte ptr es:[di+1]
    cmp al, byte ptr [fs_drive_count]
    jae disk_request_unit
    cmp byte ptr es:[di+2], 1
    je disk_request_media
    cmp byte ptr es:[di+2], 2
    je disk_request_bpb
    mov byte ptr [disk_transfer_write], 0
    cmp byte ptr es:[di+2], 8
    je disk_request_write_setup
    cmp byte ptr es:[di+2], 9
    je disk_request_write_setup
    cmp byte ptr es:[di+2], 4
    jne disk_request_unknown
    jmp disk_request_setup
# Command 1 has a 15-byte minimum; no optional volume-label support advertised.
disk_request_media:
    cmp byte ptr es:[di], 15
    jb disk_request_length
    call fs_media_check
    movzx bx, al
    mov dl, 0xff
    cmp byte ptr [disk_media_pending+bx], 0
    jne disk_media_return
    shl bx, 5
    mov cl, byte ptr [disk_dpb_a+bx+22]
    cmp cl, byte ptr es:[di+13]
    jne disk_media_return
    mov dl, 1
disk_media_return:
    mov byte ptr es:[di+14], dl
    mov ax, 0x0100
    jmp disk_request_status

# Command 2 returns a per-unit resident BPB, never a shared sector-buffer alias.
# The caller's IBM-format FAT buffer is input-only and is not touched.
disk_request_bpb:
    cmp byte ptr es:[di], 22
    jb disk_request_length
    mov byte ptr [disk_saved_drive], al
    mov byte ptr [fs_loaded_drive], 0xff
    mov byte ptr [fs_io_status], 0
    call fs_select_drive
    jnc disk_bpb_copy
    mov ax, 0x810b
    cmp byte ptr [fs_io_status], 0
    jne disk_request_status
    mov ax, 0x8107
    jmp disk_request_status
disk_bpb_copy:
    movzx bx, byte ptr [disk_saved_drive]
    imul di, bx, 25
    add di, offset disk_bpbs
    mov dx, di
    mov ax,offset DISK_BPB_SEGMENT
    mov es,ax
    mov si, offset fs_sector+11
    mov cx, 25
    rep movsb
    mov byte ptr [disk_media_pending+bx], 0
    les di, dword ptr [disk_request]
    mov word ptr es:[di+18], dx
    mov ax,offset DISK_BPB_SEGMENT
    mov word ptr es:[di+20], ax
    mov ax, 0x0100
    jmp disk_request_status

disk_request_write_setup:
    mov byte ptr [disk_transfer_write], 1
    cmp byte ptr es:[di+2], 9
    jne disk_request_setup
    mov byte ptr [disk_transfer_write], 2
disk_request_setup:
    cmp byte ptr es:[di], 22
    jb disk_request_length
    mov byte ptr [disk_saved_drive], al
    call fs_select_drive
    jc disk_request_read_error
    mov ax, word ptr es:[di+18]
    mov word ptr [disk_left], ax
    mov ax, word ptr es:[di+20]
    mov word ptr [disk_lba], ax
    mov ax, word ptr es:[di+14]
    mov word ptr [disk_buffer], ax
    mov ax, word ptr es:[di+16]
    mov word ptr [disk_buffer+2], ax
    mov word ptr [fs_cached_lba], 0xffff
    mov byte ptr [fs_loaded_drive], 0xff
    mov al, byte ptr [disk_saved_drive]
    mov byte ptr [fs_drive], al
    # BIOS DMA cannot cross a physical 64 KB boundary. Transfer each sector
    # via the kernel sector buffer below offset 8000h, then copy to the caller.
disk_request_next:
    cmp word ptr [disk_left], 0
    je disk_request_success
    mov ax, word ptr [disk_lba]
    cmp ax, word ptr [fs_total_sectors]
    jae disk_request_sector
    les di, dword ptr [disk_buffer]
    cmp di, 0xfe00
    ja disk_request_buffer_error
    cmp byte ptr [disk_transfer_write], 0
    jne disk_request_write_sector
    push cs
    pop es
    mov bx, offset fs_sector
    call fs_read_uncached
    jc disk_request_read_error
    les di, dword ptr [disk_buffer]
    mov si, offset fs_sector
    mov cx, 512
    rep movsb
    jmp disk_request_buffer_advance
disk_request_write_sector:
    push ds
    lds si, dword ptr [disk_buffer]
    push cs
    pop es
    mov di, offset fs_sector
    mov cx, 512
    rep movsb
    pop ds
    mov ax, word ptr [disk_lba]
    mov bx, offset fs_sector
    call fs_write
    jc disk_request_write_error
    cmp byte ptr [disk_transfer_write], 2
    jne disk_request_buffer_advance
    call fs_read_uncached
    jc disk_request_read_error
    push ds
    lds si, dword ptr [disk_buffer]
    mov di, offset fs_sector
    mov cx, 512
    repe cmpsb
    pop ds
    jne disk_request_verify_error
disk_request_buffer_advance:
    add word ptr [disk_buffer], 512
    jnc disk_request_advance
    add word ptr [disk_buffer+2], 0x1000
disk_request_advance:
    inc word ptr [disk_done]
    inc word ptr [disk_lba]
    dec word ptr [disk_left]
    jmp disk_request_next
disk_request_success:
    mov ax, 0x0100
    jmp disk_request_complete
disk_request_unit:
    mov ax, 0x8101
    cmp byte ptr es:[di], 22
    jb disk_request_status
    cmp byte ptr es:[di+2], 4
    je disk_request_complete
    cmp byte ptr es:[di+2], 8
    je disk_request_complete
    cmp byte ptr es:[di+2], 9
    je disk_request_complete
    jmp disk_request_status
disk_request_length:
    mov ax, 0x8105
    jmp disk_request_status
disk_request_write_error:
    mov ax, 0x8100
    cmp byte ptr [fs_io_status], 3
    je disk_request_complete
    mov ax, 0x810a
    jmp disk_request_complete
disk_request_unknown:
    mov ax, 0x8103
    jmp disk_request_status
disk_request_sector:
    mov ax, 0x8108
    jmp disk_request_complete
disk_request_buffer_error:
    mov ax, 0x810c
    jmp disk_request_complete
disk_request_verify_error:
    mov ax, 0x8104
    jmp disk_request_complete
disk_request_read_error:
    mov ax, 0x810b
disk_request_complete:
    les di, dword ptr [disk_request]
    mov dx, word ptr [disk_done]
    mov word ptr es:[di+18], dx
disk_request_status:
    mov byte ptr [fs_loaded_drive], 0xff
    mov word ptr [fs_cached_lba], 0xffff
    les di, dword ptr [disk_request]
    mov word ptr es:[di+3], ax
    pop es
    pop ds
    popa
    popf
    retf

disk_media_pending: .fill FS_MAX_DRIVES, 1, 1
.equ DISK_BPB_SEGMENT,0x0620
.equ disk_bpbs,0
disk_query_drive: .byte 0
disk_request: .long 0
disk_saved_drive: .byte 0
disk_buffer: .long 0
disk_left: .word 0
disk_lba: .word 0
disk_done: .word 0

# AH=1Bh/1Ch: legacy allocation geometry and media descriptor pointer.
disk_allocation_current:
    mov al, byte ptr [current_drive]
    jmp disk_allocation_select
disk_allocation_drive:
    mov al, byte ptr ss:[bp+10]
    test al, al
    jz disk_allocation_current
    dec al
disk_allocation_select:
    call fs_select_drive
    jc disk_allocation_invalid
    mov ax, word ptr [fs_spc]
    mov byte ptr ss:[bp+14], al
    mov word ptr ss:[bp+12], 512
    mov ax, word ptr [fs_max_cluster]
    dec ax
    mov word ptr ss:[bp+10], ax
    mov ax, word ptr [fs_fat_segment]
    mov word ptr ss:[bp+16], ax
    mov ax, word ptr [fs_fat_offset]
    mov word ptr ss:[bp+8], ax
    jmp restore
disk_allocation_invalid:
    mov ax,15
    call system_record_error
    mov byte ptr ss:[bp+14], 0xff
    jmp restore

# AH=36h: count real FAT12/FAT16 free entries; AX=FFFFh on invalid media.
disk_free_space:
    mov al, byte ptr ss:[bp+10]
    test al, al
    jnz disk_free_explicit
    mov al, byte ptr [current_drive]
    inc al
disk_free_explicit:
    dec al
    call fs_select_drive
    jc disk_free_invalid
    xor bx, bx
    mov si, 2
disk_free_scan:
    call fs_fat_get
    test ax, ax
    jnz disk_free_used
    inc bx
disk_free_used:
    inc si
    cmp si, word ptr [fs_max_cluster]
    jbe disk_free_scan
    mov word ptr ss:[bp+8], bx
    mov ax, word ptr [fs_spc]
    mov word ptr ss:[bp+14], ax
    mov word ptr ss:[bp+12], 512
    mov ax, word ptr [fs_max_cluster]
    dec ax
    mov word ptr ss:[bp+10], ax
    movzx di, byte ptr [fs_drive]
    shl di, 5
    mov word ptr [disk_dpb_a+di+0x1e], bx
    jmp restore
disk_free_invalid:
    mov ax,15
    call system_record_error
    mov word ptr ss:[bp+14], 0xffff
    jmp restore

disk_transfer_write: .byte 0
