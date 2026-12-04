# SPDX-License-Identifier: GPL-3.0-only
"""Inject a register-preserving BIOS-entry logger into an authored DOS probe."""


def instrument(source, drive=0x80, vector_trace=False, result_label='result'):
    idle = '''pushf
pusha
push es
les bx,dword ptr [trace_indos]
mov ah,byte ptr es:[bx]
mov si,offset trace_idle_marker
mov cx,9
trace_idle_loop_LABEL:
lodsb
out 0xe9,al
loop trace_idle_loop_LABEL
mov al,ah
out 0xe9,al
pop es
popa
popf
'''
    setup = '''mov ax,0x3513
int 0x21
mov word ptr [trace_old],bx
mov word ptr [trace_old+2],es
mov ah,0x34
int 0x21
mov word ptr [trace_indos],bx
mov word ptr [trace_indos+2],es
mov dx,offset trace13
mov ax,0x2513
int 0x21
'''
    if vector_trace:
        vector = '''push ax
push cx
push si
mov si,offset vector_marker
mov cx,6
vector_prefix:
lodsb
out 0xe9,al
loop vector_prefix
mov ax,bx
out 0xe9,al
mov al,ah
out 0xe9,al
mov ax,es
out 0xe9,al
mov al,ah
out 0xe9,al
pop si
pop cx
pop ax
'''
        setup = setup.replace('mov word ptr [trace_old+2],es\n', 'mov word ptr [trace_old+2],es\n' + vector, 1)
        source += '\nvector_marker: .ascii "OLD13!"\n'
    source = source.replace('cld\n', 'cld\n' + setup, 1)
    source = source.replace('mov word ptr [trace_indos+2],es\n',
                            'mov word ptr [trace_indos+2],es\n' + idle.replace('LABEL', 'before'), 1)
    restore = '''push ds
lds dx,dword ptr [trace_old]
mov ax,0x2513
int 0x21
pop ds
'''
    result_load = f'mov si,offset {result_label}\n'
    source = source.replace(result_load, restore + idle.replace('LABEL', 'after') + result_load, 1)
    source += '''
trace13:
pushf
cmp dl,0x80
jne trace_chain
pusha
push ds
push es
mov bp,sp
push cs
pop ds
cld
mov si,offset trace_marker
mov cx,7
trace_emit_marker:
lodsb
out 0xe9,al
loop trace_emit_marker
'''
    for offset in [18, 12, 16, 14, 6, 4, 2, 0, 26]:
        source += f'''mov ax,word ptr ss:[bp+{offset}]
out 0xe9,al
mov al,ah
out 0xe9,al
'''
    source += '''les di,dword ptr [trace_indos]
mov al,byte ptr es:[di]
out 0xe9,al
mov ax,word ptr ss:[bp+18]
cmp ah,0x42
je trace_dap
cmp ah,0x43
je trace_dap
xor ax,ax
mov cx,16
trace_zero:
out 0xe9,al
loop trace_zero
jmp trace_restore
trace_dap:
mov es,word ptr ss:[bp+2]
mov si,word ptr ss:[bp+6]
mov cx,16
trace_dap_byte:
mov al,byte ptr es:[si]
inc si
out 0xe9,al
loop trace_dap_byte
trace_restore:
pop es
pop ds
popa
trace_chain:
popf
ljmp cs:[trace_old]
trace_marker: .ascii "BIOS13!"
trace_old: .long 0
trace_indos: .long 0
trace_idle_marker: .ascii "ABS_IDLE!"
'''
    return source.replace('cmp dl,0x80\n', f'cmp dl,{drive}\n', 1)


def decode(output):
    import struct
    records = []
    position = 0
    while (position := output.find(b'BIOS13!', position)) >= 0:
        row = output[position + 7:position + 42]
        assert len(row) == 35
        values = struct.unpack('<9H', row[:18])
        record = dict(zip(['ax', 'bx', 'cx', 'dx', 'si', 'di', 'ds', 'es', 'flags'], values))
        record['indos'] = row[18]
        record['dap_hex'] = row[19:].hex()
        if record['ax'] >> 8 in [0x42, 0x43]:
            record['dap_lba'] = int.from_bytes(row[27:35], 'little')
            record['dap_count'] = int.from_bytes(row[21:23], 'little')
        records.append(record)
        position += 42
    return records
