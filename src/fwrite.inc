# SPDX-License-Identifier: GPL-3.0-only
# Synchronous file creation/writes on supported media; directory entry identity lives in SFT.
file_create:
    mov byte ptr [fc_pending_fat_fail],0
    # Exclusive-create capacity failure precedes path resolution on PC DOS.
    cmp byte ptr ss:[bp+15], 0x5b
    jne fc_resolve_path
    call file_reserve_handle
    jc error
fc_resolve_path:
    mov es, word ptr ss:[bp+16]
    mov si, word ptr ss:[bp+10]
    call fs_name_from_path
    jc error
    mov byte ptr [file_open_mode], 2
    cmp dword ptr [fs_name], 0x204e4f43
    je file_open_con
    cmp dword ptr [fs_name], 0x204c554e
    je file_open_nul
    mov byte ptr [file_open_kind],0
    call driver_find
    jnc file_open_slot
    cmp byte ptr [fs_is_root], 0
    jne file_access_denied
    test word ptr ss:[bp+12], 0x18
    jnz file_access_denied
    call file_reserve_handle          # preflight handle capacity before truncation
    jc error
    mov word ptr [fc_old_cluster], 0
fc_lookup_retry:
    mov byte ptr [fs_io_status],0
    call fs_lookup_attributes
    jnc fc_lookup_done
    cmp ax,30
    jne fc_new
    cmp byte ptr [fs_io_status],0
    je error
    call block_directory_read_critical
    cmp al,1
    je fc_lookup_retry
    jmp fc_critical_fail
fc_lookup_done:
    cmp byte ptr ss:[bp+15], 0x5b
    jne fc_truncate
    test byte ptr [fs_attributes], 0x10
    jnz file_access_denied
    mov ax, 80
    jmp error
fc_truncate:
    test byte ptr [fs_attributes], 0x11
    jnz file_access_denied
    mov si, word ptr [fs_cluster]
    call file_validate_chain
    jc error
    mov ax, word ptr [fs_cluster]
    mov word ptr [fc_old_cluster], ax
    # Existing creation releases the tail before publishing the zero-size entry.
    # A failed directory write leaves the original first cluster at EOF.
    test ax,ax
    jz fc_entry_ready
    mov si,ax
    call fs_fat_get
    call file_is_eof
    jnc fc_mark_first
    mov si,ax
    call file_free_chain
    jc error
fc_mark_first:
    mov si,word ptr [fc_old_cluster]
    mov ax,0xfff
    cmp byte ptr [fs_fat_bits],16
    jne fc_tail_eof
    mov ax,0xffff
fc_tail_eof:
    call fs_fat_set
    mov byte ptr [file_fat_dirty],1
    call file_flush_fat_creation
    jnc fc_entry_ready
    cmp ax,83
    jne error
    mov byte ptr [fc_pending_fat_fail],1
    jmp fc_entry_ready
fc_new:
    cmp ax, 2
    jne error
    call file_empty_slot
    jc error
fc_entry_ready:
    push cs
    pop es
    mov ax, word ptr [fs_entry_lba]
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    jc write_read_error
    mov di, word ptr [fs_entry_offset]
    add di, offset fs_sector
    push di
    xor ax, ax
    mov cx, 16
    rep stosw
    pop di
    mov si, offset fs_name
    mov cx, 11
    rep movsb
    mov al, byte ptr ss:[bp+12]
    and al, 7
    or al, 0x20
    mov byte ptr es:[di], al
    mov byte ptr [fs_attributes], al
    call file_clock_stamp
    mov word ptr es:[di+11], cx
    mov word ptr es:[di+13], dx
    mov ax, word ptr [fs_entry_lba]
    mov bx, offset fs_sector
fc_metadata_retry:
    call fs_write
    jnc fc_metadata_written
    push ax
    call block_directory_write_critical
    cmp al,1
    je fc_metadata_again
    pop ax
fc_critical_fail:
    mov word ptr [fs_cached_lba],0xffff
    mov ax,83
    call system_record_error
    mov ax,5
    jmp error_trace
