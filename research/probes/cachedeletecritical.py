# SPDX-License-Identifier: GPL-3.0-only
"""Original FAT-first delete with independent metadata critical handling."""
import hashlib,json,pathlib,shutil,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
DEST=ROOT/'build/candidates/integrated-delete-critical'
HELPERS='''
delete_write_critical:
    call fs_write
    jnc delete_write_return
    push ax
    call block_directory_write_critical
    cmp al,1
    pop ax
    je delete_write_critical
    mov ax,2
    stc
delete_write_return:
    ret
delete_flush_fat:
    pusha
    push es
    mov byte ptr [delete_fat_failed],0
    cmp byte ptr [file_fat_dirty],0
    je delete_fat_complete
    cmp word ptr [buffer_pool_segment],0
    je delete_fat_fallback
    movzx bx,byte ptr [fs_drive]
    cmp byte ptr [fq_fallback+bx],0
    jne delete_fat_fallback
delete_fat_scan:
    mov es,word ptr [buffer_pool_segment]
    xor bx,bx
    mov cx,word ptr [config_buffers_setting]
    mov dl,byte ptr [fs_drive]
delete_fat_next:
    cmp dl,byte ptr es:[bx]
    jne delete_fat_advance
    cmp byte ptr es:[bx+2],2
    jne delete_fat_advance
    test byte ptr es:[bx+1],2
    jnz delete_fat_found
delete_fat_advance:
    add bx,528
    loop delete_fat_next
    jmp delete_fat_complete
delete_fat_found:
    mov ax,word ptr es:[bx+4]
    mov word ptr [data_buffer_lba],ax
    mov byte ptr [data_buffer_drive],dl
    call fq_flush_active
    jnc delete_fat_scan
    mov byte ptr [delete_fat_failed],1
    jmp delete_fat_scan
delete_fat_fallback:
    call write_flush_fat_close
    jnc delete_fat_complete
    mov byte ptr [delete_fat_failed],1
delete_fat_complete:
    call disk_invalidate_free
    pop es
    popa
    cmp byte ptr [delete_fat_failed],0
    je delete_write_return
    stc
    ret
delete_fat_failed: .byte 0
'''


def main():
    assert not DEST.exists(),'Preserve prior experiment'
    source=ROOT/'build/candidates/integrated-mkdir-continue';shutil.copytree(source,DEST,symlinks=True)
    p=DEST/'src/rename.inc';s=p.read_text();start=s.index('file_delete:');end=s.index('# AX=LBA, BX=entry offset.',start)
    replacement='''file_delete:
    call file_mutation_source
    jc error
    mov si,word ptr [fs_cluster]
    call file_validate_chain
    jc error
    mov ax,word ptr [fs_entry_lba]
    mov word ptr [unlink_lba],ax
    mov ax,word ptr [fs_entry_offset]
    mov word ptr [unlink_offset],ax
    call file_free_chain
    jc error
    call delete_flush_fat
    mov ax,word ptr [unlink_lba]
    mov bx,word ptr [unlink_offset]
    call delete_mark_deleted
    jc error
    cmp byte ptr [delete_fat_failed],0
    je success
    mov ax,2
    jmp error

''';s=s[:start]+replacement+s[end:]
    start=s.index('file_mark_deleted:');end=s.index('\nrename_mark_deleted:',start)
    unlink=s[start:end].replace('file_mark_deleted:','delete_mark_deleted:',1).replace('    call fs_write\n    jc file_fault_write\n    clc\n    ret','    call delete_write_critical\n    ret',1)
    s=s[:end]+'\n'+unlink+HELPERS+s[end:];p.write_text(s)
    subprocess.run(['as','--32','-o','build/kernel.o','src/kernel.s'],cwd=DEST,check=True)
    subprocess.run(['ld','-T','src/kernel.ld','-o','build/kernel.bin','build/kernel.o'],cwd=DEST,check=True)
    subprocess.run([str(ROOT/'build/mkimage'),'@'+str(ROOT/'tools/image.lst')],cwd=DEST/'build',check=True)
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    (DEST/'build/delete-critical-manifest.json').write_text(json.dumps({'kernel_sha256':sha(DEST/'build/kernel.bin'),'kernel_bytes':(DEST/'build/kernel.bin').stat().st_size,'source_kernel_sha256':sha(source/'build/kernel.bin'),'scope':'FAT-first delete attempts both copies before directory publication; retains failure; Retry/Fail critical handling; not promoted','sha256':{str(f.relative_to(ROOT)):sha(f) for f in [pathlib.Path(__file__).resolve(),p,DEST/'build/gpldos.img']}},indent=2)+'\n')


if __name__=='__main__':main()
