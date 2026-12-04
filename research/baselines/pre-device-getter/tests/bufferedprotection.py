# SPDX-License-Identifier: GPL-3.0-only
"""Buffered protection gate retaining measured timing, retries and recovery."""
import hashlib,json,pathlib,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve()
    jobs=[('cachewriteprotect.py',['--trace']),('cachebuffererrors.py',[]),('cachecloserecovery.py',[])]
    for name,extra in jobs:
        log=candidate/'build'/('gate-'+name+'.log')
        with log.open('w') as output:
            subprocess.run([sys.executable,str(ROOT/'research/probes'/name),str(candidate),*extra],stdout=output,stderr=subprocess.STDOUT,check=True)
    protected=candidate/'build/cache-writeprotect-trace.json'
    errors=candidate/'build/cache-buffer-errors.json'
    recovery=candidate/'build/cache-close-recovery.json'
    a,b=json.loads(protected.read_text())['rows'];assert a['words']==b['words']==[1,582,0,1,582,88,6,583,2]
    def writes(row):return [(((e['cx']>>8)|((e['cx']&192)<<2))*2+(e['dx']>>8))*18+(e['cx']&63)-1 for e in row['bios_events'] if e['ax']>>8==3]
    assert writes(a)==writes(b)==[33]*5+[19]*5
    assert [x[:2] for x in a['critical_AX_DI_BP_SI']]==[x[:2] for x in b['critical_AX_DI_BP_SI']]==[[0x3f01,0],[0x1d01,0]]
    rows=json.loads(errors.read_text())['rows'];assert len(rows)==8
    for a,b in zip(rows[::2],rows[1::2]):
        assert a['words']==b['words'] and a['probe_sha256']==b['probe_sha256']
        assert a['words'][-2:]==([1,1] if a['injected_status']==128 else [5,5])
    a,b=json.loads(recovery.read_text())['rows'];assert a['words']==b['words']==[1,582,0,1,582,88,6,583,2,6,583,79]
    assert a['parent_returned'] and b['parent_returned']
    files=[protected,errors,recovery,pathlib.Path(__file__).resolve(),*(ROOT/'research/probes'/name for name,extra in jobs)]
    report={'status':'passed','kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'scope':'Existing-file buffered protection: deferred errors, retries, callback sequence, handle release, later writable recovery and parent return; legacy synchronous WPROTECT remains separate','sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
    (candidate/'build/buffered-protection-gate.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS buffered protection timing/retry/cleanup/recovery gate')


if __name__=='__main__':main()
