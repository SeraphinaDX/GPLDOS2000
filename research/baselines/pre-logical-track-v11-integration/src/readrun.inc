# SPDX-License-Identifier: GPL-3.0-only
# Contiguous full-sector data requests; partial edges retain the buffered path.
read_run_plan:
    pushad
    mov word ptr [read_run_count],0
    mov ax,word ptr [fs_range_left]
    shr ax,9
    cmp ax,127
    jbe read_run_limit_ready
    mov ax,127
read_run_limit_ready:
    mov word ptr [read_run_limit],ax
    movzx eax,di
    neg eax
    add eax,0x10000
    shr eax,9
    cmp ax,word ptr [read_run_limit]
    jae read_run_segment_ready
    mov word ptr [read_run_limit],ax
read_run_segment_ready:
    # ISA DMA cannot cross a physical 64 KiB page even when ES:DI fits.
    xor eax,eax
    mov ax,es
    shl eax,4
    movzx edx,di
    add eax,edx
    and eax,0xffff
    neg eax
    add eax,0x10000
    shr eax,9
    cmp ax,word ptr [read_run_limit]
    jae read_run_dma_ready
    mov word ptr [read_run_limit],ax
read_run_dma_ready:
    cmp word ptr [read_run_limit],0
    je read_run_plan_done
    mov bx,word ptr [fs_range_cluster_sector]
    mov ax,si
    call fs_cluster_lba
    add ax,bx
    mov word ptr [read_run_lba],ax
    cmp byte ptr [fs_drive],2
    jae read_run_plan_next
    xor dx,dx
    mov cx,18
    div cx
    mov ax,18
    sub ax,dx
    cmp ax,word ptr [read_run_limit]
    jae read_run_plan_next
    mov word ptr [read_run_limit],ax
read_run_plan_next:
    mov ax,si
    call fs_cluster_lba
    add ax,bx
    mov dx,word ptr [read_run_lba]
    add dx,word ptr [read_run_count]
    cmp ax,dx
    jne read_run_plan_done
    inc word ptr [read_run_count]
    mov word ptr [read_run_last_cluster],si
    mov word ptr [read_run_last_sector],bx
    mov ax,word ptr [read_run_count]
    cmp ax,word ptr [read_run_limit]
    jae read_run_plan_done
    inc bx
    cmp bx,word ptr [fs_spc]
    jb read_run_plan_next
    xor bx,bx
    call fs_fat_get
    cmp ax,2
    jb read_run_plan_done
    cmp ax,word ptr [fs_max_cluster]
    ja read_run_plan_done
    mov si,ax
    jmp read_run_plan_next
read_run_plan_done:
    popad
    ret

read_run_transfer:
    mov byte ptr [read_run_command],2
    jmp data_run_transfer
write_run_transfer:
    mov byte ptr [read_run_command],3
data_run_transfer:
    push bx
    push cx
    mov bx,di
read_run_retry:
    mov ax,word ptr [read_run_lba]
    mov cx,word ptr [read_run_count]
    call read_run_bios
    jnc read_run_accepted
    cmp byte ptr [read_run_command],3
    je data_run_write_error
    call block_read_critical
    jmp data_run_action
data_run_write_error:
    call block_write_critical
data_run_action:
    cmp al,1
    je read_run_retry
    test al,al
    jz read_run_accepted
    pop cx
    pop bx
    mov ax,83
    stc
    ret
read_run_accepted:
    mov ax,word ptr [read_run_count]
    shl ax,9
    pop cx
    pop bx
    clc
    ret

# AX=LBA, CX=sector count, ES:BX=destination; preserve all general registers.
read_run_bios:
    pushad
    mov word ptr [fs_io_lba],ax
    mov byte ptr [fs_io_reload],0
    mov si,ax
    mov di,cx
    cmp byte ptr [fs_drive],2
    jae read_run_edd
read_run_chs_retry:
    mov ax,si
    xor dx,dx
    mov cx,18
    div cx
    inc dl
    mov cl,dl
    xor dx,dx
    mov bp,2
    div bp
    mov ch,al
    mov dh,dl
    mov dl,byte ptr [fs_drive]
    mov ax,di
    mov ah,byte ptr [read_run_command]
    int 0x13
    jnc read_run_bios_ok
    mov byte ptr [fs_io_status],ah
    cmp ah,0x80
    je read_run_bios_bad
    # Track attempts separately from CHS division scratch registers.
    inc byte ptr [read_run_attempts]
    cmp byte ptr [read_run_attempts],3
    jae read_run_bios_bad
    xor ax,ax
    int 0x13
    jmp read_run_chs_retry
read_run_edd:
    mov word ptr [fs_dap+4],bx
    mov word ptr [fs_dap+6],es
    mov word ptr [fs_dap+2],cx
    movzx eax,si
    add eax,dword ptr [fs_volume_base]
    jc read_run_edd_address_bad
    mov dword ptr [fs_dap+8],eax
    mov dword ptr [fs_dap+12],0
    mov si,offset fs_dap
    mov dl,0x80
    mov ah,0x42
    cmp byte ptr [read_run_command],3
    jne data_run_edd_command
    inc ah
data_run_edd_command:
    xor al,al
    int 0x13
    jnc read_run_bios_ok
    mov byte ptr [fs_io_status],ah
    jmp read_run_bios_bad
read_run_edd_address_bad:
    mov byte ptr [fs_io_status],4
read_run_bios_bad:
    mov byte ptr [fs_loaded_drive],0xff
    mov word ptr [fs_cached_lba],0xffff
    mov byte ptr [read_run_attempts],0
    popad
    stc
    ret
read_run_bios_ok:
    mov byte ptr [fs_io_status],0
    mov word ptr [fs_cached_lba],0xffff
    mov byte ptr [read_run_attempts],0
    popad
    clc
    ret
read_run_count: .word 0
read_run_limit: .word 0
read_run_lba: .word 0
read_run_last_cluster: .word 0
read_run_last_sector: .word 0
read_run_attempts: .byte 0

read_run_command: .byte 2
