# SPDX-License-Identifier: GPL-3.0-only
"""Retain failed FAT eviction while continuing delete's remaining chain edits."""
import hashlib,json,pathlib,shutil,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
DEST=ROOT/'build/candidates/integrated-delete-eviction'


def main():
    assert not DEST.exists(),'Preserve prior experiment'
    source=ROOT/'build/candidates/integrated-delete-metadata';shutil.copytree(source,DEST,symlinks=True)
    p=DEST/'src/rename.inc';s=p.read_text();s=s.replace('file_delete:\n','file_delete:\n    mov byte ptr [delete_fat_failed],0\n',1)
    s=s.replace('    mov byte ptr [delete_fat_failed],0\n    cmp byte ptr [file_fat_dirty],0','    cmp byte ptr [file_fat_dirty],0',1)
    old='''    call fq_prepare_entry
    jc delete_stage_return
    call fs_fat_get
''';assert old in s
    s=s.replace(old,'''    call fq_prepare_entry
    jnc delete_prepare_done
    cmp byte ptr [data_metadata_kind],2
    jne delete_eviction_error
    mov byte ptr [delete_fat_failed],1
delete_prepare_done:
    call fs_fat_get
''',1)
    s=s.replace('''delete_queue_next:
    call data_buffer_prepare
    jc delete_queue_failed
''','''delete_queue_next:
    push ax
    call data_buffer_prepare
    pop ax
    jnc delete_queue_ready
    cmp byte ptr [data_metadata_kind],2
    jne delete_queue_failed
    mov byte ptr [delete_fat_failed],1
delete_queue_ready:
''',1)
    s+='\ndelete_eviction_error:\n    stc\n    ret\n';p.write_text(s)
    subprocess.run(['as','--32','-o','build/kernel.o','src/kernel.s'],cwd=DEST,check=True)
    subprocess.run(['ld','-T','src/kernel.ld','-o','build/kernel.bin','build/kernel.o'],cwd=DEST,check=True)
    subprocess.run([str(ROOT/'build/mkimage'),'@'+str(ROOT/'tools/image.lst')],cwd=DEST/'build',check=True)
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    (DEST/'build/delete-eviction-manifest.json').write_text(json.dumps({'kernel_sha256':sha(DEST/'build/kernel.bin'),'kernel_bytes':(DEST/'build/kernel.bin').stat().st_size,'source_kernel_sha256':sha(source/'build/kernel.bin'),'scope':'Continue after failed FAT eviction, preserve failure across final flush; directory eviction failure remains fatal; hard-disk retry count unchanged; not promoted','sha256':{str(p.relative_to(ROOT)):sha(p) for p in [pathlib.Path(__file__).resolve(),p]}},indent=2)+'\n')


if __name__=='__main__':main()
