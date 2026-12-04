# SPDX-License-Identifier: GPL-3.0-only
"""Continue mkdir publication after later write failure, retaining final error."""
import hashlib,json,pathlib,shutil,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
DEST=ROOT/'build/candidates/integrated-mkdir-continue'


def main():
    assert not DEST.exists(),'Preserve prior experiment'
    source=ROOT/'build/candidates/integrated-mkdir-publish';shutil.copytree(source,DEST,symlinks=True)
    p=DEST/'src/write.inc';s=p.read_text();s=s.replace('write_cluster_found:\n','write_cluster_found:\n    mov byte ptr [mkdir_later_failed],0\n',1)
    s=s.replace('    call mkdir_flush_allocation\n    jc error','    call mkdir_flush_allocation\n    jnc mkdir_allocation_done\n    mov byte ptr [mkdir_later_failed],1\nmkdir_allocation_done:',1)
    s=s.replace('    mov word ptr [fs_sector+32+26], ax\n','''    mov word ptr [fs_sector+32+26], ax
    mov ax,word ptr [file_clock_time]
    mov word ptr [fs_sector+22],ax
    mov word ptr [fs_sector+54],ax
    mov ax,word ptr [file_clock_date]
    mov word ptr [fs_sector+24],ax
    mov word ptr [fs_sector+56],ax
''',1)
    start=s.index('    mov word ptr [write_cluster_lba], ax');end=s.index('write_cluster_initialized:',start);block=s[start:end]
    block=block.replace('    call mkdir_write_critical\n    jc error','    call mkdir_write_critical\n    jnc mkdir_data_done\n    mov byte ptr [mkdir_later_failed],1\nmkdir_data_done:',1)
    block=block.replace('    call mkdir_write_critical\n    jc error','    call mkdir_write_critical\n    jnc mkdir_zero_done\n    mov byte ptr [mkdir_later_failed],1\nmkdir_zero_done:',1);s=s[:start]+block+s[end:]
    old='    call disk_invalidate_free\n    jmp success\n\nmkdir_seed_parent:';assert old in s
    s=s.replace(old,'''    call disk_invalidate_free
    cmp byte ptr [mkdir_later_failed],0
    je success
    mov ax,5
    jmp error

mkdir_seed_parent:''',1)
    s+='\nmkdir_later_failed: .byte 0\n';p.write_text(s)
    subprocess.run(['as','--32','-o','build/kernel.o','src/kernel.s'],cwd=DEST,check=True)
    subprocess.run(['ld','-T','src/kernel.ld','-o','build/kernel.bin','build/kernel.o'],cwd=DEST,check=True)
    subprocess.run([str(ROOT/'build/mkimage'),'@'+str(ROOT/'tools/image.lst')],cwd=DEST/'build',check=True)
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    (DEST/'build/mkdir-continue-manifest.json').write_text(json.dumps({'kernel_sha256':sha(DEST/'build/kernel.bin'),'kernel_bytes':(DEST/'build/kernel.bin').stat().st_size,'source_kernel_sha256':sha(source/'build/kernel.bin'),'scope':'Retain later FAT/data mkdir failure while completing remaining stages; dot timestamps from captured parent time; not promoted','sha256':{str(f.relative_to(ROOT)):sha(f) for f in [pathlib.Path(__file__).resolve(),p,DEST/'build/gpldos.img']}},indent=2)+'\n')


if __name__=='__main__':main()
