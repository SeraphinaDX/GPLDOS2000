# SPDX-License-Identifier: GPL-3.0-only
"""Executable lookup through both command interpreters, using independent files."""
import hashlib
import json
import pathlib
import struct
import tempfile

from boot import ROOT, boot
from reference import Fat12


def program(marker, mz=False, tail=None):
    body = b''.join(bytes((0xb0, value, 0xe6, 0xe9))
                    for value in (marker + '\r\n').encode('ascii'))
    body += b'\xb8\x00\x4c\xcd\x21'
    if tail is not None:
        checks = bytes([len(tail)]) + tail.encode('ascii') + b'\r'
        prefix = bytearray()
        for index, value in enumerate(checks):
            prefix += b'\x80\x3e' + struct.pack('<H', 0x80 + index) + bytes([value])
            distance = (len(checks) - index - 1) * 9 + len(body)
            prefix += b'\x0f\x85' + struct.pack('<h', distance)
        body = prefix + body + program('LOOKUP BADTAIL')
    if not mz:
        return body
    total = 32 + len(body)
    return struct.pack('<16H', 0x5a4d, total % 512, (total + 511) // 512,
                       0, 2, 0x100, 0xffff, 0, 0x1000, 0, 0, 0, 28, 0, 0, 0) + body


def entry(disk, name):
    base, _, extension = name.partition('.')
    key = f'{base:8}{extension:3}'.encode('ascii')
    return next(pos for pos in range(19 * 512, 33 * 512, 32)
                if disk.data[pos:pos + 11] == key)


def prepare(data):
    disk = Fat12(data)
    for name, marker, mz in (('PICK.COM', 'LOOKUP COM', False),
                             ('PICK.EXE', 'LOOKUP EXE', True),
                             ('ONLY.EXE', 'LOOKUP ONLY', True),
                             ('CHILD.EXE', 'LOOKUP CHILD', True),
                             ('END.COM', 'LOOKUP END', False)):
        disk.replace(name, program(marker, mz))
    disk.replace('LONGNAME.EXT', bytes(512))
    disk.replace('TAIL.EXE', program('LOOKUP TAIL', True, ' alpha beta'))
    disk.replace('UC.EXE', program('LOOKUP UPPER', True, ' Alpha Beta'))
    directory = entry(disk, 'LONGNAME.EXT')
    disk.data[directory + 11] = 0x10
    cluster = struct.unpack_from('<H', disk.data, directory + 26)[0]
    offset = (cluster + 31) * 512
    disk.data[offset:offset + 11] = b'.          '
    disk.data[offset + 11] = 0x10
    struct.pack_into('<H', disk.data, offset + 26, cluster)
    disk.data[offset + 32:offset + 43] = b'..         '
    disk.data[offset + 43] = 0x10
    child = entry(disk, 'CHILD.EXE')
    disk.data[offset + 64:offset + 96] = disk.data[child:child + 32]
    disk.data[offset + 64:offset + 75] = b'ONLY    EXE'
    disk.data[child] = 0xe5
    return disk


def main():
    commands = [('only', b'LOOKUP ONLY'), ('pick', b'LOOKUP COM'),
                ('pick.exe', b'LOOKUP EXE'), ('a:\\only', b'LOOKUP ONLY'),
                ('longname.ext\\only', b'LOOKUP CHILD'),
                ('a:\\longname.ext\\only.exe', b'LOOKUP CHILD'),
                ('  only', b'LOOKUP ONLY'), ('tail alpha beta', b'LOOKUP TAIL'),
                ('uc Alpha Beta', b'LOOKUP UPPER'), ('end', b'LOOKUP END')]
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-shell-lookup-') as temporary:
        image = pathlib.Path(temporary) / 'test.img'
        for native, source in ((False, ROOT / 'images/pcdos2000/disk01.img'),
                               (True, ROOT / 'build/gpldos.img')):
            original = source.read_bytes()
            disk = prepare(original)
            if not native:
                disk.replace('AUTOEXEC.BAT', ('@ECHO OFF\r\n' +
                             '\r\n'.join(command for command, _ in commands) + '\r\n').encode('ascii'))
                disk.replace('CONFIG.SYS', b'FILES=40\r\n')
            image.write_bytes(disk.data)
            before = image.read_bytes()
            output = boot(image, b'A> ' if native else b'LOOKUP END', commands if native else ())
            markers = [line.strip() for line in output.splitlines() if line.startswith(b'LOOKUP ')]
            expected = [marker for _, marker in commands]
            assert markers == expected, (markers, output)
            assert image.read_bytes() == before, 'lookup modified media'
            if native:
                failed = boot(image, b'A> ', [('missing.exe', b'Unknown command'),
                                              ('missing', b'Unknown command'),
                                              ('x' * 60, b'Unknown command'),
                                              ('x' * 64, b'Unknown command'),
                                              ('only', b'LOOKUP ONLY')])
                assert image.read_bytes() == before
                output += failed
                broken = Fat12(before)
                broken.replace('BROKEN.COM', b'MZ' + bytes(26))
                broken.replace('BROKEN.EXE', program('LOOKUP WRONG FALLBACK', True))
                image.write_bytes(broken.data)
                failed = boot(image, b'A> ', [('broken', b'Unknown command')])
                assert b'LOOKUP WRONG FALLBACK' not in failed, failed
                assert image.read_bytes() == broken.data
                output += failed
            assert source.read_bytes() == original
            records.append({'runtime': 'GPLDOS' if native else 'PC DOS',
                            'source_sha256': hashlib.sha256(original).hexdigest(),
                            'console': output.decode('ascii', errors='replace')})
    (ROOT / 'build/shelllookup-results.json').write_text(json.dumps({'runs': records}, indent=2) + '\n')
    print('PASS: shell COM/EXE precedence, explicit extensions, drive/dotted-directory paths and leading spaces; PC DOS oracle')


if __name__ == '__main__':
    main()
