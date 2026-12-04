# SPDX-License-Identifier: GPL-3.0-only
# Boot-reserved cache storage. Entries:16-byte internal header +512 data bytes.
# This foundation does not yet replace the single-sector data-cache policy.
buffer_pool_initialize:
    pushad
    push es
    mov bx,word ptr [config_buffers_setting]
    add bx,word ptr [config_readahead_setting]
    mov word ptr [buffer_pool_count],bx
    imul bx,bx,33
    mov word ptr [buffer_pool_paragraphs],bx
    mov dx,8
    call mem_alloc
    jc buffer_pool_failed
    mov word ptr [buffer_pool_segment],ax
    mov es,ax
    xor di,di
    xor ax,ax
    mov cx,word ptr [buffer_pool_count]
    imul cx,cx,264
    rep stosw
    xor bx,bx
    mov cx,word ptr [buffer_pool_count]
buffer_pool_entry:
    mov byte ptr es:[bx],0xff
    mov dword ptr es:[bx+4],0xffffffff
    mov ax,bx
    add ax,528
    cmp cx,1
    jne buffer_pool_link
    mov ax,0xffff
buffer_pool_link:
    mov word ptr es:[bx+12],ax
    add bx,528
    loop buffer_pool_entry
    cmp byte ptr [file_fat_dirty],0
    je buffer_pool_bootstrap_data
    movzx bx,byte ptr [fs_drive]
    mov byte ptr [fq_fallback+bx],1
buffer_pool_bootstrap_data:
    cmp byte ptr [data_buffer_dirty],0
    je buffer_pool_bootstrap_done
    mov ax,word ptr [data_buffer_lba]
    call buffer_pool_save
buffer_pool_bootstrap_done:
    pop es
    popad
    clc
    ret
buffer_pool_failed:
    pop es
    popad
    mov ax,8
    stc
    ret
buffer_pool_segment: .word 0
buffer_pool_count: .word 0
buffer_pool_paragraphs: .word 0

# AX=volume-relative LBA, BX=matching header or FFFF. Other registers preserved.
# Valid entries are tagged with the selected logical volume; media identity
# and multiple-entry replacement are separate work still to be implemented.
buffer_pool_locate:
    push ax
    push cx
    push dx
    push es
    cmp word ptr [buffer_pool_segment],0
    je buffer_pool_not_found
    mov es,word ptr [buffer_pool_segment]
    mov cx,word ptr [config_buffers_setting]
    mov dl,byte ptr [fs_drive]
    xor bx,bx
buffer_pool_locate_next:
    test byte ptr es:[bx+1],1
    jz buffer_pool_locate_advance
    cmp dl,byte ptr es:[bx]
    jne buffer_pool_locate_advance
    cmp ax,word ptr es:[bx+4]
    jne buffer_pool_locate_advance
    cmp word ptr es:[bx+6],0
    je buffer_pool_located
buffer_pool_locate_advance:
    add bx,528
    loop buffer_pool_locate_next
buffer_pool_not_found:
    mov bx,0xffff
buffer_pool_located:
    pop es
    pop dx
    pop cx
    pop ax
    ret

# Copy the current staged data sector into an existing/free primary entry.
# Never evict another valid entry here. The current one-sector policy frees
# its old entry before requesting a different sector.
buffer_pool_save:
    cmp word ptr [buffer_pool_segment],0
    je buffer_pool_saved
    pushad
    push es
    call buffer_pool_locate
    mov es,word ptr [buffer_pool_segment]
    cmp bx,0xffff
    jne buffer_pool_save_new
    xor bx,bx
    mov cx,word ptr [config_buffers_setting]
buffer_pool_find_free:
    test byte ptr es:[bx+1],1
    jz buffer_pool_save_new
    add bx,528
    loop buffer_pool_find_free
    pop es
    popad
    stc
    ret
buffer_pool_save_new:
    mov edx,dword ptr [buffer_pool_serial]
    inc dword ptr [buffer_pool_serial]
    mov dword ptr es:[bx+8],edx
buffer_pool_save_entry:
    mov dl,byte ptr [fs_drive]
    mov byte ptr es:[bx],dl
    mov byte ptr es:[bx+1],3
    mov byte ptr es:[bx+2],0
    mov word ptr es:[bx+4],ax
    mov word ptr es:[bx+6],0
    mov di,bx
    add di,16
    mov si,offset data_buffer_bytes
    mov cx,256
    rep movsw
    pop es
    popad
buffer_pool_saved:
    clc
    ret

# Restore authoritative pool contents into the BIOS-safe staging sector.
buffer_pool_restore:
    pushad
    push ds
    push es
    call buffer_pool_locate
    cmp bx,0xffff
    je buffer_pool_restore_miss
    mov si,bx
    add si,16
    mov ax,word ptr [buffer_pool_segment]
    mov ds,ax
    push cs
    pop es
    mov di,offset data_buffer_bytes
    mov cx,256
    rep movsw
    pop es
    pop ds
    popad
    clc
    ret
