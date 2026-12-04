# SPDX-License-Identifier: GPL-3.0-only
"""Compare complete recorded CTTY handle observations without masking disk bits."""
import argparse,hashlib,json
from pathlib import Path

def main():
    p=argparse.ArgumentParser()
    for k in ['reference','actual','output']:p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();old,new=[json.loads(f.read_text()) for f in [a.reference,a.actual]]
    differences=[]
    for x,y in zip(old['cases'],new['cases'],strict=True):
        for k in ['name','body','output_hex','stderr_hex','exec_status']:
            if x[k]!=y[k]:differences.append(dict(case=x['name'],field=k,expected=x[k],actual=y[k]))
    aliases=True;characters=True
    for x,y in zip(old['handle_observations'],new['handle_observations'],strict=True):
        assert x['tag']==y['tag']
        if x['aliases']!=y['aliases']:
            aliases=False;differences.append(dict(tag=x['tag'],field='aliases',expected=x['aliases'],actual=y['aliases']))
        for i,(u,v) in enumerate(zip(x['handles'],y['handles'],strict=True)):
            if u!=v:
                if (u['device']|v['device'])&0x80 or u['carry']!=v['carry']:characters=False
                differences.append(dict(tag=x['tag'],handle=i,field='device_info',expected=u,actual=v))
    report=dict(status='failed' if differences else 'passed',cases=len(old['cases']),differences=differences,
        standard_handle_aliases_match=aliases,character_device_info_matches=characters,
        evidence_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in [a.reference,a.actual]},
        limitations=['Recorded CON/NUL/file/failure forms only','Observers exit0, so these profiles do not prove CTTY status preservation','Disk information differences remain failures, even when device switching matches'])
    a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'],len(differences),'differences')
    if differences:raise SystemExit(1)

if __name__=='__main__':main()
