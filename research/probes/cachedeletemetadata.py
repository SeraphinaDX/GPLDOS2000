# SPDX-License-Identifier: GPL-3.0-only
"""Experimental shared directory/FAT replacement during delete, not promoted."""
import hashlib,json,pathlib,shutil,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
DEST=ROOT/'build/candidates/integrated-delete-metadata'
HELPERS='''
delete_stage_directory:
    mov ax,word ptr [unlink_lba]
    call data_buffer_prepare
    jc delete_stage_return
    push cs
    pop es
    mov bx,offset fs_sector
    call fs_read
    jc delete_stage_return
    mov di,word ptr [unlink_offset]
    mov byte ptr [fs_sector+di],0xe5
    call data_buffer_store
    jc delete_stage_return
    push es
    call buffer_pool_locate
    mov es,word ptr [buffer_pool_segment]
    mov byte ptr es:[bx+2],1
    pop es
    clc
delete_stage_return:
    ret
delete_free_cached:
    test si,si
    jz delete_stage_return
delete_free_next:
    call fq_prepare_entry
    jc delete_stage_return
    call fs_fat_get
    mov word ptr [ff_next_cluster],ax
    xor ax,ax
    mov byte ptr [delete_queue_mode],1
    call fs_fat_set
    jc delete_stage_return
    mov byte ptr [file_fat_dirty],1
    mov ax,word ptr [ff_next_cluster]
    call file_is_eof
    jnc delete_free_done
    mov si,ax
    jmp delete_free_next
delete_free_done:
    mov word ptr [file_alloc_hint],2
    clc
    ret
delete_queue_fat:
    pushad
    call buffer_pool_fat_position
    add ax,cx
    dec ax
delete_queue_next:
    call data_buffer_prepare
    jc delete_queue_failed
    call fq_store_sector
    dec ax
    loop delete_queue_next
    popad
    clc
    ret
delete_queue_failed:
    popad
    stc
    ret
delete_queue_mode: .byte 0
'''


def main():
    assert not DEST.exists(),'Preserve prior experiment'
    source=ROOT/'build/candidates/integrated-delete-critical';shutil.copytree(source,DEST,symlinks=True)
    p=DEST/'src/rename.inc';s=p.read_text();start=s.index('file_delete:');end=s.index('# AX=LBA, BX=entry offset.',start)
    s=s[:start]+'''file_delete:
    call file_mutation_source
    jc error
    mov si,word ptr [fs_cluster]
    call file_validate_chain
    jc error
    mov word ptr [unlink_cluster],si
    mov ax,word ptr [fs_entry_lba]
    mov word ptr [unlink_lba],ax
    mov ax,word ptr [fs_entry_offset]
    mov word ptr [unlink_offset],ax
    call delete_stage_directory
    jc delete_cached_error
    mov si,word ptr [unlink_cluster]
    call delete_free_cached
    jc delete_cached_error
    call delete_flush_fat
    mov ax,word ptr [unlink_lba]
    mov word ptr [data_buffer_lba],ax
    mov al,byte ptr [fs_drive]
    mov byte ptr [data_buffer_drive],al
    call data_buffer_flush_one
    jc delete_cached_error
    cmp byte ptr [delete_fat_failed],0
    je success
delete_cached_error:
    mov ax,2
    jmp error

'''+s[end:]
    start=s.index('delete_mark_deleted:');end=s.index('delete_flush_fat:',start)
    s=s[:start]+HELPERS+'\ndelete_write_return:\n    ret\n'+s[end:];p.write_text(s)
    p=DEST/'src/fatqueue.inc';s=p.read_text();s=s.replace('buffer_pool_fat_changed:\n','''buffer_pool_fat_changed:
    cmp byte ptr [delete_queue_mode],0
    je fq_change_normal
    mov byte ptr [delete_queue_mode],0
    cmp word ptr [buffer_pool_segment],0
    je fq_change_normal
    jmp delete_queue_fat
fq_change_normal:
''',1);p.write_text(s)
    p=DEST/'src/databuffer.inc';s=p.read_text();s=s.replace('    cmp al,2\n    pop ax\n','    cmp al,2\n    mov byte ptr [data_metadata_kind],al\n    pop ax\n',1)
    s=s.replace('    call block_write_critical\n','''    cmp byte ptr [data_metadata_kind],1
    jne data_call_data_critical
    call block_directory_write_critical
    jmp data_critical_returned
data_call_data_critical:
    call block_write_critical
data_critical_returned:
''',1);s+='\ndata_metadata_kind: .byte 0\n';p.write_text(s)
    subprocess.run(['as','--32','-o','build/kernel.o','src/kernel.s'],cwd=DEST,check=True)
    subprocess.run(['ld','-T','src/kernel.ld','-o','build/kernel.bin','build/kernel.o'],cwd=DEST,check=True)
    subprocess.run([str(ROOT/'build/mkimage'),'@'+str(ROOT/'tools/image.lst')],cwd=DEST/'build',check=True)
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    (DEST/'build/delete-metadata-manifest.json').write_text(json.dumps({'kernel_sha256':sha(DEST/'build/kernel.bin'),'kernel_bytes':(DEST/'build/kernel.bin').stat().st_size,'scope':'Directory dirty staging, pressure-driven metadata eviction and FAT12 last-sector-first queueing during delete; experimental, not promoted','sha256':{str(p.relative_to(ROOT)):sha(p) for p in [pathlib.Path(__file__).resolve(),DEST/'src/rename.inc',DEST/'src/fatqueue.inc',DEST/'src/databuffer.inc']}},indent=2)+'\n')


if __name__=='__main__':main()
