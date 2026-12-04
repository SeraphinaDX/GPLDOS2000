# SPDX-License-Identifier: GPL-3.0-only
"""Retire pending FAT state when raw writes invalidate its dirty cache record."""
import hashlib,json,pathlib,shutil,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
DEST=ROOT/'build/candidates/integrated-cache-fat-retire'


def main():
    assert not DEST.exists(),'Preserve prior experiment'
    source=ROOT/'build/candidates/integrated-v2-script';shutil.copytree(source,DEST,symlinks=True)
    p=DEST/'src/absolute.inc';s=p.read_text();needle='    call buffer_pool_refresh_dirty\nabsolute_invalidate_done:';assert needle in s
    s=s.replace(needle,'    call buffer_pool_refresh_dirty\n    call fq_refresh_pending\nabsolute_invalidate_done:',1);p.write_text(s)
    subprocess.run(['as','--32','-o','build/kernel.o','src/kernel.s'],cwd=DEST,check=True)
    subprocess.run(['ld','-T','src/kernel.ld','-o','build/kernel.bin','build/kernel.o'],cwd=DEST,check=True)
    subprocess.run([str(ROOT/'build/mkimage'),'@'+str(ROOT/'tools/image.lst')],cwd=DEST/'build',check=True)
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    (DEST/'build/fat-retire-manifest.json').write_text(json.dumps({'source_kernel_sha256':sha(source/'build/kernel.bin'),'kernel_sha256':sha(DEST/'build/kernel.bin'),'kernel_bytes':(DEST/'build/kernel.bin').stat().st_size,'scope':'Recompute selected-drive FAT pending state after selective raw invalidation; no fallback-wide discard; not promoted','sha256':{str(f.relative_to(ROOT)):sha(f) for f in [pathlib.Path(__file__).resolve(),p,DEST/'build/gpldos.img']}},indent=2)+'\n')


if __name__=='__main__':main()
