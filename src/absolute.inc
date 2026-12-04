# SPDX-License-Identifier: GPL-3.0-only
# Original absolute-sector ABI candidate. No IBM code is included.
absolute_read:
    push ax
    mov byte ptr cs:[absolute_write_mode],0
    jmp absolute_entry
absolute_write:
    push ax
    mov byte ptr cs:[absolute_write_mode],1
absolute_entry:
    push ds
    push es
    pusha
    mov bp,sp
    push cs
    pop ds
    cld
    mov ax,word ptr ss:[bp+26]
    and ax,0xfffe
    mov word ptr [absolute_flags],ax
    inc byte ptr [system_indos]
    sti
    mov byte ptr [absolute_drive],0
    mov ax,word ptr ss:[bp+14]
    cmp al,byte ptr [fs_drive_count]
    jae absolute_invalid_drive
    mov byte ptr [absolute_drive],al
    movzx bx,al
    cmp byte ptr [device_access_flags+bx],0
    jne absolute_access_ready
    mov ax,7
    jmp absolute_error
absolute_access_ready:
    call fs_select_drive
    jc absolute_bad_sector
    # PUSH DS, PUSH ES, PUSHA puts caller DS at18, ES at16.
    mov ax,word ptr ss:[bp+18]
    mov es,ax
    mov bx,word ptr ss:[bp+8]
    mov ax,word ptr ss:[bp+10]
    mov word ptr [absolute_lba],ax
    mov cx,word ptr ss:[bp+12]
    mov word ptr [absolute_buffer],bx
    mov word ptr [absolute_buffer+2],es
    cmp cx,0xffff
    jne absolute_count
    cmp bx,0xfff6
    ja absolute_bad_sector
    cmp word ptr es:[bx+2],0
    jne absolute_bad_sector
    mov ax,word ptr es:[bx]
    mov word ptr [absolute_lba],ax
    mov cx,word ptr es:[bx+4]
    mov ax,word ptr es:[bx+6]
    mov word ptr [absolute_buffer],ax
    mov ax,word ptr es:[bx+8]
    mov word ptr [absolute_buffer+2],ax
absolute_count:
    mov word ptr [absolute_left],cx
    mov byte ptr [absolute_wrap_buffer],0
    cmp byte ptr [fs_drive],2
    jae absolute_normalize
    cmp byte ptr [absolute_write_mode],0
    je absolute_keep_offset
    cmp byte ptr [verify_flag],0
    jne absolute_normalize
absolute_keep_offset:
    # The measured DOS floppy BIOS wrapper bounces crossing sectors with
    # 16-bit caller-offset copies. Keep that offset/window for the raw path.
    mov byte ptr [absolute_wrap_buffer],1
    jmp absolute_next
absolute_normalize:
    # Normalize the far buffer so each staged sector can cross its original
    # offset boundary without REP MOVSW wrapping to the old segment base.
    mov ax,word ptr [absolute_buffer]
    mov dx,ax
    shr dx,4
    add word ptr [absolute_buffer+2],dx
    jc absolute_bad_sector
    and ax,15
    mov word ptr [absolute_buffer],ax
absolute_next:
    mov word ptr [absolute_transfer_count],1
    cmp word ptr [absolute_left],0
    je absolute_success
    mov ax,word ptr [absolute_lba]
    cmp ax,word ptr [fs_total_sectors]
    jae absolute_bad_sector
    les di,dword ptr [absolute_buffer]
    cmp byte ptr [fs_drive],2
    jae absolute_staged_sector
    # BIOS floppy requests can cover a contiguous track/DMA-safe run directly.
    # Keep verified writes on the existing single-sector verification path.
    cmp byte ptr [absolute_write_mode],0
    je absolute_batch_size
    cmp byte ptr [verify_flag],0
    jne absolute_staged_sector
absolute_batch_size:
    mov ax,word ptr [absolute_buffer+2]
    shl ax,4
    add ax,word ptr [absolute_buffer]
    neg ax
    jz absolute_batch_aligned
    shr ax,9
    test ax,ax
    jz absolute_staged_sector
    jmp absolute_batch_track
