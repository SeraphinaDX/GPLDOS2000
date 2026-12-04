# SPDX-License-Identifier: GPL-3.0-only
"""Move resident BPB slots to private low memory in an isolated original build."""
import pathlib,shutil,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
def main():
 source=ROOT/'build/candidates/device-integration';target=ROOT/'build/candidates/device-bpb-segment';assert not target.exists();target.mkdir()
 for n in ['src','tools','tests']:shutil.copytree(source/n,target/n)
 for n in ['Makefile','COPYING']:shutil.copy2(source/n,target/n)
 (target/'images').symlink_to(ROOT/'images',target_is_directory=True);(target/'build').mkdir()
 p=target/'src/disk.inc';s=p.read_text();assert s.count('disk_bpbs: .space 25*FS_MAX_DRIVES')==1;s=s.replace('disk_bpbs: .space 25*FS_MAX_DRIVES','.equ DISK_BPB_SEGMENT,0x0620\n.equ disk_bpbs,0')
 start=s.index('disk_bpb_copy:\n');end=s.index('disk_request_write_setup:',start);part=s[start:end];assert part.count('    push cs\n    pop es')==1;part=part.replace('    push cs\n    pop es','    mov ax,offset DISK_BPB_SEGMENT\n    mov es,ax').replace('    mov ax, cs','    mov ax,offset DISK_BPB_SEGMENT');s=s[:start]+part+s[end:];p.write_text(s)
 p=target/'src/deviceparams.inc';s=p.read_text();s=s.replace('device_fixed:\n','device_fixed:\n    mov ax,offset DISK_BPB_SEGMENT\n    mov ds,ax\n',1)
 start=s.index('device_cache_fixed:\n');part=s[start:];assert part.count('    push cs\n    pop es')==2;part=part.replace('    push cs\n    pop es','    mov ax,offset DISK_BPB_SEGMENT\n    mov es,ax');part=part.replace('    mov bx,2\n','    mov ax,offset DISK_BPB_SEGMENT\n    mov es,ax\n    xor ax,ax\n    xor di,di\n    mov cx,(25*FS_MAX_DRIVES)/2\n    cld\n    rep stosw\n    mov bx,2\n',1);s=s[:start]+part;p.write_text(s)
 with (target/'build/build.log').open('w') as log:r=subprocess.run(['make','all'],cwd=target,stdout=log,stderr=subprocess.STDOUT)
 report={'exit_code':r.returncode,'scope':'Private resident BPBs at0620:0000..0289 (physical6200..6489); explicit zero initialization; public BuildBPB returns new far pointer; not promoted'}
 if r.returncode==0:
  b=(target/'build/kernel.bin').read_bytes();report.update(kernel_bytes=len(b),kernel_sha256=hashlib.sha256(b).hexdigest(),headroom_bytes=57344-len(b))
 (target/'build/manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
