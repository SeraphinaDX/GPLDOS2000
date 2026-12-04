# SPDX-License-Identifier: GPL-3.0-only
"""FC binary/text comparisons against PC DOS, including >64 KiB offsets."""
import hashlib
import json
import pathlib
import struct
import tempfile
from boot import ROOT, boot
from reference import Fat12
from voldata import Volume
import findutility as harness

CASES = ['/B A.BIN A.BIN', '/B EMPTY.BIN EMPTY.BIN', '/B A.BIN B.BIN',
         '/B A.BIN SHORT.BIN', '/B SHORT.BIN A.BIN', '/B EMPTY.BIN A.BIN',
         '/B A.BIN EMPTY.BIN', '/B BIGA.BIN BIGB.BIN', '/B A.BIN MISSING.BIN',
         '/B MISSING.BIN A.BIN', 'A.BIN B.BIN', 'A.EXE B.EXE',
         '/B A*.BIN B.BIN', '/B A.BIN B*.BIN', '/B ZZ*.BIN B.BIN',
         '/B A.BIN ZZ*.BIN', 'A.BIN /B B.BIN', '/B /B A.BIN B.BIN',
         '/B A?.BIN B?.BIN', '/B A?.BIN *.BIN', '/B A?.BIN *.DAT',
         'A.COM B.COM', 'A.SYS B.SYS', 'A.OBJ B.OBJ', 'A.LIB B.LIB',
         '/B HIDE.BIN A.BIN', '/B H*.BIN A.BIN', '/B SYS.BIN A.BIN',
         '/B READONLY.BIN A.BIN', '/B A.BIN HIDE.BIN', '/B A:\\A?.BIN A:\\B?.BIN',
         'LEFT.TXT LEFT.TXT', 'LEFT.TXT CHANGE.TXT', 'LEFT.TXT INSERT.TXT',
         'INSERT.TXT LEFT.TXT', 'LEFT.TXT TRUNC.TXT', 'EMPTY.BIN LEFT.TXT /L',
         '/L LEFT.TXT EMPTY.BIN', 'LEFT.TXT ODD.TXT', 'LINES.TXT LINES.TXT',
         'LINES.TXT CHUNKS.TXT', 'ISLAND1.TXT ISLAND2.TXT',
         'LAST1.TXT LAST2.TXT', 'TAB1.TXT TAB2.TXT', '/T TAB1.TXT TAB2.TXT',
         'LINES.TXT CH100.TXT', 'LINES.TXT CH101.TXT', 'LINES.TXT CH199.TXT', 'LINES.TXT CH200.TXT',
         'WIDE1.TXT WIDE2.TXT', '/L EMPTY.BIN WIDE1.TXT', '/L WIDE1.TXT EMPTY.BIN',
         'W1001.TXT W1002.TXT', 'W1011.TXT W1012.TXT', '/N LEFT.TXT CHANGE.TXT',
         '/N LEFT.TXT INSERT.TXT', '/N LEFT.TXT TRUNC.TXT', '/N LINES.TXT CHUNKS.TXT',
         '/C LEFT.TXT CASE.TXT', '/C /N CASE.TXT MIXED.TXT',
         '/N /T TAB1.TXT TAB2.TXT', '/C /N LEFT.TXT CINS.TXT',
         '/N /L EMPTY.BIN LEFT.TXT', '/W SPACE1.TXT SPACE2.TXT',
         '/W SPACE2.TXT TIGHT.TXT', '/W BLANK1.TXT BLANK2.TXT',
         '/W BLANK1.TXT NOBLANK.TXT', '/W /C /N SPACE1.TXT SPACE3.TXT',
         '/W /N BLANK1.TXT BLANK3.TXT', '/W /N /T TAB1.TXT TAB2.TXT',
         '/W /L EMPTY.BIN WHITE.TXT', '/W /N WSLINES.TXT WSCHUNKS.TXT',
         '/A LEFT.TXT CHANGE.TXT', '/A LEFT.TXT INSERT.TXT', '/A LEFT.TXT TRUNC.TXT',
         '/A /N LEFT.TXT ODD.TXT', '/A WIDE1.TXT WIDE2.TXT', '/A /L EMPTY.BIN LEFT.TXT',
         '/A /N /L FOUR.TXT EMPTY.BIN', '/A /N WIDE1.TXT WIDE2.TXT',
         '/LB3 LEFT.TXT CHANGE.TXT', '/LB4 LEFT.TXT CHANGE.TXT',
         '/LB2 LEFT.TXT ODD.TXT', '/1 ISLAND1.TXT ISLAND2.TXT',
         '/3 ISLAND1.TXT ISLAND2.TXT', '/LB4 /N LEFT.TXT INSERT.TXT',
         '/LB2 /1 ISLAND1.TXT ISLAND2.TXT', '/LB1 /1 LEFT.TXT CHANGE.TXT',
         '/LB128 /N LINES.TXT CHUNKS.TXT', '/LB101 /A WIDE1.TXT WIDE2.TXT']


