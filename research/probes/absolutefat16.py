# SPDX-License-Identifier: GPL-3.0-only
"""Compare absolute I/O on partitioned FAT16 and check surrounding disk bytes."""
import hashlib
import json
import pathlib
import struct
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT / 'tools'))
from reference import Fat12
from boot import boot
from mkvol import blank
from partitions import disk_image
from absoluteedges import program


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    candidate = pathlib.Path(sys.argv[1]).resolve()
    source = {False: (ROOT / 'images/pcdos2000/disk01.img').read_bytes(),
              True: (ROOT / 'build/gpldos.img').read_bytes()}
    kernel = (candidate / 'build/kernel.bin').read_bytes()
    cases = [(packet, write, offset, count) for packet in [False, True]
             for write in [False, True] for offset, count in [(0x2000, 2), (0xff00, 1)]]
    cases += [(True, False, 0x2000, 0)]
    packet_only = '--packet-only' in sys.argv
    trace = '--trace' in sys.argv
    fixed_geometry = '--fixed-geometry' in sys.argv
    if packet_only:
        cases = [case for case in cases if case[0]]
    one_read = '--one-read' in sys.argv
    if one_read:
        cases = cases[:1]
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-absolute-fat16-') as temp:
        directory = pathlib.Path(temp)
        for start in ([int(sys.argv[2])] if len(sys.argv) > 2 else [63, 65536]):
            volume = blank((ROOT / 'build/boot.bin').read_bytes(), 24)
            volume[-1024:] = b'R' * 512 + b'S' * 512
            original = disk_image(volume, start, 6, 0)
            sector = len(volume) // 512 - 2
            end = (start + sector) * 512
            for packet, write, offset, count in cases:
                assembly = program(packet, write, offset, count)
                assembly = assembly.replace('mov dl,2\n', 'mov dl,3\n').replace('mov ax,1\n', 'mov ax,2\n')
                assembly = assembly.replace('mov dx,2878\n', f'mov dx,{sector}\n').replace('packet: .long 2878', f'packet: .long {sector}')
                assembly = assembly.replace('int 0x21\npush cs', "int 0x21\npush ax\nmov al,'D'\nout 0xe9,al\npop ax\nout 0xe9,al\npush cs", 1)
                if trace:
                    from abstrace import instrument
                    assembly = instrument(assembly)
                (directory / 'p.s').write_text(assembly)
                subprocess.run(['as', '--32', '-o', str(directory / 'p.o'), str(directory / 'p.s')], check=True)
                subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(directory / 'p.com'), str(directory / 'p.o')], check=True)
                probe = (directory / 'p.com').read_bytes()
                pair = []
                for native in [False, True]:
                    disk = Fat12(source[native])
                    for name, data in [('EDGE.COM', probe), ('CONFIG.SYS', b'FILES=40\r\n'),
                                       ('AUTOEXEC.BAT', b'@ECHO OFF\r\nEDGE.COM\r\n')]:
                        disk.replace(name, data)
                    if native:
                        disk.replace('KERNEL.SYS', kernel)
                    a, c = directory / 'a.img', directory / 'c.img'
                    a.write_bytes(disk.data)
                    c.write_bytes(original)
                    output = boot(a, b'A> ' if native else b'EDGE DONE',
                                  [('edge', b'EDGE DONE')] if native else (),
                                  hard_disk=c, hard_disk_readonly=False,
                                  hard_disk_geometry=(len(original) // (1008 * 512), 16, 63) if fixed_geometry else None)
                    stop = output.index(b'EDGE DONE')
                    ax, flags, stacked, delta, first, second = struct.unpack('<4H2B', output[stop - 10:stop])
                    after = c.read_bytes()
                    assert after[:end] == original[:end] and after[end + 1024:] == original[end + 1024:]
                    expected = bytearray(original[end:end + 1024])
                    if write:
                        expected[:512] = b'P' * 512
                        if count == 2:
                            expected[512:] = b'Q' * 512
                    assert after[end:end + 1024] == expected
                    if trace:
                        from abstrace import decode
                        bios_requests = decode(output)
                        idle_values = []
                        idle_position = 0
                        while (idle_position := output.find(b'ABS_IDLE!', idle_position)) >= 0:
                            idle_values.append(output[idle_position+9])
                            idle_position += 10
                        assert idle_values == [0, 0], idle_values
                    if not (ax == 0 and not flags & 1 and delta == 0 and stacked & 1):
                        failure = {'runtime': 'GPLDOS' if native else 'PC DOS', 'start': start,
                                   'packet': packet, 'write': write, 'offset': offset, 'count': count,
                                   'ax': ax, 'flags': flags, 'stack_flags': stacked, 'stack_delta': delta,
                                   'console_hex': output.hex(),
                                   'buffer_bytes': [first, second], 'prior_records': records,
                                   'kernel_sha256': sha(kernel), 'disk_unchanged': after == original}
                        if trace:
                            from abstrace import decode
                            failure['bios_requests'] = decode(output)
                            failure['probe_assembly'] = assembly
                            failure['probe_sha256'] = sha(probe)
                        trace_suffix = '-trace-final' if trace else ''
                        (ROOT / f'build/absolutefat16-failure-{start}-{packet}-{native}{trace_suffix}.json').write_text(json.dumps(failure, indent=2) + '\n')
                        raise AssertionError(failure)
                    if not write:
                        assert [first, second] == ([82, 83] if count == 2 else [82, 81] if count == 1 else [80, 81])
                    assert a.read_bytes() == disk.data
                    row = {'runtime': 'GPLDOS' if native else 'PC DOS', 'start': start,
                           'packet': packet, 'write': write, 'offset': offset, 'count': count,
                           'ax': ax, 'flags': flags, 'stack_flags': stacked, 'stack_delta': delta,
                           'buffer_bytes': [first, second], 'disk_sha256': sha(after),
                           'probe_sha256': sha(probe)}
                    if trace:
                        row['bios_requests'] = bios_requests
                        row['idle_indos'] = idle_values
                    pair.append(row)
                    records.append(row)
                for key in pair[0]:
                    if key not in ['runtime', 'flags', 'bios_requests']:
                        assert pair[0][key] == pair[1][key], (key, pair)
                print('PASS', start, packet, write, hex(offset), count, flush=True)
    assert (ROOT / 'images/pcdos2000/disk01.img').read_bytes() == source[False]
    assert (ROOT / 'build/gpldos.img').read_bytes() == source[True]
    result = {'kernel_sha256': sha(kernel), 'records': records,
              'environment': 'QEMU PC/AT TCG16MiB; read-only A:; disposable24MiB FAT16 primary partition on BIOS80h, type06h',
              'scope': 'Selected partition base(s), classic/packet read/write, normal/cross-segment buffer, zero-count read; options may select a subset. Only final two volume sectors can change; MBR, prefix, other volume sectors and trailing disk bytes compared unchanged. Returned flags are recorded for comparison; no critical-error/metadata/cache-coherence coverage.'}
    suffix = '-' + sys.argv[2] if len(sys.argv) > 2 else ''
    if packet_only:
        suffix += '-packet'
    if trace:
        suffix += '-trace'
    if one_read:
        suffix += '-one-read'
    if fixed_geometry:
        suffix += '-fixed'
    result['fixed_geometry'] = (len(original) // (1008 * 512), 16, 63) if fixed_geometry else None
    (ROOT / ('build/absolutefat16-' + sha(kernel)[:12] + suffix + '.json')).write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
