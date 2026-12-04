# SPDX-License-Identifier: GPL-3.0-only
"""Persistent, isolated writes through EBR mappings, with untouched EBR sectors."""
import tempfile
import pathlib
import json
import hashlib
from boot import ROOT
from logicalparts import disk_image
from partmulti import run,probes

if __name__=='__main__':
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-logicalwrites-') as t:
        tmp=pathlib.Path(t);dprobe,cwdprobe=probes(tmp)
        for primary in (False,True):
            starts=(63,100863) if primary else (1071,51471)
            identities=(b'A',b'L') if primary else (b'L',b'M')
            for native in (False,True):
                layout=(disk_image(primary),starts,0,1,identities)
                result=run(native,tmp,dprobe,cwdprobe,layout)
                records.append(dict(primary=primary,**result))
    (ROOT/'build/logicalwrites-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),indent=2)+'\n')
    print('Logical volumes: isolated writes, DPBs, cwd, EBR preservation and reboot persistence passed in both runtimes')