absolute_batch_aligned:
    mov ax,128
absolute_batch_track:
    mov cx,ax
    mov ax,word ptr [absolute_lba]
    xor dx,dx
    mov bx,18
    div bx
    sub bx,dx
    cmp cx,bx
    jbe absolute_batch_left
    mov cx,bx
absolute_batch_left:
    cmp cx,word ptr [absolute_left]
    jbe absolute_batch_volume
    mov cx,word ptr [absolute_left]
absolute_batch_volume:
    mov ax,word ptr [fs_total_sectors]
    sub ax,word ptr [absolute_lba]
    cmp cx,ax
    jbe absolute_batch_ready
    mov cx,ax
absolute_batch_ready:
    mov word ptr [absolute_transfer_count],cx
    les bx,dword ptr [absolute_buffer]
    mov ax,word ptr [absolute_lba]
    mov byte ptr [absolute_io_policy],1
    cmp byte ptr [absolute_write_mode],0
    jne absolute_batch_write
    call absolute_read_physical
    jmp absolute_batch_return
absolute_batch_write:
    call absolute_invalidate
    call fs_write
absolute_batch_return:
    mov byte ptr [absolute_io_policy],0
    jc absolute_io_failed
    jmp absolute_advance
absolute_staged_sector:
    cmp byte ptr [absolute_wrap_buffer],1
    je absolute_staged_address_ready
    cmp di,0xfe00
    ja absolute_bad_sector
absolute_staged_address_ready:
    mov ax,word ptr [absolute_lba]
    cmp byte ptr [absolute_write_mode],0
    jne absolute_write_sector
    push cs
    pop es
    mov bx,offset fs_sector
    mov byte ptr [absolute_io_policy],1
    call absolute_read_physical
    mov byte ptr [absolute_io_policy],0
    jc absolute_io_failed
    les di,dword ptr [absolute_buffer]
    mov si,offset fs_sector
    mov cx,512
    rep movsb
    jmp absolute_advance
absolute_write_sector:
    call absolute_invalidate
    push ds
    lds si,dword ptr [absolute_buffer]
    push cs
    pop es
    mov di,offset fs_sector
    mov cx,512
    rep movsb
    pop ds
    mov ax,word ptr [absolute_lba]
    mov bx,offset fs_sector
    mov byte ptr [absolute_io_policy],1
    call fs_write
    mov byte ptr [absolute_io_policy],0
    jc absolute_write_failed
absolute_advance:
    mov ax,word ptr [absolute_transfer_count]
    mov dx,ax
    shl ax,9
    add word ptr [absolute_buffer],ax
    jnc absolute_advance_lba
    cmp byte ptr [absolute_wrap_buffer],1
    je absolute_advance_lba
    add word ptr [absolute_buffer+2],0x1000
absolute_advance_lba:
    add word ptr [absolute_lba],dx
    sub word ptr [absolute_left],dx
    jmp absolute_next
absolute_success:
    xor ax,ax
    jmp absolute_return
absolute_invalid_drive:
    xor ax,ax
    jmp absolute_error
absolute_write_failed:
absolute_io_failed:
    mov ax,0x0300
    cmp byte ptr [fs_io_status],3
    je absolute_error
    mov ax,0x1004
    cmp byte ptr [fs_io_status],0x10
    je absolute_error
    mov ax,0x020c
    cmp byte ptr [fs_io_status],0x20
    je absolute_error
    mov ax,0x8002
    cmp byte ptr [fs_io_status],0x80
    je absolute_error
absolute_bad_sector:
    mov ax,0x0408
absolute_error:
    or word ptr [absolute_flags],1
