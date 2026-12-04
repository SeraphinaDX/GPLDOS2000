#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Decode the bounded, statically traced PC DOS COMMAND built-in table."""
import hashlib
import json
import pathlib
import struct

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main():
    source = ROOT / 'COMMAND.COM'
    data = source.read_bytes()
    identity = '6bdab428500f5d57d099e63d63f5e4f4f0c1c4708920618aa734e239d1c0f239'
    assert hashlib.sha256(data).hexdigest() == identity, 'addresses belong to the recorded build only'
    start, position, transient_base = 0xbd62, 0xbd62, 0x2670
    rows = []
    while position < 0xbed7 and data[position]:
        length = data[position]
        assert 1 <= length <= 8
        name = data[position + 1:position + 1 + length].decode('ascii')
        assert name.isalpha() and name.isupper()
        flags, handler, auxiliary = struct.unpack_from('<BHH', data, position + 1 + length)
        assert handler < len(data) - transient_base
        rows.append({'entry_file_offset': position, 'name': name, 'flags': flags,
                     'handler_transient_offset': handler,
                     'handler_file_offset': transient_base + handler,
                     'auxiliary_transient_offset': auxiliary})
        position += length + 6
    assert position == 0xbed6 and len(rows) == 37
    output = ROOT / 'build/pcdos-re'
    output.mkdir(parents=True, exist_ok=True)
    result = {'source': 'COMMAND.COM', 'source_sha256': identity,
              'evidence': 'Local static bytes and traced table walker; not REA Evidence.',
              'command_table_start_file_offset': start, 'terminator_file_offset': position,
              'transient_block_file_offset': transient_base, 'entries': rows,
              'limits': ['Table membership and handler pointers do not prove command semantics.',
                         'Flags and auxiliary pointer semantics are only partially traced.']}
    destination = output / 'shell-command-table.json'
    destination.write_text(json.dumps(result, indent=2) + '\n')
    assert hashlib.sha256(source.read_bytes()).hexdigest() == identity
    print(f'{len(rows)} built-in names mapped: {destination}')


if __name__ == '__main__':
    main()