buffer_pool_restore_miss:
    pop es
    pop ds
    popad
    stc
    ret

buffer_pool_discard_active:
    pushad
    push es
    mov ax,word ptr [data_buffer_lba]
    call buffer_pool_locate
    cmp bx,0xffff
    je buffer_pool_discard_done
    mov es,word ptr [buffer_pool_segment]
    mov byte ptr es:[bx+1],0
buffer_pool_discard_done:
    pop es
    popad
    ret

# Oldest valid dirty data entry on the selected logical volume, AX=LBA.
buffer_pool_first:
    push bp
    mov bp,2
    jmp buffer_pool_first_mask
buffer_pool_first_valid:
    push bp
    mov bp,1
buffer_pool_first_mask:
    push cx
    push edx
    push si
    push di
    push es
    cmp word ptr [buffer_pool_segment],0
    je buffer_pool_first_none
    mov es,word ptr [buffer_pool_segment]
    mov cx,word ptr [config_buffers_setting]
    xor si,si
    mov di,0xffff
    mov edx,0xffffffff
buffer_pool_first_next:
    mov ax,bp
    test byte ptr es:[si+1],al
    jz buffer_pool_first_advance
    cmp bp,1
    je buffer_pool_first_age
    mov al,byte ptr [fs_drive]
    cmp al,byte ptr es:[si]
    jne buffer_pool_first_advance
buffer_pool_first_age:
    cmp di,0xffff
    je buffer_pool_first_choose
    cmp dword ptr es:[si+8],edx
    jae buffer_pool_first_advance
buffer_pool_first_choose:
    mov di,si
    mov edx,dword ptr es:[si+8]
buffer_pool_first_advance:
    add si,528
    loop buffer_pool_first_next
    mov bx,di
    cmp bx,0xffff
    je buffer_pool_first_none
    mov ax,word ptr es:[bx+4]
    pop es
    pop di
    pop si
    pop edx
    pop cx
    pop bp
    clc
    ret
buffer_pool_first_none:
    pop es
    pop di
    pop si
    pop edx
    pop cx
    pop bp
    stc
    ret

buffer_pool_refresh_dirty:
    push ax
    push cx
    push si
    push es
    mov byte ptr [data_buffer_dirty],0
    cmp word ptr [buffer_pool_segment],0
    je buffer_pool_refresh_done
    mov es,word ptr [buffer_pool_segment]
    mov cx,word ptr [config_buffers_setting]
    xor si,si
buffer_pool_refresh_next:
    test byte ptr es:[si+1],2
    jnz buffer_pool_refresh_found
    add si,528
    loop buffer_pool_refresh_next
    jmp buffer_pool_refresh_done
buffer_pool_refresh_found:
    mov byte ptr [data_buffer_dirty],1
buffer_pool_refresh_done:
    pop es
    pop si
    pop cx
    pop ax
    ret

buffer_pool_discard_volume:
    push ax
    push cx
    push si
    push es
    cmp word ptr [buffer_pool_segment],0
    je buffer_pool_discard_volume_done
    mov es,word ptr [buffer_pool_segment]
    mov cx,word ptr [config_buffers_setting]
    mov al,byte ptr [fs_drive]
    xor si,si
buffer_pool_discard_volume_next:
    cmp al,byte ptr es:[si]
    jne buffer_pool_discard_volume_advance
    mov byte ptr es:[si+1],0
buffer_pool_discard_volume_advance:
    add si,528
    loop buffer_pool_discard_volume_next
buffer_pool_discard_volume_done:
    pop es
    pop si
    pop cx
    pop ax
    ret
buffer_pool_serial: .long 0

# Read hits promote an entry just as write hits do. Internal serials implement
# access recency without reproducing the reference's linked-list representation.
buffer_pool_promote:
    pushad
    push es
    call buffer_pool_locate
    cmp bx,0xffff
    je buffer_pool_promote_done
    mov es,word ptr [buffer_pool_segment]
    mov edx,dword ptr [buffer_pool_serial]
    inc dword ptr [buffer_pool_serial]
    mov dword ptr es:[bx+8],edx
buffer_pool_promote_done:
    pop es
    popad
    ret

# Optional clean-root fill from ES:BX. This first metadata stage reuses a clean
# victim, but does not yet evict dirty data during a metadata read.
buffer_pool_save_clean_root:
    pushad
    push ds
    push es
    mov dx,es
    mov si,bx
    push ax
    mov es,word ptr [buffer_pool_segment]
    mov cx,word ptr [config_buffers_setting]
    xor bx,bx
