# SPDX-License-Identifier: GPL-3.0-only
# Experimental data-read critical path; metadata and writes remain separate work.
block_read_critical:
    mov ah,0x3e
    jmp block_data_critical
block_write_critical:
    mov ah,0x3f
    jmp block_data_critical
block_directory_read_critical:
    mov ah,0x18
    jmp block_metadata_area
block_directory_write_critical:
    mov ah,0x19
block_metadata_area:
    push bx
    cmp byte ptr [fs_io_reload],0
    jne block_metadata_fat
    mov bx,word ptr [fs_io_lba]
    cmp bx,1
    jb block_metadata_ready
    or ah,2
    cmp bx,word ptr [fs_root_start]
    jb block_metadata_ready
    add ah,2
    cmp bx,word ptr [fs_data_start]
    jb block_metadata_ready
    add ah,2
    jmp block_metadata_ready
block_metadata_fat:
    or ah,2
block_metadata_ready:
    pop bx
    jmp block_data_critical
block_access_critical:
    inc word ptr [block_critical_serial]
    push bx
    mov al,7
    jmp block_code_ready
block_data_critical:
    inc word ptr [block_critical_serial]
    push bx
    mov al,12
    cmp byte ptr [fs_io_status],0x10
    jne block_not_crc
    mov al,4
    jmp block_code_ready
block_not_crc:
    cmp byte ptr [fs_io_status],3
    jne block_not_protected
    xor al,al
    jmp block_code_ready
block_not_protected:
    cmp byte ptr [fs_io_status],4
    jne block_not_sector
    mov al,8
    jmp block_code_ready
block_not_sector:
    cmp byte ptr [fs_io_status],0x80
    jne block_code_ready
    mov al,2
block_code_ready:
    call system_record_device_error
    mov byte ptr [extended_locus],2
    pop bx
    push word ptr [system_critical_error]
    pushad
    push ds
    push es
    movzx di,al
    mov bp,cs
    mov si,offset disk_header
    mov al,byte ptr [fs_drive]
    mov word ptr [system_critical_error],1
    call sft_public_export
    int 0x24
    mov bp,sp
    mov byte ptr ss:[bp+32],al
    pop es
    pop ds
    popad
    pop word ptr [system_critical_error]
    test ah,0x20
    jnz block_action_allowed
    test al,al
    jnz block_action_allowed
    mov al,3
block_action_allowed:
    cmp al,2
    jne block_read_action
    cmp word ptr [process_depth],0
    je block_read_action
    cmp byte ptr [data_buffer_critical_active],0
    je block_abort_data_ready
    call buffer_pool_discard_volume
    cmp byte ptr [fq_critical],0
    je block_abort_fat_ready
    call fq_discard_volume
    mov byte ptr [file_fat_dirty],0
    mov byte ptr [fq_critical],0
block_abort_fat_ready:
    mov byte ptr [data_buffer_dirty],0
    mov byte ptr [data_buffer_critical_active],0
block_abort_data_ready:
    mov ax,0x0200
    jmp terminate_status
block_read_action:
    ret

block_critical_serial: .word 0
