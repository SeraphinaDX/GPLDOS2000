# SPDX-License-Identifier: GPL-3.0-only
"""Replay first-layer RAM at its measured DOS load base; stop inner far jump."""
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
    name = sys.argv[1].lower()
    assert name in ['fdisk', 'format']
    parent = ROOT / 'build/pcdos-diskutils-analysis' / name / 'capture'
    out = pathlib.Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    assert not any(out.iterdir()), 'Preserve existing evidence'
    prior = json.loads((parent / 'manifest.json').read_text())
    memory = (parent / 'ram.bin').read_bytes()
    assert sha(memory) == prior['ram_sha256']
    source = ROOT / prior['source']
    assert sha(source.read_bytes()) == prior['source_sha256']
    entry = prior['application_entry']
    load = entry['ds'] + 0x10
    base = entry['cs'] * 16
    assert memory[base + 0x103:base + 0x106] == bytes.fromhex('2eff2f')
    stub_size = struct.unpack_from('<H', memory, base + 6)[0]
    payload = bytearray(memory[load * 16:base + stub_size])
    patch = base - load * 16 + 0x103
    payload[patch:patch + 2] = b'\xeb\xfe'
    total = 32 + len(payload)
    header = struct.pack('<16H', 0x5a4d, total % 512, (total + 511) // 512,
                         0, 2, 0x1000, 0xffff, entry['ss'] - load,
                         entry['sp_after_retf'], 0, entry['ip'], entry['cs'] - load,
                         28, 0, 0, 0)
    executable = header + payload
    (out / 'replay.exe').write_bytes(executable)
    media = ROOT / 'images/pcdos2000/disk01.img'
    original = media.read_bytes()
    disk = Fat12(original)
    disk.replace('UNPACK.COM', executable)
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
                if int(re.search(r'EIP=([0-9a-fA-F]+)', registers)[1], 16) == 0x103:
                    request('stop')
                    registers = request('human-monitor-command', {'command-line': 'info registers'})
                    if int(re.search(r'EIP=([0-9a-fA-F]+)', registers)[1], 16) == 0x103:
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
    ram = (out / 'ram.bin').read_bytes()
    reg = lambda key: int(re.search(r'\b' + key + r'\s*=([0-9a-fA-F]+)', registers)[1], 16)
    cs, ds = reg('CS'), reg('DS')
    assert ds == entry['ds'], 'Relocations require the original measured load base'
    assert ram[cs * 16 + 0x103:cs * 16 + 0x105] == b'\xeb\xfe'
    ip, target = struct.unpack_from('<HH', ram, cs * 16)
    assert target != cs and target * 16 + ip < 0xa0000
    code = ram[target * 16:target * 16 + 65536]
    (out / 'entry-code-segment.bin').write_bytes(code)
    assert media.read_bytes() == original and image.read_bytes() == disk.data
    assert sha(source.read_bytes()) == prior['source_sha256']
    report = {'source_sha256': prior['source_sha256'], 'parent_manifest_sha256': sha((parent / 'manifest.json').read_bytes()),
              'parent_ram_sha256': sha(memory), 'replay_sha256': sha(executable),
              'patch_payload_offset': patch, 'old_bytes': '2eff', 'new_bytes': 'ebfe',
              'load_segment': load, 'stop_cs': cs, 'stop_ip': 0x103,
              'application_entry': {'cs': target, 'ip': ip, 'ds': ds,
                                    'ss': reg('SS'), 'sp': reg('ESP') & 0xffff},
              'ram_sha256': sha(ram), 'code_sha256': sha(code), 'qemu_command': command,
              'scope': 'Synthetic MZ replay of outer-decoded bytes at verified original load base. No new MZ relocations. Stops before inner indirect far jump; actual utility entry is not executed. DOS load AX may differ from outer replay. No hard disks. Not REA Evidence.'}
    (out / 'manifest.json').write_text(json.dumps(report, indent=2) + '\n')
    print(name, report['application_entry'], flush=True)


if __name__ == '__main__':
    main()
