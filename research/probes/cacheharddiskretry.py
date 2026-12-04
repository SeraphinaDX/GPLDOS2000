# SPDX-License-Identifier: GPL-3.0-only
"""Original two-attempt buffered hard-disk write policy; raw/read paths preserved."""
import hashlib,json,pathlib,shutil,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
DEST=ROOT/'build/candidates/integrated-harddisk-retry'


def main():
    assert not DEST.exists(),'Preserve prior experiment'
    source=ROOT/'build/candidates/integrated-delete-eviction';shutil.copytree(source,DEST,symlinks=True)
    p=DEST/'src/fs.inc';s=p.read_text();s=s.replace('fs_edd_io:\n    pushad\n','fs_edd_io:\n    pushad\n    mov word ptr [fs_edd_function],dx\n',1)
    s=s.replace('    mov word ptr [fs_dap+2], 1\n    mov si, offset fs_dap\n    mov ax, dx\n','''    mov bp,1
    cmp byte ptr [absolute_io_policy],0
    jne fs_edd_retry
    cmp dh,0x43
    jne fs_edd_retry
    inc bp
fs_edd_retry:
    mov word ptr [fs_dap+2],1
    mov si,offset fs_dap
    mov ax,word ptr [fs_edd_function]
''',1)
    needle='    jnc fs_edd_ok\n    mov byte ptr [fs_io_status], ah\n';assert needle in s
    s=s.replace(needle,'''    jnc fs_edd_ok
    dec bp
    jnz fs_edd_retry
    mov byte ptr [fs_io_status], ah
''',1)
    s+='\nfs_edd_function: .word 0\n';p.write_text(s)
    subprocess.run(['as','--32','-o','build/kernel.o','src/kernel.s'],cwd=DEST,check=True)
    subprocess.run(['ld','-T','src/kernel.ld','-o','build/kernel.bin','build/kernel.o'],cwd=DEST,check=True)
    subprocess.run([str(ROOT/'build/mkimage'),'@'+str(ROOT/'tools/image.lst')],cwd=DEST/'build',check=True)
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    (DEST/'build/harddisk-retry-manifest.json').write_text(json.dumps({'kernel_sha256':sha(DEST/'build/kernel.bin'),'kernel_bytes':(DEST/'build/kernel.bin').stat().st_size,'source_kernel_sha256':sha(source/'build/kernel.bin'),'scope':'Two buffered EDD write attempts; raw/read policy unchanged; no complete BIOS reset/register trace equivalence claim; not promoted','sha256':{str(f.relative_to(ROOT)):sha(f) for f in [pathlib.Path(__file__).resolve(),p]}},indent=2)+'\n')


if __name__=='__main__':main()