fc_metadata_again:
    pop ax
    jmp fc_metadata_retry
fc_metadata_written:
    cmp byte ptr [fc_pending_fat_fail],0
    je fc_metadata_no_pending_fail
    cmp byte ptr [fat_primary_complete],0
    je fc_critical_fail
    # Primary FAT is durable; retain the cached truncation through mirror Fail.
    mov si,word ptr [fc_old_cluster]
    xor ax,ax
    call fs_fat_set
    mov byte ptr [file_fat_dirty],1
    mov word ptr [file_alloc_hint],2
    mov al,byte ptr [fs_drive]
    mov byte ptr [fs_loaded_drive],al
    jmp fc_critical_fail
fc_metadata_no_pending_fail:
    mov si, word ptr [fc_old_cluster]
    call file_free_chain
    jc error
    call file_flush_fat
    jc error
    mov word ptr [fs_cluster], 0
    mov dword ptr [fs_size], 0
    mov byte ptr [file_open_kind], 0
    mov byte ptr [extended_locus],1
    jmp file_open_slot

# Return fs_entry_lba/offset for a free entry in the resolved parent.
file_empty_slot:
    mov word ptr [fc_index], 0
fc_scan_slot:
    mov ax, word ptr [fc_index]
    call directory_write_sector
    jc fc_slot_return
    mov word ptr [fs_entry_lba], ax
    push cs
    pop es
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    jc file_fault_read
    mov di, word ptr [fc_index]
    and di, 15
    shl di, 5
    mov word ptr [fs_entry_offset], di
    cmp byte ptr [fs_sector+di], 0
    je fc_slot_ok
    cmp byte ptr [fs_sector+di], 0xe5
    je fc_slot_ok
    inc word ptr [fc_index]
    jnz fc_scan_slot
fc_no_slot:
    mov ax, 5
    stc
    ret
fc_slot_ok:
    clc
fc_slot_return:
    ret

# Validate the whole chain before any destructive truncation. SI=first cluster.
file_validate_chain:
    push cx
    push si
    mov cx, word ptr [fs_max_cluster]
    test si, si
    jz fv_ok
fv_next:
    cmp si, 2
    jb fv_bad
    cmp si, word ptr [fs_max_cluster]
    ja fv_bad
    call fs_fat_get
    call file_is_eof
    jnc fv_ok
    mov si, ax
    loop fv_next
fv_bad:
    pop si
    pop cx
    mov ax, 30
    stc
    ret
fv_ok:
    pop si
    pop cx
    clc
    ret
# AX FAT value: CF clear for EOF, set otherwise. AX preserved.
file_is_eof:
    cmp byte ptr [fs_fat_bits], 16
    je file_is_eof16
    cmp ax, 0xff8
    ret
file_is_eof16:
    cmp ax, 0xfff8
    ret
file_free_chain:
    test si, si
    jz ff_done
    call file_validate_chain
    jc ff_return
ff_next:
    call fs_fat_get
    mov word ptr [ff_next_cluster], ax
    xor ax, ax
    call fs_fat_set
    mov byte ptr [file_fat_dirty], 1
    mov ax, word ptr [ff_next_cluster]
    call file_is_eof
    jnc ff_finished
    mov si, ax
    jmp ff_next
ff_finished:
    mov word ptr [file_alloc_hint], 2
ff_done:
    clc
ff_return:
    ret

# DI=SFT. Refresh mutable metadata on its recorded drive.
file_refresh:
    cmp byte ptr [di+13], 0
    jne fr_success
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov al, byte ptr [di+14]
    call fs_select_drive
    jc fr_return
    cmp byte ptr [di+26], 0
    jne fr_wrong_disk
    cmp byte ptr [di+28], 0
    jne fr_pending_fcb
    push cs
    pop es
    mov ax, word ptr [di+16]
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    jc fr_read_error
    mov si, word ptr [di+18]
    add si, offset fs_sector
    test byte ptr [di+27],8
    jnz fr_cached_allocation
    mov ax, word ptr [si+26]
    mov word ptr [di+2], ax
    mov eax, dword ptr [si+28]
    mov dword ptr [di+4], eax
