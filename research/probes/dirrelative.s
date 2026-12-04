# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov bx, 0x1000
    mov ah, 0x4a
    int 0x21
    jc fail
    cmp byte ptr [0x80], 2
    jb ready
    mov al, byte ptr [0x82]
    and al, 0xdf
    cmp al, 'A'
    jb select_mode
    cmp al, 'B'
    ja select_mode
    mov dl, al
    mov si, offset paths
set_drive:
    lodsw
    test ax, ax
    jz drive_selected
    mov bx, ax
    mov byte ptr [bx], dl
    jmp set_drive
drive_selected:
    cmp byte ptr [0x80], 4
    jb ready
    mov al, byte ptr [0x84]
    and al, 0xdf
select_mode:
    mov byte ptr [mode], al
ready:
    cmp byte ptr [mode], 'G'
    je guards
    cmp byte ptr [mode], 'M'
    je moves
    cmp byte ptr [mode], 'V'
    je verify
    mov byte ptr [stage], 'A'
    mov dx, offset ra
    call mkdir
    mov dx, offset rb
    call mkdir
    mov dx, offset old
    call mkdir
    mov dx, offset sub
    call mkdir
    mov dx, offset origfile
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jc fail
    mov bx, ax
    mov cx, payload_end-payload
    mov dx, offset payload
    mov ah, 0x40
    int 0x21
    jc fail
    cmp ax, payload_end-payload
    jne fail
    mov cx, 0x645c
    mov dx, 0x5822
    mov ax, 0x5701
    int 0x21
    jc fail
    mov ah, 0x3e
    int 0x21
    jc fail
    mov dx, offset origfile
    mov cx, 0x21
    mov ax, 0x4301
    int 0x21
    jc fail
    cmp byte ptr [mode], 'P'
    jne guards
    mov si, offset populated
    jmp pass
guards:
    mov byte ptr [stage], 'B'
    mov dx, offset old
    mov di, offset rb
    call denied
    mov byte ptr [stage], 'G'
    mov dx, offset old
    mov di, offset moved
    call denied
    mov dx, offset old
    mov di, offset cycle
    call denied
    mov dx, offset sub
    mov ah, 0x3b
    int 0x21
    jc fail
    mov dx, offset sub
    mov di, offset current_new
    call rename
    jnc fail
    cmp ax, 16
    je current_rejected
    cmp ax, 5
    jne fail
current_rejected:
    mov dl, byte ptr [rb]
    sub dl, 'A'-1
    mov si, offset cwd
    mov ax, 0x4700
    int 0x21
    jc fail
    push cs
    pop es
    mov si, offset original_cwd
    mov di, offset cwd
    mov cx, original_cwd_end-original_cwd
    repe cmpsb
    jne fail
    mov dx, offset root
    mov ah, 0x3b
    int 0x21
    jc fail
    cmp byte ptr [mode], 'G'
    jne moves
    mov si, offset guarded
    jmp pass
moves:
    cmp byte ptr [mode],'T'
    jne moves_ready
    # Reference timing profile: wait beyond the FAT two-second interval.
    pushad
    xor ah,ah
    int 0x1a
    mov bx,dx
moves_wait:
    xor ah,ah
    int 0x1a
    sub dx,bx
    cmp dx,40
    jb moves_wait
    popad
moves_ready:
    mov byte ptr [stage], 'C' 
    mov dx, offset sub
    mov ah, 0x3b
    int 0x21
    jc fail
    mov dx, offset old
    mov di, offset renamed
    call rename
    jc fail
    mov byte ptr [stage], 'J'
    call root_reset
    mov byte ptr [stage], 'D'
    # Renaming the containing directory must keep an open child handle valid.
    mov dx, offset renamedfile
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov word ptr [handle], ax
    mov dx, offset renamed
    mov di, offset final
    call rename
    jc fail
    mov bx, word ptr [handle]
    call read_payload
    mov ah, 0x3e
    int 0x21
    jc fail
    cmp byte ptr [mode], 'M'
    jne verify
    mov si, offset renamed_pass
    jmp pass
verify:
    mov byte ptr [stage], 'F'
    mov dx, offset finalfile
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov bx, ax
    mov ax, 0x5700
    int 0x21
    jc fail
    cmp cx, 0x645c
    jne fail
    cmp dx, 0x5822
    jne fail
    call read_payload
    mov ah, 0x3e
    int 0x21
    jc fail
    mov dx, offset finalfile
    mov ax, 0x4300
    int 0x21
    jc fail
    cmp cx, 0x21
    jne fail
    mov si, offset verified
pass:
    xor bx, bx
    jmp emit
mkdir:
    mov ah, 0x39
    int 0x21
    jc fail
    ret
