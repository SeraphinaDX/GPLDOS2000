# SPDX-License-Identifier: GPL-3.0-only
"""Build isolated EXEC dynamic-environment candidate from original GPL-DOS source."""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);shutil.copytree(ROOT/'src',out/'src');(out/'tools').mkdir();shutil.copyfile(ROOT/'tools/mkimage.c',out/'tools/mkimage.c');shutil.copyfile(ROOT/'Makefile',out/'Makefile');shutil.copyfile(Path(__file__),out/'analysis-builder.py')
 path=out/'src/process.inc';original=path.read_text();s=original.replace('    # Allocate an environment before reserving the program\'s largest block.\n    mov bx, 36\n', '''    # Validate strings before allocating; bound matches measured native scan.
    push es
    mov es,word ptr [exec_env_source]
    xor di,di
    mov cx,0x8000
    xor al,al
exec_env_measure:
    repne scasb
    jne exec_env_invalid
    dec cx
    js exec_env_invalid
    scasb
    jne exec_env_measure
    mov word ptr [exec_env_bytes],di
    pop es
    # Strings + trailer word + drive prefix + canonical path + NUL, rounded.
    mov bx,di
    add bx,21
    mov si,offset path_canonical
exec_env_path_measure:
    cmp byte ptr [si],0
    je exec_env_allocate
    inc bx
    inc si
    jmp exec_env_path_measure
exec_env_invalid:
    pop es
    mov ax,10
    jmp error
exec_env_allocate:
    shr bx,4
''')
 start=s.index('    mov cx, 512\n',s.index('# Each environment'))
 end=s.index('    pop ds\n    mov ax, 1\n',start)
 s=s[:start]+'''    mov cx,word ptr ss:[exec_env_bytes]
    rep movsb
'''+s[end:]
 # The byte count is kernel data; DS points at the caller environment here.
 s=s.replace('mov cx,word ptr ss:[exec_env_bytes]','mov cx,word ptr cs:[exec_env_bytes]')
 s=s.replace('exec_env_source: .word 0','exec_env_source: .word 0\nexec_env_bytes: .word 0');assert s!=original;path.write_text(s)
 subprocess.run(['make','-C',str(out),'build/boot.bin','build/kernel.bin','build/mkimage'],check=True)
 build=out/'build';package=ROOT/'build/bootfloppy'
 subprocess.run([str(build/'mkimage'),str(build/'boot.bin'),str(build/'kernel.bin'),str(build/'gpldos.img'),'COMMAND.COM',str(package/'COMMAND.COM'),'CONFIG.SYS',str(package/'CONFIG.SYS')],check=True)
 report=dict(status='candidate built; runtime unverified',baseline_process_sha256=hashlib.sha256(original.encode()).hexdigest(),candidate_process_sha256=hashlib.sha256(s.encode()).hexdigest(),kernel_bytes=(build/'kernel.bin').stat().st_size,kernel_sha256=hashlib.sha256((build/'kernel.bin').read_bytes()).hexdigest(),native_evidence='build/pcdos-exec-initial-registers/unpacked-entry.asm:97FF..983B',limitations=['No source integration; candidate runtime tests pending','Source environment zero-segment behavior not newly changed or established','Whole native EXEC semantics and allocation failure behavior remain broader audit work'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
if __name__=='__main__':main()
