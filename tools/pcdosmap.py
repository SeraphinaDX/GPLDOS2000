#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Map supplied PC DOS core binaries to a controlled QEMU memory snapshot."""
import argparse
import hashlib
import json
import pathlib
import struct
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from reference import Fat12


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--critical', action='store_true', help='halt inside a real protected-media INT24 callback')
    args = parser.parse_args()
    output = ROOT / 'build/pcdos-re'
    if args.critical:
        output /= 'critical' 
    output.mkdir(parents=True, exist_ok=True)
    source = ROOT / 'images/pcdos2000/disk01.img'
    original = source.read_bytes()
    disk = Fat12(original)
    originals = {name: disk.read(name) for name in ('IBMBIO.COM', 'IBMDOS.COM', 'COMMAND.COM')}
    probe = (ROOT / ('build/pcdoscrit.com' if args.critical else 'build/pcdosmap.com')).read_bytes()
    disk.replace('MAP.COM', probe)
    disk.replace('CONFIG.SYS', b'REM Controlled core mapping: no optional drivers\r\n')
    disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nMAP.COM\r\n')
    memory_path = output / 'memory.bin'
    with tempfile.TemporaryDirectory(prefix='pcdos-map-') as directory:
        directory = pathlib.Path(directory)
        image, log = directory / 'boot.img', directory / 'debug.log'
        image.write_bytes(disk.data)
        extra = []
        if args.critical:
            sys.path.insert(0, str(ROOT / 'tools'))
            from mkvol import blank
            medium = Fat12(blank((ROOT / 'build/boot.bin').read_bytes()))
            medium.replace('LOCK.DAT', b'protected payload')
            extra_path = directory / 'protected.img'
            extra_path.write_bytes(medium.data)
            extra = ['-drive', f'file={extra_path},format=raw,if=floppy,index=1,readonly=on']
        marker = b'PCDOS CRITICAL READY\r\n' if args.critical else b'PCDOS MAP READY\r\n'
        process = subprocess.Popen([
            'qemu-system-i386', '-machine', 'pc', '-accel', 'tcg', '-m', '16M',
            '-display', 'none', '-serial', 'none', '-monitor', 'none', '-no-reboot',
            '-boot', 'a', '-qmp', 'stdio', '-debugcon', f'file:{log}',
            '-drive', f'file={image},format=raw,if=floppy,index=0,readonly=on', *extra,
        ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        def request(execute, arguments=None):
            message = {'execute': execute}
            if arguments is not None:
                message['arguments'] = arguments
            process.stdin.write(json.dumps(message).encode() + b'\n')
            process.stdin.flush()
            while True:
                result = json.loads(process.stdout.readline())
                if 'error' in result:
                    raise RuntimeError(result)
                if 'return' in result:
                    return result['return']

        try:
            json.loads(process.stdout.readline())
            request('qmp_capabilities')
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                console = log.read_bytes() if log.exists() else b''
                if marker in console:
                    break
                assert process.poll() is None, process.stderr.read()
                time.sleep(0.04)
            else:
                raise AssertionError(console)
            request('stop')
            result = request('human-monitor-command', {
                'command-line': f'pmemsave 0 0x110000 "{memory_path}"'})
            assert not result.strip(), result
            assert image.read_bytes() == disk.data
            if args.critical:
                assert extra_path.read_bytes() == medium.data
        finally:
            process.terminate()
            _, errors = process.communicate(timeout=5)
            assert process.returncode in (0, -15), errors
    assert source.read_bytes() == original
    memory = memory_path.read_bytes()
    assert len(memory) == 0x110000

    def word(address):
        return struct.unpack_from('<H', memory, address)[0]

    def pointer(address):
        offset, segment = struct.unpack_from('<HH', memory, address)
        return {'segment': segment, 'offset': offset, 'linear': segment * 16 + offset}

    def matches(address):
        # A byte match is an address-mapping observation, not function identity.
        found = []
        for length in (32, 16):
            sample = memory[address:address + length]
            if len(sample) != length or len(set(sample)) < 4:
                continue
            for name, data in originals.items():
                start = 0
                while (offset := data.find(sample, start)) >= 0:
                    found.append({'path': name, 'file_offset': offset, 'matched_bytes': length})
                    start = offset + 1
            if found:
                break
        return found

    def location(point):
        return {**point, 'prefix_hex': memory[point['linear']:point['linear'] + 32].hex(),
                'file_matches': matches(point['linear'])}

    vectors = {}
    for number in (0x13, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x2f):
        vectors[f'{number:02x}'] = location(pointer(number * 4))
    candidates = []
    start = 0
    while (candidate := memory.find(b'PCDOSMAPv1', start)) >= 0:
        psp = word(candidate + 24)
        if (psp * 16 + 0x100 <= candidate < psp * 16 + 0x100 + len(probe)
                and memory[psp * 16:psp * 16 + 2] == b'\xcd\x20'):
            candidates.append(candidate)
        start = candidate + 1
    assert len(candidates) == 1, candidates
    record = candidates[0]
    version = {'ax': word(record + 10), 'bx': word(record + 12), 'cx': word(record + 14)}
    indos = pointer(record + 16)
    lol = pointer(record + 20)
    # DOS 3.1+ list-of-lists NUL header is inline at +22h; next pointers are far.
    devices = []
    point = {'segment': lol['segment'], 'offset': lol['offset'] + 0x22,
             'linear': lol['linear'] + 0x22}
    seen = set()
    while point['linear'] not in seen and len(devices) < 64:
        address = point['linear']
        assert address + 18 <= len(memory)
        seen.add(address)
        strategy, interrupt = word(address + 6), word(address + 8)
        def entry(offset):
            return location({'segment': point['segment'], 'offset': offset,
                             'linear': point['segment'] * 16 + offset})
        devices.append({**point, 'raw_hex': memory[address:address + 18].hex(),
                        'attributes': word(address + 4),
                        'name_or_units_hex': memory[address + 10:address + 18].hex(),
                        'strategy': entry(strategy), 'interrupt': entry(interrupt)})
        successor = pointer(address)
        if successor['offset'] == 0xffff:
            break
        point = successor
    assert successor['offset'] == 0xffff, 'device chain did not terminate within bound'
    dpbs = []
    point = pointer(lol['linear'])
    seen = set()
    while point['linear'] not in seen and len(dpbs) < 26:
        address = point['linear']
        assert address + 33 <= len(memory)
        seen.add(address)
        dpbs.append({**point, 'raw_hex': memory[address:address + 33].hex(),
                     'drive': memory[address], 'unit': memory[address + 1],
                     'driver': pointer(address + 19)})
        successor = pointer(address + 25)
        if successor['offset'] == 0xffff:
            break
        point = successor
    assert successor['offset'] == 0xffff, 'DPB chain did not terminate within bound'
    for name, data in originals.items():
        (output / name).write_bytes(data)
    segments = {v['segment'] for v in vectors.values()}
    segments.update(d['segment'] for d in devices)
    segments.add(lol['segment'])
    for segment in segments:
        data = memory[segment * 16:segment * 16 + 0x10000]
        (output / f'segment-{segment:04x}.bin').write_bytes(data)
    report = {
        'scope': 'Controlled PC DOS disk 1 boot; CONFIG optional drivers disabled; no C: disk',
        'environment': 'QEMU pc TCG 16 MiB; read-only disposable floppy; stopped after public-pointer probe',
        'source': str(source.relative_to(ROOT)), 'source_sha256': digest(original),
        'derived_sha256': digest(disk.data), 'probe_sha256': digest(probe),
        'memory_sha256': digest(memory), 'memory_bytes': len(memory),
        'core_files': {n: {'size': len(d), 'sha256': digest(d),
                           'same_as_root': d == (ROOT / n).read_bytes()} for n, d in originals.items()},
        'probe_record_linear': record, 'probe_psp': word(record + 24),
        'version': version, 'indos': indos, 'list_of_lists': lol,
        'interrupt_vectors': vectors, 'devices': devices, 'dpbs': dpbs,
        'console': console.decode('ascii'),
        'limits': ['Local QEMU/objdump evidence, not REA Evidence.',
                   'Byte matches do not establish whole-function identity or original source.',
                   'One controlled boot profile; HMA, CONFIG drivers and installed C: state unobserved.'],
    }
    if args.critical:
        position = memory.find(b'PCDOSCRIT1', record)
        assert record < position < record + len(probe)
        names = ('ax', 'bx', 'cx', 'dx', 'si', 'di', 'bp', 'ds', 'es', 'ss', 'sp', 'flags')
        values = dict(zip(names, struct.unpack_from('<12H', memory, position + 10)))
        header = values['bp'] * 16 + values['si']
        report['critical_entry'] = {
            'registers': values, 'original_int24': location(pointer(position + 34)),
            'indos_value': memory[position + 38], 'critical_flag': memory[position + 39],
            'user_stack_hex': memory[position + 40:position + 104].hex(),
            'header_at_bp_si_hex': memory[header:header + 18].hex(),
            'header_at_bp_si_linear': header,
        }
        assert values['ax'] & 0xff == 1 and values['di'] & 0xff == 0
        assert memory[position + 38:position + 40] == b'\x00\x01'
        assert any(header == d['linear'] for d in devices)
    (output / 'map.json').write_text(json.dumps(report, indent=2) + '\n')
    print('PC DOS resident mapping saved:', output / 'map.json')
    print('version AX=%04x; %d device headers; %d DPBs' % (version['ax'], len(devices), len(dpbs)))
    for number, vector in vectors.items():
        print('INT %s %04x:%04x matches=%s' % (number, vector['segment'], vector['offset'], vector['file_matches']))


if __name__ == '__main__':
    main()
