# SPDX-License-Identifier: GPL-3.0-only
# Original DOS calendar for the measured 1980..2099 date range.
system_date_set:
    mov cx, word ptr ss:[bp+12]
    mov dx, word ptr ss:[bp+10]
    call calendar_validate
    jc calendar_invalid
    call calendar_read_ticks
    mov cx, word ptr ss:[bp+12]
    mov dx, word ptr ss:[bp+10]
    mov word ptr [calendar_year], cx
    mov word ptr [calendar_month_day], dx
    mov byte ptr [calendar_ready], 1
    call calendar_write_rtc
    mov byte ptr ss:[bp+14], 0
    jmp restore
calendar_write_rtc:
    mov cx, word ptr [calendar_year]
    mov dx, word ptr [calendar_month_day]
    mov ax, cx
    mov bl, 100
    div bl
    mov bh, ah
    call system_time_bcd
    mov ch, al
    mov al, bh
    call system_time_bcd
    mov cl, al
    mov al, dh
    call system_time_bcd
    mov dh, al
    mov al, dl
    call system_time_bcd
    mov dl, al
    mov ah, 5
    int 0x1a
    ret
calendar_invalid:
    mov byte ptr ss:[bp+14], 0xff
    jmp restore

# CX=year, DH=month, DL=day. Carry on invalid; no clock state changed.
calendar_validate:
    cmp cx, 1980
    jb calendar_bad
    cmp cx, 2099
    ja calendar_bad
    movzx bx, dh
    cmp bx, 1
    jb calendar_bad
    cmp bx, 12
    ja calendar_bad
    call calendar_month_length
    cmp dl, 1
    jb calendar_bad
    cmp dl, al
    ja calendar_bad
    clc
    ret
calendar_bad:
    stc
    ret
calendar_month_length:
    mov al, byte ptr [calendar_lengths+bx-1]
    cmp bx, 2
    jne calendar_length_done
    test cx, 3
    jnz calendar_length_done
    inc al
calendar_length_done:
    ret

system_date_get:
    mov byte ptr [extended_locus],1
    call calendar_read_ticks
    mov cx, word ptr [calendar_year]
    mov dx, word ptr [calendar_month_day]
    mov word ptr ss:[bp+12], cx
    mov word ptr ss:[bp+10], dx
    # Count days from Tuesday 1980-01-01 to compute Sunday-based weekday.
    mov di, 2
    mov bx, 1980
calendar_week_year:
    cmp bx, cx
    jae calendar_week_month_start
    add di, 365
    test bx, 3
    jnz calendar_week_year_next
    inc di
calendar_week_year_next:
    inc bx
    jmp calendar_week_year
calendar_week_month_start:
    mov bx, 1
calendar_week_month:
    cmp bl, dh
    jae calendar_week_day
    call calendar_month_length
    movzx ax, al
    add di, ax
    inc bx
    jmp calendar_week_month
calendar_week_day:
    movzx ax, dl
    dec ax
    add ax, di
    xor dx, dx
    mov bx, 7
    div bx
    mov byte ptr ss:[bp+14], dl
    jmp restore

# Return BIOS ticks in CX:DX and apply each pending midnight exactly once.
# RTC normally advances independently; synthetic BIOS indicators do not alter it.
calendar_read_ticks:
    call calendar_initialize
    xor ah, ah
    int 0x1a
    push cx
    push dx
    movzx si, al
calendar_roll_next:
    test si, si
    jz calendar_roll_done
    mov cx, word ptr [calendar_year]
    mov dx, word ptr [calendar_month_day]
    movzx bx, dh
    call calendar_month_length
    cmp dl, al
    jb calendar_roll_day
    mov dl, 1
    inc dh
    cmp dh, 13
    jb calendar_roll_store
    mov dh, 1
    inc cx
    cmp cx, 2100
    jae calendar_roll_done
    jmp calendar_roll_store
calendar_roll_day:
    inc dl
calendar_roll_store:
    mov word ptr [calendar_year], cx
    mov word ptr [calendar_month_day], dx
    dec si
    jmp calendar_roll_next
calendar_roll_done:
    pop dx
    pop cx
    ret

calendar_initialize:
    cmp byte ptr [calendar_ready], 0
    jne calendar_init_done
    mov ah, 4
    int 0x1a
    jc calendar_fallback
    mov al, ch
    call calendar_unbcd
    imul di, ax, 100
    mov al, cl
    call calendar_unbcd
    add ax, di
    mov cx, ax
    mov al, dh
    call calendar_unbcd
    mov dh, al
    mov al, dl
    call calendar_unbcd
    mov dl, al
    call calendar_validate
    jc calendar_fallback
    mov word ptr [calendar_year], cx
    mov word ptr [calendar_month_day], dx
calendar_fallback:
    mov byte ptr [calendar_ready], 1
calendar_init_done:
    ret
calendar_unbcd:
    mov ah, al
    and al, 15
    shr ah, 4
    aad
    ret
calendar_year: .word 1980
calendar_month_day: .word 0x0101
calendar_ready: .byte 0
calendar_lengths: .byte 31,28,31,30,31,30,31,31,30,31,30,31

# Internal clock snapshot, CH/CL=hour/minute, DH/DL=second/hundredth.
# No public DOS call: internal metadata stamping preserves error context.
calendar_get_time:
    call calendar_read_ticks
    movzx eax,cx
    shl eax,16
    mov ax,dx
    mov ebx,6553600
    mul ebx
    mov ebx,1193180
    div ebx
    xor edx,edx
    mov ebx,100
    div ebx
    push dx
    xor edx,edx
    mov ebx,60
    div ebx
    push dx
    xor edx,edx
    div ebx
    mov cl,dl
    mov ch,al
    pop dx
    mov dh,dl
    pop ax
    mov dl,al
    ret