absolute_return:
    mov word ptr ss:[bp+14],ax
    mov word ptr ss:[bp+20],ax
    mov byte ptr [fs_loaded_drive],0xff
    mov word ptr [fs_cached_lba],0xffff
    # The measured common exit decrements InDOS before returning. Preserve
    # its arithmetic flags while retaining the separate I/O carry result.
    dec byte ptr [system_indos]
    pushf
    pop dx
    and dx,0x08d4
    and word ptr [absolute_flags],0xf72b
    or word ptr [absolute_flags],dx
    popa
    pop es
    pop ds
    pop ax
    push word ptr cs:[absolute_flags]
    popf
    # RETF consumes IP:CS while leaving the original interrupt flags word.
    retf
absolute_flags: .word 0
absolute_io_policy: .byte 0
absolute_write_mode: .byte 0
absolute_drive: .byte 0
absolute_lba: .word 0
absolute_transfer_count: .word 1
absolute_wrap_buffer: .byte 0
absolute_left: .word 0
absolute_buffer: .long 0

# Invalidate only the current raw interval on its selected logical volume.
# Deliberately discard overlapping dirty data rather than writing stale bytes.
absolute_invalidate:
    pushf
    pusha
    push es
    mov ax,word ptr [absolute_lba]
    mov cx,word ptr [absolute_transfer_count]
absolute_invalidate_next:
    call buffer_pool_locate
    cmp bx,0xffff
    je absolute_invalidate_legacy
    mov es,word ptr [buffer_pool_segment]
    mov byte ptr es:[bx+1],0
absolute_invalidate_legacy:
    cmp word ptr [buffer_pool_segment],0
    jne absolute_invalidate_advance
    cmp ax,word ptr [data_buffer_lba]
    jne absolute_invalidate_advance
    mov dl,byte ptr [fs_drive]
    cmp dl,byte ptr [data_buffer_drive]
    jne absolute_invalidate_advance
    mov byte ptr [data_buffer_dirty],0
absolute_invalidate_advance:
    inc ax
    loop absolute_invalidate_next
    cmp word ptr [buffer_pool_segment],0
    je absolute_invalidate_done
    call buffer_pool_refresh_dirty
    call fq_refresh_pending
absolute_invalidate_done:
    pop es
    popa
    popf
    ret

# AX=LBA, ES:BX physical destination; preserve public transfer registers/flags.
absolute_read_physical:
    call fs_read_uncached
    jc absolute_read_physical_done
    call absolute_overlay
absolute_read_physical_done:
    ret
absolute_overlay:
    pushf
    pusha
    push ds
    push es
    mov di,bx
    mov ax,word ptr [absolute_lba]
    mov cx,word ptr [absolute_transfer_count]
absolute_overlay_next:
    push cx
    push di
    call buffer_pool_locate
    cmp bx,0xffff
    je absolute_overlay_legacy
    push es
    mov es,word ptr [buffer_pool_segment]
    test byte ptr es:[bx+1],2
    jz absolute_overlay_clean
    mov si,bx
    add si,16
    mov dx,es
    pop es
    push ds
    mov ds,dx
    mov cx,512
    rep movsb
    pop ds
    jmp absolute_overlay_advance
absolute_overlay_clean:
    pop es
    jmp absolute_overlay_advance
absolute_overlay_legacy:
    cmp word ptr [buffer_pool_segment],0
    jne absolute_overlay_advance
    cmp byte ptr [data_buffer_dirty],0
    je absolute_overlay_advance
    cmp ax,word ptr [data_buffer_lba]
    jne absolute_overlay_advance
    mov dl,byte ptr [fs_drive]
    cmp dl,byte ptr [data_buffer_drive]
    jne absolute_overlay_advance
    mov si,offset data_buffer_bytes
    mov cx,512
    rep movsb
absolute_overlay_advance:
    pop di
    pop cx
    add di,512
    jnc absolute_overlay_no_wrap
    cmp byte ptr [absolute_wrap_buffer],1
    je absolute_overlay_no_wrap
    mov dx,es
    add dx,0x1000
    mov es,dx
absolute_overlay_no_wrap:
    inc ax
    dec cx
    jnz absolute_overlay_next
    pop es
    pop ds
    popa
    popf
    ret
