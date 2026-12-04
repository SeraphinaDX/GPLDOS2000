# SPDX-License-Identifier: GPL-3.0-only
"""Original isolated0840/0860 state prototype; recovered code is research only."""
import pathlib,shutil,subprocess,json,hashlib,argparse
ROOT=pathlib.Path(__file__).resolve().parents[2]
CODE='''
.equ DEVICE_STATE_SEGMENT,0x0660
.equ DEVICE_LAYOUT_SEGMENT,0x06d0
# Each64-byte slot: valid bits, six-byte header, pad, default25,current25.
device_set:
    push ds
    dec bl
    movzx bx,bl
    shl bx,6
    mov ax,offset DEVICE_STATE_SEGMENT
    mov es,ax
    mov ds,word ptr ss:[bp+16]
    mov si,word ptr ss:[bp+10]
    test byte ptr [si],2
    jnz device_set_layout
    or byte ptr es:[bx],4
    mov di,bx
    inc di
    push si
    inc si
    mov cx,6
    cld
    rep movsb
    pop si
    mov di,bx
    add di,8
    mov al,1
    test byte ptr [si],1
    jz device_set_bpb
    add di,25
    mov al,2
device_set_bpb:
    or byte ptr es:[bx],al
    add si,7
    mov cx,25
    rep movsb
    mov si,word ptr ss:[bp+10]
device_set_layout:
    and byte ptr es:[bx],0xf7
    test byte ptr [si],4
    jz device_set_count
    or byte ptr es:[bx],8
device_set_count:
    mov cx,word ptr [si+38]
    cmp cx,63
    ja device_set_invalid
    mov ax,offset DEVICE_LAYOUT_SEGMENT
    mov es,ax
    mov word ptr es:[252],cx
    xor di,di
    add si,40
    shl cx,2
    rep movsb
    jmp device_default_done
device_set_invalid:
    pop ds
    mov ax,12
    jmp error

# Overlay only fields explicitly replaced by0840; caller byte0 is preserved.
device_state_overlay:
    call file_ioctl_drive
    dec bl
    movzx bx,bl
    shl bx,6
    push ds
    mov ax,offset DEVICE_STATE_SEGMENT
    mov ds,ax
    mov es,word ptr ss:[bp+16]
    mov di,word ptr ss:[bp+10]
    test byte ptr [bx],4
    jz device_state_done
    mov si,bx
    inc si
    inc di
    mov cx,6
    cld
    rep movsb
    mov al,1
    mov si,bx
    add si,8
    test byte ptr es:[di-7],1
    jz device_state_bpb
    mov al,2
    add si,25
device_state_bpb:
    test byte ptr [bx],al
    jz device_state_done
    mov cx,25
    rep movsb
device_state_done:
    pop ds
    ret
'''
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--target',default='device-parameter-state-v2');args=parser.parse_args()
 source=ROOT/'build/candidates/track-write';target=ROOT/'build/candidates'/args.target;assert not target.exists();target.mkdir()
 for n in ['src','tools','tests']:shutil.copytree(source/n,target/n)
 for n in ['Makefile','COPYING']:shutil.copy2(source/n,target/n)
 (target/'images').symlink_to(ROOT/'images',target_is_directory=True);(target/'build').mkdir()
 p=target/'src/deviceparams.inc';s=p.read_text();needle='    cmp word ptr ss:[bp+12],0x0841\n';assert s.count(needle)==1;s=s.replace(needle,'    cmp word ptr ss:[bp+12],0x0840\n    je device_set\n'+needle)
 s=s.replace('device_default_done:\n    pop ds\n','device_default_done:\n    pop ds\n    cmp word ptr ss:[bp+12],0x0860\n    jne device_state_return\n    call device_state_overlay\ndevice_state_return:\n')
 needle='device_cache_fixed:\n    pushad\n    push es\n';assert s.count(needle)==1;s=s.replace(needle,needle+'''    mov ax,offset DEVICE_STATE_SEGMENT
    mov es,ax
    xor ax,ax
    xor di,di
    mov cx,32*FS_MAX_DRIVES
    cld
    rep stosw
''');p.write_text(s+CODE)
 with (target/'build/build.log').open('w') as log:r=subprocess.run(['make','all'],cwd=target,stdout=log,stderr=subprocess.STDOUT)
 report={'exit_code':r.returncode,'scope':'Original experimental setter state atphysical6600..6C7F and sharedlayout6D00..6DFF. Separate BPBs and headers. Layout/flags not yet consumed by raw transfer; no public BuildBPB update. Not promoted.'}
 if r.returncode==0:
  b=(target/'build/kernel.bin').read_bytes();report.update(kernel_bytes=len(b),headroom_bytes=57344-len(b),kernel_sha256=hashlib.sha256(b).hexdigest())
 (target/'build/manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
