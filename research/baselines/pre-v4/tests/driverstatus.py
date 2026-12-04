# SPDX-License-Identifier: GPL-3.0-only
"""Compare character-driver readiness and legacy input status with PC DOS."""
import argparse
import pathlib
import tempfile
import subprocess
import hashlib
import json
import driverload


def program(binary=False,legacy=False):
    source=driverload.program()
    start=source.index('mov bx,ax\nmov ax,0x4400')
    end=source.index('copied:',start)
    calls=''
    if legacy:
        calls+='''xor bx,bx
mov ah,0x45
int 0x21
jc failed
mov word ptr [saved_input],ax
mov bx,word ptr [devhandle]
xor cx,cx
mov ah,0x46
int 0x21
jc failed
'''
    if binary:
        calls+='mov bx,word ptr [devhandle]\nmov dx,0xe0\nmov ax,0x4401\nint 0x21\n'
    for index,kind in enumerate(('input','output','read','input','read','input','output','flags')):
        calls+='mov bx,word ptr [devhandle]\n'
        if kind=='read':
            calls+='mov dx,offset read_buffer\nmov cx,4\nmov ah,0x3f\n'
        else:
            ax={'input':0x0b00 if legacy else 0x4406,'output':0x4407,'flags':0x4400}[kind]
            calls+=f'mov ax,{ax}\n'
        calls+='stc\nint 0x21\n'
        calls+=f'mov word ptr [results+{index*4}],'+('dx' if kind=='flags' else 'ax')+'\n'
        calls+='pushf\npop dx\nand dx,1\n'
        calls+=f'mov word ptr [results+{index*4+2}],dx\n'
    calls+='mov bx,word ptr [devhandle]\nmov ah,0x3e\nint 0x21\n'
    if legacy:
        calls+='''mov bx,word ptr [saved_input]
xor cx,cx
mov ah,0x46
int 0x21
jc failed
mov ah,0x3e
int 0x21
'''
    return (source[:start]+calls+source[end:]).replace('payload: .byte 65,9,66,26,67',
                                                                  'saved_input: .word 0\nread_buffer: .space 4\npayload: .byte 65,9,66,26,67')


def build(tmp,binary=False,busy=False,legacy=False):
    source=(driverload.ROOT/'tests/programs/testdrv.s').read_text()
    source=source.replace('    mov al,byte ptr es:[bx+2]','''    mov al,byte ptr es:[bx+2]
    cmp al,5
    je snapshot_peek
    cmp al,10
    jne snapshot_end
    mov di,offset info+50
    jmp snapshot_packet
snapshot_peek:
    mov di,offset info+36
snapshot_packet:
    xor si,si
    mov cx,14
snapshot_byte:
    mov al,byte ptr es:[bx+si]
    mov byte ptr cs:[di],al
    inc si
    inc di
    loop snapshot_byte
snapshot_end:
    mov al,byte ptr es:[bx+2]''')
    source=source.replace('\npeek:\n','\npeek:\n    inc word ptr cs:[info+136]\n')
    source=source.replace('    cmp al,10\n    je okay','    cmp al,10\n    je output_status')
    # A dedicated label avoids counting other successful requests as status calls.
    source=source.replace('okay:\n', '    jmp okay\noutput_status:\n    inc word ptr cs:[info+138]\nokay:\n',1)
    if busy:
        source=source.replace('    jmp okay\nflush:', '    mov word ptr es:[bx+3],0x0300\n    jmp done\nflush:')
        source=source.replace('output_status:\n    inc word ptr cs:[info+138]\nokay:',
                              'output_status:\n    inc word ptr cs:[info+138]\n    mov word ptr es:[bx+3],0x0300\n    jmp done\nokay:')
    driver,_=driverload.build(tmp,source)
    (tmp/'status.s').write_text(program(binary,legacy))
    subprocess.run(['as','--32','-o',str(tmp/'status.o'),str(tmp/'status.s')],check=True)
    subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'status.bin'),str(tmp/'status.o')],check=True)
    return driver,(tmp/'status.bin').read_bytes()


def expected_prefix(binary,busy,legacy=False):
    ready=0 if busy else 0xff
    count=4 if binary else 2
    middle=67 if binary else 66
    final=66 if binary else 67
    values=((11 if legacy else 65)*256+ready,256+ready,count,
            (11 if legacy else middle)*256+ready,count,
            (11 if legacy else final)*256+ready,256+ready,0x80e0 if binary else 0x8080)
    return b''.join(value.to_bytes(2,'little')+int(legacy and i in (0,3,5)).to_bytes(2,'little')
                    for i,value in enumerate(values))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--kernel',type=pathlib.Path)
    parser.add_argument('--oracle-only',action='store_true')
    args=parser.parse_args()
    rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-driver-status-') as t:
        tmp=pathlib.Path(t)
        for legacy in (False,True):
            for binary in (False,True):
                for busy in (False,True):
                    driver,probe=build(tmp,binary,busy,legacy)
                    config=b'DEVICE=A:\\GLTEST.SYS /X:MiXeD Arg\r\n'
                    result,echo=driverload.run(False,config,tmp,driver,probe)
                    assert result[:32]==expected_prefix(binary,busy,legacy), result.hex()
                    assert echo==b''
                    assert result[68:82]==bytes([14,0,5])+bytes(11)
                    assert result[82:96]==bytes([13,0,10])+bytes(11)
                    counts=(2 if binary else 4,0,3,2,4 if binary else 1,0)
                    assert result[164:176]==b''.join(n.to_bytes(2,'little') for n in counts)
                    row={'legacy':legacy,'binary':binary,'busy':busy,'reference':result.hex(),
                         'driver_sha256':hashlib.sha256(driver).hexdigest(),
                         'probe_sha256':hashlib.sha256(probe).hexdigest()}
                    if not args.oracle_only:
                        extra=[('KERNEL.SYS',args.kernel.read_bytes())] if args.kernel else ()
                        actual,output=driverload.run(True,config,tmp,driver,probe,extra)
                        assert actual[:32]==result[:32], (actual.hex(),result.hex())
                        assert actual[68:96]==result[68:96]
                        assert actual[164:176]==result[164:176]
                        assert output==echo
                        row['native']=actual.hex()
                    rows.append(row)
                    print('PASS: legacy',legacy,'binary',binary,'busy',busy,'readiness/peek/count/EOF/request layout')
    report={'cases':rows,'kernel_sha256':None if args.oracle_only else hashlib.sha256(
        (args.kernel or driverload.ROOT/'build/kernel.bin').read_bytes()).hexdigest()}
    (driverload.ROOT/'build/driverstatus-results.json').write_text(json.dumps(report,indent=2)+'\n')
