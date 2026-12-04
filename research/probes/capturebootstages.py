# SPDX-License-Identifier: GPL-3.0-only
"""Capture ordered trace-derived boot checkpoints without modifying guest code."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--checkpoints', type=Path, required=True)
    parser.add_argument('--ram-bytes', type=lambda value: int(value, 0), default=1048576)
    parser.add_argument('--image', type=Path,
                        default=ROOT/'build/pcdos-kernel-analysis/capture-default/disposable.img')
    args = parser.parse_args()
    assert 1048576 <= args.ram_bytes <= 0x110000
    out = args.output.resolve()
    out.mkdir(exist_ok=False)
    checkpoints = json.loads(args.checkpoints.read_text())
    assert checkpoints and len({p['name'] for p in checkpoints}) == len(checkpoints)
    for checkpoint in checkpoints:
        assert checkpoint['name'].replace('-', '').isalnum()
        assert 0 <= checkpoint['physical'] < args.ram_bytes
        bytes.fromhex(checkpoint['prefix_hex'])
        (out/checkpoint['name']).mkdir()
    (out/'checkpoints.json').write_text(json.dumps(checkpoints, indent=2)+'\n')
    shutil.copyfile(Path(__file__), out/'capture-builder.py')
    source = args.image.resolve()
    image = out/'disposable.img'
    shutil.copyfile(source, image)
    fifo = out/'gdb'
    for suffix in ('.in', '.out'):
        os.mkfifo(str(fifo)+suffix)
    script = out/'capture.gdb'
    script.write_text(f'''set pagination off
set confirm off
set architecture i386
target remote | python3 {ROOT}/tools/gdbpipe.py {fifo}
python
import gdb,json,pathlib
root=pathlib.Path({str(out)!r})
for checkpoint in json.loads((root/'checkpoints.json').read_text()):
    gdb.execute('delete breakpoints')
    current=int(gdb.parse_and_eval('$cs'))*16+(int(gdb.parse_and_eval('$eip'))&0xffff)
    if current==checkpoint['physical']:
        # A newly recreated hardware breakpoint at the stopped instruction
        # retraps immediately. Execute that instruction before waiting for
        # the next occurrence of the same checkpoint.
        gdb.execute('stepi')
    gdb.execute('hbreak *'+hex(checkpoint['physical']))
    conditions=[]
    if 'cs' in checkpoint: conditions.append('$cs == '+str(int(checkpoint['cs'])))
    if 'ip' in checkpoint: conditions.append('($eip & 0xffff) == '+str(int(checkpoint['ip'])))
    if conditions: gdb.breakpoints()[-1].condition=' && '.join(conditions)
    gdb.execute('continue')
    regs={{name:int(gdb.parse_and_eval('$'+name)) for name in ['cs','eip','ds','es','ss','esp','eax','ebx','ecx','edx','esi','edi','ebp','eflags']}}
    physical=regs['cs']*16+(regs['eip']&0xffff)
    assert physical==checkpoint['physical'],(checkpoint,regs)
    # Some QEMU real-mode SIGTRAPs are not associated with GDB's logical
    # breakpoint, so a GDB condition alone cannot establish segment context.
    if 'cs' in checkpoint: assert regs['cs']==checkpoint['cs'],(checkpoint,regs)
    if 'ip' in checkpoint: assert (regs['eip']&0xffff)==checkpoint['ip'],(checkpoint,regs)
    prefix=bytes(gdb.selected_inferior().read_memory(physical,len(bytes.fromhex(checkpoint['prefix_hex'])))) if checkpoint['prefix_hex'] else b''
    assert prefix.hex()==checkpoint['prefix_hex'],(checkpoint,prefix.hex())
    directory=root/checkpoint['name']
    (directory/'registers.json').write_text(json.dumps(regs,indent=2)+'\\n')
    gdb.execute('dump binary memory '+str(directory/'ram.bin')+' 0 {args.ram_bytes:#x}')
    print('CAPTURED',checkpoint['name'],json.dumps(regs),flush=True)
end
disconnect
quit
''')
    command = ['qemu-system-i386','-machine','pc','-accel','tcg','-m','16M',
               '-display','none','-serial','none','-monitor','none','-no-reboot',
               '-boot','a','-drive',f'file={image},format=raw,if=floppy,index=0,readonly=off',
               '-S','-chardev',f'pipe,id=gdb,path={fifo}','-gdb','chardev:gdb',
               '-debugcon',f'file:{out}/debug.bin']
    versions = {tool: subprocess.check_output([tool, '--version'], text=True).splitlines()[0]
                for tool in ('qemu-system-i386', 'gdb')}
    report = dict(status='running', ram_bytes=args.ram_bytes, tool_versions=versions, input_image_sha256=sha(source),
                  kernel_sha256=sha(ROOT/'IBMDOS.COM'), command_sha256=sha(ROOT/'COMMAND.COM'),
                  checkpoints_sha256=sha(out/'checkpoints.json'), qemu_command=command,
                  checkpoints=[], limitations=[
                      'Ordered hardware-breakpoint observations in one disposable boot profile.',
                      'Addresses originate in the retained executed-block trace; not universal boot constants.',
                      'Snapshots prove memory/register state at checkpoints, not all intervening instruction behavior.'])
    try:
        with (out/'qemu-stderr.log').open('w') as error:
            process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=error)
            try:
                with (out/'gdb.log').open('w') as log:
                    result = subprocess.run(['gdb','-q','-nx','-batch','-x',str(script)],
                                            stdout=log,stderr=subprocess.STDOUT,timeout=45)
                report['gdb_returncode'] = result.returncode
                assert result.returncode == 0
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        for checkpoint in checkpoints:
            directory = out/checkpoint['name']
            assert (directory/'ram.bin').stat().st_size == args.ram_bytes
            report['checkpoints'].append(dict(**checkpoint,
                registers=json.loads((directory/'registers.json').read_text()),
                ram_sha256=sha(directory/'ram.bin')))
        assert sha(source) == report['input_image_sha256']
        report['status'] = 'all declared boot checkpoints captured'
        print(report['status'], len(checkpoints))
    except Exception as error:
        report.update(status='capture incomplete', failure=repr(error))
        raise
    finally:
        (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__ == '__main__':
    main()