fr_cached_allocation:
    mov al, byte ptr [si+11]
    test byte ptr [di+27],2
    jz fr_archive_ready
    # Pending publication retains the SFT's complete cached attributes.
    mov al,byte ptr [di+20]
fr_archive_ready:
    mov byte ptr [di+20],al
    # Open-file timestamps stay authoritative until an explicit update/commit.
    clc
    jmp fr_return
fr_pending_fcb:
    clc
    jmp fr_return
fr_wrong_disk:
    mov ax, 34
    stc
    jmp fr_return
fr_read_error:
    mov ax, 30
    stc
fr_return:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret
fr_success:
    clc
    ret

file_disk_write:
    mov ax,word ptr [block_critical_serial]
    mov word ptr [fw_critical_serial],ax
    call file_check_buffer
    jc error
    call file_refresh
    jc error
    and byte ptr [di+30],0xbf
    mov eax,dword ptr [di+4]
    mov dword ptr [fw_original_size],eax
    mov ax,word ptr [di+2]
    mov word ptr [fw_original_cluster],ax
    mov word ptr [fw_file],di
    mov word ptr [fw_done], 0
    mov word ptr [fw_error], 0
    mov ax, word ptr ss:[bp+12]
    mov word ptr [fw_left], ax
    mov ax, word ptr ss:[bp+10]
    mov word ptr [fw_user], ax
    mov ax, word ptr ss:[bp+16]
    mov word ptr [fw_user+2], ax
    mov eax, dword ptr [di+8]
    test eax, eax
    js file_access_denied
    mov dword ptr [fw_requested], eax
    mov dword ptr [fw_cursor], eax
    cmp eax, dword ptr [di+4]
    jbe fw_no_gap
    mov eax, dword ptr [di+4]
    mov dword ptr [fw_cursor], eax
fw_no_gap:
    cmp word ptr [fw_left], 0
    jne fw_loop
    mov eax, dword ptr [fw_requested]
    cmp eax, dword ptr [di+4]
    jbe fw_truncate
fw_loop:
    mov eax, dword ptr [fw_cursor]
    cmp eax, dword ptr [fw_requested]
    jb fw_have_work
    cmp word ptr [fw_left], 0
    je fw_finish
fw_have_work:
    call file_write_sector
    jc fw_failed
    test ax, ax
    jz fw_finish                    # disk full: report actual written byte count
    # Direct existing-data runs; extension, gaps, partial edges and VERIFY
    # retain the buffered path until their request contexts are implemented.
    cmp byte ptr [verify_flag],0
    jne fw_buffered_chunk
    mov eax,dword ptr [fw_cursor]
    cmp eax,dword ptr [fw_requested]
    jb fw_buffered_chunk
    test ax,511
    jnz fw_buffered_chunk
    cmp word ptr [fw_left],512
    jb fw_buffered_chunk
    mov di,word ptr [fw_file]
    mov edx,dword ptr [di+4]
    sub edx,eax
    jc fw_buffered_chunk
    cmp edx,512
    jb fw_buffered_chunk
    movzx eax,word ptr [fw_left]
    cmp edx,eax
    jae fw_run_left_ready
    mov ax,dx
fw_run_left_ready:
    mov word ptr [fs_range_left],ax
    mov ax,word ptr [fw_sector_in_cluster]
    mov word ptr [fs_range_cluster_sector],ax
    mov si,word ptr [di+24]
    les di,dword ptr [fw_user]
    call read_run_plan
    cmp word ptr [read_run_count],0
    je fw_buffered_chunk
    call data_buffer_flush
    jc fw_failed
    call write_run_transfer
    jc fw_failed
    mov word ptr [fw_chunk],ax
    mov di,word ptr [fw_file]
    mov si,word ptr [read_run_last_cluster]
    mov word ptr [di+24],si
    movzx eax,word ptr [fw_chunk]
    add eax,dword ptr [fw_cursor]
    dec eax
    shr eax,9
    mov cl,byte ptr [fs_cluster_shift]
    shr eax,cl
    mov word ptr [di+22],ax
    jmp fw_write_count
