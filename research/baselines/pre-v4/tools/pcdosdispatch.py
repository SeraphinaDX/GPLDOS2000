#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Recover the supplied PC DOS INT21 dispatch table from mapped resident bytes."""
import hashlib
import json
import pathlib
import struct

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main():
    directory = ROOT / 'build/pcdos-re'
    report = json.loads((directory / 'map.json').read_text())
    data = (ROOT / 'IBMDOS.COM').read_bytes()
    memory = (directory / 'memory.bin').read_bytes()
    assert hashlib.sha256(data).hexdigest() == report['core_files']['IBMDOS.COM']['sha256']
    assert hashlib.sha256(memory).hexdigest() == report['memory_sha256']
    vector = report['interrupt_vectors']['21']
    assert vector['file_matches'] == [{'path': 'IBMDOS.COM', 'file_offset': 0x29e, 'matched_bytes': 32}]
    assert data[0x29e:0x2a4] == bytes.fromhex('fa80fc6c77d2')
    assert data[0x383:0x388] == bytes.fromhex('2e8b9f1e3e')
    bias = vector['offset'] - 0x29e
    table = vector['segment'] * 16 + 0x3e1e
    table_file = 0x3e1e - bias
    assert table_file == 0xbe
    assert memory[table:table + 0x6d * 2] == data[table_file:table_file + 0x6d * 2]
    names = {0x00: 'Terminate', 0x0f: 'FCB open', 0x10: 'FCB close', 0x14: 'FCB sequential read',
             0x15: 'FCB sequential write', 0x21: 'FCB random read', 0x22: 'FCB random write',
             0x27: 'FCB random block read', 0x28: 'FCB random block write',
             0x2a: 'Get date', 0x2b: 'Set date', 0x2c: 'Get time', 0x2d: 'Set time',
             0x30: 'Get version', 0x34: 'Get InDOS pointer', 0x36: 'Get free space',
             0x39: 'Create directory', 0x3a: 'Remove directory', 0x3b: 'Change directory',
             0x3c: 'Create file', 0x3d: 'Open file', 0x3e: 'Close file', 0x3f: 'Read file',
             0x40: 'Write file', 0x42: 'Seek', 0x48: 'Allocate memory', 0x49: 'Free memory',
             0x4a: 'Resize memory', 0x4b: 'EXEC', 0x4c: 'Terminate with status',
             0x4e: 'Find First', 0x4f: 'Find Next', 0x52: 'Get list of lists',
             0x59: 'Get extended error', 0x68: 'Commit file', 0x6c: 'Extended open/create'}
    fast = {0x33: 0x24d, 0x50: 0x24f, 0x51: 0x25b, 0x62: 0x25b, 0x64: 0x267}
    entries = []
    for ah in range(0x6d):
        offset = struct.unpack_from('<H', memory, table + ah * 2)[0]
        address = vector['segment'] * 16 + offset
        file_offset = offset - bias
        # Some runtime patches make an exact function-prefix match impossible.
        matches = 0 <= file_offset < len(data) - 32 and data[file_offset:file_offset + 32] == memory[address:address + 32]
        entry = {'ah_hex': f'{ah:02X}', 'table_word_offset': table_file + ah * 2,
                 'target_cs': vector['segment'], 'target_ip': offset,
                 'candidate_file_offset': file_offset, 'exact_prefix_32': matches,
                 'runtime_prefix_hex': memory[address:address + 32].hex()}
        if ah in names:
            entry['documented_service_label'] = names[ah]
        if ah in fast:
            entry['entrypoint_fast_path_file_offset'] = fast[ah]
            entry['table_slot_bypassed'] = True
        entries.append(entry)
    groups = {}
    for e in entries:
        groups.setdefault(f"{e['target_ip']:04X}", []).append(e['ah_hex'])
    result = {'source': 'IBMDOS.COM', 'sha256': hashlib.sha256(data).hexdigest(),
              'runtime_map_memory_sha256': report['memory_sha256'],
              'table_file_offset': table_file, 'table_runtime_linear': table,
              'runtime_ip_minus_candidate_file_offset': bias, 'entries': entries,
              'shared_target_groups': {k: v for k, v in groups.items() if len(v) > 1},
              'limits': ['109 table slots are entry-point evidence, not 109 fully analyzed functions.',
                         'Five AH values use entry fast paths; additional subfunctions remain untraced.',
                         'Service labels are DOS API names, not names recovered from the binaries.',
                         'Exact byte matches establish only the reported prefix; other offsets remain candidates.']}
    (directory / 'dispatch.json').write_text(json.dumps(result, indent=2) + '\n')
    print('Recovered %d table slots; %d unique targets; %d exact 32-byte prefix matches' % (
        len(entries), len(groups), sum(e['exact_prefix_32'] for e in entries)))


if __name__ == '__main__':
    main()
