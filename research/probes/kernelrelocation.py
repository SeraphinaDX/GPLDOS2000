# SPDX-License-Identifier: GPL-3.0-only
"""Verify the kernel copy and vector fixups from ordered native checkpoints."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    capture = args.capture.resolve()
    manifest = json.loads((capture/'manifest.json').read_text())
    assert manifest['status'] == 'all declared boot checkpoints captured'
    assert manifest['kernel_sha256'] == digest((ROOT/'IBMDOS.COM').read_bytes())
    stages = {}
    for stage in manifest['checkpoints']:
        ram = (capture/stage['name']/'ram.bin').read_bytes()
        assert digest(ram) == stage['ram_sha256']
        stages[stage['name']] = (stage['registers'], ram)
    before, src = stages['kernel-copy-before']
    after, dst = stages['kernel-copy-after']
    count = before['ecx'] & 0xffff
    source_ip, destination_ip = before['esi'] & 0xffff, before['edi'] & 0xffff
    source = before['ds']*16+source_ip
    destination = before['es']*16+destination_ip
    assert not before['eflags'] & 0x400
    assert source_ip+count <= 0x10000 and destination_ip+count <= 0x10000
    assert after['ecx'] & 0xffff == 0
    assert after['esi'] & 0xffff == source_ip+count
    assert after['edi'] & 0xffff == destination_ip+count
    assert src[source:source+count] == dst[destination:destination+count]
    assert (destination-source_ip) % 16 == 0
    resident_cs = (destination-source_ip)//16
    fixup, fixup_ram = stages['fixup-entry']
    fixed, fixed_ram = stages['fixup-exit']
    dispatch, dispatch_ram = stages['resident-dispatch']
    assert fixup['es'] == fixed['es'] == dispatch['cs'] == resident_cs
    vectors = []
    for vector in (0x20,0x21,0x25,0x26,0x27,0x2f):
        initial = struct.unpack_from('<HH', fixup_ram, vector*4)
        final = struct.unpack_from('<HH', fixed_ram, vector*4)
        vectors.append(dict(vector=vector, before=list(initial), after=list(final)))
    int21 = next(row for row in vectors if row['vector'] == 0x21)
    assert int21['before'] == [0x3ffe, before['ds']]
    assert int21['after'] == [0x3ffe, resident_cs]
    assert struct.unpack_from('<HH', dispatch_ram, 0x84) == (0x3ffe,resident_cs)
    original = (ROOT/'IBMDOS.COM').read_bytes()
    assert original[fixup['eip']-0x3d60:fixup['eip']-0x3d60+6] == bytes.fromhex('1e2e8e1e673d')
    report = dict(status='kernel resident copy and INT21 relocation verified',
        capture=str(capture.relative_to(ROOT)),
        capture_manifest_sha256=digest((capture/'manifest.json').read_bytes()),
        source_kernel_sha256=digest(original),
        copy=dict(source_segment=before['ds'], source_offset=source_ip,
                  destination_segment=before['es'], destination_offset=destination_ip,
                  source_physical=source, destination_physical=destination, bytes=count,
                  copied_bytes_sha256=digest(src[source:source+count]), exact_copy=True),
        resident=dict(segment=resident_cs, start_offset=source_ip, end_offset_exclusive=source_ip+count),
        callback=dict(segment=fixup['cs'], entry_offset=fixup['eip'],
                      observed_exit_offset=fixed['eip'], incoming_ax=fixup['eax']&0xffff),
        vectors=vectors,
        limitations=[
            'One controlled DOS-only boot profile; other configurations, HMA and Windows paths remain unverified.',
            'The resident byte range includes header/data and is an ownership bound, not a declaration that every byte is executable.',
            'Original-file code outside this resident copy still belongs to whole-program recovery; it must not be discarded.',
            'Snapshots verify exact copying and selected vector states; individual pointer mutations require assembly review.'])
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({key:report[key] for key in ('status','copy','resident','callback')},indent=2))


if __name__ == '__main__':
    main()
