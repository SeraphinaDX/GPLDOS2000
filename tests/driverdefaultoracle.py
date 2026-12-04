# SPDX-License-Identifier: GPL-3.0-only
"""Measure default critical-error interaction with BIOS-queued choices."""
import pathlib
import tempfile
import subprocess
import json
import hashlib
import time
import argparse
import driverload
import driverioerror


def build(tmp,choices,mask=None,recover=False,signal=False):
    driver,_=driverioerror.build(tmp,binary=True,action=3,recover=recover)
    if signal:
        fixture=(tmp/'driver.s').read_text().replace('    mov word ptr es:[bx+3],0x8103',
            "    push ax\n    mov al,'!'\n    out 0xe9,al\n    pop ax\n    mov word ptr es:[bx+3],0x8103")
        fixture=fixture.replace('    mov word ptr es:[bx+3],33027',
            "    push ax\n    mov al,'!'\n    out 0xe9,al\n    pop ax\n    mov word ptr es:[bx+3],33027")
        driver,_=driverload.build(tmp,fixture)
    source=driverload.program(binary=True)
    scans={'F':0x21,'I':0x17,'R':0x13,'A':0x1e,'X':0x2d}
    keys=''
    for ch in choices:
        keys+=f'mov cx,{scans[ch]*256+ord(ch)}\nmov ah,5\nint 0x16\ntest al,al\njnz failed\n'
    marker='mov bx,word ptr [devhandle]\nmov dx,offset results+16'
    source=source.replace(marker,keys+marker,1)
    source=source.replace('mov bx,word ptr [devhandle]\nmov ah,0x3e','''mov ah,1
int 0x16
pushf
pop dx
and dx,0x40
mov word ptr [results+24],dx
drain_choices:
mov ah,1
int 0x16
jz drained
xor ah,ah
int 0x16
jmp drain_choices
drained:
mov bx,word ptr [devhandle]
mov ah,0x3e''',1)
    if mask is not None:
        source=source.replace('_start:\n','''_start:
mov ax,0x3524
int 0x21
mov word ptr [old_default],bx
mov word ptr [old_default+2],es
mov dx,offset mask_handler
mov ax,0x2524
int 0x21
''',1)
        source+=f'\nmask_handler:\nand ah,0xc7\nor ah,{mask}\nljmp cs:[old_default]\nold_default: .long 0\n'
    (tmp/'default.s').write_text(source)
    subprocess.run(['as','--32','-o',str(tmp/'default.o'),str(tmp/'default.s')],check=True)
    subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'default.bin'),str(tmp/'default.o')],check=True)
    return driver,(tmp/'default.bin').read_bytes()


