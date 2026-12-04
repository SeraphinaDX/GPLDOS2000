# SPDX-License-Identifier: GPL-3.0-only
"""Remove unreachable embedded-shell data from the isolated kernel only."""
import hashlib,json,pathlib,re,shutil,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
DEST=ROOT/'build/candidates/integrated-kernel-reclaim'
LABELS=['prompt','newline','unknown','status_text','status_cmd','help_text','ver_cmd','help_cmd','line']


def main():
    assert not DEST.exists(),'Preserve prior experiment'
    source=ROOT/'build/candidates/integrated-harddisk-retry';shutil.copytree(source,DEST,symlinks=True)
    live=set()
    def visit(relative):
        if relative in live:return
        live.add(relative)
        for target in re.findall(r'^\s*\.include\s+"([^"]+)"',(DEST/relative).read_text(),re.M):visit(target)
    visit('src/kernel.s')
    code='\n'.join((DEST/path).read_text() for path in live)
    code=re.sub(r'"(?:\\.|[^"\\])*"','',code)
    code='\n'.join(line.split('#',1)[0] for line in code.splitlines())
    counts={label:len(re.findall(r'\b'+re.escape(label)+r'\b',code)) for label in LABELS}
    assert all(value==1 for value in counts.values()),counts
    p=DEST/'src/kernel.s';text=p.read_text();removed=[];kept=[]
    for line in text.splitlines(True):
        if any(line.startswith(label+':') for label in LABELS):removed.append(line)
        else:kept.append(line)
    assert len(removed)==len(LABELS);p.write_text(''.join(kept))
    subprocess.run(['as','--32','-o','build/kernel.o','src/kernel.s'],cwd=DEST,check=True)
    subprocess.run(['ld','-T','src/kernel.ld','-o','build/kernel.bin','build/kernel.o'],cwd=DEST,check=True)
    subprocess.run([str(ROOT/'build/mkimage'),'@'+str(ROOT/'tools/image.lst')],cwd=DEST/'build',check=True)
    before=(source/'build/kernel.bin').stat().st_size;after=(DEST/'build/kernel.bin').stat().st_size;assert after<before
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    assert (source/'build/command.com').read_bytes()==(DEST/'build/command.com').read_bytes()
    report={'scope':'Unreferenced kernel definitions only; selected .include graph excludes separate COMMAND and unused shell includes; no features removed; not promoted','removed_definitions':removed,'token_counts_in_kernel_include_graph':counts,'live_kernel_sources':sorted(live),'before_bytes':before,'after_bytes':after,'saved_bytes':before-after,'headroom_bytes':57344-after,'kernel_sha256':sha(DEST/'build/kernel.bin'),'sha256':{str(f.relative_to(ROOT)):sha(f) for f in [pathlib.Path(__file__).resolve(),p,DEST/'build/command.com',DEST/'build/gpldos.img']}}
    (DEST/'build/reclaim-manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(before,after,before-after,57344-after)


if __name__=='__main__':main()
