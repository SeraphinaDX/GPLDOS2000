# SPDX-License-Identifier: GPL-3.0-only
"""Measure FORMAT's AX440D/CX0860 device-parameter call without disk writes."""
import hashlib
import argparse
import json
import pathlib
import struct
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT / 'tools'))
from boot import boot
from reference import Fat12
from voldata import Volume
from mkvol import blank
from fcbdeletes import partitioned

CASES = [(drive, special, carry) for drive in [0, 1, 2, 26]
         for special in [0, 1] for carry in [False, True]]
STRIDE = 564


def assembly(touch_b=False, cases=CASES, fault_bios=False, dirty_file=False, padding=0, bios_type=False, fault_target='b'):
    text = '''.intel_syntax noprefix
.code16
.global _start
_start:
mov ax,0x3524
int 0x21
mov word ptr [old24],bx
mov word ptr [old24+2],es
mov dx,offset critical_fail
mov ax,0x2524
int 0x21
'''
    if fault_bios:
        text += '''mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov dx,offset fault13
mov ax,0x2513
int 0x21
'''
    if touch_b:
        text += 'mov dl,2\nmov ah,0x36\nint 0x21\n'
    if bios_type:
        text += '''mov dl,1
mov ax,0x0800
int 0x13
pushf
pop word ptr cs:[bios_record+8]
mov word ptr cs:[bios_record],ax
mov word ptr cs:[bios_record+2],bx
mov word ptr cs:[bios_record+4],cx
mov word ptr cs:[bios_record+6],dx
push cs
pop ds
push cs
pop es
mov si,offset bios_marker
mov cx,15
bios_emit:
lodsb
out 0xe9,al
loop bios_emit
'''
    if dirty_file:
        text += '''mov dx,offset dirty_name
mov ax,0x3d02
int 0x21
jc fail
mov word ptr [dirty_handle],ax
mov bx,ax
mov dx,offset dirty_payload
mov cx,1
mov ah,0x40
int 0x21
jc fail
cmp ax,1
jne fail
'''
    for index, (drive, special, carry) in enumerate(cases):
        offset = index * STRIDE
        text += f'''push cs
pop es
mov di,offset guarded
mov cx,544
mov al,0xcc
rep stosb
mov byte ptr [buffer],{special}
mov word ptr [critical_calls],0
mov bx,{0x5a00 + drive}
mov cx,0x0860
mov dx,offset buffer
mov si,0x1234
mov di,0x4567
mov ax,0x440d
{'stc' if carry else 'clc'}
int 0x21
pushf
pop word ptr cs:[records+{offset + 16}]
'''
        for slot, register in enumerate(['ax', 'bx', 'cx', 'dx', 'si', 'di', 'ds', 'es']):
            text += f'mov word ptr cs:[records+{offset + slot * 2}],{register}\n'
        text += f'''push cs
pop ds
push cs
pop es
mov ax,word ptr [critical_calls]
mov word ptr [records+{offset + 18}],ax
mov si,offset guarded
mov di,offset records+{offset + 20}
mov cx,544
cld
rep movsb
'''
    if dirty_file:
        text += '''mov bx,word ptr [dirty_handle]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
jc fail
mov dx,offset dirty_read
mov cx,1
mov ah,0x3f
int 0x21
jc fail
cmp ax,1
jne fail
cmp byte ptr [dirty_read],'X'
jne fail
mov ah,0x3e
int 0x21
jc fail
'''
    if fault_bios:
        text += '''push ds
lds dx,dword ptr [old13]
mov ax,0x2513
int 0x21
pop ds
'''
    text += f'''push ds
lds dx,dword ptr [old24]
mov ax,0x2524
int 0x21
pop ds
mov dx,offset output
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov bx,ax
mov dx,offset records
mov cx,{len(cases) * STRIDE}
mov ah,0x40
int 0x21
jc fail
cmp ax,{len(cases) * STRIDE}
jne fail
mov ah,0x3e
int 0x21
jc fail
mov si,offset message
emit:
lodsb
test al,al
jz done
out 0xe9,al
jmp emit
done:
mov ax,0x4c00
int 0x21
fail:
mov al,'!'
out 0xe9,al
mov ax,0x4c01
int 0x21
critical_fail:
inc word ptr cs:[critical_calls]
mov al,3
iret
old24: .long 0
critical_calls: .word 0
output: .asciz "PGET.BIN"
message: .asciz "PARAMETERS DONE"
.space {padding}
guarded: .space 16
buffer: .space 512
after: .space 16
records: .space {len(cases) * STRIDE}
dirty_handle: .word 0
dirty_payload: .ascii "X"
dirty_read: .byte 0
dirty_name: .asciz "QDIRTY.DAT"
bios_marker: .ascii "BTYPE"
bios_record: .space 10
'''
    if fault_bios:
        text += f'''
fault13:
cmp dl,{1 if fault_target == 'b' else 128}
jne chain13
cmp ah,2
je reject13
cmp ah,0x42
jne chain13
reject13:
mov ah,4
stc
retf 2
chain13:
ljmp cs:[old13]
old13: .long 0
'''
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', type=pathlib.Path)
    parser.add_argument('--b-media', choices=['1440', '720', '1200', '2880'], default='1440')
    parser.add_argument('--drive-type', choices=['144', '120', '288'])
    parser.add_argument('--touch-b', action='store_true')
    parser.add_argument('--hard-disk', action='store_true')
    parser.add_argument('--special-values', default='0,1',
                        help='Comma-separated byte values, decimal or0x-prefixed')
    parser.add_argument('--fault-bios', action='store_true',
                        help='Persistently fail BIOS reads on B with status04')
    parser.add_argument('--drives', help='Comma-separated DOS drive numbers;0 means default')
    parser.add_argument('--dirty-file', action='store_true')
    parser.add_argument('--buffer-padding', type=lambda value:int(value,0), default=0)
    parser.add_argument('--bios-type', action='store_true')
    parser.add_argument('--fault-target', choices=['b', 'c'], default='b')
    parser.add_argument('--hard-media', choices=['valid', 'unformatted', 'bad-bps', 'bad-jump', 'bad-media', 'zero-spc', 'odd-spc'], default='valid')
    parser.add_argument('--format-bios-success', action='store_true')
    parser.add_argument('--format-bios-status', type=lambda x:int(x,0))
    parser.add_argument('--format-query', action='store_true', help='0842 query-only; requires odd special values')
    parser.add_argument('--hard-sectors', type=int, default=49152,
                        help='Partition sectors; nondefault sizes require unformatted media')
    args = parser.parse_args()
    assert 64 <= args.hard_sectors <= 262145
    assert args.hard_sectors == 49152 or (args.hard_disk and args.hard_media == 'unformatted')
    if args.format_bios_success:
        assert args.format_query and args.fault_bios and args.format_bios_status is None
    if args.format_bios_status is not None:
        assert args.format_query and args.fault_bios and 0 <= args.format_bios_status <= 255
    candidate = args.candidate.resolve()
    output = ROOT / 'build/deviceparameters'
    output.mkdir(exist_ok=True)
    kernel_hash = hashlib.sha256((candidate / 'build/kernel.bin').read_bytes()).hexdigest()
    suffix = '' if args.b_media == '1440' and not args.touch_b else '-b' + args.b_media + ('-mounted' if args.touch_b else '-untouched')
    if args.hard_disk:
        suffix += '-hard24' if args.hard_sectors == 49152 else '-hardsectors' + str(args.hard_sectors)
    if args.hard_media != 'valid':
        assert args.hard_disk
        suffix += '-media-' + args.hard_media
    specials = [int(value, 0) for value in args.special_values.split(',')]
    if args.format_query:
        assert all(value & 1 for value in specials), 'Only0842 query paths are authorized by this probe'
        suffix += '-format-query'
        if args.format_bios_success:
            suffix += '-bios18-success-preserved'
        if args.format_bios_status is not None:
            suffix += '-bios18-status' + f'{args.format_bios_status:02x}'
    assert specials and len(set(specials)) == len(specials) and all(0 <= value <= 255 for value in specials)
    if specials != [0, 1]:
        suffix += '-s' + '-'.join(f'{value:02x}' for value in specials)
    if args.fault_bios:
        suffix += '-readfault'
        if args.fault_target != 'b':
            suffix += '-target-' + args.fault_target
    if args.dirty_file:
        suffix += '-dirty'
    assert 0 <= args.buffer_padding <= 256
    if args.buffer_padding:
        suffix += '-pad' + str(args.buffer_padding)
    if args.drive_type:
        suffix += '-type' + args.drive_type
    if args.bios_type:
        suffix += '-bios'
    drives = [int(value, 0) for value in args.drives.split(',')] if args.drives else [0, 1, 2, 26] + ([3] if args.hard_disk else [])
    assert drives and all(0 <= drive <= 26 for drive in drives)
    if args.drives:
        suffix += '-d' + '-'.join(f'{drive:02x}' for drive in drives)
    cases = [(drive, special, carry) for drive in drives
             for special in specials for carry in [False, True]]
    identity = kernel_hash[:12] + suffix
    target = output / (identity + '.json')
    assert not target.exists(), 'Preserve prior evidence'
    rows = []
    qemu_commands = []
    bios_types = {}
    format18_counts = {}
    with tempfile.TemporaryDirectory(prefix='gpldos-device-params-') as temporary:
        directory = pathlib.Path(temporary)
        source = assembly(args.touch_b, cases, args.fault_bios, args.dirty_file, args.buffer_padding, args.bios_type, args.fault_target)
        if args.format_query:
            source = source.replace('mov cx,0x0860', 'mov cx,0x0842')
            if args.format_bios_status is not None or args.format_bios_success:
                source = source.replace('cmp ah,2\nje reject13\ncmp ah,0x42\njne chain13', 'cmp ah,0x18\njne chain13')
                if args.format_bios_success:
                    source = source.replace('reject13:\nmov ah,4\nstc\nretf 2', '''reject13:
inc word ptr cs:[format18_calls]
push bx
push cx
push dx
mov ah,8
pushf
call far ptr cs:[old13]
pop dx
pop cx
pop bx
xor ah,ah
clc
retf 2''')
                    source = source.replace('push ds\nlds dx,dword ptr [old13]', '''mov si,offset format18_marker
mov cx,6
format18_emit:
lodsb
out 0xe9,al
loop format18_emit
push ds
lds dx,dword ptr [old13]''')
                    source += '\nformat18_marker: .ascii "F18C"\nformat18_calls: .word 0\n'
                else:
                    source = source.replace('reject13:\nmov ah,4', f'reject13:\nmov ah,{args.format_bios_status}')
        (directory / 'probe.s').write_text(source)
        subprocess.run(['as', '--32', '-o', str(directory / 'probe.o'), str(directory / 'probe.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(directory / 'probe.com'), str(directory / 'probe.o')], check=True)
        probe = (directory / 'probe.com').read_bytes()
        other = directory / 'b.img'
        other_data = blank((candidate / 'build/boot.bin').read_bytes())
        if args.b_media != '1440':
            spc, entries, sectors, media, fat, spt = {
                '720': (2, 112, 1440, 0xf9, 3, 9),
                '1200': (1, 224, 2400, 0xf9, 7, 15),
                '2880': (2, 240, 5760, 0xf0, 9, 36),
            }[args.b_media]
            header = other_data[:512]
            other_data = bytearray(sectors * 512)
            other_data[:512] = header
            other_data[13] = spc
            struct.pack_into('<HH', other_data, 17, entries, sectors)
            other_data[21] = media
            struct.pack_into('<HH', other_data, 22, fat, spt)
            other_data[512:] = bytes(len(other_data) - 512)
            other_data[512:515] = other_data[(fat + 1) * 512:(fat + 1) * 512 + 3] = bytes([media, 255, 255])
        other_data = bytes(other_data)
        other.write_bytes(other_data)
        hard = directory / 'c.img' if args.hard_disk else None
        hard_data = bytes(partitioned(blank((candidate / 'build/boot.bin').read_bytes(), 24))) if hard else None
        if hard and args.hard_sectors != 49152:
            hard_data = bytes(partitioned(bytearray(args.hard_sectors * 512)))
        if hard and args.hard_media != 'valid':
            modified = bytearray(hard_data)
            if args.hard_media == 'unformatted':
                modified[63 * 512:(63 + args.hard_sectors) * 512] = bytes(args.hard_sectors * 512)
            elif args.hard_media == 'bad-bps':
                struct.pack_into('<H', modified, 63 * 512 + 11, 1024)
            else:
                offset, value = {'bad-jump': (0, 0), 'bad-media': (21, 0xe8),
                                 'zero-spc': (13, 0), 'odd-spc': (13, 3)}[args.hard_media]
                modified[63 * 512 + offset] = value
            hard_data = bytes(modified)
        if hard:
            hard.write_bytes(hard_data)
        for runtime, path in [('PC DOS', ROOT / 'images/pcdos2000/disk01.img'),
                              ('GPLDOS', candidate / 'build/gpldos.img')]:
            original = path.read_bytes()
            disk = Fat12(original)
            disk.replace('PGET.COM', probe)
            disk.replace('CONFIG.SYS', b'FILES=40\r\n')
            disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nPGET.COM\r\n')
            if args.dirty_file:
                disk.replace('QDIRTY.DAT', b'O' * 512)
            image = directory / 'a.img'
            image.write_bytes(disk.data)
            actual_popen = subprocess.Popen
            def configured_qemu(command, *positional, **keyword):
                command = list(command)
                if command[0] == 'qemu-system-i386':
                    if args.drive_type:
                        indices = [i for i, value in enumerate(command) if 'if=floppy,index=1' in value]
                        assert len(indices) == 1
                        index = indices[0]
                        command[index] = command[index].replace('if=floppy,index=1', 'if=none,id=parameter_b')
                        command += ['-device', f'floppy,drive=parameter_b,unit=1,drive-type={args.drive_type}']
                    qemu_commands.append(command)
                return actual_popen(command, *positional, **keyword)
            subprocess.Popen = configured_qemu
            try:
                console = boot(image, b'PARAMETERS DONE' if runtime == 'PC DOS' else b'A> ',
                               [] if runtime == 'PC DOS' else [('pget', b'PARAMETERS DONE')],
                               floppy_writable=True, extra_image=other, command_timeout=60,
                               hard_disk=hard, hard_disk_readonly=False,
                               hard_disk_geometry=((63 + args.hard_sectors + 1007) // 1008, 16, 63) if hard else None)
            finally:
                subprocess.Popen = actual_popen
            if args.format_bios_success:
                position = console.index(b'F18C') + 4
                format18_counts[runtime] = struct.unpack('<H', console[position:position + 2])[0]
            if args.bios_type:
                position = console.index(b'BTYPE') + 5
                bios_types[runtime] = list(struct.unpack('<5H', console[position:position + 10]))
            result = Volume(image.read_bytes()).read_file('PGET.BIN')
            if args.dirty_file:
                assert Volume(image.read_bytes()).read_file('QDIRTY.DAT') == b'X' + b'O' * 511
            assert len(result) == len(cases) * STRIDE
            (output / (identity + '-' + ('pcdos' if runtime == 'PC DOS' else 'gpldos') + '.bin')).write_bytes(result)
            for index, (drive, special, carry) in enumerate(cases):
                record = result[index * STRIDE:(index + 1) * STRIDE]
                words = struct.unpack_from('<10H', record)
                assert record[20:36] == record[-16:] == bytes([0xcc]) * 16
                buffer = record[36:548]
                seed = bytes([special]) + bytes([0xcc]) * 511
                changed = [i for i, (a, b) in enumerate(zip(seed, buffer)) if a != b]
                rows.append({'runtime': runtime, 'drive': drive, 'special': special,
                             'incoming_carry': carry, 'register_words': list(words),
                             'carry': words[8] & 1, 'critical_calls': words[9],
                             'buffer_hex': buffer.hex(), 'changed_offsets': changed})
            assert path.read_bytes() == original and other.read_bytes() == other_data
            if hard:
                assert hard.read_bytes() == hard_data
    report = {'kernel_sha256': kernel_hash, 'probe_sha256': hashlib.sha256(probe).hexdigest(),
              'b_media_kib': int(args.b_media), 'touch_b_before_queries': args.touch_b,
              'b_physical_drive_type': args.drive_type, 'qemu_commands': qemu_commands,
              'bios_type_word_order': ['AX', 'BX', 'CX', 'DX', 'FLAGS'], 'bios_type_words': bios_types,
              'hard_disk_sha256': hashlib.sha256(hard_data).hexdigest() if hard_data else None,
              'hard_disk_geometry': [(63 + args.hard_sectors + 1007) // 1008, 16, 63] if args.hard_disk else None,
              'hard_partition_sectors': args.hard_sectors if args.hard_disk else None,
              'format_query_only': args.format_query,
              'format_bios18_injected_status': args.format_bios_status,
              'format_bios18_success_injected': args.format_bios_success,
              'format_bios18_hook_counts': format18_counts,
              'hard_media': args.hard_media if args.hard_disk else None,
              'hard_disk_protection': 'Disposable writable IDE backend; complete byte equality asserted after each runtime' if args.hard_disk else None,
              'special_values': specials, 'persistent_B_read_status': 4 if args.fault_bios and args.format_bios_status is None and not args.format_bios_success and args.fault_target == 'b' else None,
              'persistent_read_status': 4 if args.fault_bios and args.format_bios_status is None and not args.format_bios_success else None,
              'fault_target': args.fault_target if args.fault_bios else None,
              'dirty_file': args.dirty_file,
              'buffer_padding': args.buffer_padding,
              'assembly_sha256': hashlib.sha256(source.encode()).hexdigest(),
              'register_order': ['AX', 'BX', 'CX', 'DX', 'SI', 'DI', 'DS', 'ES', 'FLAGS', 'INT24 count'],
              'rows': rows, 'scope': 'Read-only device query only: default/A/B/Z, special0/1, input carry clear/set; 512-byte sentinel buffer and16-byte guards; disposable writable output A and read-only B. No set-parameters/format mutation.'}
    target.write_text(json.dumps(report, indent=2) + '\n')
    for row in rows:
        print(row['runtime'], row['drive'], row['special'], row['incoming_carry'],
              'AX', row['register_words'][0], 'CF', row['carry'], 'changed', row['changed_offsets'])


if __name__ == '__main__':
    main()
