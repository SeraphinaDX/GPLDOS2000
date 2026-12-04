# SPDX-License-Identifier: GPL-3.0-only
"""Record the reference's OEM-dependent FAT12 primary-partition interpretation."""
import pathlib
import tempfile
import hashlib
import json
from boot import ROOT
import partitions
from voldata import Volume

if __name__=='__main__':
    original_builder=partitions.disk_image
    source=ROOT/'images/pcdos2000/disk01.img';source_before=source.read_bytes()
    records=[]
    for oem in (b'GPL  3.3',b'GPLDOS C'):
        def builder(volume,*args):
            volume[3:11]=oem
            return original_builder(volume,*args)
        partitions.disk_image=builder
        with tempfile.TemporaryDirectory(prefix='gpldos-partition-oem-') as t:
            tmp=pathlib.Path(t)
            try:
                result=partitions.run(False,63,None,1,0,tmp)
                assert oem==b'GPL  3.3'
                records.append(dict(oem=oem.decode(),bpb_layout_preserved=True,result=result))
            except AssertionError:
                assert oem==b'GPLDOS C'
                data=(tmp/'c.img').read_bytes()[63*512:63*512+1474560]
                volume=Volume(data)
                assert not volume.mirrors_equal()
                assert data[5*512:5*512+11]==b'WRITE   DAT'
                assert data[19*512:19*512+11]!=b'WRITE   DAT'
                records.append(dict(oem=oem.decode(),bpb_layout_preserved=False,
                    observed_root_sector=5,bpb_root_sector=volume.root_start,
                    image_sha256=hashlib.sha256(data).hexdigest()))
    assert source.read_bytes()==source_before
    (ROOT/'build/partition-oem-results.json').write_text(json.dumps(dict(
        runtime='PC DOS',cases=records,source_sha256=hashlib.sha256(source_before).hexdigest()),indent=2)+'\n')
    print('Recorded PC DOS FAT12 primary OEM-dependent layout; GPLDOS fallback remains open')
