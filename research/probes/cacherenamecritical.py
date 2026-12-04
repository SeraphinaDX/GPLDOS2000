# SPDX-License-Identifier: GPL-3.0-only
"""Original critical-error handling for rename metadata writes, isolated."""
import hashlib,json,pathlib,shutil,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
DEST=ROOT/'build/candidates/integrated-rename-critical'
HELPER='''
# Metadata Ignore is not offered. Retry repeats the unchanged staged write;
# Fail returns the measured rename error, leaving caller rollback in control.
rename_write_critical:
    call fs_write
    jnc rename_write_return
    push ax
    call block_directory_write_critical
    cmp al,1
    pop ax
    je rename_write_critical
    mov ax,3
    stc
rename_write_return:
    ret
'''


def main():
    assert not DEST.exists(),'Preserve prior experiment'
    source=ROOT/'build/candidates/integrated-cache-fat-retire';shutil.copytree(source,DEST,symlinks=True)
    p=DEST/'src/rename.inc';s=p.read_text();start=s.index('file_mark_deleted:');end=s.index('\nfile_rename:',start)
    unlink=s[start:end].replace('file_mark_deleted:','rename_mark_deleted:',1).replace('    call fs_write\n    jc file_fault_write\n    clc\n    ret','    call rename_write_critical\n    ret',1)
    prefix=s[:end];tail=s[end:]
    assert tail.count('    call fs_write\n    jc write_io_error')==2
    tail=tail.replace('    call fs_write\n    jc write_io_error','    call rename_write_critical\n    jc error').replace('    call file_mark_deleted','    call rename_mark_deleted')
    p.write_text(prefix+'\n'+unlink+HELPER+tail)
    subprocess.run(['as','--32','-o','build/kernel.o','src/kernel.s'],cwd=DEST,check=True)
    subprocess.run(['ld','-T','src/kernel.ld','-o','build/kernel.bin','build/kernel.o'],cwd=DEST,check=True)
    subprocess.run([str(ROOT/'build/mkimage'),'@'+str(ROOT/'tools/image.lst')],cwd=DEST/'build',check=True)
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    (DEST/'build/rename-critical-manifest.json').write_text(json.dumps({'kernel_sha256':sha(DEST/'build/kernel.bin'),'kernel_bytes':(DEST/'build/kernel.bin').stat().st_size,'source_kernel_sha256':sha(source/'build/kernel.bin'),'scope':'Rename staged writes support metadata Retry/Fail; delete/mkdir unchanged; not promoted','sha256':{str(f.relative_to(ROOT)):sha(f) for f in [pathlib.Path(__file__).resolve(),p,DEST/'build/gpldos.img']}},indent=2)+'\n')


if __name__=='__main__':main()