fw_buffered_chunk:
    mov cx,512
    mov bx, word ptr [fw_cursor]
    and bx, 511
    mov word ptr [fw_sector_offset], bx
    sub cx, bx
    mov eax, dword ptr [fw_requested]
    sub eax, dword ptr [fw_cursor]
    ja fw_gap_chunk
    cmp cx, word ptr [fw_left]
    jbe fw_chunk_ready
    mov cx, word ptr [fw_left]
    jmp fw_chunk_ready
fw_gap_chunk:
    cmp eax, 512
    jae fw_chunk_ready
    cmp cx, ax
    jbe fw_chunk_ready
    mov cx, ax
fw_chunk_ready:
    mov word ptr [fw_chunk], cx
    push cs
    pop es
    mov ax, word ptr [fw_lba]
    mov bx, offset fs_sector
    call data_buffer_prepare
    jc fw_failed
    call fs_read
    jc fw_read_failed
    mov di, offset fs_sector
    add di, word ptr [fw_sector_offset]
    mov eax, dword ptr [fw_cursor]
    cmp eax, dword ptr [fw_requested]
    jae fw_copy_user
    xor al, al
    rep stosb
    jmp fw_write_sector
fw_copy_user:
    push ds
    lds si, dword ptr [fw_user]
    rep movsb
    pop ds
fw_write_sector:
    cmp byte ptr [verify_flag],0
    jne fw_uncached_write
    cmp word ptr [fw_chunk],512
    jae fw_uncached_write
    mov eax,dword ptr [fw_cursor]
    cmp eax,dword ptr [fw_requested]
    jb fw_uncached_write
    mov ax,word ptr [fw_lba]
    call data_buffer_store
    jc fw_failed
    jmp fw_write_count
fw_uncached_write:
    call data_buffer_flush
    jc fw_failed
    mov ax, word ptr [fw_lba]
    mov bx, offset fs_sector
fw_data_retry:
    call fs_write
    jnc fw_write_count
    push ax
    call block_write_critical
    cmp al,1
    je fw_data_again
    test al,al
    jz fw_data_ignored
    pop ax
    mov ax,83
    jmp fw_failed
fw_data_again:
    pop ax
    jmp fw_data_retry
fw_data_ignored:
    pop ax
fw_write_count:
    movzx eax, word ptr [fw_chunk]
    mov edx, dword ptr [fw_cursor]
    add dword ptr [fw_cursor], eax
    cmp edx, dword ptr [fw_requested]
    jb fw_update_size
    add word ptr [fw_done], ax
    sub word ptr [fw_left], ax
    add word ptr [fw_user], ax
fw_update_size:
    mov di, word ptr [fw_file]
    mov eax, dword ptr [fw_cursor]
    cmp eax, dword ptr [di+4]
    jbe fw_loop
    mov dword ptr [di+4], eax
    jmp fw_loop
fw_read_failed:
    mov ax, 30
    jmp fw_failed
fw_write_failed:
    call file_write_error_code
fw_failed:
    mov word ptr [fw_error], ax
fw_finish:
    # An unaccepted first data request has nothing to publish. Preserve the
    # chosen critical failure rather than provoking a second metadata error.
    cmp word ptr [fw_error],83
    jne fw_finish_commit
    cmp word ptr [fw_done],0
    jne fw_finish_commit
    cmp byte ptr [file_fat_dirty],0
    jne fw_finish_commit
    mov ax,83
    jmp error
fw_finish_commit:
    mov di, word ptr [fw_file]
    movzx eax, word ptr [fw_done]
    add dword ptr [di+8], eax
    or byte ptr [di+20], 0x20
    test byte ptr [di+27],8
    jnz fw_defer_publication
    cmp byte ptr [data_buffer_dirty],0
    je fw_flush_publication
    mov eax,dword ptr [di+4]
    cmp eax,dword ptr [fw_original_size]
    jne fw_defer_publication
    mov ax,word ptr [di+2]
    cmp ax,word ptr [fw_original_cluster]
    jne fw_defer_publication
