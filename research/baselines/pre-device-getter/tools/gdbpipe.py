# SPDX-License-Identifier: GPL-3.0-only
"""GDB remote stdio bridge to a QEMU pipe chardev (PATH.in/PATH.out)."""
import os
import select
import sys

incoming = os.open(sys.argv[1] + '.out', os.O_RDONLY | os.O_NONBLOCK)
outgoing = os.open(sys.argv[1] + '.in', os.O_WRONLY)
while True:
    ready, _, _ = select.select([0, incoming], [], [])
    for source in ready:
        data = os.read(source, 65536)
        if not data:
            sys.exit(0)
        target = outgoing if source == 0 else 1
        while data:
            data = data[os.write(target, data):]
