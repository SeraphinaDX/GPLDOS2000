# SPDX-License-Identifier: GPL-3.0-only
"""Use retained current floppy geometry for original media initialization."""
import pathlib,shutil,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
REMEMBER='''
# SI is the logical floppy index after a successful current-media boot read.
device_remember_geometry:
    pushad
    push es
    mov ax,offset FS_VERIFY_SEGMENT
    mov es,ax
    mov cx,word ptr es:[24]
    mov ax,offset DEVICE_STATE_SEGMENT
    mov es,ax
    imul di,si,64
    mov word ptr es:[di+58],cx
    pop es
    popad
    ret
'''
def main():
 source=ROOT/'build/candidates/format-media';target=ROOT/'build/candidates/format-current-geometry';assert not target.exists();target.mkdir()
 for n in ['src','tools','tests']:shutil.copytree(source/n,target/n)
 for n in ['Makefile','COPYING']:shutil.copy2(source/n,target/n)
 (target/'images').symlink_to(ROOT/'images',target_is_directory=True);(target/'build').mkdir()
 p=target/'src/deviceparams.inc';s=p.read_text();needle='    rep stosw\n    mov ax,offset DISK_BPB_SEGMENT';assert s.count(needle)==1;s=s.replace(needle,'    rep stosw\n    mov word ptr es:[58],18\n    mov word ptr es:[122],9\n    mov ax,offset DISK_BPB_SEGMENT',1)
 start=s.index('device_floppy_current:\n');end=s.index('device_fixed:\n',start);part=s[start:end];part=part.replace('    jc device_get_error\n','    jc device_get_error\n    call device_remember_geometry\n');s=s[:start]+part+s[end:]
 start=s.index('format_initialize:\n');end=s.index('format_ready: .byte 0',start);part=s[start:end];part=part.replace('format_initialize:\n','format_initialize:\n    push cx\n',1);part=part.replace('    dec bl\n','    dec bl\n    movzx si,bl\n    shl si,6\n',1)
 part=part.replace('    mov ah,8\n    int 0x13\n    pop dx\n','''    push si
    mov ah,8
    int 0x13
    pop si
    pop dx
    push es
    mov ax,offset DEVICE_STATE_SEGMENT
    mov es,ax
    mov ax,word ptr es:[si+58]
    test byte ptr es:[si],2
    jz format_geometry_ready
    mov ax,word ptr es:[si+46]
format_geometry_ready:
    test ax,ax
    jz format_geometry_physical
    and cl,0xc0
    or cl,al
format_geometry_physical:
    pop es
    xor al,al
''',1);part=part.replace('format_initialize_done:\n    ret','format_initialize_done:\n    pop cx\n    ret');s=s[:start]+part+s[end:]
 s=s.replace('    call format_prepare\n    jc track_error\n    mov byte ptr [format_attempts],5', '    movzx cx,byte ptr [format_dx+1]\n    call format_prepare\n    jc track_error\n    mov byte ptr [format_attempts],5',1)
 s=s.replace('    mov byte ptr [format_ready],0\n    call format_prepare','    mov byte ptr [format_ready],0\n    movzx cx,byte ptr [format_attempts]\n    call format_prepare',1);p.write_text(s+REMEMBER)
 with (target/'build/build.log').open('w') as log:r=subprocess.run(['make','all'],cwd=target,stdout=log,stderr=subprocess.STDOUT)
 report={'exit_code':r.returncode,'scope':'Original retained currentSPT: native A18/B9 initially, refreshed by current getter or explicit current setter. Query helper preserves CX and fallback sees caller context. Retry AL and other geometry/state remain open. Not promoted.'}
 if r.returncode==0:
  b=(target/'build/kernel.bin').read_bytes();report.update(kernel_bytes=len(b),headroom_bytes=57344-len(b),kernel_sha256=hashlib.sha256(b).hexdigest())
 (target/'build/manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
