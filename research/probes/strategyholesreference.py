# SPDX-License-Identifier: GPL-3.0-only
"""Check first/best/last placement with each AH58 upper-memory bit pair."""
import argparse,subprocess,tempfile
from pathlib import Path
import commandmatrix
from commandmatrix import ROOT,run

def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--native',action='store_true');p.add_argument('--stem',required=True);a=p.parse_args()
    base=(ROOT/'tests/programs/memstrat.s').read_text();files={};cases=[]
    artifacts=ROOT/'build'/f'{a.stem}-artifacts';artifacts.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='strategy-holes-') as t:
        w=Path(t)
        for i,mask in enumerate([0,0x40,0x80,0xc0]):
            s=base.replace('policy:\n','policy:\n    or bx,'+str(mask)+'\n')
            s=s.replace('cmp ax, 2\n',f'cmp ax, {mask|2}\n')
            (artifacts/f'probe-{i}.s').write_text(s);(w/'p.s').write_text(s)
            subprocess.run(['as','--32','-o',str(w/'p.o'),str(w/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
            name=f'MSTR{i}.COM';files[name]=(w/'p.com').read_bytes()
            (artifacts/f'probe-{i}.com').write_bytes(files[name])
            cases.append(dict(name=f'strategy-holes-{mask:02x}',body=name))
    logs=[];original=commandmatrix.boot
    def capture(*args,**kwargs):
        raw=original(*args,**kwargs);logs.append(raw);return raw
    commandmatrix.boot=capture
    report=run(cases,a.stem,clone=not a.native,runtime='PC DOS' if a.native else 'GPL-DOS',
        files=files,capture_stderr=True,target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')
    raw=b''.join(logs)
    for i,log in enumerate(logs):(artifacts/f'group-{i}.log').write_bytes(log)
    assert raw.count(b'MEMSTRAT PASS')==4 and b'MEMSTRAT FAIL' not in raw
    assert all(c['exec_status']==0 for c in report['cases'])
    print('all four placement profiles passed')

if __name__=='__main__':main()
