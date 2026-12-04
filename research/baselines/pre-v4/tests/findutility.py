# SPDX-License-Identifier: GPL-3.0-only
"""Run the original FIND and its replacement on identical files and command tails."""
import hashlib
import json
import pathlib
import struct
import subprocess
import tempfile

from boot import ROOT, boot
from reference import Fat12
from voldata import Volume

CASES = ['"Alpha" DATA.TXT', '/I "alpha" DATA.TXT', '/V "Alpha" DATA.TXT',
         '/N "Alpha" DATA.TXT', '/C "Alpha" DATA.TXT', '"absent" DATA.TXT',
         '"Alpha" EMPTY.TXT', '"Alpha" DATA.TXT OTHER.TXT',
         '/I /N "alpha" DATA.TXT', '/C /V "Alpha" DATA.TXT', '"" DATA.TXT',
         '/V "" DATA.TXT', '/C /N "Alpha" DATA.TXT',
         '"Alpha" CTRLZ.TXT', '"needle" LONG.TXT', '/V "absent" DATA.TXT',
         '/V "Alpha" ALL.TXT', '/C /V "absent" DATA.TXT',
         '"Alpha" MISSING.TXT', '"Alpha" MISSING.TXT DATA.TXT',
         '"Alpha" DATA.TXT MISSING.TXT', '/X "Alpha" DATA.TXT',
         'Alpha DATA.TXT', '"Alpha DATA.TXT', '/CN "Alpha" DATA.TXT',
         '"Alpha" /N DATA.TXT', '/I/I "Alpha" DATA.TXT',
         '"Alpha" DATA.TXT EMPTY.TXT', '"Alpha" EMPTY.TXT DATA.TXT',
         '"Alpha" DATA.TXT /N OTHER.TXT',
         '"Alpha" MISSING.TXT EMPTY.TXT',
         '"Alpha" DATA.TXT MISSING.TXT EMPTY.TXT',
         '"Alpha" EMPTY.TXT MISSING.TXT',
         '"Alpha" "DATA.TXT"', '/N/N "Alpha" DATA.TXT',
         '"Alpha" DATA.TXT/N', '"Alpha"', '/C "Alpha"', '/N "Alpha"',
         '/I "alpha"', '/V "absent"', '/C /V "Alpha"', '""', '/V ""']
CASES += ['"Alpha" DA*.TXT', '"Alpha" D?TA.TXT', '"Alpha" ZZ*.TXT',
          '"Alpha" A:\\DATA.TXT', '/?', '/? "Alpha" DATA.TXT',
          '"Alpha" DATA.TXT /?', '/X /?', '', '/',
          '/S "Alpha" DA*.TXT', '/S /N "Alpha" SUBONE\\*.TXT',
          '/S /C "Alpha" DA*.TXT', '/S "Alpha" DEEP.TXT',
          '/S "Alpha" ZZ*.TXT', '/? /X', '"Alpha" HIDE.TXT',
          '"Alpha" H*.TXT', '"Alpha" SYS.TXT', '"Alpha" READONLY.TXT']
CASES += ['"Alpha" NULL.TXT', '/N "Alpha" NULL.TXT', '"tail" NULL.TXT',
          '"Alpha" CR.TXT', '/N "Alpha" CR.TXT', '"Alpha" LF.TXT',
          '"Alpha" ZTAIL.TXT']
INPUTS = ['DATA.TXT'] * len(CASES)
for command, input_name in [('"Alpha"', 'EMPTY.TXT'), ('/C "Alpha"', 'EMPTY.TXT'),
                            ('"Alpha"', 'CTRLZ.TXT'), ('"needle"', 'LONG.TXT'),
                            ('/N "Alpha"', 'OTHER.TXT'), ('"Alpha"', 'NULL.TXT'),
                            ('"Alpha"', 'CR.TXT'), ('"Alpha"', 'LF.TXT'),
                            ('"Alpha"', 'ZTAIL.TXT')]:
    CASES.append(command)
    INPUTS.append(input_name)