rename:
    push cs
    pop es
    mov ax, 0x5600
    int 0x21
    ret
denied:
    call rename
    pushf
    pop word ptr [rename_flags]
    jnc fail
    cmp ax, 5
    jne fail
    ret
root_reset:
    mov dl, byte ptr [rb]
    sub dl, 'A'-1
    mov si, offset cwd
    mov ah, 0x47
    int 0x21
    jc fail
    cmp byte ptr [cwd], 0
    je root_reset_empty
    # L/T explicitly select the reference's observed timing-dependent path.
    cmp byte ptr [mode],'L'
    je root_reset_reference
    cmp byte ptr [mode],'T'
    jne fail
root_reset_reference:
    push cs
    pop es
    mov si,offset original_cwd
    mov di,offset cwd
    mov cx,original_cwd_end-original_cwd
    repe cmpsb
    jne fail
    mov dx,offset relative_keep
    mov ax,0x3d00
    int 0x21
    pushf
    pop word ptr [relative_flags]
    mov word ptr [relative_result],ax
    mov dx,ax
    call debug_word
    mov dx,word ptr [relative_flags]
    and dx,1
    call debug_word
    test word ptr [relative_flags],1
    jnz relative_done
    mov bx,word ptr [relative_result]
    call read_payload
    mov ah,0x3e
    int 0x21
    jc fail
relative_done:
    mov si,offset cwd_stale_message
    jmp root_reset_trace
root_reset_empty:
    mov si,offset cwd_root_message
root_reset_trace:
    lodsb
    test al,al
    jz root_reset_done
    out 0xe9,al
    jmp root_reset_trace
root_reset_done:
    ret
read_payload:
    mov dx, offset buffer
    mov cx, payload_end-payload
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp ax, payload_end-payload
    jne fail
    push cs
    pop es
    mov si, offset payload
    mov di, offset buffer
    mov cx, payload_end-payload
    repe cmpsb
    jne fail
    ret
fail:
    mov dx, ax
    call debug_word
    mov dx, word ptr [rename_flags]
    call debug_word
    mov al, byte ptr [stage]
    out 0xe9, al
    mov si, offset cwd
fail_cwd:
    lodsb
    test al, al
    jz fail_message
    out 0xe9, al
    jmp fail_cwd
fail_message:
    mov si, offset failed
    mov bx, 1
emit:
    lodsb
    test al, al
    jz exit
    out 0xe9, al
    jmp emit
exit:
    mov al, bl
    mov ah, 0x4c
    int 0x21
debug_word:
    mov cx, 4
digit:
    rol dx, 4
    mov al, dl
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe output
    add al, 7
output:
    out 0xe9, al
    loop digit
    ret
mode: .byte 0
stage: .byte '?'
handle: .word 0
ra: .asciz "C:\\RA"
rb: .asciz "C:\\RB"
old: .asciz "C:\\RA\\OLD"
sub: .asciz "C:\\RA\\OLD\\SUB"
origfile: .asciz "C:\\RA\\OLD\\SUB\\KEEP.DAT"
renamed: .asciz "C:\\RA\\REN"
renamedfile: .asciz "C:\\RA\\REN\\SUB\\KEEP.DAT"
moved: .asciz "C:\\RB\\MOVED"
final: .asciz "C:\\RA\\FINAL"
finalfile: .asciz "C:\\RA\\FINAL\\SUB\\KEEP.DAT"
cycle: .asciz "C:\\RA\\OLD\\SUB\\LOOP"
root: .asciz "C:\\"
paths: .word ra, rb, old, sub, origfile, renamed, renamedfile, moved, final, finalfile, cycle, root, current_new, 0
payload: .ascii "directory payload"
payload_end:
buffer: .space payload_end-payload
cwd: .space 64
populated: .asciz "DRENPOP PASS\r\n"
guarded: .asciz "DRENGUARD PASS\r\n"
renamed_pass: .asciz "DRENNAME PASS\r\n"
verified: .asciz "DRENVER PASS\r\n"
failed: .asciz "DIRREN FAIL\r\n"

rename_flags: .word 0

current_new: .ascii "C:"
    .byte 92
    .ascii "RA"
    .byte 92
    .ascii "OLD"
    .byte 92
    .asciz "NEWSUB"

original_cwd: .ascii "RA"
    .byte 92
    .ascii "OLD"
    .byte 92
    .asciz "SUB"
original_cwd_end:

cwd_root_message: .asciz "DRENCWD ROOT\r\n"
cwd_stale_message: .asciz "DRENCWD STALE\r\n"

relative_keep: .asciz "KEEP.DAT"
relative_result: .word 0
relative_flags: .word 0
