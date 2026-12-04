# SPDX-License-Identifier: GPL-3.0-only
"""Unpack exact supplied FDISK/FORMAT in disposable DOS, stop before app entry."""
import hashlib
import json
import pathlib
import re
import struct
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from reference import Fat12


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    name = sys.argv[1].upper()
    assert name in ['FDISK', 'FORMAT']
    out = pathlib.Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    assert not any(out.iterdir()), 'Preserve previous captures'
    source = ROOT / 'DOS' / (name + '.COM')
    original = source.read_bytes()
    header = struct.unpack_from('<14H', original)
    assert header[4] == 8 and header[10:12] == (0x100, 0xfff0)
    offset = {'FDISK': 0x25b, 'FORMAT': 0x1b3}[name]
    at = header[4] * 16 + offset
    assert original[at:at + 3] == b'\x8b\xfb\xcb'
    modified = bytearray(original)
    # Replace final MOV DI,BX with a self-loop, leaving RETF and decode tables intact.
    # The unmodified application never receives control or performs disk operations.
    modified[at:at + 2] = b'\xeb\xfe'
    relocated_offset = offset - 0x54
    media = ROOT / 'images/pcdos2000/disk01.img'
    media_before = media.read_bytes()
    disk = Fat12(media_before)
    disk.replace('UNPACK.COM', modified)
    disk.replace('CONFIG.SYS', b'FILES=40\r\n')
    disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nUNPACK.COM /?\r\n')
    image = out / 'disposable.img'
    image.write_bytes(disk.data)
    command = ['qemu-system-i386', '-machine', 'pc', '-accel', 'tcg', '-m', '16M',
               '-display', 'none', '-serial', 'none', '-monitor', 'none', '-no-reboot',
               '-boot', 'a', '-qmp', 'stdio',
               '-drive', f'file={image},format=raw,if=floppy,index=0,readonly=on']
    with (out / 'stderr.log').open('wb') as error:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=error)

        def request(execute, arguments=None):
            message = {'execute': execute}
            if arguments is not None:
                message['arguments'] = arguments
            process.stdin.write(json.dumps(message).encode() + b'\n')
            process.stdin.flush()
            while True:
                reply = json.loads(process.stdout.readline())
                assert 'error' not in reply, reply
                if 'return' in reply:
                    return reply['return']

        try:
            json.loads(process.stdout.readline())
            request('qmp_capabilities')
            deadline = time.monotonic() + 30
            while True:
                registers = request('human-monitor-command', {'command-line': 'info registers'})
                ip = re.search(r'EIP=([0-9a-fA-F]+)', registers)
                if ip and int(ip[1], 16) == relocated_offset:
                    request('stop')
                    registers = request('human-monitor-command', {'command-line': 'info registers'})
                    if int(re.search(r'EIP=([0-9a-fA-F]+)', registers)[1], 16) == relocated_offset:
                        break
                    request('cont')
                assert process.poll() is None and time.monotonic() < deadline, registers
                time.sleep(0.1)
            (out / 'registers.txt').write_text(registers)
            request('pmemsave', {'val': 0, 'size': 1048576, 'filename': str(out / 'ram.bin')})
            request('quit')
            process.wait(timeout=5)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
    memory = (out / 'ram.bin').read_bytes()
    reg = lambda key: int(re.search(r'\b' + key + r'\s*=([0-9a-fA-F]+)', registers)[1], 16)
    cs, ss, sp, psp = reg('CS'), reg('SS'), reg('ESP') & 0xffff, reg('DS')
    assert memory[cs * 16 + relocated_offset:cs * 16 + relocated_offset + 2] == b'\xeb\xfe'
    assert memory[psp * 16:psp * 16 + 2] == b'\xcd\x20'
    entry_ip, entry_cs = struct.unpack_from('<HH', memory, ss * 16 + sp)
    assert entry_cs != cs and entry_cs * 16 + entry_ip < 0xa0000
    code = memory[entry_cs * 16:entry_cs * 16 + 65536]
    (out / 'entry-code-segment.bin').write_bytes(code)
    assert media.read_bytes() == media_before and source.read_bytes() == original
    assert image.read_bytes() == disk.data
    record = {'source': str(source.relative_to(ROOT)), 'source_sha256': sha(original),
              'media_sha256': sha(media_before), 'patched_file_offset': at,
              'old_bytes': '8bfb', 'new_bytes': 'ebfe', 'modified_executable_sha256': sha(modified),
              'stop': {'cs': cs, 'ip': relocated_offset, 'ss': ss, 'sp': sp},
              'application_entry': {'cs': entry_cs, 'ip': entry_ip, 'ds': psp,
                                    'ss': ss, 'sp_after_retf': (sp + 4) & 0xffff},
              'ram_sha256': sha(memory), 'code_sha256': sha(code), 'qemu_command': command,
              'scope': 'Controlled patched replay stops before final MOV DI,BX / RETF. DI still needs clearing for application entry. Decoder relocation records executed; utility application not executed. No hard disks attached. Not REA Evidence.'}
    (out / 'manifest.json').write_text(json.dumps(record, indent=2) + '\n')
    print(name, record['application_entry'], flush=True)


if __name__ == '__main__':
    main()