fw_flush_publication:
    call file_flush_fat
    jc fw_finish_error
    cmp byte ptr [di+28],0
    jne fw_publish_now
    mov eax,dword ptr [di+4]
    cmp eax,dword ptr [fw_original_size]
    jne fw_publish_now
    mov ax,word ptr [di+2]
    cmp ax,word ptr [fw_original_cluster]
    jne fw_publish_now
    or byte ptr [di+27],2
    jmp fw_publication_ready
fw_defer_publication:
    or byte ptr [di+27],10
    jmp fw_publication_ready
fw_publish_now:
    call file_publish
    jc fw_finish_error
    and byte ptr [di+27],0xfd
fw_publication_ready:
    cmp word ptr [fw_done],0
    jne fw_mark_timestamp
    cmp word ptr [fw_error], 0
    jne fw_timestamp_ready
fw_mark_timestamp:
    or byte ptr [di+27],1
fw_timestamp_ready:
    mov ax, word ptr [fw_error]
    test ax, ax
    jnz error
    mov ax,word ptr [block_critical_serial]
    cmp ax,word ptr [fw_critical_serial]
    je fw_success_locus_ready
    mov byte ptr [extended_locus],1
fw_success_locus_ready:
    mov ax, word ptr [fw_done]
    mov word ptr ss:[bp+14], ax
    jmp success
fw_finish_error:
    mov byte ptr [fs_loaded_drive], 0xff
    cmp ax, 19
    jne error
    # A protected write cannot publish truncation/allocation metadata. Reload
    # the authoritative directory/FAT before exporting this handle's state.
    push ax
    call file_refresh
    pop ax
    jmp error

# Resolve/allocate cluster for fw_cursor, return AX=1 (sector), 0 (full), CF/error.
file_write_sector:
    mov eax, dword ptr [fw_cursor]
    shr eax, 9
    mov bx, word ptr [fs_spc]
    dec bx
    and bx, ax
    mov word ptr [fw_sector_in_cluster], bx
    mov cl, byte ptr [fs_cluster_shift]
    shr eax, cl
    cmp eax, 0xffff
    jae fws_full
    mov word ptr [fw_cluster_index], ax
    mov di, word ptr [fw_file]
    mov si, word ptr [di+2]
    test si, si
    jnz fws_walk
    call file_write_alloc_cluster
    jc fws_return
    test ax, ax
    jz fws_return
    mov di, word ptr [fw_file]
    mov word ptr [di+2], ax
    mov si, ax
fws_walk:
    cmp word ptr [fw_cluster_index], 0
    je fws_found
    call fs_fat_get
    call file_is_eof
    jc fws_existing
    mov word ptr [fw_previous_cluster], si
    call file_write_alloc_cluster
    jc fws_return
    test ax, ax
    jz fws_return
    push ax
    mov si, word ptr [fw_previous_cluster]
    call fs_fat_set
    # Allocation may have flushed its EOF before this final chain link.
    mov byte ptr [file_fat_dirty],1
    pop ax
    mov si, ax
    jmp fws_advance
fws_existing:
    cmp ax, 2
    jb fws_bad
    cmp ax, word ptr [fs_max_cluster]
    ja fws_bad
    mov si, ax
fws_advance:
    dec word ptr [fw_cluster_index]
    jmp fws_walk
fws_found:
    mov di, word ptr [fw_file]
    mov word ptr [di+24], si
    mov eax, dword ptr [fw_cursor]
    shr eax, 9
    mov cl, byte ptr [fs_cluster_shift]
    shr eax, cl
    mov word ptr [di+22], ax
    mov ax, si
    call fs_cluster_lba
    add ax, word ptr [fw_sector_in_cluster]
    mov word ptr [fw_lba], ax
    mov ax, 1
    clc
fws_return:
    ret
