# SPDX-License-Identifier: GPL-3.0-only
"""GOTO byte/status/screen oracle and actual GPL-DOS batch control flow."""
import hashlib,json,sys,tempfile
from pathlib import Path
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume
sys.path.insert(0,str(ROOT/'research/probes'))
from commandgotoreference import run

def main():
    native=json.loads((ROOT/'build/command-goto-reference.json').read_text())
    assert native['source_sha256']==hashlib.sha256((ROOT/'COMMAND.COM').read_bytes()).hexdigest()
    run(clone=True)
    clone=json.loads((ROOT/'build/command-goto-clone-native.json').read_text())
    for expected,actual in zip(native['cases'],clone['cases'],strict=True):
        for key in ['name','script_hex','output_hex','exit_status','screen']:
            assert expected[key]==actual[key],(expected['name'],key,expected[key],actual[key])
    source=ROOT/'build/bootfloppy/gpldos-boot.img';before=source.read_bytes();disk=Fat12(before)
    for case in native['cases']:disk.replace(case['filename'],bytes.fromhex(case['script_hex']))
    commands=[]
    errors=0
    for i,case in enumerate(native['cases']):
        commands.append((f'{case["filename"]}>O{i}.TXT',b'A> '))
        errors+=case['name'] in ['missing','empty','eof']
    commands += [('echo restored stdout',b'restored stdout\r\nA> '),('goto missing',b'A> ')]
    with tempfile.TemporaryDirectory(prefix='gpldos-goto-') as temp:
        image=Path(temp)/'a.img';image.write_bytes(disk.data)
        log=boot(image,b'A> ',commands,floppy_writable=True,startup_timeout=30)
        v=Volume(image.read_bytes())
        for i,case in enumerate(native['cases']):assert v.read_file(f'O{i}.TXT').hex()==case['output_hex'],case['name']
        assert log.count(b'Label not found\r\n')==errors,log
        # Reboot the written image to check filesystem persistence and valid startup.
        boot(image,b'A> ',[('type O0.TXT',b'forward\r\nA> ')],floppy_writable=True)
    assert source.read_bytes()==before
    command=(ROOT/'build/command.com').read_bytes()
    assert len(command)+0x100<=0x4000
    report=dict(status='passed',command_sha256=hashlib.sha256(command).hexdigest(),image_sha256=hashlib.sha256(before).hexdigest(),native_cases=len(native['cases']),native_clone_outputs_exit_status_and_vga_screens_equal=True,gpldos_direct_batch_outputs_equal=True,gpldos_errors_equal=True,redirection_restored=True,reboot_persistence=True,layout=dict(code_limit=0x4000,stack_top=0x5000,allocation_bytes=0x5000),limitations=['Label punctuation/DBCS, long batch lines, read failures and Ctrl-Break remain unverified','FOR, pipes and full batch compatibility remain unfinished'])
    (ROOT/'build/command-goto-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS GOTO native outputs/status/screens, GPL-DOS control flow, redirection and reboot')
if __name__=='__main__':main()
