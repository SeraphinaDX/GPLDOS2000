# SPDX-License-Identifier: GPL-3.0-only
"""Verify the saved BIOS handoff hypothesis with a disposable boot capture."""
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
    parser.add_argument('--entry-physical', type=lambda value: int(value, 0),
                        help='Trace-derived kernel entry address; still verified against original bytes')
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(exist_ok=False)
    source = ROOT/'build/pcdos-kernel-analysis/capture-default/disposable.img'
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
hbreak *0x48a9
continue
python
import gdb,json,pathlib
regs={{name:int(gdb.parse_and_eval('$'+name)) for name in ['cs','eip','ds','es','ss','esp','eax','ebx','ecx','edx','esi','edi']}}
pathlib.Path({str(out/'bios-registers.json')!r}).write_text(json.dumps(regs,indent=2)+'\\n')
print('BIOS_HANDOFF',json.dumps(regs),flush=True)
gdb.execute('dump binary memory {out}/bios-ram.bin 0 0x100000')
ram=pathlib.Path({str(out/'bios-ram.bin')!r}).read_bytes()
original=pathlib.Path({str(ROOT/'IBMDOS.COM')!r}).read_bytes()
pattern=original[0x7889:0x7899]
candidates=[offset for offset in range(len(ram)) if ram.startswith(pattern,offset)]
assert 1<=len(candidates)<=2,candidates
pathlib.Path({str(out/'entry-candidates.json')!r}).write_text(json.dumps(candidates)+'\\n')
gdb.execute('delete breakpoints')
for address in sorted(set({[args.entry_physical] if args.entry_physical is not None else []!r} or candidates+[0xb649])):
    gdb.execute('hbreak *'+hex(address))
gdb.execute('continue')
regs={{name:int(gdb.parse_and_eval('$'+name)) for name in ['cs','eip','ds','es','ss','esp','eax','ebx','ecx','edx','esi','edi']}}
pathlib.Path({str(out/'registers.json')!r}).write_text(json.dumps(regs,indent=2)+'\\n')
print('KERNEL_ENTRY',json.dumps(regs),flush=True)
end
dump binary memory {out}/ram.bin 0 0x100000
disconnect
quit
''')
    command = ['qemu-system-i386', '-machine', 'pc', '-accel', 'tcg', '-m', '16M',
               '-display', 'none', '-serial', 'none', '-monitor', 'none', '-no-reboot',
               '-boot', 'a', '-drive', f'file={image},format=raw,if=floppy,index=0,readonly=off',
               '-S', '-chardev', f'pipe,id=gdb,path={fifo}', '-gdb', 'chardev:gdb',
               '-debugcon', f'file:{out}/debug.bin']
    report = dict(status='running', hypothesis='Observe BIOS handoff at 048A9h, then locate and trap original kernel initialization entry',
                  input_image_sha256=sha(source), kernel_sha256=sha(ROOT/'IBMDOS.COM'),
                  qemu_command=command, timeout_seconds=35)
    if args.entry_physical is not None:
        report['trace_derived_entry_physical'] = args.entry_physical
    try:
        with (out/'qemu-stderr.log').open('w') as err:
            process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=err)
            try:
                with (out/'gdb.log').open('w') as log:
                    result = subprocess.run(['gdb','-q','-nx','-batch','-x',str(script)],
                                            stdout=log, stderr=subprocess.STDOUT, timeout=35)
                report['gdb_returncode'] = result.returncode
                assert result.returncode == 0
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        regs = json.loads((out/'registers.json').read_text())
        ram = (out/'ram.bin').read_bytes()
        assert len(ram) == 1048576
        physical = regs['cs']*16+(regs['eip'] & 0xffff)
        original = (ROOT/'IBMDOS.COM').read_bytes()
        assert ram[physical:physical+8] == original[0x7889:0x7891]
        observed = ram[physical:physical+64]
        expected = original[0x7889:0x78c9]
        report.update(status='observed original kernel initialization handoff', registers=regs,
                      physical=physical, file_offset=0x7889, exact_prefix_bytes=8,
                      entry_prefix_differences=[dict(entry_offset=i,file_byte=a,runtime_byte=b)
                                                for i,(a,b) in enumerate(zip(expected,observed)) if a!=b],
                      ram_sha256=sha(out/'ram.bin'))
        (out/'entry-code-segment.bin').write_bytes(ram[regs['cs']*16:regs['cs']*16+65536])
        print(json.dumps(report, indent=2))
    except Exception as error:
        report.update(status='capture failed; hypothesis not established', failure=repr(error))
        raise
    finally:
        (out/'manifest.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