fws_full:
    xor ax, ax
    ret
fws_bad:
    mov ax, 30
    stc
    ret

# A partial first-sector write can retain a whole single-sector cluster in
# the existing cache; allocation itself need not write the zero-filled sector.
file_write_alloc_cluster:
    mov byte ptr [file_alloc_cache_zero],0
    cmp byte ptr [verify_flag],0
    jne fwa_allocate
    cmp word ptr [fs_spc],1
    jne fwa_allocate
    cmp word ptr [fw_left],0
    je fwa_allocate
    cmp word ptr [fw_left],512
    jae fwa_allocate
    mov eax,dword ptr [fw_cursor]
    cmp eax,dword ptr [fw_requested]
    jne fwa_allocate
    mov byte ptr [file_alloc_cache_zero],1
fwa_allocate:
    call file_alloc_cluster
    mov byte ptr [file_alloc_cache_zero],0
    ret
file_alloc_cache_zero: .byte 0

# Allocate and zero a whole cluster, without publishing it in a file yet.
file_alloc_cluster:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov si, word ptr [file_alloc_hint]
    cmp si, word ptr [fs_max_cluster]
    jbe fa_scan_init
    mov si, 2
fa_scan_init:
    mov cx, word ptr [fs_max_cluster]
    dec cx
fa_scan:
    call fs_fat_get
    test ax, ax
    jz fa_found
    inc si
    cmp si, word ptr [fs_max_cluster]
    jbe fa_scan_next
    mov si, 2
fa_scan_next:
    loop fa_scan
    xor ax, ax
    clc
    jmp fa_return
fa_found:
    mov word ptr [fa_cluster], si
    inc si
    mov word ptr [file_alloc_hint], si
    cmp byte ptr [file_alloc_cache_zero],0
    je fa_zero_direct
    # Reserve/update FAT before requesting the new partial data sector. Clear
    # the eligibility flag while eviction may enter critical Abort cleanup.
    mov byte ptr [file_alloc_cache_zero],0
    mov si,word ptr [fa_cluster]
    call fq_prepare_entry
    jc fa_return
    call fa_mark_fat
    mov ax,word ptr [fa_cluster]
    call fs_cluster_lba
    call data_buffer_prepare
    jc fa_return
    mov byte ptr [file_alloc_cache_zero],1
fa_zero_direct:
    push cs
    pop es
    mov di, offset fs_sector
    xor ax, ax
    push cx
    mov cx, 256
    rep stosw
    pop cx
    mov ax, word ptr [fa_cluster]
    call fs_cluster_lba
    mov bx, offset fs_sector
    mov cx, word ptr [fs_spc]
    cmp byte ptr [file_alloc_cache_zero],0
    je fa_zero
    call data_buffer_store
    jc fa_return
    jmp fa_allocated_return
fa_zero:
    call fs_write
    jc fa_write_error
    inc ax
    loop fa_zero
fa_mark_allocated:
    call fa_mark_fat
fa_allocated_return:
    mov ax, word ptr [fa_cluster]
    clc
    jmp fa_return
fa_write_error:
    call file_write_error_code
fa_return:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

fa_mark_fat:
    mov si, word ptr [fa_cluster]
    mov ax, 0xfff
    cmp byte ptr [fs_fat_bits], 16
    jne fa_eof
    mov ax, 0xffff
fa_eof:
    call fs_fat_set
    mov byte ptr [file_fat_dirty], 1
    ret

file_flush_fat:
    cmp byte ptr [file_fat_dirty], 0
    je ffl_ok
    call fq_discard_volume
    push di
    call write_flush_fat_critical
    pop di
    jc ffl_critical_return
    mov byte ptr [file_fat_dirty], 0
    call disk_invalidate_free
ffl_ok:
    clc
ffl_critical_return:
    ret

# Existing creation publishes both FAT copies before directory metadata even
# after a Fail on one copy. Keep the failure for the public create result.
file_flush_fat_creation:
    cmp byte ptr [file_fat_dirty],0
    je ffl_ok
    call fq_discard_volume
    push di
    call write_flush_fat_creation
    pop di
    jc ffl_critical_return
    mov byte ptr [file_fat_dirty],0
    call disk_invalidate_free
    clc
    ret

