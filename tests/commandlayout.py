# SPDX-License-Identifier: GPL-3.0-only
"""Verify derived COMMAND allocation, stack bounds and a larger runnable image."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from boot import ROOT, boot
from reference import Fat12


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--baseline', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    package, baseline = a.package.resolve(), a.baseline.resolve()
    sources = [json.loads((x/'manifest.json').read_text())['sources'] for x in (baseline, package)]
    assert sources[0].keys() == sources[1].keys()
    assert [k for k in sources[0] if sources[0][k] != sources[1][k]] == ['src/command.ld']
    original = (package/'gpldos-boot.img').read_bytes()
    payload = (package/'COMMAND.COM').read_bytes()
    old = (baseline/'COMMAND.COM').read_bytes()
    with tempfile.TemporaryDirectory(prefix='command-layout-') as t:
        w = Path(t)

        def assemble(source, name):
            (w/f'{name}.s').write_text(source)
            subprocess.run(['as', '--32', '-o', str(w/f'{name}.o'), str(w/f'{name}.s')],
                           cwd=ROOT, check=True, capture_output=True)
            return w/f'{name}.o'

        def link(obj, name, script=ROOT/'src/command.ld', fail=False):
            result = subprocess.run(['ld', '-T', str(script), '-Map', str(w/f'{name}.map'),
                                     '-o', str(w/f'{name}.com'), str(obj)], capture_output=True, text=True)
            if fail:
                assert result.returncode != 0
                return result.stderr
            assert result.returncode == 0, result.stderr
            symbols = {}
            for line in (w/f'{name}.map').read_text().splitlines():
                match = re.match(r'\s*(0x[0-9a-fA-F]+)\s+(command_\w+)\s*=', line)
                if match:
                    symbols[match[2]] = int(match[1], 16)
            return (w/f'{name}.com').read_bytes(), symbols

        source = (ROOT/'src/command.s').read_text()
        current, symbols = link(assemble(source, 'current'), 'current')
        assert current == payload
        assert symbols['command_image_end'] == len(payload)+0x100
        assert 0 <= symbols['command_stack_bottom']-symbols['command_image_end'] < 16
        assert symbols['command_stack_top']-symbols['command_stack_bottom'] == 4096
        assert symbols['command_stack_top'] <= 0xfff0
        assert symbols['command_memory_paras']*16 == symbols['command_stack_top']
        sp = old.index(b'\xbc', 0, 20)+1
        paras = old.index(b'\xbb\x00\x08\xb4\x4a')+1
        allowed = {sp, sp+1, paras, paras+1}
        changed = [i for i, (x, y) in enumerate(zip(old, payload, strict=True)) if x != y]
        assert set(changed) <= allowed
        assert int.from_bytes(payload[sp:sp+2], 'little') == symbols['command_stack_top']
        assert int.from_bytes(payload[paras:paras+2], 'little') == symbols['command_memory_paras']

        grown_obj = assemble(source+'\n.space 512,0x90\n', 'grown')
        grown, grown_symbols = link(grown_obj, 'grown')
        assert len(grown) == len(payload)+512
        assert grown_symbols['command_stack_top'] == symbols['command_stack_top']+512
        old_guard = link(grown_obj, 'old-guard', ROOT/'research/baselines/pre-command-stack-layout/command.ld', fail=True)
        assert 'COMMAND overlaps reserved stack' in old_guard
        oversized_obj = assemble(source+'\n.space 65536,0x90\n', 'oversized')
        segment_guard = link(oversized_obj, 'oversized', fail=True)
        assert 'COMMAND image and reserved stack exceed COM segment' in segment_guard

        size_source = '''.intel_syntax noprefix
.code16
.global _start
_start:
mov ax,word ptr [0x16]
dec ax
mov es,ax
mov ax,word ptr es:[3]
mov word ptr [paragraphs],ax
mov si,offset marker
mov cx,10
emit:
lodsb
out 0xe9,al
loop emit
mov ax,0x4c00
int 0x21
marker: .ascii "CMDSIZE!"
paragraphs: .word 0
'''
        size_obj = assemble(size_source, 'size')
        size_com, _ = link(size_obj, 'size', ROOT/'tests/programs/com.ld')
        consoles = {}
        for name, data, layout in [('current', payload, symbols), ('grown', grown, grown_symbols)]:
            disk = Fat12(original)
            disk.replace('COMMAND.COM', data)
            disk.replace('SIZE.COM', size_com)
            for depth in range(9):
                body = '@ECHO OFF\r\n'
                body += f'CALL R{depth+1}.BAT\r\nECHO return-{depth}\r\n' if depth < 8 else 'ECHO deepest\r\n'
                disk.replace(f'R{depth}.BAT', body.encode())
            image = w/f'{name}.img'
            image.write_bytes(disk.data)
            expected = b'CMDSIZE!'+layout['command_memory_paras'].to_bytes(2, 'little')
            raw = boot(image, b'GPL-DOS 2000 command interpreter\r\nA> ',
                       [('size', expected), ('r0', b'return-0\r\nA> '),
                        ('command /c echo child', b'child\r\nA> ')], floppy_writable=True)
            assert b'deepest\r\n' in raw
            assert all(f'return-{n}\r\n'.encode() in raw for n in range(8))
            consoles[name] = raw.hex()
        artifacts = a.output.parent/(a.output.stem+'-artifacts')
        artifacts.mkdir(exist_ok=False)
        for name in ['current.com', 'current.map', 'grown.com', 'grown.map', 'grown.s', 'size.com', 'size.s']:
            shutil.copyfile(w/name, artifacts/name)
        (artifacts/'old-guard.stderr').write_text(old_guard)
        (artifacts/'segment-guard.stderr').write_text(segment_guard)
        retained = {str(x): hashlib.sha256(x.read_bytes()).hexdigest()
                    for x in sorted(artifacts.iterdir())}
    assert (package/'gpldos-boot.img').read_bytes() == original
    report = dict(status='passed', layout=symbols, grown_layout=grown_symbols,
        relocation_only_byte_changes=changed, consoles_hex=consoles,
        current_command_sha256=hashlib.sha256(payload).hexdigest(),
        grown_command_sha256=hashlib.sha256(grown).hexdigest(),
        retained_artifacts_sha256=retained,
        emulator=dict(version=subprocess.check_output(['qemu-system-i386', '--version'], text=True).splitlines()[0],
                      machine='pc', accelerator='tcg', memory='16M',
                      disk='Disposable writable1.44MiB FAT12 image'),
        old_guard_failure=old_guard, segment_guard_failure=segment_guard,
        limitations=['Original flat-image layout, not a proof of native COMMAND footprint',
                     'Eight nested CALLs and secondary shell only; full interrupt/reentrancy stack depth unverified'])
    a.output.write_text(json.dumps(report, indent=2)+'\n')
    print('PASS: runtime allocation, eight CALLs,512-byte growth and oversized-image rejection')


if __name__ == '__main__':
    main()
