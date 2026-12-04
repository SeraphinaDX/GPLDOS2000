# SPDX-License-Identifier: GPL-3.0-only
"""Build an isolated primary-shell experiment; never promotes kernel sources."""
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEST = ROOT / 'build/candidates/primary-shell'


def main():
    global DEST
    source = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv)>1 else ROOT
    if len(sys.argv)>2: DEST=pathlib.Path(sys.argv[2]).resolve()
    DEST.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source / 'src', DEST / 'src', dirs_exist_ok=True)
    kernel = (DEST / 'src/kernel.s').read_text()
    kernel = kernel.replace('shell:\n', '''primary_shell:
    push cs
    pop ds
    push cs
    pop es
    mov word ptr [primary_params+4],cs
    mov dx,offset primary_name
    mov bx,offset primary_params
    mov ax,0x4b00
    int 0x21
    jc primary_failed
    # Unexpected termination reloads the boot shell through the system caller.
    jmp primary_shell
primary_failed:
    mov dx,offset primary_error
    mov ah,9
    int 0x21
primary_halt:
    cli
    hlt
    jmp primary_halt
primary_name: .asciz "COMMAND.COM"
primary_tail: .byte 3
    .ascii " /P"
    .byte 13
primary_params: .word 0,primary_tail,0,0,0,0,0
primary_error: .asciz "Cannot load COMMAND.COM; boot halted.\\r\\n$"
shell:
''', 1)
    start = kernel.index('\nshell:\n')
    end = kernel.index('# Saved INT 21h frame', start)
    kernel = kernel[:start] + '\n' + kernel[end:]
    kernel = kernel.replace('.include "src/shellio.inc"\n', '')
    (DEST / 'src/kernel.s').write_text(kernel)
    proc = (DEST / 'src/process.inc').read_text().replace('cmp word ptr [process_depth], 4', 'cmp word ptr [process_depth], 5').replace('process_frames: .space 32', 'process_frames: .space 40')
    proc = proc.replace('.include "src/shellexec.inc"\n', '')
    if 'shell_exec_command:' in proc:
        start=proc.index('shell_exec_command:')
        end=proc.index('exec_program:',start)
        proc=proc[:start]+proc[end:]
    start = proc.index('shell_implicit_extension:')
    end = proc.index('initial_env:', start)
    proc = proc[:start] + proc[end:]
    (DEST / 'src/process.inc').write_text(proc)
    out = DEST / 'build'
    out.mkdir(exist_ok=True)
    subprocess.run(['as', '--32', '-o', str(out / 'kernel.o'), 'src/kernel.s'], cwd=DEST, check=True)
    subprocess.run(['ld', '-T', 'src/kernel.ld', '-o', str(out / 'kernel.bin'), str(out / 'kernel.o')], cwd=DEST, check=True)
    shutil.copy2(ROOT/'build/boot.bin',out/'boot.bin')
    for line in (ROOT / 'tools/image.lst').read_text().splitlines():
        for name in line.split()[1:]:
            if name != 'kernel.bin' and (ROOT / 'build' / name).is_file():
                shutil.copy2(ROOT / 'build' / name, out / name)
    subprocess.run([str(ROOT / 'build/mkimage'), '@' + str(ROOT / 'tools/image.lst')], cwd=out, check=True)
    def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
    manifest = {'source_root':str(source), 'status': 'experimental; not promoted', 'scope': 'EXEC COMMAND /P at startup, five frames reserve one boot-shell context plus four user contexts; embedded shell loop, lookup/redirection and process shell buffers removed', 'kernel_bytes': (out / 'kernel.bin').stat().st_size, 'sha256': {str(p.relative_to(ROOT)): sha(p) for p in [pathlib.Path(__file__).resolve(), DEST / 'src/kernel.s', DEST / 'src/process.inc', out / 'kernel.bin', out / 'command.com', out / 'gpldos.img']}}
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')


if __name__ == '__main__':
    main()