# DI=SFT, persist metadata (data and FAT are already durable).
file_publish:
    cmp byte ptr [di+28], 0
    je fp_publish
    clc
    ret
fp_publish:
    push di
    push cs
    pop es
    mov ax, word ptr [di+16]
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    jc fp_read_error
    mov si, word ptr [di+18]
    add si, offset fs_sector
    mov ax, word ptr [di+2]
    mov word ptr [si+26], ax
    mov eax, dword ptr [di+4]
    mov dword ptr [si+28], eax
    mov al, byte ptr [di+20]
    mov byte ptr [si+11], al
    mov ax, word ptr [di+16]
    call fs_write
    jc fp_write_error
    pop di
    clc
    ret
fp_read_error:
    pop di
    jmp file_fault_read
fp_write_error:
    pop di
    jmp file_fault_write
file_fault_read:
    mov ax, 30
    stc
    ret
file_fault_write:
    call file_write_error_code
    stc
    ret
file_write_error_code:
    mov ax, 29
    cmp byte ptr [fs_io_status], 3
    jne fwe_done
    mov ax, 19
fwe_done:
    ret

# CX=0 truncates/extends at the current file position.
fw_truncate:
    mov si, word ptr [di+2]
    call file_validate_chain
    jc error
    mov eax, dword ptr [fw_requested]
    test eax, eax
    jz fwt_empty
    dec eax
    mov cl, byte ptr [fs_cluster_shift]
    add cl, 9
    shr eax, cl
    mov cx, ax
    mov si, word ptr [di+2]
fwt_walk:
    jcxz fwt_keep
    call fs_next_cluster
    jc error
    loop fwt_walk
fwt_keep:
    call fs_fat_get
    call file_is_eof
    jnc fwt_set_size
    mov word ptr [fwt_release], ax
    mov ax, 0xfff
    cmp byte ptr [fs_fat_bits], 16
    jne fwt_eof
    mov ax, 0xffff
fwt_eof:
    call fs_fat_set
    mov byte ptr [file_fat_dirty], 1
    mov si, word ptr [fwt_release]
    call file_free_chain
    jc error
    jmp fwt_set_size
fwt_empty:
    mov word ptr [di+2], 0
    call file_free_chain
    jc error
fwt_set_size:
    mov eax, dword ptr [fw_requested]
    mov dword ptr [di+4], eax
    # Zero-count shrink updates the open record before any physical write.
    or byte ptr [di+20],0x20
    or byte ptr [di+27],11
    xor ax,ax
    mov word ptr ss:[bp+14],ax
    jmp success

file_set_attributes:
    mov es, word ptr ss:[bp+16]
    mov si, word ptr ss:[bp+10]
    call fs_name_from_path
    jc error
attribute_lookup_retry:
    mov byte ptr [fs_io_status],0
    call fs_lookup_attributes
    jnc attribute_lookup_done
    cmp ax,30
    jne error
    cmp byte ptr [fs_io_status],0
    je error
    call block_directory_read_critical
    cmp al,1
    je attribute_lookup_again
    jmp attribute_critical_fail
attribute_lookup_again:
    mov byte ptr [extended_locus],1
    jmp attribute_lookup_retry
attribute_lookup_done:
    push cs
    pop es
    mov ax, word ptr [fs_entry_lba]
    mov bx, offset fs_sector
attribute_sector_read_retry:
    call fs_read
    jnc attribute_sector_read_done
    push ax
    call block_directory_read_critical
    cmp al,1
    je attribute_sector_read_again
    pop ax
    jmp attribute_critical_fail
attribute_sector_read_again:
    mov byte ptr [extended_locus],1
    pop ax
    jmp attribute_sector_read_retry
