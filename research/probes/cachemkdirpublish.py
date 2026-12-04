# SPDX-License-Identifier: GPL-3.0-only
"""Original root-first mkdir publication experiment, guided by recorded payloads."""
import hashlib,json,pathlib,shutil,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
DEST=ROOT/'build/candidates/integrated-mkdir-publish'
HELPERS='''
mkdir_seed_parent:
    push cs
    pop es
    mov ax,word ptr [write_parent_lba]
    mov bx,offset fs_sector
    call fs_read
    jc mkdir_failed
    mov di,word ptr [write_parent_offset]
    add di,offset fs_sector
    push di
    xor ax,ax
    mov cx,16
    rep stosw
    pop di
    mov si,offset fs_name
    mov cx,11
    rep movsb
    mov byte ptr es:[di],0x10
    push di
    call file_clock_stamp
    pop di
    mov word ptr es:[di+11],cx
    mov word ptr es:[di+13],dx
    mov ax,word ptr [write_parent_lba]
    mov bx,offset fs_sector
mkdir_write_critical:
    call fs_write
    jnc mkdir_write_return
    push ax
    call block_directory_write_critical
    cmp al,1
    pop ax
    je mkdir_write_critical
mkdir_failed:
    mov ax,5
    stc
mkdir_write_return:
    ret
mkdir_flush_allocation:
    cmp word ptr [buffer_pool_segment],0
    je mkdir_flush_fallback
    movzx bx,byte ptr [fs_drive]
    cmp byte ptr [fq_fallback+bx],0
    jne mkdir_flush_fallback
    mov si,word ptr [write_cluster]
    call buffer_pool_fat_position
mkdir_flush_next:
    mov word ptr [data_buffer_lba],ax
    mov dl,byte ptr [fs_drive]
    mov byte ptr [data_buffer_drive],dl
    push ax
    call buffer_pool_locate
    cmp bx,0xffff
    pop ax
    je mkdir_flush_fallback
    call fq_flush_active
    jc mkdir_write_return
    inc ax
    loop mkdir_flush_next
    clc
    ret
mkdir_flush_fallback:
    call write_flush_fat_critical
    ret
'''


def main():
    assert not DEST.exists(),'Preserve prior experiment'
    source=ROOT/'build/candidates/integrated-rename-critical';shutil.copytree(source,DEST,symlinks=True)
    p=DEST/'src/write.inc';s=p.read_text();allocation=s[s.index('    mov si, word ptr [write_cluster]\n',s.index('write_cluster_initialized:')):s.index('    # Only publish the parent entry')]
    s=s.replace(allocation,'',1)
    allocation=allocation.replace('call write_flush_fat','call mkdir_flush_allocation').replace('jc write_invalidate_error','jc error')
    s=s.replace('    # Initialize the new cluster before allocating/publishing it.','    call mkdir_seed_parent\n    jc error\n'+allocation+'    # Parent entry and FAT exist before directory initialization.',1)
    start=s.index('    # Only publish the parent entry');end=s.index('write_invalidate_read_error:',start)
    tail=s[start:end]
    zero='''    push di
    xor ax, ax
    mov cx, 16
    rep stosw
    pop di
    mov si, offset fs_name
    mov cx, 11
    rep movsb
    mov byte ptr es:[di], 0x10
''';assert zero in tail
    tail=tail.replace(zero,'    add di,11\n',1).replace('call fs_write','call mkdir_write_critical').replace('jc write_invalidate_error','jc error')
    s=s[:start]+tail+s[end:]
    end=s.index('write_invalidate_read_error:');prefix=s[:end].replace('call fs_write','call mkdir_write_critical').replace('jc write_io_error','jc error')
    s=prefix+HELPERS+s[end:];p.write_text(s)
    subprocess.run(['as','--32','-o','build/kernel.o','src/kernel.s'],cwd=DEST,check=True)
    subprocess.run(['ld','-T','src/kernel.ld','-o','build/kernel.bin','build/kernel.o'],cwd=DEST,check=True)
    subprocess.run([str(ROOT/'build/mkimage'),'@'+str(ROOT/'tools/image.lst')],cwd=DEST/'build',check=True)
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    (DEST/'build/mkdir-publish-manifest.json').write_text(json.dumps({'kernel_sha256':sha(DEST/'build/kernel.bin'),'kernel_bytes':(DEST/'build/kernel.bin').stat().st_size,'source_kernel_sha256':sha(source/'build/kernel.bin'),'scope':'Timestamped cluster0 parent, queued FAT publication, directory data, final parent cluster; later-stage failure cleanup still unverified; not promoted','sha256':{str(f.relative_to(ROOT)):sha(f) for f in [pathlib.Path(__file__).resolve(),p,DEST/'build/gpldos.img']}},indent=2)+'\n')


if __name__=='__main__':main()
