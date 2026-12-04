# SPDX-License-Identifier: GPL-3.0-only
"""Public device searches: native results plus header-segment coherence."""
import hashlib,json,subprocess
from pathlib import Path
from boot import ROOT

def main():
    probe=ROOT/'research/probes/searchdevicereference.py'
    for flags in [[],['--clone']]:subprocess.run(['python3',str(probe),*flags],check=True)
    native=json.loads((ROOT/'build/search-device-reference.json').read_text());clone=json.loads((ROOT/'build/search-device-clone.json').read_text())
    for expected,actual in zip(native['cases'],clone['cases'],strict=True):
        for key in ['path','attributes','carry','ax','next_ax','next_carry']:assert expected[key]==actual[key],(expected['path'],key,expected[key],actual[key])
        ep=bytes.fromhex(expected['public_hex']);ap=bytes.fromhex(actual['public_hex'])
        if not expected['carry'] and ep[0]==0x40:
            for row,pub in [(expected,ep),(actual,ap)]:
                assert row['header_segment']!=0xffff
                assert int.from_bytes(pub[5:9],'little')==row['header_segment'],row
            assert ep[:5]==ap[:5] and ep[9:]==ap[9:],(expected['path'],ep,ap)
        else:assert ep==ap,(expected['path'],ep,ap)
        for row in [expected,actual]:assert bytes.fromhex(row['dta_hex'])[43:]==bytes([0xcc])*85,row['path']
    for flags in [['--installed'],['--installed','--clone']]:subprocess.run(['python3',str(probe),*flags],check=True)
    nr=json.loads((ROOT/'build/search-device-installed-reference.json').read_text());cr=json.loads((ROOT/'build/search-device-installed-clone.json').read_text())
    for expected,actual in zip(nr['cases'],cr['cases'],strict=True):
        for key in ['path','attributes','carry','ax','next_ax','next_carry']:assert expected[key]==actual[key],(expected['path'],key)
        ep=bytes.fromhex(expected['public_hex']);ap=bytes.fromhex(actual['public_hex'])
        if not expected['carry'] and ep[0]==0x40:
            for row,pub in [(expected,ep),(actual,ap)]:assert row['header_segment']!=0xffff and int.from_bytes(pub[5:9],'little')==row['header_segment'],row
            assert ep[:5]==ap[:5] and ep[9:]==ap[9:],expected['path']
        else:assert ep==ap,expected['path']
    assert nr['cases'][-1]['header_segment']!=nr['cases'][0]['header_segment'] and cr['cases'][-1]['header_segment']!=cr['cases'][0]['header_segment']
    image=ROOT/'build/bootfloppy/gpldos-boot.img';report=dict(status='passed',image_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),kernel_sha256=hashlib.sha256((ROOT/'build/bootfloppy/KERNEL.SYS').read_bytes()).hexdigest(),cases=len(native['cases']),installed_driver_cases=len(nr['cases']),exact_status_metadata_names_and_canaries=True,device_size_matches_own_header_segment=True,limitations=['Device DTA size contains a runtime header segment; raw numeric addresses differ between implementations and are checked against each runtime linked device list','Reserved private DTA layout remains original; broader device aliases and unusual path variants remain open'])
    (ROOT/'build/search-device-validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS device FindFirst/FindNext metadata/status, name write footprint and header coherence')
if __name__=='__main__':main()