buffer_pool_root_free:
    test byte ptr es:[bx+1],1
    jz buffer_pool_root_slot
    add bx,528
    loop buffer_pool_root_free
    call buffer_pool_first_valid
    jc buffer_pool_root_skip
    test byte ptr es:[bx+1],2
    jnz buffer_pool_root_skip
buffer_pool_root_slot:
    pop ax
    mov byte ptr es:[bx+1],1
    mov byte ptr es:[bx+2],1
    mov word ptr es:[bx+4],ax
    mov word ptr es:[bx+6],0
    mov al,byte ptr [fs_drive]
    mov byte ptr es:[bx],al
    mov eax,dword ptr [buffer_pool_serial]
    inc dword ptr [buffer_pool_serial]
    mov dword ptr es:[bx+8],eax
    mov di,bx
    add di,16
    mov ds,dx
    mov cx,256
    rep movsw
    jmp buffer_pool_root_done
buffer_pool_root_skip:
    pop ax
buffer_pool_root_done:
    pop es
    pop ds
    popad
    ret

buffer_pool_invalidate_clean:
    pushad
    push es
    call buffer_pool_locate
    cmp bx,0xffff
    je buffer_pool_invalidate_done
    mov es,word ptr [buffer_pool_segment]
    test byte ptr es:[bx+1],2
    jnz buffer_pool_invalidate_done
    mov byte ptr es:[bx+1],0
buffer_pool_invalidate_done:
    pop es
    popad
    ret

buffer_pool_purge_clean:
    pushad
    push es
    cmp word ptr [buffer_pool_segment],0
    je buffer_pool_purge_done
    mov es,word ptr [buffer_pool_segment]
    mov cx,word ptr [config_buffers_setting]
    xor bx,bx
buffer_pool_purge_next:
    test byte ptr es:[bx+1],2
    jnz buffer_pool_purge_advance
    mov byte ptr es:[bx+1],0
buffer_pool_purge_advance:
    add bx,528
    loop buffer_pool_purge_next
buffer_pool_purge_done:
    pop es
    popad
    ret

# SI=cluster. Clean FAT sectors share the pool. Pending full-FAT state remains
# authoritative under the existing writer until dirty metadata joins the pool.
buffer_pool_fat_read:
    pushad
    cmp word ptr [buffer_pool_segment],0
    je buffer_pool_fat_read_done
    cmp byte ptr [file_fat_dirty],0
    jne buffer_pool_fat_read_done
    call buffer_pool_fat_position
buffer_pool_fat_read_next:
    call buffer_pool_fat_sector
    inc ax
    loop buffer_pool_fat_read_next
buffer_pool_fat_read_done:
    popad
    ret

# AX=first primary-FAT LBA, CX=one or two sectors for the entry word.
buffer_pool_fat_position:
    mov ax,si
    cmp byte ptr [fs_fat_bits],16
    je buffer_pool_fat_position16
    shr ax,1
    add ax,si
    jmp buffer_pool_fat_position_ready
buffer_pool_fat_position16:
    shl ax,1
buffer_pool_fat_position_ready:
    mov dx,ax
    and dx,511
    shr ax,9
    inc ax
    mov cx,1
    cmp dx,511
    jne buffer_pool_fat_position_done
    inc cx
buffer_pool_fat_position_done:
    ret

buffer_pool_fat_sector:
    pushad
    push es
    mov dx,ax
    dec dx
    shl dx,9
    add dx,word ptr [fs_fat_offset]
    mov es,word ptr [fs_fat_segment]
    call buffer_pool_locate
    cmp bx,0xffff
    je buffer_pool_fat_sector_miss
    push ax
    push ds
    mov si,bx
    add si,16
    mov di,dx
    mov ax,word ptr [buffer_pool_segment]
    mov ds,ax
    mov cx,256
    rep movsw
    pop ds
    pop ax
    call buffer_pool_promote
    jmp buffer_pool_fat_sector_done
buffer_pool_fat_sector_miss:
    mov bx,dx
    call buffer_pool_save_clean_root
    call buffer_pool_locate
    cmp bx,0xffff
    je buffer_pool_fat_sector_done
    mov es,word ptr [buffer_pool_segment]
    mov byte ptr es:[bx+2],2
buffer_pool_fat_sector_done:
    pop es
    popad
    ret

# FAT12 may modify a packed word crossing a sector boundary. Invalidate both
# cached sectors before mutating the private image, preserving the new value AX.
buffer_pool_invalidate_fat_entry:
    pushad
    cmp word ptr [buffer_pool_segment],0
    je buffer_pool_invalidate_fat_done
    call buffer_pool_fat_position
buffer_pool_invalidate_fat_next:
    call buffer_pool_invalidate_clean
    inc ax
    loop buffer_pool_invalidate_fat_next
buffer_pool_invalidate_fat_done:
    popad
    ret
