# SPDX-License-Identifier: GPL-3.0-only
"""CALL lifecycle observations on disposable PC DOS copies, with full captures."""
import hashlib,json,sys,tempfile,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'));sys.path.insert(0,str(ROOT/'research/probes'))
from boot import boot
from reference import Fat12
from voldata import Volume
from shelllookup import program
from fdiskstatus import SCREEN
FILES={
 'CHILD.BAT':'@ECHO OFF\r\nECHO child\r\n',
 'NEST.BAT':'@ECHO OFF\r\nECHO nest\r\nCALL CHILD\r\nECHO nestafter\r\n',
 'CHAIN.BAT':'@ECHO OFF\r\nECHO chain\r\nCHILD.BAT\r\nECHO forbidden\r\n',
 'BADGOTO.BAT':'@ECHO OFF\r\nGOTO missing\r\nECHO forbidden\r\n',
 'ENV.BAT':'@ECHO OFF\r\nSET CALLCASE=child\r\n',
 'EXIT.BAT':'@ECHO OFF\r\nECHO exiting\r\nEXIT\r\nECHO forbidden\r\n',
 'ARGS.BAT':'@ECHO OFF\r\nECHO [%0][%1][%2][%3][%9]\r\n',
 'ARGSHIFT.BAT':'@ECHO OFF\r\nECHO [%0][%1][%9]\r\nSHIFT\r\nECHO [%0][%1][%9]\r\nSHIFT\r\nECHO [%0][%1][%9]\r\n',
}
BODIES={
 'basic':'CALL CHILD.BAT\r\nECHO after',
 'implicit':'CALL CHILD\r\nECHO after',
 'nested':'CALL NEST\r\nECHO after',
 'chain':'CALL CHAIN\r\nECHO after',
 'builtin':'CALL ECHO called\r\nECHO after',
 'empty':'CALL\r\nECHO after',
 'missing':'CALL MISSING\r\nECHO after',
 'colon':'CALL :sub\r\nECHO after\r\nGOTO end\r\n:sub\r\nECHO forbidden\r\n:end',
 'badgoto':'CALL BADGOTO\r\nECHO after',
 'redirect':'CALL CHILD>INNER.TXT\r\nECHO after\r\nTYPE INNER.TXT',
 'environment':'SET CALLCASE=parent\r\nCALL ENV\r\nECHO %CALLCASE%\r\nSET CALLCASE=\r\nECHO after',
 'exit':'CALL EXIT\r\nECHO forbidden',
 'callshift':'ECHO before[%0]\r\nCALL SHIFT\r\nECHO after[%0]',
 'callgoto':'CALL GOTO finish\r\nECHO forbidden\r\n:finish\r\nECHO gotoafter',
 'percent':'SET CALLCASE=hello world\r\nECHO [%CALLCASE%][%callcase%][%NO_SUCH%]\r\nECHO [%%][end%]\r\nECHO [%UNFIN]\r\nCALL ECHO [%%CALLCASE%%]\r\nECHO after',
 'parentargs':'ECHO parent[%0][%1]\r\nCALL ARGS nested\r\nECHO parent[%0][%1]',
 'delimiters':'CALL ARGS a,b;c=d/e\r\nECHO after',
 'args':'CALL ARGS one "two words" three four five six seven eight nine ten\r\nECHO after',
 'shift':'CALL ARGSHIFT one two three four five six seven eight nine ten eleven\r\nECHO after',
}
def capture_failure(process):
 stream=process.stdout;json.loads(stream.readline())
 for request in [dict(execute='qmp_capabilities'),dict(execute='stop'),dict(execute='pmemsave',arguments={'val':0xb8000,'size':4000,'filename':str(ROOT/'build/command-call-failed-vga.bin')}),dict(execute='pmemsave',arguments={'val':0,'size':1048576,'filename':str(ROOT/'build/command-call-failed-ram.bin')}),dict(execute='human-monitor-command',arguments={'command-line':'info registers'})]:
  process.stdin.write(json.dumps(request).encode()+b'\n');process.stdin.flush()
  while True:
   reply=json.loads(stream.readline())
   if 'error' in reply:raise RuntimeError(reply)
   if 'return' in reply:
    if request['execute']=='human-monitor-command':(ROOT/'build/command-call-failed-registers.txt').write_text(reply['return'])
    break

