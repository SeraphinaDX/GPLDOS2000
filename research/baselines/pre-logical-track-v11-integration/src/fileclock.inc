# SPDX-License-Identifier: GPL-3.0-only
# Return packed FAT time/date in CX/DX, preserving other registers.
file_clock_stamp:
    pushad
    call calendar_get_time
    movzx ax, ch
    shl ax, 11
    movzx bx, cl
    shl bx, 5
    or ax, bx
    movzx bx, dh
    shr bx, 1
    or ax, bx
    mov word ptr [file_clock_time], ax
    mov cx,word ptr [calendar_year]
    mov dx,word ptr [calendar_month_day]
    sub cx,1980
    shl cx, 9
    movzx ax, dh
    shl ax, 5
    or cx, ax
    movzx ax, dl
    or cx, ax
    mov word ptr [file_clock_date], cx
    popad
    mov cx, word ptr [file_clock_time]
    mov dx, word ptr [file_clock_date]
    ret

# DI=private SFT. Each close timestamps a modified file, including aliases.
file_clock_close:
    cmp byte ptr [di+13], 0
    jne file_clock_no_change
    cmp byte ptr [di+27], 0
    je file_clock_no_change
    pushad
    push es
    mov byte ptr [file_clock_fat_failed],0
file_clock_refresh_retry:
    call data_buffer_flush
    jnc file_clock_data_ready
    # PC DOS attempts metadata publication after failed data writeback even
    # for an existing untruncated file. Retain the failed-close indication.
    mov byte ptr [file_clock_fat_failed],1
file_clock_data_ready:
    mov al,byte ptr [di+14]
    call fs_select_drive
    jc file_clock_close_error
    test byte ptr [di+27],8
    jz file_clock_fat_ready
    cmp byte ptr [file_fat_dirty],0
    je file_clock_fat_ready
    call write_flush_fat_close
    jnc file_clock_fat_ready
    mov byte ptr [file_clock_fat_failed],1
file_clock_fat_ready:
    push dword ptr [di+4]
    push word ptr [di+2]
    call file_refresh
    pop word ptr [di+2]
    pop dword ptr [di+4]
    jnc file_clock_refresh_ready
    cmp ax,30
    jne file_clock_close_error
    mov ax,word ptr [di+16]
    call block_directory_read_critical
    cmp al,1
    je file_clock_refresh_retry
    mov ax,83
    jmp file_clock_close_error
file_clock_refresh_ready:
    test byte ptr [di+27],1
    jz file_clock_explicit_time
    call file_clock_stamp
    jmp file_clock_time_ready
file_clock_explicit_time:
    test byte ptr [di+27],4
    jz file_clock_directory_time
    call sft_public_address
    mov bx,ax
    mov ax,PUBLIC_SFT_SEGMENT
    mov es,ax
    mov cx,word ptr es:[bx+13]
    mov dx,word ptr es:[bx+15]
    jmp file_clock_time_ready
file_clock_directory_time:
    # Refresh supplied the directory record containing the explicit time.
    mov si,word ptr [di+18]
    add si,offset fs_sector
    mov cx,word ptr [si+22]
    mov dx,word ptr [si+24]
file_clock_time_ready:
    push cx
    push dx
    push cs
    pop es
    mov ax, word ptr [di+16]
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    pop dx
    pop cx
    jc file_clock_read_error
    mov si, word ptr [di+18]
    add si, offset fs_sector
    mov word ptr [si+22], cx
    mov word ptr [si+24],dx
    test byte ptr [di+27],2
    jz file_clock_archive_ready
    mov al,byte ptr [di+20]
    mov byte ptr [si+11],al
file_clock_archive_ready:
    mov ax,word ptr [di+2]
    mov word ptr [si+26],ax
    mov eax,dword ptr [di+4]
    mov dword ptr [si+28],eax
    mov ax,word ptr [di+16]
file_clock_metadata_retry:
    call fs_write
    jnc file_clock_metadata_done
    push ax
    call block_directory_write_critical
    cmp al,1
    je file_clock_metadata_again
    pop ax
    mov ax,83
    jmp file_clock_close_error
file_clock_metadata_again:
    pop ax
    jmp file_clock_metadata_retry
file_clock_metadata_done:
    mov byte ptr [extended_locus],2
    and byte ptr [di+27],0xf3
    call sft_public_time
    cmp word ptr [di], 1
    jne file_clock_keep_pending
    mov byte ptr [di+27], 0
file_clock_keep_pending:
    cmp byte ptr [file_clock_fat_failed],0
    je file_clock_close_ok
    mov ax,83
    jmp file_clock_close_error
file_clock_close_ok:
    pop es
    popad
file_clock_no_change:
    clc
    ret
file_clock_read_error:
    call block_directory_read_critical
    cmp al,1
    je file_clock_time_ready
    mov ax,83
    jmp file_clock_close_error
file_clock_write_error:
    call file_write_error_code
file_clock_close_error:
    mov word ptr [file_clock_error], ax
    pop es
    popad
    mov ax, word ptr [file_clock_error]
    stc
    ret
file_clock_time: .word 0
file_clock_date: .word 0
file_clock_error: .word 0

file_clock_fat_failed: .byte 0
