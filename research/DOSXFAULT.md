# Windows DOS extender fault investigation

Reproduce after `make all`:

```
python3 tools/winprobe.py --express-setup --writable-destination --follow-media --trace-interrupts
```

The supplied Windows disks remain unchanged. The writable destination and copied
vendor files are disposable test artifacts. This investigation uses local QEMU
runtime evidence, not a REA Evidence record.

After fixing full EXEC environment pathnames and implementing AH=34h, the
installer starts DOSX and KRNL386. It does not finish. The saved exception log
proves protected-mode execution, but does not prove enhanced mode or usable GUI.

In the captured run, the first #GP occurs at DOSX CS=0053h, IP=2B9Ah, linear
001134BAh. The instruction is a 16-bit IRET. The saved RAM shows a zero return
IP and CS at SS:SP=027F:01A6, followed by flags 3246h. The zero CS explains the
immediate IRET fault; it does not by itself explain how the bad frame arose.

The interrupt trace narrows the preceding transition:

- At an INT31 AX=0000h descriptor-allocation request, CX=1; active SS=027Fh
  with base 00027E80h.
- Before the later INT31 AX=0500h memory query, SS still equals 027Fh but has
  base 0003A2C0h. Kernel code subsequently uses SI=027Fh for an allocation.
- At INT31 AX=0501h memory allocation, SS base is 0003A2C0h.
- At INT31 AX=0008h (set segment limit), BX=027Fh and CX:DX=0002:57BFh.
  The active stack still has its old base before entry.
- On IRET, SS=027Fh has base 00126030h and limit 000257BFh. The old stack at
  physical 0003A466h contains return IP=BF0Bh, CS=0307h; the corresponding
  relocated stack at 001261D6h contains zeros for both.

The fault is associated with reloading a changed stack descriptor. Whether the
underlying cause is descriptor allocation/state, earlier register corruption,
or another DOS compatibility assumption remains unproven. Compare a PC DOS
runtime or trace descriptor creation before changing the implementation.

AX=DC44h appears earlier in the Windows kernel's own protected-mode INT21 trace,
so it is not sufficient evidence for a new public DOS API. The native handler
sees a fabricated DOSX transition return address, 2678:0257h in this run.

Saved artifacts: `build/windows-destination.json`, `build/windows-interrupts.log`,
`build/windows-memory.bin` (16 MiB physical RAM), `build/windows-screen.ppm`, and
`build/windows-destination.img`. Memory contains runtime vendor code; it is not
part of the original implementation's GPL grant. Addresses are specific to this
build/run and must be recomputed after layout changes.

## Descriptor watch trace

`tools/gdbpipe.py` bridges GDB's remote stdio to QEMU pipe chardev FIFOs. Unix
socket binding is unavailable in this sandbox. Start the probe with
`--gdb-pipe /tmp/gpldos-gdb`, then run
`gdb -q -batch -x research/dosxwatch.gdb` from the repository root. The script's
physical addresses match the recorded build only. It handles QEMU reporting
protected-mode EIP offsets separately from linear breakpoint addresses.

`build/windows-descriptors.log` rules out the initial free-list collision
hypothesis. The final observed one-descriptor allocation takes free entry 0338h,
returns AX=033Ch inside DOSX, and returns AX=033Fh to the Windows caller (RPL 3).
The free head advances to 0340h. Windows itself later writes the base of existing
selector 027Fh through its own LDT-editing helper at CS=0307h, IP=22B5h. This is
stronger evidence than inferring the allocation result from the later SI value.

The NetWare connection query AH=DCh now returns AL=0, as verified against PC DOS
and RBIL. It removes that unsupported marker but leaves the same IRET fault.
`--reference-boot` is a diagnostic comparison using a disposable PC DOS boot
copy and a partitioned C: volume. It writes separately named reference artifacts
and cannot establish acceptance of the original GPLDOS implementation.

## Load layout finding

The PC DOS reference reaches the graphical Setup registration screen, captured
in `build/windows-reference-screen.ppm`. Its early heap selector is 0277h, while
the active stack is 027Fh. GPLDOS's old layout used 027Fh for both. Comparing the
real-mode allocation and the KRNL386 MZ header exposed the missing `/HIGH`
request (both extra-memory fields zero). The native loader now implements that
layout, with a shared partial-page MZ placement oracle. The initial placement
fix gets past the old IRET fault. Treat the later current-state capture as the
authority for the next startup issue; the old fault addresses and watch script
are historical and will need recalculation after the placement change.

## Current next issue: SFT chain

The exact `/HIGH` implementation passes the shared PC DOS placement oracle and
eliminates the IRET fault. The subsequent native capture stays at “Please wait
while Windows for Workgroups 3.11 starts.” BOOTLOG.TXT contains only `[boot]`.
CPU/INT31 traces show a tight loop in Windows code at CS=037Fh, IP=BC49h/BC51h,
repeatedly setting a selector base and limit. Caller BB68h invokes AH=52h, reads
the SFT pointer at list-of-lists offset 04h, and walks linked SFT blocks until a
FFFFh end marker while summing their entry counts.

GPLDOS currently publishes FFFF:FFFF as the unavailable DOS-format SFT pointer
(`src/system.inc`). Windows dereferences it rather than checking pointer
availability, eventually following a zero pointer indefinitely. This is not a
new DPMI failure. The next implementation must publish a valid DOS-format SFT
chain coherent with actual handles and file metadata. A dummy empty table would
not establish file-handle compatibility. The native screenshot remains the text
startup-wait screen; only the PC DOS reference reached graphical registration.

Large completed QEMU interrupt logs have been losslessly compressed as `.log.gz`.
The harness now bounds new interrupt logging to about 64 MiB during media-following
and records when it disables logging. Debug FIFO paths reject non-FIFO files.
