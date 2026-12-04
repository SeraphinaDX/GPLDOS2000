# SPDX-License-Identifier: GPL-3.0-only
"""Swap disposable B: disks during a running program, without DOS reset/reboot."""
import hashlib
import json
import pathlib
import subprocess
import tempfile
import time
import datetime
from boot import ROOT, KEYS
from reference import Fat12
from voldata import Volume
from floppywrites import seed_directory
import sys
sys.path.insert(0, str(ROOT / 'tools'))
from mkvol import blank


def buffered_program():
    source = (ROOT / 'tests/programs/media.s').read_text()
    # Media lifecycle is the subject here. Seed DOS clock explicitly: this
    # environment's BIOS tick clock can disagree with its RTC/host UTC.
    source = source.replace('_start:\n', '''_start:
    mov cx,2026
    mov dx,0x0b0f
    mov ah,0x2b
    int 0x21
    test al,al
    jnz fail
    mov cx,0x0c22
    mov dx,0x3800
    mov ah,0x2d
    int 0x21
    test al,al
    jnz fail
''', 1)
    before = '''    mov dx, offset written
    mov cx, 1
    mov ah, 0x40
    int 0x21
    jnc fail
    cmp ax, 19
    jne fail
    mov ah, 0x3e
    int 0x21
    jc fail
'''
    after = '''    push bx
    mov dx,offset buffered_fail
    mov ax,0x2524
    int 0x21
    pop bx
    mov dx,offset written
    mov cx,1
    mov ah,0x40
    int 0x21
    jc fail
    cmp ax,1
    jne fail
    mov ah,0x3e
    int 0x21
    jnc fail
    cmp ax,6
    jne fail
    mov ah,0x3e
    int 0x21
    jnc fail
    cmp ax,6
    jne fail
    cmp word ptr [buffered_calls],2
    jne fail
'''
    assert source.count(before) == 1
    source = source.replace(before, after) + '''
buffered_fail:
    inc word ptr cs:[buffered_calls]
    mov al,3
    iret
buffered_calls: .word 0
'''
    with tempfile.TemporaryDirectory(prefix='gpldos-media-buffered-probe-') as temporary:
        directory = pathlib.Path(temporary)
        (directory / 'media.s').write_text(source)
        subprocess.run(['as', '--32', '-o', str(directory / 'media.o'), str(directory / 'media.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(directory / 'media.com'), str(directory / 'media.o')], check=True)
        return (directory / 'media.com').read_bytes()


def main(buffered=False):
    source = (ROOT / 'build/gpldos.img').read_bytes()
    boot = Fat12(source)
    program = buffered_program() if buffered else (ROOT / 'build/media.com').read_bytes()
    boot.replace('MEDIA.COM', program)
    old = Volume(blank((ROOT / 'build/boot.bin').read_bytes()))
    old.add_file('TEST.DAT', b'O' * 1024, first_cluster=2)
    seed_directory(old)
    new = Volume(blank((ROOT / 'build/boot.bin').read_bytes()))
    new.add_file('TEST.DAT', b'N' * 1024, first_cluster=8)
    damaged = bytearray(new.data)
    damaged[13] = 2
    with tempfile.TemporaryDirectory(prefix='gpldos-media-') as directory:
        directory = pathlib.Path(directory)
        a, b, replacement, invalid, log = [directory / n for n in
                                           ('a.img', 'b.img', 'new.img', 'bad.img', 'console.log')]
        for path, data in ((a, boot.data), (b, old.data), (replacement, new.data), (invalid, damaged)):
            path.write_bytes(data)
        started = datetime.datetime.now(datetime.timezone.utc)
        process = subprocess.Popen([
            'qemu-system-i386', '-machine', 'pc', '-accel', 'tcg', '-m', '16M',
            '-display', 'none', '-serial', 'none', '-monitor', 'none', '-no-reboot',
            '-rtc', 'base=utc',
            '-boot', 'a', '-qmp', 'stdio', '-debugcon', f'file:{log}',
            '-drive', f'file={a},format=raw,if=floppy,index=0,readonly=on',
            '-drive', f'file={b},format=raw,if=floppy,index=1,id=swapmedia,readonly=on',
        ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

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

        def wait(marker):
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                console = log.read_bytes() if log.exists() else b''
                assert b'MEDIA FAIL' not in console, console
                if marker in console:
                    return console
                assert process.poll() is None, process.stderr.read()
                time.sleep(0.03)
            raise AssertionError((marker, console))

        try:
            json.loads(process.stdout.readline())
            request('qmp_capabilities')
            wait(b'A> ')
            for key in (*'media', 'ret'):
                request('human-monitor-command', {'command-line': f'sendkey {KEYS.get(key, key)} 1'})
                time.sleep(0.04)
            for marker, medium, readonly in ((b'MEDIA SWAP', replacement, 'read-write'),
                                              (b'MEDIA INVALID', invalid, 'read-write'),
                                              (b'MEDIA RECOVER', replacement, 'read-only')):
                wait(marker)
                request('blockdev-change-medium', {'device': 'swapmedia', 'filename': str(medium),
                        'format': 'raw', 'read-only-mode': readonly, 'force': True})
                request('human-monitor-command', {'command-line': 'sendkey spc 1'})
            console = wait(b'MEDIA PASS\r\nA> ')
        finally:
            process.terminate()
            _, errors = process.communicate(timeout=5)
            assert process.returncode in (0, -15), errors
        stopped = datetime.datetime.now(datetime.timezone.utc)
        assert a.read_bytes() == boot.data
        assert b.read_bytes() == old.data
        assert invalid.read_bytes() == damaged
        result = Volume(replacement.read_bytes())
        assert result.read_file('TEST.DAT') == b'W' + b'N' * 1023
        expected = bytearray(new.data)
        expected[new.cluster_offset(8)] = ord('W')
        # DOS also updates the directory archive bit; it was already set at creation.
        # Closing the modified file now publishes its last-write timestamp.
        entry = result.lookup('TEST.DAT')
        packed_time, packed_date = entry['time'], entry['date']
        stamp = datetime.datetime(1980+(packed_date>>9), (packed_date>>5)&15,
                                  packed_date&31, packed_time>>11,
                                  (packed_time>>5)&63, (packed_time&31)*2,
                                  tzinfo=datetime.timezone.utc)
        clock_start = datetime.datetime(2026, 11, 15, 12, 34, 56, tzinfo=datetime.timezone.utc) if buffered else started
        clock_stop = clock_start + (stopped - started) if buffered else stopped
        assert clock_start-datetime.timedelta(seconds=2) <= stamp <= clock_stop+datetime.timedelta(seconds=2), (stamp.isoformat(), clock_start.isoformat(), clock_stop.isoformat(), packed_time, packed_date)
        offset = entry['offset']+22
        expected[offset:offset+4] = result.data[offset:offset+4]
        assert result.data == expected
        assert (ROOT / 'build/gpldos.img').read_bytes() == source
        record = {'boot_sha256': hashlib.sha256(source).hexdigest(),
                  'program_sha256': hashlib.sha256(program).hexdigest(),
                  'console': console.decode('ascii'),
                  'write_timestamp_utc': stamp.isoformat(),
                  'started_utc': started.isoformat(), 'stopped_utc': stopped.isoformat(),
                  'environment': 'QEMU PC/AT TCG 16 MiB; disposable B: media; no reset or reboot'}
        record['protected_write_policy'] = ('AH40 buffers one byte; AH3E fails6 after two INT24 Fail callbacks; second close6 with no new callback' if buffered else 'Legacy synchronous AH40 failure19; successful close')
        record['clock_policy'] = 'DOS date/time seeded2026-11-15T12:34:56; timestamp bounded by elapsed runtime and FAT rounding' if buffered else 'Host UTC expectation'
        (ROOT / ('build/media-buffered-results.json' if buffered else 'build/media-results.json')).write_text(json.dumps(record, indent=2) + '\n')
        print('Media swap, stale handle/search, CWD, writable/invalid/protected recovery PASS')


if __name__ == '__main__':
    main()
