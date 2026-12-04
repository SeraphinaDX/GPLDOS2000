# SPDX-License-Identifier: GPL-3.0-only
"""Connect original setter state to original raw track transfers."""
import pathlib,shutil,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
MAP='''
track_layout_map:
    push es
    mov ax,offset DEVICE_STATE_SEGMENT
    mov es,ax
    movzx bx,byte ptr [track_unit]
    shl bx,6
    test byte ptr es:[bx],16
    jz track_layout_done
    mov ax,offset DEVICE_LAYOUT_SEGMENT
    mov es,ax
    movzx bx,cl
    and bx,63
    dec bx
    shl bx,2
    mov al,byte ptr es:[bx]
    and cl,0xc0
    or cl,al
track_layout_done:
    pop es
    xor bx,bx
    ret
track_unit: .byte 0
'''
def main():
 source=ROOT/'build/candidates/device-parameter-state-v2';target=ROOT/'build/candidates/track-layout';assert not target.exists();target.mkdir()
 for n in ['src','tools','tests']:shutil.copytree(source/n,target/n)
 for n in ['Makefile','COPYING']:shutil.copy2(source/n,target/n)
 (target/'images').symlink_to(ROOT/'images',target_is_directory=True);(target/'build').mkdir()
 p=target/'src/deviceparams.inc';s=p.read_text();s=s.replace('track_start:\n    push ds\n    dec bl','track_start:\n    push ds\n    dec bl\n    mov byte ptr [track_unit],bl',1)
 s=s.replace('    mov bx,1\ntrack_count_ready:','''    push es
    mov ax,offset DEVICE_STATE_SEGMENT
    mov es,ax
    movzx si,byte ptr [track_unit]
    shl si,6
    test byte ptr es:[si],8
    pop es
    jnz track_count_ready
    mov bx,1
track_count_ready:''',1)
 # The geometry query's cylinder bits remain in CH/CL until encoded below.
 # AX is scratch at this count stage, but CX must remain untouched.
 s=s.replace('    mov dh,byte ptr [track_head]\n','    call track_layout_map\n    mov dh,byte ptr [track_head]\n',1)
 s=s.replace('    ja device_set_invalid\n    mov ax,offset DEVICE_LAYOUT_SEGMENT','    ja device_set_invalid\n    or byte ptr es:[bx],16\n    mov ax,offset DEVICE_LAYOUT_SEGMENT',1)
 p.write_text(s+MAP)
 with (target/'build/build.log').open('w') as log:r=subprocess.run(['make','all'],cwd=target,stdout=log,stderr=subprocess.STDOUT)
 report={'exit_code':r.returncode,'scope':'Original layout-index mapping and fixed bulk-flag consumption. Only512-byte descriptors measured; variable sizes, global table sharing, bounds/fault and cache behavior remain open. Not promoted.'}
 if r.returncode==0:
  b=(target/'build/kernel.bin').read_bytes();report.update(kernel_bytes=len(b),headroom_bytes=57344-len(b),kernel_sha256=hashlib.sha256(b).hexdigest())
 (target/'build/manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