def main():
    replacement = Fat12((ROOT / 'build/setup/setup01.img').read_bytes()).read('FC.EXE')
    fixtures = {'DATA.TXT': b'', 'A.BIN': bytes(range(256)) * 2,
                'B.BIN': bytes([255]) + bytes(range(1, 256)) + bytes([0, 3]) + bytes(range(2, 256)),
                'SHORT.BIN': b'\x00\x01', 'EMPTY.BIN': b'',
                'BIGA.BIN': bytes(range(256)) * 257}
    changed = bytearray(fixtures['BIGA.BIN'])
    changed[65536] ^= 255
    fixtures['BIGB.BIN'] = bytes(changed)
    fixtures['A.EXE'] = fixtures['A.BIN']
    fixtures['B.EXE'] = fixtures['B.BIN']
    for extension in ('COM', 'SYS', 'OBJ', 'LIB'):
        fixtures['A.' + extension] = b'\x00\xff\x1a'
        fixtures['B.' + extension] = b'\x00\xfe\x1a'
    fixtures.update({'A1.BIN': b'one', 'B1.BIN': b'one', 'A2.BIN': b'two', 'B2.BIN': b'Two'})
    fixtures.update({'LEFT.TXT': b'head\r\nalpha\r\nbeta\r\ngamma\r\nend\r\n',
                     'CHANGE.TXT': b'head\r\nchanged\r\nbeta\r\ngamma\r\nend\r\n',
                     'INSERT.TXT': b'head\r\nadded\r\nalpha\r\nbeta\r\ngamma\r\nend\r\n',
                     'TRUNC.TXT': b'head\r\nalpha\r\n'})
    fixtures['CASE.TXT'] = b'HEAD\r\nALPHA\r\nBETA\r\nGAMMA\r\nEND\r\n'
    fixtures['MIXED.TXT'] = b'head\r\nchanged\r\nbeta\r\ngamma\r\nend\r\n'
    fixtures['CINS.TXT'] = b'HEAD\r\nADDED\r\nALPHA\r\nBETA\r\nGAMMA\r\nEND\r\n'
    fixtures.update({'SPACE1.TXT': b'head\r\n  alpha   beta  \r\nend\r\nlast\r\n',
                     'SPACE2.TXT': b'head\r\nalpha beta\r\nend\r\nlast\r\n',
                     'SPACE3.TXT': b'HEAD\r\n alpha  changed \r\nEND\r\nLAST\r\n',
                     'TIGHT.TXT': b'head\r\nalphabeta\r\nend\r\nlast\r\n',
                     'BLANK1.TXT': b'head\r\n\r\nalpha\r\nend\r\nlast\r\n',
                     'BLANK2.TXT': b'head\r\n   \r\nalpha\r\nend\r\nlast\r\n',
                     'NOBLANK.TXT': b'head\r\nalpha\r\nend\r\nlast\r\n'})
    fixtures['BLANK3.TXT'] = b'head\r\n   \r\n\r\nchanged\r\nend\r\nlast\r\n'
    fixtures['WHITE.TXT'] = b'\r\n  \r\n\t\r\n'
    fixtures['FOUR.TXT'] = b'one\r\ntwo\r\nthree\r\nfour\r\n'
    fixtures['ODD.TXT'] = b'head\r\ndifferent\r\nother\r\ntail\r\n'
    fixtures['LINES.TXT'] = b''.join(f'line{i:03}\r\n'.encode('ascii') for i in range(250))
    fixtures['CHUNKS.TXT'] = fixtures['LINES.TXT'].replace(b'line099', b'changed099').replace(b'line200', b'changed200')
    fixtures['WSLINES.TXT'] = fixtures['LINES.TXT'].replace(b'\r\n', b'\r\n\r\n')
    fixtures['WSCHUNKS.TXT'] = fixtures['CHUNKS.TXT'].replace(b'\r\n', b'\r\n\r\n')
    fixtures['ISLAND1.TXT'] = b'head\r\na\r\none\r\nb\r\nend\r\nlast\r\n'
    fixtures['ISLAND2.TXT'] = b'head\r\nx\r\none\r\ny\r\nend\r\nlast\r\n'
    fixtures['LAST1.TXT'] = b'head\r\na\r\nlast\r\n'
    fixtures['LAST2.TXT'] = b'head\r\nb\r\nlast\r\n'
    fixtures['TAB1.TXT'] = b'head\r\na\tb\r\nend\r\nlast\r\n'
    fixtures['TAB2.TXT'] = b'head\r\na       b\r\nend\r\nlast\r\n'
    for index in (100, 101, 199, 200):
        fixtures[f'CH{index}.TXT'] = fixtures['LINES.TXT'].replace(f'line{index:03}'.encode('ascii'), f'changed{index:03}'.encode('ascii'))
    fixtures['WIDE1.TXT'] = b''.join(f'left{i:03}\r\n'.encode('ascii') for i in range(150))
    fixtures['WIDE2.TXT'] = b''.join(f'right{i:03}\r\n'.encode('ascii') for i in range(150))
    for count in (100, 101):
        for side, prefix in ((1, 'left'), (2, 'right')):
            fixtures[f'W{count}{side}.TXT'] = b''.join(f'{prefix}{i:03}\r\n'.encode('ascii') for i in range(count))
    for name in ('HIDE.BIN', 'SYS.BIN', 'READONLY.BIN'):
        fixtures[name] = fixtures['A.BIN']
    harness.CASES = CASES
    harness.INPUTS = ['DATA.TXT'] * len(CASES)
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-fc-') as temporary:
        work = pathlib.Path(temporary)
        probe = harness.runner(work, 'FC.EXE')
        for profile in ('reference', 'replacement-pcdos', 'replacement-gpldos'):
            native = profile.endswith('gpldos')
            source = ROOT / ('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
            original = source.read_bytes()
            disk = Fat12(original)
            if not native:
                for name in ('SETUP.COM', 'SETUP1.OVL', 'SETUP2.OVL', 'AV1', 'PCM1'):
                    disk.replace(name, b'')
                disk.replace('CONFIG.SYS', b'FILES=40\r\n')
                disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nUFC.COM\r\n')
            disk.replace('FC.EXE', (ROOT / 'DOS/FC.EXE').read_bytes() if profile == 'reference' else replacement)
            disk.replace('UFC.COM', probe)
            for name, data in fixtures.items():
                disk.replace(name, data)
            attributes = {'HIDE.BIN': 2, 'SYS.BIN': 4, 'READONLY.BIN': 1}
            initial = Volume(disk.data)
            for name, value in attributes.items():
                disk.data[initial.lookup(name)['offset'] + 11] = value
            image = work / 'test.img'
            image.write_bytes(disk.data)
            console = boot(image, b'A> ' if native else b'UFIND PASS',
                           [('ufc', b'UFIND PASS')] if native else (), floppy_writable=True, command_timeout=30)
            assert b'UFIND FAIL' not in console
            result = Fat12(image.read_bytes())
            volume = Volume(result.data)
            assert volume.mirrors_equal()
            assert result.read('FC.EXE') == disk.read('FC.EXE')
            for name, data in fixtures.items():
                assert result.read(name) == data, (profile, name)
            for name, value in attributes.items():
                assert volume.lookup(name)['attributes'] == value
            record = {'profile': profile,
                      'statuses': list(struct.unpack('<' + 'H' * len(CASES), result.read('STATUS.BIN'))),
                      'stdout': [volume.read_file(f'LOGS/OUT{i:02}.TXT').decode('latin1') for i in range(len(CASES))],
                      'stderr': [volume.read_file(f'LOGS/ERR{i:02}.TXT').decode('latin1') for i in range(len(CASES))],
                      'source_sha256': hashlib.sha256(original).hexdigest()}
            records.append(record)
            assert source.read_bytes() == original
    (ROOT / 'build/fc-results.json').write_text(json.dumps({'cases': CASES, 'runs': records,
        'replacement_sha256': hashlib.sha256(replacement).hexdigest(),
        'reference_sha256': hashlib.sha256((ROOT / 'DOS/FC.EXE').read_bytes()).hexdigest(),
        'probe_sha256': hashlib.sha256(probe).hexdigest(),
        'fixture_sha256': {name: hashlib.sha256(data).hexdigest() for name, data in fixtures.items()},
        'environment': 'QEMU pc/TCG, 16 MiB; disposable writable FAT12 copies; lossless Latin-1 output mapping'}, indent=2) + '\n')
    for record in records[1:]:
        differences = [(CASES[i], {key: (records[0][key][i], record[key][i]) for key in ('statuses', 'stdout', 'stderr')})
                       for i in range(len(CASES)) if any(records[0][key][i] != record[key][i] for key in ('statuses', 'stdout', 'stderr'))]
        assert not differences, (record['profile'], differences)
    print(f'PASS: FC {len(CASES)} binary/text cases, raw output/error streams and exit statuses; PC DOS oracle')


if __name__ == '__main__':
    main()
