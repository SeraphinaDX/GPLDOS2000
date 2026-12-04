# SPDX-License-Identifier: GPL-3.0-only
"""Build an isolated buffered timeout retry correction."""
import hashlib,json,pathlib,shutil,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
DEST=ROOT/'build/candidates/primary-cache-timeout-retry'


def main():
    assert not DEST.exists(),'Preserve prior experiment'
    source=ROOT/'build/candidates/primary-cache-buffer-retry';shutil.copytree(source,DEST,symlinks=True)
    p=DEST/'src/fs.inc';s=p.read_text()
    old="""    cmp byte ptr [absolute_io_policy],0
    je fs_chs_reset_retry
    cmp ah,3
    je fs_chs_failed
    cmp ah,0x80
    je fs_chs_failed
"""
    assert old in s
    s=s.replace(old,"""    cmp ah,0x80
    je fs_chs_failed
    cmp byte ptr [absolute_io_policy],0
    je fs_chs_reset_retry
    cmp ah,3
    je fs_chs_failed
""",1);p.write_text(s)
    subprocess.run(['as','--32','-o','build/kernel.o','src/kernel.s'],cwd=DEST,check=True)
    subprocess.run(['ld','-T','src/kernel.ld','-o','build/kernel.bin','build/kernel.o'],cwd=DEST,check=True)
    subprocess.run([str(ROOT/'build/mkimage'),'@'+str(ROOT/'tools/image.lst')],cwd=DEST/'build',check=True)
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    (DEST/'build/buffer-retry-manifest.json').write_text(json.dumps({'source_kernel_sha256':sha(source/'build/kernel.bin'),'kernel_sha256':sha(DEST/'build/kernel.bin'),'kernel_bytes':(DEST/'build/kernel.bin').stat().st_size,'scope':'Buffered timeout80 exits after one attempt; other tested buffered errors use five; raw status03/80 early exits preserved; not promoted','sha256':{str(f.relative_to(ROOT)):sha(f) for f in [pathlib.Path(__file__).resolve(),p,DEST/'build/gpldos.img']}},indent=2)+'\n')


if __name__=='__main__':main()
