# SPDX-License-Identifier: GPL-3.0-only
"""Compare external-command redirection through the PC DOS and GPLDOS shells."""
import hashlib
import json
import pathlib
import tempfile
from boot import ROOT, boot
from reference import Fat12
from voldata import Volume

COMMANDS = ['find "Alpha"<in.txt>out.txt', 'find /c "Alpha"<in.txt>>out.txt',
            'find "absent"<in.txt>empty.out', 'find "Alpha"<in.txt>>new.out',
            'find "<" <in.txt >quoted.out', 'missing<in.txt>failed.out',
            'find "Alpha"<missing.txt>never.out', 'find "Alpha"<in.txt>lock.out']
COMMANDS += ['find /c "Alpha"<in.txt>>repeat.out'] * 8
COMMANDS += ['find "Alpha">first.out<in.txt', 'find "Alpha">cut.out<missing.txt',
             'find "Alpha">early.out<missing.txt',
             'find "Alpha"<"in.txt">"qfile.out"',
             'find /c "Alpha"<"in.txt">>"qfile.out"']


def main():
    executable = Fat12((ROOT / 'build/setup/setup01.img').read_bytes()).read('FIND.EXE')
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-shell-redirect-') as temporary:
        image = pathlib.Path(temporary) / 'test.img'
        # Independent standalone probe: standard handles must be character devices.
        body = bytearray()
        jumps = []
        for handle in (0, 1):
            body += b'\xbb' + handle.to_bytes(2, 'little') + b'\xb8\x00\x44\xcd\x21'
            jumps.append(len(body)); body += b'\x72\x00'
            body += b'\xf7\xc2\x80\x00'
            jumps.append(len(body)); body += b'\x74\x00'
        def emit(marker):
            return b''.join(bytes((0xb0, c, 0xe6, 0xe9)) for c in marker) + b'\xb8\x00\x4c\xcd\x21'
        body += emit(b'REDIRECT PASS\r\n')
        failure = len(body)
        body += emit(b'REDIRECT FAIL\r\n')
        for offset in jumps:
            body[offset + 1] = failure - offset - 2
        for native in (False, True):
            source = ROOT / ('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
            original = source.read_bytes()
            disk = Fat12(original)
            disk.replace('FIND.EXE', executable)
            disk.replace('END.COM', body)
            disk.replace('BAD.EXE', b'MZ' + bytes(26))
            disk.replace('IN.TXT', b'Alpha first\r\nbeta\r\nless < more\r\nAlpha last\r\n')
            disk.replace('OUT.TXT', b'obsolete data that must be truncated')
            disk.replace('EMPTY.OUT', b'old')
            disk.replace('CUT.OUT', b'existing output before missing input')
            disk.replace('LOCK.OUT', b'read-only output')
            lock = next(p for p in range(19 * 512, 33 * 512, 32) if disk.data[p:p + 11] == b'LOCK    OUT')
            disk.data[lock + 11] = 1
            if not native:
                disk.replace('CONFIG.SYS', b'FILES=40\r\n')
                disk.replace('AUTOEXEC.BAT', ('@ECHO OFF\r\n' + '\r\n'.join(COMMANDS) + '\r\nEND.COM\r\n').encode('ascii'))
            image.write_bytes(disk.data)
            output = boot(image, b'A> ' if native else b'REDIRECT PASS',
                          [(command, b'A> ') for command in COMMANDS] + [('end', b'REDIRECT PASS')] if native else (),
                          floppy_writable=True)
            assert b'REDIRECT FAIL' not in output, output
            if native:
                output += boot(image, b'A> ', [('bad.exe<in.txt>bad.out', b'Unknown command'),
                                              ('end', b'REDIRECT PASS')], floppy_writable=True)
                assert Fat12(image.read_bytes()).read('BAD.OUT') == b''
                before = image.read_bytes()
                output += boot(image, b'A> ', [('find "Alpha">out.txt>other.out', b'Unknown command'),
                                              ('find "Alpha">', b'Unknown command'), ('end', b'REDIRECT PASS')],
                               floppy_writable=True)
                assert image.read_bytes() == before, 'syntax failure changed media'
            result = Fat12(image.read_bytes())
            assert Volume(result.data).mirrors_equal(), 'FAT copies disagree'
            files = {name: result.read(name).decode('latin1') for name in
                     ('OUT.TXT', 'EMPTY.OUT', 'NEW.OUT', 'QUOTED.OUT', 'REPEAT.OUT', 'LOCK.OUT', 'FIRST.OUT', 'CUT.OUT')}
            try:
                files['EARLY.OUT'] = result.read('EARLY.OUT').decode('latin1')
            except FileNotFoundError:
                files['EARLY.OUT'] = None
            try:
                files['QFILE.OUT'] = result.read('QFILE.OUT').decode('latin1')
            except FileNotFoundError:
                files['QFILE.OUT'] = None
            for name in ('FAILED.OUT', 'NEVER.OUT'):
                try:
                    result.read(name)
                except FileNotFoundError:
                    pass
                else:
                    raise AssertionError(f'unexpected output {name}')
            assert result.read('IN.TXT') == disk.read('IN.TXT')
            assert result.data[lock + 11] == 1
            assert source.read_bytes() == original
            records.append({'runtime': 'GPLDOS' if native else 'PC DOS', 'files': files,
                            'source_sha256': hashlib.sha256(original).hexdigest(),
                            'console': output.decode('ascii', errors='replace')})
    assert records[0]['files'] == records[1]['files'], [record['files'] for record in records]
    assert records[1]['files']['OUT.TXT'] == 'Alpha first\r\nAlpha last\r\n2\r\n'
    assert records[1]['files']['EMPTY.OUT'] == ''
    assert records[1]['files']['REPEAT.OUT'] == '2\r\n' * 8
    (ROOT / 'build/shellredirect-results.json').write_text(json.dumps({
        'commands': COMMANDS, 'runs': records,
        'find_sha256': hashlib.sha256(executable).hexdigest(),
        'probe_sha256': hashlib.sha256(body).hexdigest(),
        'environment': 'QEMU pc/TCG, 16 MiB; disposable writable FAT12 boot copies'}, indent=2) + '\n')
    print('PASS: shell input/output/append, truncation, quoted operators and standard-handle restoration; PC DOS oracle')


if __name__ == '__main__':
    main()
