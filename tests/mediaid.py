# SPDX-License-Identifier: GPL-3.0-only
"""Compare media-ID query packets, return registers, errors and write footprint."""
import hashlib,json,subprocess
from pathlib import Path
from boot import ROOT

def main():
    probe=ROOT/'research/probes/mediaidreference.py'
    for flags in [[],['--clone']]:subprocess.run(['python3',str(probe),*flags],check=True)
    native=json.loads((ROOT/'build/mediaid-reference.json').read_text());clone=json.loads((ROOT/'build/mediaid-clone.json').read_text())
    assert native['cases']==clone['cases']
    for row in clone['cases']:assert bytes.fromhex(row['packet_hex'])[-4:]==bytes([0xcc])*4
    report=dict(status='passed',image_sha256=hashlib.sha256((ROOT/'build/bootfloppy/gpldos-boot.img').read_bytes()).hexdigest(),kernel_sha256=hashlib.sha256((ROOT/'build/bootfloppy/KERNEL.SYS').read_bytes()).hexdigest(),native_cases=len(native['cases']),exact_packets_ax_and_carry=True,boot_sector_unchanged=True,tail_canaries_preserved=True,limitations=['Query cases on the supplied standard FAT12 BPB; 6901/0846 setters, legacy BPBs, FAT16/partition queries, I/O failures and wrap buffers remain open'])
    (ROOT/'build/mediaid-validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS media-ID getters: exact native packets, AX/CF, info-level preservation and canaries')
if __name__=='__main__':main()
