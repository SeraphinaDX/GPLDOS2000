# SPDX-License-Identifier: GPL-3.0-only
"""Observe supplied COMMAND.COM /C and ECHO on disposable PC DOS media."""
import hashlib
import json
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from boot import boot
from reference import Fat12
from voldata import Volume
from shelllookup import program


def main():
    source = ROOT / 'images/pcdos2000/disk01.img'
    original = source.read_bytes()
    commands = [
        'COMMAND.COM /C ECHO Alpha Beta>ARG.TXT',
        'COMMAND.COM /c echo Dollar$Text>DOLLAR.TXT',
        'COMMAND.COM /C ECHO ON>ON.TXT',
        'COMMAND.COM /C ECHO OFF>OFF.TXT',
        'COMMAND.COM /C ECHO ONLY>ONLY.TXT',
        'COMMAND.COM /C ECHO>QUERY.TXT',
        'COMMAND.COM /C EXIT',
        'DONE.COM',
    ]
    disk = Fat12(original)
    # Bind the exact researched shell rather than assuming the media copy matches.
    shell = (ROOT / 'COMMAND.COM').read_bytes()
    disk.replace('COMMAND.COM', shell)
    clone = pathlib.Path(sys.argv[1]).resolve().read_bytes() if len(sys.argv) > 1 else None
    if clone:
        disk.replace('GPLCMD.COM', clone)
        commands = [command.replace('COMMAND.COM', 'GPLCMD.COM') for command in commands]
    disk.replace('DONE.COM', program('COMMAND OPTIONS DONE'))
    disk.replace('CONFIG.SYS', b'FILES=40\r\n')
    disk.replace('AUTOEXEC.BAT', ('@ECHO OFF\r\n' + '\r\n'.join(commands) + '\r\n').encode())
    with tempfile.TemporaryDirectory(prefix='gpldos-command-options-') as temp:
        image = pathlib.Path(temp) / 'reference.img'
        image.write_bytes(disk.data)
        console = boot(image, b'COMMAND OPTIONS DONE', floppy_writable=True, startup_timeout=30)
        volume = Volume(image.read_bytes())
        outputs = {name: volume.read_file(name) for name in
                   ['ARG.TXT', 'DOLLAR.TXT', 'ON.TXT', 'OFF.TXT', 'ONLY.TXT', 'QUERY.TXT']}
        record = {'source_sha256': hashlib.sha256(original).hexdigest(),
                  'command_sha256': hashlib.sha256(clone or shell).hexdigest(),
                  'commands': commands, 'outputs_hex': {k: v.hex() for k, v in outputs.items()},
                  'console': console.decode('ascii', errors='replace'),
                  'environment': 'QEMU PC/AT TCG 16MiB; disposable writable PC DOS disk1 copy',
                  'scope': 'Exact /C argument/ECHO examples and EXIT returning to parent batch. No /P or errorlevel assertions.'}
        (ROOT / ('build/command-options-clone.json' if clone else 'build/command-options-reference.json')).write_text(json.dumps(record, indent=2) + '\n')
        print(outputs)
        assert outputs['ARG.TXT'] == b'Alpha Beta\r\n'
        assert outputs['DOLLAR.TXT'] == b'Dollar$Text\r\n'
        assert outputs['ON.TXT'] == outputs['OFF.TXT'] == b''
        assert outputs['ONLY.TXT'] == b'ONLY\r\n'
        assert outputs['QUERY.TXT'] == b'ECHO is on\r\n'
    assert source.read_bytes() == original
    assert (ROOT / 'COMMAND.COM').read_bytes() == shell


if __name__ == '__main__':
    main()
