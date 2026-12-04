# SPDX-License-Identifier: GPL-3.0-only
"""Native CALL/SHIFT/expansion comparisons and GPL-DOS lifecycle checks."""
import hashlib,json,sys,tempfile
from pathlib import Path
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume
sys.path.insert(0,str(ROOT/'research/probes'))
from commandcallreference import run

def main():
    native=json.loads((ROOT/'build/command-call-reference.json').read_text())
    assert native['supplied_command_sha256']==hashlib.sha256((ROOT/'COMMAND.COM').read_bytes()).hexdigest()
    assert native['omitted_cases']==['badgoto']
    old=sys.argv[:];sys.argv+=['--skip-badgoto']
    try:run(clone=True)
    finally:sys.argv[:]=old
    clone=json.loads((ROOT/'build/command-call-clone-native.json').read_text())
    assert clone['executed_command_sha256']==hashlib.sha256((ROOT/'build/command.com').read_bytes()).hexdigest()
    for expected,actual in zip(native['cases'],clone['cases'],strict=True):
        for key in ['name','script_hex','output_hex','exit_status','screen']:
            assert expected[key]==actual[key],(expected['name'],key,expected[key],actual[key])
    source=ROOT/'build/bootfloppy/gpldos-boot.img';before=source.read_bytes();disk=Fat12(before)
    for name,body in native['files'].items():disk.replace(name,body.encode())
    for case in native['cases']:disk.replace(case['filename'],bytes.fromhex(case['script_hex']))
    commands=[(f'command /c {case["filename"]}>O{i}.TXT',b'A> ') for i,case in enumerate(native['cases'])]
    # Direct execution proves nested reads return to the permanent interpreter.
    commands += [('NEST.BAT>DIRECT.TXT',b'A> '),('echo restored stdout',b'restored stdout\r\nA> '),('set>ENV.TXT',b'A> ')]
    with tempfile.TemporaryDirectory(prefix='gpldos-call-') as temp:
        image=Path(temp)/'a.img';image.write_bytes(disk.data);log=boot(image,b'A> ',commands,floppy_writable=True,startup_timeout=30)
        v=Volume(image.read_bytes())
        for i,case in enumerate(native['cases']):assert v.read_file(f'O{i}.TXT').hex()==case['output_hex'],(case['name'],v.read_file(f'O{i}.TXT'),bytes.fromhex(case['output_hex']))
        assert v.read_file('DIRECT.TXT')==b'nest\r\nchild\r\nnestafter\r\n'
        assert b'CALLCASE=' not in v.read_file('ENV.TXT') # /C changes stay in the child environment.
        assert log.count(b'Bad command or file name\r\n')==2
        boot(image,b'A> ',[('type DIRECT.TXT',b'nest\r\nchild\r\nnestafter\r\nA> ')],floppy_writable=True)
    assert source.read_bytes()==before
    report=dict(status='passed',command_sha256=hashlib.sha256((ROOT/'build/command.com').read_bytes()).hexdigest(),image_sha256=hashlib.sha256(before).hexdigest(),native_cases=len(native['cases']),native_outputs_status_screens_equal=True,gpldos_outputs_equal=True,primary_call_return=True,stdout_restored=True,reboot_persistence=True,limitations=['Native CALL to a batch with missing GOTO label stops before the next marker; cleanup behavior remains unresolved and this case is outside this passing matrix','Interactive percent expansion, FOR percent syntax and complete parameter punctuation remain unfinished','Eight nested CALL frames; 127-byte lines; overlong-line recovery and native nesting limits remain open'])
    (ROOT/'build/command-call-validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS CALL/SHIFT/batch expansion native comparisons and GPL-DOS lifecycle')
if __name__=='__main__':main()
