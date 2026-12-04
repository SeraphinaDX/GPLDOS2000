# SPDX-License-Identifier: GPL-3.0-only
# Experimental single-sector existing-data writeback cache.
data_buffer_prepare:
    cmp word ptr [buffer_pool_segment],0
    je data_buffer_prepare_legacy
    pusha
    push es
    call buffer_pool_locate
    cmp bx,0xffff
    jne data_buffer_prepare_ready
    mov es,word ptr [buffer_pool_segment]
    mov cx,word ptr [config_buffers_setting]
    xor bx,bx
data_buffer_prepare_room:
    test byte ptr es:[bx+1],1
    jz data_buffer_prepare_ready
    add bx,528
    loop data_buffer_prepare_room
    call buffer_pool_first_valid
    jc data_buffer_prepare_no_owner
    test byte ptr es:[bx+1],2
    jnz data_buffer_prepare_dirty_victim
    mov byte ptr es:[bx+1],0
    jmp data_buffer_prepare_ready
data_buffer_prepare_dirty_victim:
    push ax
    mov al,byte ptr [fs_drive]
    cmp al,byte ptr es:[bx]
    pop ax
    jne data_buffer_prepare_no_owner
    mov word ptr [data_buffer_lba],ax
    mov al,byte ptr [fs_drive]
    mov byte ptr [data_buffer_drive],al
    call data_buffer_flush_one
    jc data_buffer_prepare_failed
data_buffer_prepare_ready:
    pop es
    popa
    clc
    ret
data_buffer_prepare_no_owner:
    mov ax,8
data_buffer_prepare_failed:
    mov word ptr [data_buffer_prepare_error],ax
    pop es
    popa
    mov ax,word ptr [data_buffer_prepare_error]
    stc
    ret
data_buffer_prepare_legacy:
    cmp byte ptr [data_buffer_dirty],0
    je data_buffer_ok
    cmp ax,word ptr [data_buffer_lba]
    jne data_buffer_flush
    ret

# Public flush drains dirty data entries belonging to the selected volume.
data_buffer_flush:
    cmp word ptr [buffer_pool_segment],0
    je data_buffer_flush_one
    pusha
    mov byte ptr [data_flush_failed],0
data_buffer_flush_next:
    call buffer_pool_first
    jc data_buffer_flush_complete
    mov word ptr [data_buffer_lba],ax
    mov al,byte ptr [fs_drive]
    mov byte ptr [data_buffer_drive],al
    call data_buffer_flush_one
    jnc data_buffer_flush_next
    mov byte ptr [data_flush_failed],1
    jmp data_buffer_flush_next
data_buffer_flush_complete:
    cmp byte ptr [data_flush_failed],0
    jne data_buffer_flush_failed
    popa
    clc
    ret
data_buffer_flush_failed:
    popa
    mov ax,83
    stc
    ret

data_buffer_flush_one:
    push ax
    call fq_active_kind
    cmp al,2
    mov byte ptr [data_metadata_kind],al
    pop ax
    je fq_flush_active
    cmp byte ptr [data_buffer_dirty],0
    je data_buffer_ok
    push ax
    mov ax,word ptr [data_buffer_lba]
    call buffer_pool_restore
    pop ax
    pusha
    push es
    push cs
    pop es
    mov bx,offset data_buffer_bytes
    mov ax,word ptr [data_buffer_lba]
data_buffer_flush_retry:
    call fs_write
    jnc data_buffer_flushed
    push ax
    mov byte ptr [data_buffer_critical_active],1
    cmp byte ptr [data_metadata_kind],1
    jne data_call_data_critical
    call block_directory_write_critical
    jmp data_critical_returned
data_call_data_critical:
    call block_write_critical
data_critical_returned:
    mov byte ptr [data_buffer_critical_active],0
    cmp al,1
    je data_buffer_flush_again
    test al,al
    je data_buffer_flush_ignored
    pop ax
    call buffer_pool_discard_active
    call buffer_pool_refresh_dirty
    pop es
    popa
    mov ax,83
    stc
    ret
data_buffer_flush_again:
    pop ax
    jmp data_buffer_flush_retry
data_buffer_flush_ignored:
    pop ax
data_buffer_flushed:
    call buffer_pool_discard_active
    call buffer_pool_refresh_dirty
    pop es
    popa
data_buffer_ok:
    clc
    ret

data_buffer_store:
    pusha
    push es
    mov word ptr [data_buffer_lba],ax
    mov al,byte ptr [fs_drive]
    mov byte ptr [data_buffer_drive],al
    push cs
    pop es
    mov si,offset fs_sector
    mov di,offset data_buffer_bytes
    mov cx,256
    rep movsw
    mov byte ptr [data_buffer_dirty],1
    mov ax,word ptr [data_buffer_lba]
    call buffer_pool_save
    pop es
    popa
    jc data_buffer_store_full
    clc
    ret
data_buffer_store_full:
    mov ax,8
    stc
    ret

data_buffer_read:
    call buffer_pool_restore
    call buffer_pool_promote
    pusha
    mov si,offset data_buffer_bytes
    mov di,bx
    mov cx,256
    rep movsw
    popa
    clc
    ret

data_buffer_critical_active: .byte 0
data_buffer_dirty: .byte 0
data_buffer_drive: .byte 0
data_buffer_lba: .word 0
.align 2
data_buffer_bytes: .space 512

data_buffer_prepare_error: .word 0

data_metadata_kind: .byte 0
