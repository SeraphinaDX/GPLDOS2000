# SPDX-License-Identifier: GPL-3.0-only
"""IF native byte/status/screen oracle, GPL-DOS predicates and interactive use."""
import hashlib,json,sys,tempfile
from pathlib import Path
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume
from shelllookup import program
sys.path.insert(0,str(ROOT/'research/probes'))
from commandmatrix import run
from commandifreference import CASES,FILES

def main():
    native=json.loads((ROOT/'build/command-if-reference.json').read_text())
    assert native['supplied_command_sha256']==hashlib.sha256((ROOT/'COMMAND.COM').read_bytes()).hexdigest()
    command_hash=hashlib.sha256((ROOT/'build/command.com').read_bytes()).hexdigest()
    clone=run(CASES,'if',clone=True,files=FILES)
    gpl=run(CASES,'if',clone=True,runtime='GPL-DOS',files=FILES)
    assert clone['executed_command_sha256']==gpl['executed_command_sha256']==command_hash
    for expected,actual,actual_gpl in zip(native['cases'],clone['cases'],gpl['cases'],strict=True):
        for key in ['name','body','output_hex','exec_status','screen']:assert expected[key]==actual[key],('PC DOS',expected['name'],key,expected[key],actual[key])
        for key in ['name','body','output_hex','exec_status']:assert expected[key]==actual_gpl[key],('GPL-DOS',expected['name'],key,expected[key],actual_gpl[key])
    source=ROOT/'build/bootfloppy/gpldos-boot.img';before=source.read_bytes();disk=Fat12(before);disk.replace('ERR7.COM',program('INTERACTIVE SEVEN').replace(b'\xb8\x00\x4c\xcd\x21',b'\xb8\x07\x4c\xcd\x21'))
    commands=[('if exist NUL echo device',b'device\r\nA> '),('if NOT exist absent echo missing',b'missing\r\nA> '),('ERR7',b'A> '),('if ERRORLEVEL 7 echo seven',b'seven\r\nA> '),('if ERRORLEVEL 8 echo forbidden',b'A> '),('status',b'Exit code: 07\r\nA> '),('if x==x echo saved>IFOUT.TXT',b'A> '),('type IFOUT.TXT',b'saved\r\nA> '),('if x=x echo nope',b'Syntax error\r\nA> '),('status',b'Exit code: 07\r\nA> ')]
    with tempfile.TemporaryDirectory(prefix='gpldos-if-interactive-') as temp:
        image=Path(temp)/'a.img';image.write_bytes(disk.data);log=boot(image,b'A> ',commands,floppy_writable=True)
        assert b'INTERACTIVE SEVEN\r\n' in log
        assert Volume(image.read_bytes()).read_file('IFOUT.TXT')==b'saved\r\n'
        boot(image,b'A> ',[('type IFOUT.TXT',b'saved\r\nA> ')],floppy_writable=True)
    assert source.read_bytes()==before
    report=dict(status='passed',image_sha256=hashlib.sha256(before).hexdigest(),command_sha256=command_hash,kernel_sha256=hashlib.sha256((ROOT/'build/bootfloppy/KERNEL.SYS').read_bytes()).hexdigest(),native_cases=len(native['cases']),exact_native_outputs_vga_and_exec_status=True,gpldos_outputs_and_exec_status_equal=True,observed_exit_status_words=sorted({c['exec_status'] for c in native['cases']}),interactive_predicates_status_and_redirection=True,reboot_persistence=True,limitations=['General pipes, FOR, interactive environment expansion, help/localization and broad redirection error recovery remain unfinished','CALL missing-GOTO recovery remains unresolved; IF does not establish full batch or kernel compatibility','Device search private DTA layout remains original; runtime header segment values differ and have a separate coherence test'])
    (ROOT/'build/command-if-validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS IF native output/status/screens, GPL-DOS predicates, interactive use and reboot')
if __name__=='__main__':main()
