# SPDX-License-Identifier: GPL-3.0-only
"""Build original experimental fixed-volume default BPB synthesis."""
import pathlib, shutil, subprocess, hashlib, json, argparse
ROOT=pathlib.Path(__file__).resolve().parents[2]
FALLBACK='''
# Original BPB synthesis from partition size and BIOS geometry.
device_synthesize:
    pushad
    push es
    push cs
    pop es
    imul di,bx,25
    add di,offset disk_bpbs
    mov ax,512
    stosw
    mov ax,0x0100
    stosw
    mov ax,0x0200
    stosw
    mov ax,512
    stosw
    shl bx,2
    mov eax,dword ptr [fs_volume_sizes+bx]
    mov edx,dword ptr [fs_volume_bases+bx]
    mov dword ptr es:[di+9],edx
    mov dword ptr es:[di+13],0
    mov word ptr es:[di],ax
    add edx,eax
    cmp edx,65536
    jb device_default_small
    mov word ptr es:[di],0
    mov dword ptr es:[di+13],eax
device_default_small:
    mov byte ptr es:[di+2],0xf8
    mov ecx,8
    cmp eax,32680
    jbe device_default_fat12
    mov ecx,4
    mov edx,262144
device_default_cluster:
    cmp eax,edx
    jbe device_default_fat16
    shl ecx,1
    shl edx,1
    cmp ecx,128
    jb device_default_cluster
device_default_fat16:
    mov byte ptr es:[di-6],cl
    sub eax,33
    shl ecx,8
    add ecx,2
    add eax,ecx
    dec eax
    xor edx,edx
    div ecx
    jmp device_default_fat_ready
device_default_fat12:
    mov byte ptr es:[di-6],cl
    add eax,7
    shr eax,3
    inc eax
    and al,0xfe
    mov edx,eax
    shr eax,1
    add eax,edx
    add eax,511
    shr eax,9
device_default_fat_ready:
    mov word ptr es:[di+3],ax
    mov dl,0x80
    mov ah,8
    push di
    int 0x13
    pop di
    xor ax,ax
    mov al,cl
    and al,63
    mov word ptr es:[di+5],ax
    mov al,dh
    inc ax
    mov word ptr es:[di+7],ax
    pop es
    popad
    ret
'''
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--target',default='device-getter-defaults-v2');args=parser.parse_args()
 source=ROOT/'build/candidates/device-getter-fixed-cache';target=ROOT/'build/candidates'/args.target;assert not target.exists();target.mkdir()
 for name in ['src','tools','tests']:shutil.copytree(source/name,target/name)
 shutil.copy2(source/'Makefile',target/'Makefile');(target/'images').symlink_to(ROOT/'images',target_is_directory=True);(target/'build').mkdir()
 p=target/'src/deviceparams.inc';s=p.read_text();old='''    jc device_cache_advance
    imul di,bx,25''';new='''    jc device_cache_advance
    push es
    mov ax,offset FS_VERIFY_SEGMENT
    mov es,ax
    cmp word ptr es:[11],512
    jne device_cache_defaults
    cmp byte ptr es:[0],0xe9
    je device_cache_valid
    cmp byte ptr es:[0],0xeb
    jne device_cache_defaults
    cmp byte ptr es:[2],0x90
    jne device_cache_defaults
device_cache_valid:
    mov al,byte ptr es:[21]
    and al,0xf0
    cmp al,0xf0
    jne device_cache_defaults
    mov al,byte ptr es:[13]
    test al,al
    jz device_cache_defaults
    mov ah,al
    dec ah
    test al,ah
    jnz device_cache_defaults
    pop es
    imul di,bx,25''';assert s.count(old)==1;s=s.replace(old,new)
 s=s.replace('device_cache_advance:\n','    jmp device_cache_advance\ndevice_cache_defaults:\n    pop es\n    call device_synthesize\ndevice_cache_advance:\n');p.write_text(s+FALLBACK)
 with (target/'build/build.log').open('w') as log:r=subprocess.run(['make','all'],cwd=target,stdout=log,stderr=subprocess.STDOUT)
 report={'exit_code':r.returncode,'scope':'Experimental original default BPB synthesis. Not promoted. Startup read failures and default/current refresh remain open.'}
 if r.returncode==0:
  b=(target/'build/kernel.bin').read_bytes();report.update(kernel_sha256=hashlib.sha256(b).hexdigest(),kernel_bytes=len(b),headroom_bytes=57344-len(b))
 (target/'build/manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
