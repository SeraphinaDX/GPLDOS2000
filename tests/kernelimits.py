# SPDX-License-Identifier: GPL-3.0-only
"""Keep linker and image-builder kernel limits below the reserved stack region."""
import hashlib
import json
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
LIMIT = 0xe000


def main():
    kernel = (ROOT / 'build/kernel.bin').read_bytes()
    symbols = subprocess.check_output(['nm', str(ROOT / 'build/kernel.o')], text=True)
    endings = [line.split() for line in symbols.splitlines() if line.endswith(' kernel_image_end')]
    assert len(endings) == 1 and endings[0][1] == 'T', endings
    assert int(endings[0][0], 16) == len(kernel) <= LIMIT, endings
    linked = {parts[2]: int(parts[0], 16) for line in symbols.splitlines()
              if len(parts := line.split()) == 3}
    public_start = linked['PUBLIC_SFT_SEGMENT'] * 16 + linked['public_sft']
    public_end = public_start + 6 + linked['SFT_COUNT'] * 53
    assert linked['SFT_COUNT'] == 255
    assert 0x500 <= public_start < public_end <= 0x7000, (public_start, public_end)
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-kernel-limits-') as temporary:
        directory = pathlib.Path(temporary)
        for length in (LIMIT, LIMIT + 1):
            source = directory / 'size.s'
            obj = directory / 'size.o'
            binary = directory / 'size.bin'
            image = directory / 'size.img'
            source.write_text(f'.section .text\n.global kernel_image_end\n.space {length}\nkernel_image_end:\n')
            subprocess.run(['as', '--32', '-o', str(obj), str(source)], check=True)
            link = subprocess.run(['ld', '-T', str(ROOT / 'src/kernel.ld'), '-o', str(binary), str(obj)],
                                  capture_output=True, text=True)
            if length <= LIMIT:
                assert link.returncode == 0 and binary.stat().st_size == length, link.stderr
            else:
                assert link.returncode != 0 and 'kernel overlaps reserved stack region' in link.stderr, link
            # Test the independent C builder even when the linker rejected it.
            binary.write_bytes(bytes(length))
            build = subprocess.run([str(ROOT / 'build/mkimage'), str(ROOT / 'build/boot.bin'),
                                    str(binary), str(image)], capture_output=True, text=True)
            if length <= LIMIT:
                assert build.returncode == 0 and image.stat().st_size == 1474560, build.stderr
            else:
                assert build.returncode != 0 and 'unsupported size' in build.stderr, build
            records.append({'bytes': length, 'linker_status': link.returncode,
                            'builder_status': build.returncode, 'linker_stderr': link.stderr.strip(),
                            'builder_stderr': build.stderr.strip()})
    (ROOT / 'build/kernel-limit-results.json').write_text(json.dumps({
        'limit_bytes': LIMIT, 'kernel_bytes': len(kernel),
        'public_sft_physical_range': [public_start, public_end],
        'kernel_sha256': hashlib.sha256(kernel).hexdigest(), 'cases': records,
    }, indent=2) + '\n')
    print('PASS: external public SFT fits below the root environment and above BIOS/IVT memory')
    print('PASS: global kernel-end symbol and matching 56 KiB linker/image-builder limits')


if __name__ == '__main__':
    main()
