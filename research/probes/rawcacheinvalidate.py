# SPDX-License-Identifier: GPL-3.0-only
"""Build isolated selective raw-write cache invalidation experiment."""
import hashlib
import json
import pathlib
import shutil
import subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
DEST=ROOT/'build/candidates/primary-absolute-cache-invalidate'
ROUTINE='''
# Invalidate only the current raw interval on its selected logical volume.
# Deliberately discard overlapping dirty data rather than writing stale bytes.
absolute_invalidate:
    pushf
    pusha
    push es
    mov ax,word ptr [absolute_lba]
    mov cx,word ptr [absolute_transfer_count]
absolute_invalidate_next:
    call buffer_pool_locate
    cmp bx,0xffff
    je absolute_invalidate_legacy
    mov es,word ptr [buffer_pool_segment]
    mov byte ptr es:[bx+1],0
absolute_invalidate_legacy:
    cmp word ptr [buffer_pool_segment],0
    jne absolute_invalidate_advance
    cmp ax,word ptr [data_buffer_lba]
    jne absolute_invalidate_advance
    mov dl,byte ptr [fs_drive]
    cmp dl,byte ptr [data_buffer_drive]
    jne absolute_invalidate_advance
    mov byte ptr [data_buffer_dirty],0
absolute_invalidate_advance:
    inc ax
    loop absolute_invalidate_next
    cmp word ptr [buffer_pool_segment],0
    je absolute_invalidate_done
    call buffer_pool_refresh_dirty
absolute_invalidate_done:
    pop es
    popa
    popf
    ret
'''


def main():
    assert not DEST.exists(),'Preserve prior experiment'
    source=ROOT/'build/candidates/primary-absolute-cache'
    shutil.copytree(source,DEST)
    p=DEST/'src/absolute.inc';text=p.read_text()
    text=text.replace('absolute_batch_write:\n    call fs_write','absolute_batch_write:\n    call absolute_invalidate\n    call fs_write')
    text=text.replace('absolute_write_sector:\n','absolute_write_sector:\n    call absolute_invalidate\n',1)
    p.write_text(text+ROUTINE)
    subprocess.run(['as','--32','-o','build/kernel.o','src/kernel.s'],cwd=DEST,check=True)
    subprocess.run(['ld','-T','src/kernel.ld','-o','build/kernel.bin','build/kernel.o'],cwd=DEST,check=True)
    subprocess.run([str(ROOT/'build/mkimage'),'@'+str(ROOT/'tools/image.lst')],cwd=DEST/'build',check=True)
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    files=[pathlib.Path(__file__).resolve(),p,DEST/'build/kernel.bin',DEST/'build/gpldos.img']
    (DEST/'build/invalidate-manifest.json').write_text(json.dumps({'status':'Raw-write data invalidation experiment; raw-read overlay and metadata/error cases unfinished','kernel_bytes':(DEST/'build/kernel.bin').stat().st_size,'source_kernel_sha256':sha(source/'build/kernel.bin'),'sha256':{str(f.relative_to(ROOT)):sha(f) for f in files}},indent=2)+'\n')


if __name__=='__main__':main()
