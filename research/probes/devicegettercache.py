# SPDX-License-Identifier: GPL-3.0-only
"""Cache fixed-volume BPBs before applications can install disk fault hooks."""
import hashlib
import json
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
CACHE = '''
# Startup-only fixed-volume BPB snapshot. Existing25-byte slots avoid new data.
device_cache_fixed:
    pushad
    push es
    mov bx,2
device_cache_next:
    cmp bl,byte ptr [fs_drive_count]
    jae device_cache_done
    mov ax,bx
    call device_read_boot
    jc device_cache_advance
    imul di,bx,25
    add di,offset disk_bpbs
    push ds
    mov ax,offset FS_VERIFY_SEGMENT
    mov ds,ax
    push cs
    pop es
    mov si,11
    mov cx,25
    cld
    rep movsb
    pop ds
device_cache_advance:
    inc bx
    jmp device_cache_next
device_cache_done:
    pop es
    popad
    ret
'''


def main():
    source = ROOT / 'build/candidates/verify-buffer-segment-fixed'
    target = ROOT / 'build/candidates/device-getter-fixed-cache'
    assert not target.exists(), 'Preserve earlier evidence'
    target.mkdir()
    for name in ['src', 'tools', 'tests']:
        shutil.copytree(source / name, target / name)
    shutil.copy2(source / 'Makefile', target / 'Makefile')
    path = target / 'src/disk.inc'
    text = path.read_text()
    assert text.count('    call fs_discover\n') == 1
    path.write_text(text.replace('    call fs_discover\n', '    call fs_discover\n    call device_cache_fixed\n', 1))
    path = target / 'src/deviceparams.inc'
    text = path.read_text()
    start = text.index('device_fixed:\n')
    end = text.index('    # Candidate geometry', start)
    text = text[:start] + '''device_fixed:
    imul si,si,25
    add si,offset disk_bpbs
    cmp word ptr [si],512
    jne device_get_error
''' + text[end:]
    for old, new in [('[fs_verify_buffer+24]', '[si+13]'),
                     ('[fs_verify_buffer+26]', '[si+15]'),
                     ('[fs_verify_buffer+19]', '[si+8]'),
                     ('[fs_verify_buffer+32]', '[si+21]')]:
        assert text.count(old) == 1
        text = text.replace(old, new)
    assert text.count('device_current_copy:\n') == 1
    text = text.replace('device_current_copy:\n', '    jmp device_copy_bpb\ndevice_current_copy:\n', 1)
    path.write_text(text + CACHE)
    (target / 'build').mkdir()
    (target / 'images').symlink_to(ROOT / 'images', target_is_directory=True)
    with (target / 'build/build.log').open('w') as log:
        subprocess.run(['make', 'all'], cwd=target, stdout=log, stderr=subprocess.STDOUT, check=True)
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    size = (target / 'build/kernel.bin').stat().st_size
    report = {'kernel_sha256': sha(target / 'build/kernel.bin'), 'kernel_bytes': size,
              'headroom_bytes': 57344 - size, 'source_kernel_sha256': sha(source / 'build/kernel.bin'),
              'scope': 'Original startup fixed-BPB snapshots; later0860 fixed queries do not read disk. Experimental, not promoted.',
              'limits': ['Invalid/unformatted volume initialization and failed startup reads remain open',
                         'Explicit BPB refresh/default-current divergence and parameter setters remain open',
                         'Cylinder derivation on other layouts and media-change behavior remain unverified']}
    (target / 'build/manifest.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
