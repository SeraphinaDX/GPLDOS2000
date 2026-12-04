# SPDX-License-Identifier: GPL-3.0-only
"""Observe each native PROMPT selector under the routine's actual DS context."""
import argparse
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12
from voldata import Volume

SELECTORS='BDEGHLNPQTV_$'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.mkdir(exist_ok=False)
    source=ROOT/'images/pcdos2000/disk01.img';original=source.read_bytes()
    command_source=(ROOT/'COMMAND.COM').read_bytes()
    assert Volume(original).read_file('COMMAND.COM')==command_source
    batch=('@ECHO OFF\r\nPROMPT '+''.join('$'+c for c in SELECTORS)+'\r\n').encode('ascii')
    disk=Fat12(original)
    for name,data in [('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',batch)]:disk.replace(name,data)
    image=out/'probe.img';image.write_bytes(disk.data);(out/'AUTOEXEC.BAT').write_bytes(batch)
    checkpoints=[dict(name=f'prompt-{ord(c):02x}',physical=0x97403,prefix_hex='ff5701') for c in SELECTORS]
    (out/'checkpoints.json').write_text(json.dumps(checkpoints,indent=2)+'\n')
    subprocess.run(['python3',str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True)
    capture=json.loads((out/'capture/manifest.json').read_text())
    assert capture['status']=='all declared boot checkpoints captured' and len(capture['checkpoints'])==len(SELECTORS)
    rows=[];transient=command_source[0x2670:]
    for character,stage in zip(SELECTORS,capture['checkpoints']):
        path=out/'capture'/stage['name']/'ram.bin';assert sha(path)==stage['ram_sha256']
        ram=path.read_bytes();regs=stage['registers'];base=regs['cs']*16
        assert regs['eip']==0x2083 and regs['ds']==regs['cs']
        assert regs['eax']&0xff==ord(character)
        entry=regs['ebx']&0xffff
        assert 0x96ae<=entry<0x96d5 and (entry-0x96ae)%3==0
        assert ram[base+entry]==ord(character)
        target=struct.unpack_from('<H',ram,base+entry+1)[0]
        assert transient[entry]==ord(character) and struct.unpack_from('<H',transient,entry+1)[0]==target
        rows.append(dict(character=character,segment=regs['cs'],ds=regs['ds'],entry=entry,target=target))
    assert source.read_bytes()==original
    report=dict(status='all thirteen native PROMPT dispatch cases observed',
                source_image_sha256=hashlib.sha256(original).hexdigest(),
                source_sha256=sha(ROOT/'COMMAND.COM'),capture_manifest_sha256=sha(out/'capture/manifest.json'),
                batch_sha256=sha(out/'AUTOEXEC.BAT'),analysis_script_sha256=sha(Path(__file__)),cases=rows,
                limitations=['One primary-shell fixture; external prompt hooks, locale variants and mutations remain open','Targets and DS=CS are observed at call sites; this does not validate every resulting output byte or FLAGS/stack effect'])
    (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['status']);print(json.dumps(rows,indent=2))


if __name__=='__main__':main()
