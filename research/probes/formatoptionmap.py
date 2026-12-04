# SPDX-License-Identifier: GPL-3.0-only
"""Bind recovered FORMAT option strings to verified option-mask instructions."""
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    base = ROOT / 'build/pcdos-diskutils-analysis/format'
    capture = base / 'inner-capture'
    manifest = json.loads((capture / 'manifest.json').read_text())
    ram = (capture / 'ram.bin').read_bytes()
    code = (capture / 'entry-code-segment.bin').read_bytes()
    assert sha(ram) == manifest['ram_sha256']
    assert sha(code) == manifest['code_sha256']
    assert sha((ROOT / 'DOS/FORMAT.COM').read_bytes()) == manifest['source_sha256']
    # DS is explicit in the recovered result-handler instructions, not the
    # capture's initial PSP value. These are replay-specific segment addresses.
    data = ram[0x0f98 * 16:0x0f98 * 16 + 0x1700]
    rows = []
    for offset, label, instruction, mask in [
        (0x779, '/V', 0x2754, 2), (0x785, '/S', 0x2694, 1),
        (0x791, '/4', 0x266e, 0x80), (0x79d, '/1', 0x265c, 0x40),
        (0x7a9, '/8', 0x2681, 0x100), (0x7b5, '/B', 0x26cb, 0x200),
        (0x7c1, '/T', 0x26ec, 0x10), (0x7cd, '/N', 0x271f, 0x20),
        (0x7d9, '/SELECT', 0x26b8, 0x400),
        (0x7ea, '/BACKUP', 0x26a6, 4),
        (0x7fb, '/AUTOTEST', 0x27c8, 0x800),
        (0x80e, '/F', 0x27ef, 0x1000),
        (0x81a, '/U', 0x2637, 0x8000), (0x832, '/Q', 0x264a, 8),
    ]:
        assert data[offset:offset + len(label) + 1] == label.encode() + b'\0'
        encoding = (b'\x83\x0e\xbc\x12' + bytes([mask]) if mask < 0x80
                    else b'\x81\x0e\xbc\x12' + mask.to_bytes(2, 'little'))
        assert code[instruction:instruction + len(encoding)] == encoding, label
        rows.append({'option': label, 'descriptor_ds_offset': hex(offset),
                     'or_instruction_cs_offset': hex(instruction),
                     'instruction_hex': encoding.hex(), 'mask': hex(mask)})
    assert data[0x826:0x829] == b'/?\0'
    output = {'source_sha256': manifest['source_sha256'],
              'ram_sha256': sha(ram), 'code_sha256': sha(code),
              'cs': '11f3', 'ds': '0f98', 'mask_ds_offset': '12bc',
              'rows': rows, 'help_descriptor_ds_offset': '0826',
              'scope': 'Static descriptor/instruction correspondence only. Not runtime argument acceptance, option compatibility, or formatting behavior. Parser result-handler export options-25f6; normalized decompiler data labels are not literal DS offsets.'}
    (base / 'option-map.json').write_text(json.dumps(output, indent=2) + '\n')
    print('Verified 14 option-mask instructions and help descriptor against captured bytes')


if __name__ == '__main__':
    main()
