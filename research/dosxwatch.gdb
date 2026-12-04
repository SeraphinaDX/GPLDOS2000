set pagination off
set confirm off
set architecture i386
target remote | python3 tools/gdbpipe.py /tmp/gpldos-gdb
watch *(unsigned int*)0x114ec8
hbreak *0x1128ff
hbreak *0x112921
hbreak *0x2b1c1
python
import gdb
for step in range(100):
    try:
        gdb.execute('continue')
        print('STOP', step, 'CS', gdb.parse_and_eval('$cs'), 'EIP', gdb.parse_and_eval('$eip'), 'SS', gdb.parse_and_eval('$ss'), 'AX', gdb.parse_and_eval('$eax'), 'BX', gdb.parse_and_eval('$ebx'), 'SI', gdb.parse_and_eval('$esi'), 'BP', gdb.parse_and_eval('$ebp'), flush=True)
        gdb.execute('x/hx 0x225da')
        gdb.execute('x/2wx 0x114ec8')
        gdb.execute('disable')
        gdb.execute('stepi')
        gdb.execute('enable')
    except gdb.error as error:
        print(error, flush=True)
        break
end
