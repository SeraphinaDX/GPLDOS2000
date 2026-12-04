# SPDX-License-Identifier: GPL-3.0-only
# Verify a test-data span: EAX=file offset, CX=count, DS:SI=buffer.
check_pattern:
    push edx
check_pattern_next:
    jcxz check_pattern_ok
    imul edx, eax, 37
    push ebx
    mov ebx, eax
    shr ebx, 8
    xor edx, ebx
    pop ebx
    cmp byte ptr [si], dl
    jne check_pattern_bad
    inc si
    inc eax
    loop check_pattern_next
check_pattern_ok:
    pop edx
    clc
    ret
check_pattern_bad:
    pop edx
    stc
    ret