def run(clone=False):
 source=ROOT/'images/pcdos2000/disk01.img';before=source.read_bytes();disk=Fat12(before);disk.replace('SETUP2.OVL',b'');disk.replace('SETUP1.OVL',b'');disk.replace('COMMAND.COM',(ROOT/'COMMAND.COM').read_bytes());target=ROOT/'build/command.com' if clone else ROOT/'COMMAND.COM';command='GPLCMD.COM' if clone else 'COMMAND.COM'
 if clone:disk.replace(command,target.read_bytes())
 for name,body in FILES.items():disk.replace(name,body.encode())
 cases=[];lines=['@ECHO OFF']
 selected={name:body for name,body in BODIES.items() if not ('--skip-badgoto' in sys.argv and name=='badgoto')}
 for i,(name,body) in enumerate(selected.items()):
  filename=f'C{i}.BAT';script=('@ECHO OFF\r\n'+body+'\r\n').encode();disk.replace(filename,script);cases.append(dict(name=name,filename=filename,script_hex=script.hex()));disk.replace(f'M{i}.COM',program(f'CALL CASE {i}'));lines.extend([f'M{i}.COM',f'{command} /C {filename}>O{i}.TXT',f'IF ERRORLEVEL 1 ECHO ERROR>S{i}.TXT',f'IF NOT ERRORLEVEL 1 ECHO OK>>S{i}.TXT','CAP.COM',f'REN SCREEN.TXT V{i}.TXT'])
 lines.append('DONE.COM');disk.replace('DONE.COM',program('CALL PROBE DONE'));disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',('\r\n'.join(lines)+'\r\n').encode())
 with tempfile.TemporaryDirectory(prefix='gpldos-call-ref-') as temp:
  work=Path(temp);(work/'cap.s').write_text('.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'+SCREEN+'mov ax,0x4c00\nint 0x21\nfail:\nmov ax,0x4c01\nint 0x21\nscreen: .space 2000\nscreen_name: .asciz "SCREEN.TXT"\n');subprocess.run(['as','--32',str(work/'cap.s'),'-o',str(work/'cap.o')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'cap.com'),str(work/'cap.o')],check=True);disk.replace('CAP.COM',(work/'cap.com').read_bytes());assert sum(disk.get(n)==0 for n in range(2,2849))>=128
  image=work/'a.img';image.write_bytes(disk.data);
  try:log=boot(image,b'CALL PROBE DONE',floppy_writable=True,startup_timeout=12,on_failure=capture_failure)
  except Exception:
   (ROOT/'build/command-call-failed.img').write_bytes(image.read_bytes());raise
  v=Volume(image.read_bytes())
  for i,row in enumerate(cases):row.update(output_hex=v.read_file(f'O{i}.TXT').hex(),screen=v.read_file(f'V{i}.TXT').decode('cp437'),exit_status=v.read_file(f'S{i}.TXT').decode('ascii'))
 assert source.read_bytes()==before
 incomplete=[(c['name'],len(c['screen']),c['exit_status']) for c in cases if len(c['screen'])!=2000 or c['exit_status'] not in ['OK\r\n','ERROR\r\n']]
 assert not incomplete,incomplete
 report=dict(status='observed',omitted_cases=[name for name in BODIES if name not in selected],supplied_command_sha256=hashlib.sha256((ROOT/'COMMAND.COM').read_bytes()).hexdigest(),executed_command_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),cases=cases,files=FILES,console=log.decode(errors='replace'))
 out=ROOT/('build/command-call-clone-native.json' if clone else 'build/command-call-reference.json');out.write_text(json.dumps(report,indent=2)+'\n')
 for c in cases:print(c['name'],repr(bytes.fromhex(c['output_hex'])),c['exit_status'].strip())
 print([cases[-1]['screen'][i:i+80].rstrip() for i in range(0,2000,80) if cases[-1]['screen'][i:i+80].strip()])
if __name__=='__main__':run('--clone' in sys.argv)