def runner(work, executable='FIND.EXE'):
    source = '''.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov bx, 0x1000
    mov ah, 0x4a
    int 0x21
    jc fail
    mov ax, cs
    mov word ptr [params+4], ax
    mov dx, offset log_directory
    mov ah, 0x39
    int 0x21
    jc fail
next:
    mov bx, word ptr [index]
    shl bx, 1
    mov dx, word ptr [inputs+bx]
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov bx, ax
    xor cx, cx
    mov ah, 0x46
    int 0x21
    jc fail
    mov ah, 0x3e
    int 0x21
    jc fail
    mov bx, word ptr [index]
    shl bx, 2
    mov dx, word ptr [cases+bx+2]
    mov ah, 0x3c
    xor cx, cx
    int 0x21
    jc fail
    mov bx, ax
    mov cx, 1
    mov ah, 0x46
    int 0x21
    jc fail
    mov ah, 0x3e
    int 0x21
    jc fail
    mov bx, word ptr [index]
    shl bx, 1
    mov dx, word ptr [errors+bx]
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jc fail
    mov bx, ax
    mov cx, 2
    mov ah, 0x46
    int 0x21
    jc fail
    mov ah, 0x3e
    int 0x21
    jc fail
    mov bx, word ptr [index]
    shl bx, 2
    mov ax, word ptr [cases+bx]
    mov word ptr [params+2], ax
    push cs
    pop es
    mov dx, offset executable
    mov bx, offset params
    mov ax, 0x4b00
    int 0x21
    jc fail
    mov ah, 0x4d
    int 0x21
    mov bx, word ptr [index]
    shl bx, 1
    mov word ptr [statuses+bx], ax
    inc word ptr [index]
    cmp word ptr [index], CASE_COUNT
    jb next
    mov bx, 1
    mov ah, 0x3e
    int 0x21
    mov bx, 2
    mov ah, 0x3e
    int 0x21
    mov dx, offset status_name
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jc fail
    mov bx, ax
    mov dx, offset statuses
    mov cx, CASE_COUNT*2
    mov ah, 0x40
    int 0x21
    jc fail
    mov ah, 0x3e
    int 0x21
    mov si, offset passed
    jmp emit
fail:
    mov si, offset failed
emit:
    lodsb
    test al, al
    jz exit
    out 0xe9, al
    jmp emit
exit:
    mov ax, 0x4c00
    int 0x21
index: .word 0
params: .word 0, 0, 0, 0, 0, 0, 0
executable: .asciz "FIND.EXE"
status_name: .asciz "STATUS.BIN"
log_directory: .asciz "LOGS"
passed: .asciz "UFIND PASS\\r\\n"
failed: .asciz "UFIND FAIL\\r\\n"
statuses: .space CASE_COUNT*2
'''.replace('CASE_COUNT', str(len(CASES))).replace('FIND.EXE', executable)
    source += 'cases: ' + '\n'.join(f'.word tail{i}, output{i}' for i in range(len(CASES))) + '\n'
    source += 'errors: ' + '\n'.join(f'.word error{i}' for i in range(len(CASES))) + '\n'
    source += 'inputs: ' + '\n'.join(f'.word input{i}' for i in range(len(CASES))) + '\n'
    for i, command in enumerate(CASES):
        tail = (' ' + command).encode('ascii')
        source += f'tail{i}: .byte ' + ','.join(str(b) for b in bytes([len(tail)]) + tail + b'\r') + '\n'
        source += f'output{i}: .ascii "LOGS"\n.byte 92\n.asciz "OUT{i:02}.TXT"\n'
        source += f'error{i}: .ascii "LOGS"\n.byte 92\n.asciz "ERR{i:02}.TXT"\n'
        source += f'input{i}: .asciz "{INPUTS[i]}"\n'
    path = work / 'runner.s'
    path.write_text(source)
    subprocess.run(['as', '--32', '-o', str(work / 'runner.o'), str(path)], check=True)
    subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o',
                    str(work / 'runner.com'), str(work / 'runner.o')], check=True)
    return (work / 'runner.com').read_bytes()


def tree(disk):
    def add(name, content, parent=0, directory=False, attributes=0):
        disk.replace('TMPX', content)
        pos = next(p for p in range(19 * 512, 33 * 512, 32) if disk.data[p:p + 11] == b'TMPX       ')
        record = bytearray(disk.data[pos:pos + 32])
        base, _, extension = name.partition('.')
        record[:11] = f'{base:8}{extension:3}'.encode('ascii')
        record[11] = (0x10 if directory else 0x20) | attributes
        if directory:
            record[28:32] = bytes(4)
        cluster = struct.unpack_from('<H', record, 26)[0]
        if parent:
            start = (parent + 31) * 512
            target = next(p for p in range(start + 64, start + 512, 32) if disk.data[p] == 0)
            disk.data[target:target + 32] = record
            disk.data[pos] = 0xe5
        else:
            disk.data[pos:pos + 32] = record
        if directory:
            start = (cluster + 31) * 512
            for i, (key, value) in enumerate(((b'.          ', cluster), (b'..         ', parent))):
                offset = start + i * 32
                disk.data[offset:offset + 11] = key
                disk.data[offset + 11] = 0x10
                struct.pack_into('<H', disk.data, offset + 26, value)
        return cluster
    one = add('SUBONE', bytes(512), directory=True)
    add('DATA.TXT', b'Alpha child\r\n', one)
    nested = add('NEST', bytes(512), one, directory=True)
    add('DATA.TXT', b'Alpha deep\r\n', nested)
    add('DEEP.TXT', b'Alpha deepest\r\n', nested)
    two = add('SUBTWO', bytes(512), directory=True)
    add('DATA.TXT', b'no match\r\n', two)
    add('HIDE.TXT', b'Alpha hidden\r\n', attributes=2)
    add('SYS.TXT', b'Alpha system\r\n', attributes=4)
    add('READONLY.TXT', b'Alpha readonly\r\n', attributes=1)
    hidden = add('HIDDIR', bytes(512), directory=True, attributes=2)
    add('DATA.TXT', b'Alpha hidden directory\r\n', hidden)