attribute_sector_read_done:
    mov si, word ptr [fs_entry_offset]
    add si, offset fs_sector
    mov al, byte ptr [si+11]
    and al, 0x18
    mov dl, byte ptr ss:[bp+12]
    and dl, 0x27
    or al, dl
    mov byte ptr [si+11], al
    mov ax, word ptr [fs_entry_lba]
attribute_metadata_retry:
    call fs_write
    jnc attribute_metadata_done
    push ax
    call block_directory_write_critical
    cmp al,1
    je attribute_metadata_again
    pop ax
attribute_critical_fail:
    mov word ptr [fs_cached_lba],0xffff
    mov ax,83
    call system_record_error
    mov ax,2
    jmp error_trace
attribute_metadata_again:
    pop ax
    jmp attribute_metadata_retry
attribute_metadata_done:
    mov word ptr [fs_cached_lba], 0xffff
    mov word ptr ss:[bp+14],0
    jmp success

file_commit:
    mov byte ptr [extended_locus],1
    mov bx, word ptr ss:[bp+8]
    call handle_get
    jc error
    cmp byte ptr [di+27],0
    jne commit_refresh_retry
    cmp byte ptr [di+13],0
    jne commit_clean_done
    mov al,byte ptr [di+14]
    call fs_select_drive
    jc error
    cmp byte ptr [di+26],0
    je commit_clean_done
    mov ax,34
    jmp error
commit_clean_done:
    jmp success
commit_refresh_retry:
    mov byte ptr [fs_io_status],0
    push dword ptr [di+4]
    push word ptr [di+2]
    call file_refresh
    pop word ptr [di+2]
    pop dword ptr [di+4]
    jnc commit_refresh_ready
    cmp ax,30
    jne error
    cmp byte ptr [fs_io_status],0
    je error
    call block_directory_read_critical
    cmp al,1
    je commit_refresh_retry
    mov ax,83
    jmp error
commit_refresh_ready:
    mov al,byte ptr [di+27]
    push ax
    call file_clock_close
    pop dx
    jc error
    and dl,3
    or byte ptr [di+27],dl
    jmp success
file_datetime:
    mov bx,word ptr ss:[bp+8]
    call handle_get
    jc error
    cmp byte ptr [di+13],0
    jne file_invalid_handle
    # Time/date are cached open-file metadata; no media access here.
    cmp byte ptr ss:[bp+14],0
    je file_datetime_get
    cmp byte ptr ss:[bp+14],1
    jne file_invalid_function
    cmp byte ptr [di+26],0
    je file_datetime_cached_set
    mov ax,34
    jmp error
file_datetime_cached_set:
    call sft_public_address
    mov bx,ax
    mov ax,PUBLIC_SFT_SEGMENT
    mov es,ax
    mov ax,word ptr ss:[bp+12]
    mov word ptr es:[bx+13],ax
    mov ax,word ptr ss:[bp+10]
    mov word ptr es:[bx+15],ax
    and byte ptr [di+27],0xfe
    or byte ptr [di+27],4
    jmp success
file_datetime_get:
    call sft_public_address
    mov bx,ax
    mov ax,PUBLIC_SFT_SEGMENT
    mov es,ax
    mov ax,word ptr es:[bx+13]
    mov word ptr ss:[bp+12],ax
    mov ax,word ptr es:[bx+15]
    mov word ptr ss:[bp+10],ax
    jmp success

fc_pending_fat_fail: .byte 0
fc_old_cluster: .word 0
fc_index: .word 0
ff_next_cluster: .word 0
fw_file: .word 0
fw_done: .word 0
fw_error: .word 0
fw_left: .word 0
fw_user: .long 0
fw_requested: .long 0
fw_cursor: .long 0
fw_lba: .word 0
fw_sector_offset: .word 0
fw_sector_in_cluster: .word 0
fw_cluster_index: .word 0
fw_previous_cluster: .word 0
fw_chunk: .word 0
fa_cluster: .word 0
fwt_release: .word 0
file_alloc_hint: .word 2
file_fat_dirty: .byte 0

fw_original_size: .long 0
fw_original_cluster: .word 0

fw_critical_serial: .word 0
