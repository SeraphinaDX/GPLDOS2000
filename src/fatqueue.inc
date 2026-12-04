# SPDX-License-Identifier: GPL-3.0-only
# Dirty FAT sectors enter the shared cache when a slot is available. A per-drive
# fallback bit retains the full-image writer when not all edits can be queued.
buffer_pool_fat_changed:
    cmp byte ptr [delete_queue_mode],0
    je fq_change_normal
    mov byte ptr [delete_queue_mode],0
    cmp word ptr [buffer_pool_segment],0
    je fq_change_normal
    jmp delete_queue_fat
fq_change_normal:
    pushad
    cmp word ptr [buffer_pool_segment],0
    je fq_changed_done
    call buffer_pool_fat_position
fq_changed_next:
    call fq_store_sector
    inc ax
    loop fq_changed_next
fq_changed_done:
    popad
    ret
fq_store_sector:
    pushad
    push ds
    push es
    mov dx,ax
    dec dx
    shl dx,9
    add dx,word ptr [fs_fat_offset]
    call buffer_pool_locate
    mov es,word ptr [buffer_pool_segment]
    cmp bx,0xffff
    jne fq_store_ready
    xor bx,bx
    mov cx,word ptr [config_buffers_setting]
fq_store_find:
    test byte ptr es:[bx+1],1
    jz fq_store_ready
    add bx,528
    loop fq_store_find
    movzx bx,byte ptr [fs_drive]
    mov byte ptr [fq_fallback+bx],1
    jmp fq_store_done
fq_store_ready:
    mov word ptr es:[bx+4],ax
    mov word ptr es:[bx+6],0
    mov al,byte ptr [fs_drive]
    mov byte ptr es:[bx],al
    mov byte ptr [data_buffer_drive],al
    mov byte ptr es:[bx+1],3
    mov byte ptr es:[bx+2],2
    mov byte ptr es:[bx+3],2
    mov ax,word ptr [fs_fat_sectors]
    mov word ptr es:[bx+14],ax
    mov eax,dword ptr [buffer_pool_serial]
    inc dword ptr [buffer_pool_serial]
    mov dword ptr es:[bx+8],eax
    mov di,bx
    add di,16
    mov si,dx
    mov ax,word ptr [fs_fat_segment]
    mov ds,ax
    mov cx,256
    rep movsw
    pop es
    pop ds
    popad
    mov byte ptr [data_buffer_dirty],1
    ret
fq_store_done:
    pop es
    pop ds
    popad
    ret

# AL=active entry type. Preserve all other registers.
fq_active_kind:
    push bx
    push es
    mov ax,word ptr [data_buffer_lba]
    call buffer_pool_locate
    xor ax,ax
    cmp bx,0xffff
    je fq_kind_done
    mov es,word ptr [buffer_pool_segment]
    mov al,byte ptr es:[bx+2]
fq_kind_done:
    pop es
    pop bx
    ret

fq_flush_active:
    pushad
    push es
    mov byte ptr [fq_failed],0
    mov ax,word ptr [data_buffer_lba]
    call buffer_pool_restore
    call buffer_pool_locate
    mov es,word ptr [buffer_pool_segment]
    mov dx,word ptr es:[bx+14]
    movzx cx,byte ptr es:[bx+3]
    push cs
    pop es
    mov bx,offset data_buffer_bytes
fq_flush_copy:
    call fs_write
    jnc fq_flush_next
    push ax
    mov ah,0x1b
    mov byte ptr [fq_critical],1
    mov byte ptr [data_buffer_critical_active],1
    call block_data_critical
    mov byte ptr [data_buffer_critical_active],0
    mov byte ptr [fq_critical],0
    cmp al,1
    pop ax
    je fq_flush_copy
    mov byte ptr [fq_failed],1
fq_flush_next:
    add ax,dx
    loop fq_flush_copy
    call buffer_pool_discard_active
    call buffer_pool_refresh_dirty
    call fq_refresh_pending
    call disk_invalidate_free
    pop es
    popad
    cmp byte ptr [fq_failed],0
    je fq_flush_ok
    mov ax,83
    stc
    ret
fq_flush_ok:
    clc
    ret

fq_refresh_pending:
    pushad
    push es
    movzx bx,byte ptr [fs_drive]
    mov al,byte ptr [fq_fallback+bx]
    mov byte ptr [file_fat_dirty],al
    cmp word ptr [buffer_pool_segment],0
    je fq_pending_done
    mov es,word ptr [buffer_pool_segment]
    mov al,byte ptr [fs_drive]
    mov cx,word ptr [config_buffers_setting]
    xor bx,bx
fq_pending_next:
    cmp al,byte ptr es:[bx]
    jne fq_pending_advance
    cmp byte ptr es:[bx+2],2
    jne fq_pending_advance
    test byte ptr es:[bx+1],2
    jz fq_pending_advance
    mov byte ptr [file_fat_dirty],1
    jmp fq_pending_done
fq_pending_advance:
    add bx,528
    loop fq_pending_next
fq_pending_done:
    pop es
    popad
    ret

# Retire cached FAT records before the legacy whole-image writer takes over.
fq_discard_volume:
    pushad
    push es
    movzx bx,byte ptr [fs_drive]
    mov byte ptr [fq_fallback+bx],0
    cmp word ptr [buffer_pool_segment],0
    je fq_discard_done
    mov es,word ptr [buffer_pool_segment]
    mov al,byte ptr [fs_drive]
    mov cx,word ptr [config_buffers_setting]
    xor bx,bx
fq_discard_next:
    cmp al,byte ptr es:[bx]
    jne fq_discard_advance
    cmp byte ptr es:[bx+2],2
    jne fq_discard_advance
    mov byte ptr es:[bx+1],0
fq_discard_advance:
    add bx,528
    loop fq_discard_next
fq_discard_done:
    pop es
    popad
    call buffer_pool_refresh_dirty
    ret
fq_fallback: .space FS_MAX_DRIVES
fq_failed: .byte 0
fq_critical: .byte 0
data_flush_failed: .byte 0

# SI=cluster. Prepare cache room for its FAT word before mutation. This path
# propagates eviction failure through allocation's existing error return.
fq_prepare_entry:
    cmp word ptr [buffer_pool_segment],0
    je fq_prepare_ok
    push cx
    push dx
    call buffer_pool_fat_position
fq_prepare_next:
    call data_buffer_prepare
    jc fq_prepare_failed
    inc ax
    loop fq_prepare_next
    pop dx
    pop cx
fq_prepare_ok:
    clc
    ret
fq_prepare_failed:
    pop dx
    pop cx
    stc
    ret
