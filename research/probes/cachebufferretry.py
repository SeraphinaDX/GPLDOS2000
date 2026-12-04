# SPDX-License-Identifier: GPL-3.0-only
"""Build an isolated buffered-floppy retry correction."""
import hashlib,json,pathlib,shutil,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
DEST=ROOT/'build/candidates/primary-cache-buffer-retry'


def main():
    assert not DEST.exists(),'Preserve prior experiment'
    source=ROOT/'build/candidates/primary-cache-close-continue';shutil.copytree(source,DEST,symlinks=True)
    p=DEST/'src/fs.inc';s=p.read_text();old='''    mov bp, 3
    cmp byte ptr [absolute_io_policy],0
    je fs_read_retry
    mov bp,5
''';assert old in s;s=s.replace(old,'    mov bp,5\n',1)
    old='''    cmp ah, 3
    je fs_chs_failed
    cmp byte ptr [absolute_io_policy],0
    je fs_chs_reset_retry
''';assert old in s;s=s.replace(old,'''    # Buffered requests exhaust retries before the critical-error callback.
    # Raw requests retain their independently measured early-error policy.
    cmp byte ptr [absolute_io_policy],0
    je fs_chs_reset_retry
    cmp ah,3
    je fs_chs_failed
''',1);p.write_text(s)
    subprocess.run(['as','--32','-o','build/kernel.o','src/kernel.s'],cwd=DEST,check=True)
    subprocess.run(['ld','-T','src/kernel.ld','-o','build/kernel.bin','build/kernel.o'],cwd=DEST,check=True)
    subprocess.run([str(ROOT/'build/mkimage'),'@'+str(ROOT/'tools/image.lst')],cwd=DEST/'build',check=True)
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    (DEST/'build/buffer-retry-manifest.json').write_text(json.dumps({'source_kernel_sha256':sha(source/'build/kernel.bin'),'kernel_sha256':sha(DEST/'build/kernel.bin'),'kernel_bytes':(DEST/'build/kernel.bin').stat().st_size,'scope':'Five buffered CHS attempts; raw status03/80 early exit preserved; candidate not promoted; broader status oracle needed','sha256':{str(f.relative_to(ROOT)):sha(f) for f in [pathlib.Path(__file__).resolve(),p,DEST/'build/gpldos.img']}},indent=2)+'\n')


if __name__=='__main__':main()