def main():
    replacement = Fat12((ROOT / 'build/setup/setup01.img').read_bytes()).read('FIND.EXE')
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-find-') as temporary:
        work = pathlib.Path(temporary)
        probe = runner(work)
        for profile in ('reference', 'replacement-pcdos', 'replacement-gpldos'):
            native = profile.endswith('gpldos')
            source = ROOT / ('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
            original = source.read_bytes()
            disk = Fat12(original)
            if not native:
                for name in ('SETUP.COM', 'SETUP1.OVL', 'SETUP2.OVL', 'AV1', 'PCM1'):
                    disk.replace(name, b'')
                disk.replace('CONFIG.SYS', b'FILES=40\r\n')
                disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nUFIND.COM\r\n')
            disk.replace('FIND.EXE', (ROOT / 'DOS/FIND.EXE').read_bytes() if profile == 'reference' else replacement)
            disk.replace('UFIND.COM', probe)
            disk.replace('DATA.TXT', b'Alpha first\r\nbeta\r\nalpha lower\r\n\r\nAlpha last')
            disk.replace('OTHER.TXT', b'other\r\nAlpha other\r\n')
            disk.replace('EMPTY.TXT', b'')
            disk.replace('CTRLZ.TXT', b'Alpha before\r\n\x1aAlpha after\r\n')
            disk.replace('LONG.TXT', b'x' * 2048 + b'needle\r\n')
            disk.replace('ALL.TXT', b'Alpha\r\nAlpha\r\n')
            disk.replace('NULL.TXT', b'Alpha\x00tail\r\nprefix\x00Alpha\r\nA\x00lpha\r\n')
            disk.replace('CR.TXT', b'Alpha\rskip\rAlpha\r')
            disk.replace('LF.TXT', b'Alpha\nskip\nAlpha\n')
            disk.replace('ZTAIL.TXT', b'Alpha\x1aAlpha after')
            tree(disk)
            image = work / 'test.img'
            image.write_bytes(disk.data)
            initial = Volume(disk.data)
            paths = ['SUBONE', 'SUBONE/DATA.TXT', 'SUBONE/NEST', 'SUBONE/NEST/DATA.TXT',
                     'SUBONE/NEST/DEEP.TXT', 'SUBTWO', 'SUBTWO/DATA.TXT', 'HIDDIR',
                     'HIDDIR/DATA.TXT', 'HIDE.TXT', 'SYS.TXT', 'READONLY.TXT']
            output = boot(image, b'A> ' if native else b'UFIND PASS',
                          [('ufind', b'UFIND PASS')] if native else (), floppy_writable=True,
                          command_timeout=30)
            assert b'UFIND FAIL' not in output, output
            result = Fat12(image.read_bytes())
            volume = Volume(result.data)
            assert volume.mirrors_equal()
            for name in paths:
                assert volume.lookup(name) == initial.lookup(name), (profile, name)
                if not initial.lookup(name)['attributes'] & 0x10:
                    assert volume.read_file(name) == initial.read_file(name), (profile, name)
            for name in ('DATA.TXT', 'OTHER.TXT', 'EMPTY.TXT', 'CTRLZ.TXT', 'LONG.TXT', 'ALL.TXT', 'NULL.TXT', 'CR.TXT', 'LF.TXT', 'ZTAIL.TXT', 'FIND.EXE'):
                assert result.read(name) == disk.read(name), f'{profile} modified {name}'
            statuses = list(struct.unpack('<' + 'H' * len(CASES), result.read('STATUS.BIN')))
            logs = [volume.read_file(f'LOGS/OUT{i:02}.TXT').decode('latin1') for i in range(len(CASES))]
            errors = [volume.read_file(f'LOGS/ERR{i:02}.TXT').decode('latin1') for i in range(len(CASES))]
            records.append({'profile': profile, 'statuses': statuses, 'outputs': logs, 'errors': errors,
                            'source_sha256': hashlib.sha256(original).hexdigest()})
            assert source.read_bytes() == original
    (ROOT / 'build/find-results.json').write_text(json.dumps({'cases': CASES, 'inputs': INPUTS, 'runs': records,
        'output_encoding': 'latin1; lossless mapping of output bytes to JSON characters',
        'environment': 'QEMU pc/TCG, 16 MiB; disposable writable FAT12 boot copies; stdout/stderr redirected by standalone EXEC runner',
        'reference_program_sha256': hashlib.sha256((ROOT / 'DOS/FIND.EXE').read_bytes()).hexdigest(),
        'runner_sha256': hashlib.sha256(probe).hexdigest(),
        'replacement_sha256': hashlib.sha256(replacement).hexdigest()}, indent=2) + '\n')
    for record in records[1:]:
        differences = [(CASES[i], {key: (records[0][key][i], record[key][i]) for key in ('statuses', 'outputs', 'errors')})
                       for i in range(len(CASES)) if any(records[0][key][i] != record[key][i] for key in ('statuses', 'outputs', 'errors'))]
        assert not differences, (record['profile'], differences)
    print(f'PASS: FIND {len(CASES)} cases, separate stdout/stderr and exit statuses; PC DOS byte-output oracle')


if __name__ == '__main__':
    main()