def interactive_boot(image,expected,choices,commands=(),mask=None,signal=False,
                     extra_image=None,floppy_writable=True,
                     prompt_text='Abort, Retry, Ignore, Fail?',capture_final=False,
                     prompt_anchor='Abort',allowed_choices=None,choice_terminator=None,
                     return_prompt=None,after_prompt_command=None,require_question=True,
                     choice_key_names=None,prompt_sequence=None):
    with tempfile.TemporaryDirectory(prefix='gpldos-default-monitor-') as t:
        tmp=pathlib.Path(t);log=tmp/'debug.log'
        q=subprocess.Popen(['qemu-system-i386','-machine','pc','-accel','tcg','-m','16M',
            '-display','none','-serial','none','-monitor','none','-no-reboot','-boot','a',
            '-qmp','stdio','-drive',f'file={image},format=raw,if=floppy,index=0,readonly={"off" if floppy_writable else "on"}',
            *(['-drive',f'file={extra_image},format=raw,if=floppy,index=1,readonly=on'] if extra_image else []),
            '-debugcon',f'file:{log}'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            json.loads(q.stdout.readline())
            def request(execute,arguments=None):
                payload={'execute':execute}
                if arguments is not None:payload['arguments']=arguments
                q.stdin.write((json.dumps(payload)+'\n').encode());q.stdin.flush()
                while True:
                    reply=json.loads(q.stdout.readline())
                    if 'return' in reply:return reply['return']
                    if 'error' in reply:raise AssertionError(reply)
            request('qmp_capabilities');sent=0;answered=0;screens=[];queues=[];followup_sent=False
            allowed='A'+('R' if mask is None or mask&0x10 else '')+('I' if mask is None or mask&0x20 else '')+('F' if mask is None or mask&8 else '')
            if allowed_choices is not None:allowed=allowed_choices
            if commands:
                deadline=time.monotonic()+12
                while time.monotonic()<deadline:
                    if log.exists() and expected in log.read_bytes():break
                    time.sleep(0.05)
                else:raise AssertionError('native shell did not start')
                from boot import KEYS
                for key in (*commands[0][0],'\n'):
                    request('human-monitor-command',{'command-line':f'sendkey {KEYS.get(key,key)} 1'})
                    time.sleep(0.03)
                expected=commands[0][1]
            deadline=time.monotonic()+15
            while time.monotonic()<deadline:
                output=log.read_bytes() if log.exists() else b''
                if expected in output:
                    assert sent==len(choices),(sent,choices)
                    if capture_final:
                        request('human-monitor-command',{'command-line':f'pmemsave 0xb8000 0xfa0 "{tmp}/vram.bin"'})
                        chars=(tmp/'vram.bin').read_bytes()[::2]
                        screens.append('\n'.join(chars[n:n+80].decode('cp437').rstrip() for n in range(0,len(chars),80)))
                    return output,screens,queues
                reply=request('human-monitor-command',{'command-line':f'pmemsave 0xb8000 0xfa0 "{tmp}/vram.bin"'})
                assert not reply,reply
                chars=(tmp/'vram.bin').read_bytes()[::2]
                screen='\n'.join(chars[n:n+80].decode('cp437').rstrip() for n in range(0,len(chars),80))
                if (after_prompt_command is not None and not followup_sent and sent==len(choices)
                    and return_prompt is not None and screen.rstrip().endswith(return_prompt)):
                    from boot import KEYS
                    for key in (*after_prompt_command,'\n'):
                        request('human-monitor-command',{'command-line':f'sendkey {KEYS.get(key,key)} 1'})
                        time.sleep(0.03)
                    followup_sent=True
                active_text,active_anchor=(prompt_sequence[sent] if prompt_sequence and sent<len(prompt_sequence)
                                            else (prompt_text,prompt_anchor))
                count=(answered+1 if active_text in screen else answered) if prompt_sequence else output.count(b'!') if signal else screen.count(prompt_text)
                if count>answered and sent<len(choices) and active_anchor in screen and (not require_question or '?' in screen):
                    time.sleep(0.1)
                    reply=request('human-monitor-command',{'command-line':f'pmemsave 0x41a 4 "{tmp}/queue.bin"'})
                    assert not reply,reply
                    queues.append((tmp/'queue.bin').read_bytes().hex());screens.append(screen)
                    choice_key = (choice_key_names or {}).get(choices[sent], f'shift-{choices[sent].lower()}')
                    request('human-monitor-command',{'command-line':f'sendkey {choice_key} 1'})
                    if choice_terminator is not None:
                        time.sleep(0.03)
                        request('human-monitor-command',{'command-line':f'sendkey {choice_terminator} 1'})
                    if choices[sent] in allowed:answered+=1
                    sent+=1
                time.sleep(0.05)
            raise AssertionError(('default prompt did not finish',sent,screen,output))
        finally:
            q.terminate();q.communicate(timeout=3)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--package',type=pathlib.Path)
    parser.add_argument('--output',type=pathlib.Path,default=driverload.ROOT/'build/driverdefault-oracle.json')
    args=parser.parse_args()
    rows=[];ordinary_boot=driverload.boot
    with tempfile.TemporaryDirectory(prefix='gpldos-default-error-') as t:
        tmp=pathlib.Path(t)
        cases=[('FF',None,False),('II',None,False),('RFF',None,False),('XFF',None,False),('FII',0x20,False),('RIFF',8,False),('RR',0x10,True)]
        for choices,mask,recover in cases:
            driver,app=build(tmp,choices,mask,recover,signal=True);captures={};details={}
            def boot(image,expected,commands=(),**kwargs):
                output,screens,queues=interactive_boot(image,expected,choices,commands,mask,signal=True)
                details['native' if native else 'reference']={'screens':screens,'keyboard_queues':queues}
                return output
            driverload.boot=boot
            for native in (False,True):
                extra=[]
                if native and args.package:
                    extra=[('KERNEL.SYS',(args.package/'KERNEL.SYS').read_bytes()),('COMMAND.COM',(args.package/'COMMAND.COM').read_bytes())]
                result,output=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS /X:MiXeD Arg\r\n',tmp,driver,app,extra)
                captures['native' if native else 'reference']={'result':result.hex(),'output':output.hex()}
                print(native,choices,'API',result[8:16].hex(),'empty',driverload.word(result,24),'counts',result[164:176].hex(),flush=True)
            ref=bytes.fromhex(captures['reference']['result']);our=bytes.fromhex(captures['native']['result'])
            assert ref[:20]==our[:20],(choices,ref.hex(),our.hex())
            assert ref[24:26]==our[24:26]==bytes([64,0])
            assert ref[164:170]==our[164:170]
            assert ref[172:208]==our[172:208]
            assert captures['reference']['output']==captures['native']['output']==''
            rows.append({'choices':choices,'mask':mask,'recover':recover,**captures,'interaction':details,'driver_sha256':hashlib.sha256(driver).hexdigest(),
                         'probe_sha256':hashlib.sha256(app).hexdigest()})
    driverload.boot=ordinary_boot
    kernel=args.package/'KERNEL.SYS' if args.package else driverload.ROOT/'build/kernel.bin'
    args.output.write_text(json.dumps({'status':'passed','cases':rows,'kernel_sha256':hashlib.sha256(kernel.read_bytes()).hexdigest()},indent=2)+'\n')
