# System File Table and handle coherence

GPLDOS publishes a DOS 3.3-format SFT through AH=52h, list-of-lists offset 04h.
The table has a real FFFFh end marker and a configured FILES count of 8..255
records, each 53 bytes. It is published at segment 0200h rather than inside the
kernel code segment. The JFT bytes index those same slots, backed by up to 255
private records; FFh stays invalid. See [FILES.md](FILES.md) for the layout,
standard-handle sharing, memory bounds and exact capacity/exhaustion evidence.
The layout follows [RBIL's DOS 3.1–3.3 SFT table](https://fd.lod.bz/rbil/interrup/dos_kernel/2152.html).

The public records reflect reference counts, open modes, attributes, device/drive
classification, DPB or device-header pointers, first cluster, packed timestamp,
size, position, directory location, filename, owner PSP and the last accessed
cluster. Sharing-related fields remain zero because sharing is not implemented.

The kernel imports DOS-owned mutable fields at INT21 entry and publishes its
changes on return. Successful EXEC also publishes inheritance before transferring
control; termination publishes the remaining parent's references. Direct edits
to the public position field affect subsequent handle reads. This is tested
behavior, not a claim that arbitrary edits to every SFT field are supported.
Names and timestamps are initialized when a slot is opened; handle timestamp
queries/updates and metadata refresh keep the corresponding public time current.

NUL, CON, AUX and PRN have named, linked device headers. The SFT device pointers
refer to these headers, and the list of lists exposes the CON header. CON handles
still use the existing BIOS console paths; direct driver requests support basic
raw read/write and a limited set of status commands. AUX/PRN data requests return
an explicit unsupported-command status. Flat character DEVICE loading and initial installed-device handle routing now
have direct oracle coverage; see [DEVICE.md](DEVICE.md). Complete console/IOCTL
semantics, serial/printer I/O and CLOCK$ remain foundation work.

## Shared validation

`make test` runs `tests/sfts.py`. The exact SFTTEST.COM binary runs under GPLDOS
and a disposable PC DOS boot copy with FILES=128. The development GPLDOS image
now supplies FILES=128 through its own CONFIG.SYS; the absent-file default is 8. The independent probe obtains
pointers using DOS calls and PSP layouts; it imports no kernel symbols. It checks:

- JFT-to-SFT lookup through the linked table, live file metadata and timestamps.
- Duplicate aliases, shared positions, direct SFT position changes and closing.
- Reference counts while a child inherits two aliases, and reclamation on exit.
- At least 110 simultaneous opens, exhaustion with DOS error 4, closing all handles
  and successful subsequent process execution.
- NUL/CON header names and calls through their real strategy/interrupt addresses.

The PC DOS device reference establishes that a successful raw NUL read packet
leaves its requested count unchanged. DOS handle-level NUL reads return EOF
separately. Driver status checks use the defined done/error bits; the low status
byte is not assumed zero on successful PC DOS CON writes.

`build/sft-results.json` records binary and source-media hashes, emulator settings
and both consoles. The source boot images are checked unchanged. Existing
filesystem, process, JFT, system-variable, write and rename tests remain necessary
regressions. This work does not complete the file/device subsystem: configurable
or external SFT expansion, sharing/locking, installed devices and other gates in
[FOUNDATION.md](FOUNDATION.md) remain open. No Windows acceptance run substitutes
for those gates.

CON/NUL mode and EOF flags now have direct reference coverage in
`tests/nulmode.py`; IOCTL returns the public entry flags OR 8000h, while the
public entry retains its low flags without that IOCTL attribute bit. Ordinary
NUL EOF and CON Ctrl-Z/NUL-mode reads clear bit 40h; zero-length NUL reads do
not. See [CONSOLE.md](CONSOLE.md) for the tested scope and remaining device work.
