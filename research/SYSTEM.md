# System queries, drives and conventional memory

## Current default version report

The PROMPT integration supersedes the original3.30/FF version choice below:
AH30 now returns AX7,BX0,CX0, andAX3306 returns BX7,DX1 while preserving AX/CX,
matching three direct native calls. SETVER/OEM/serial/HMA variants remain open.
See [PROMPT.md](PROMPT.md) for the saved-decompilation review, native evidence,
validation and limitations. This default report does not establish full DOS7
compatibility. The following early-stage service descriptions are historical.

## Original services and limits

- AH=30h returns AX=1E03h (DOS 3.30 compatibility), BX=FF00h and CX=0. The native
  product remains GPLDOS 0.1; the compatibility report is provisional and does
  not imply that all DOS services exist.
- AH=19h/0Eh get/select A: or B:. Each drive currently has only its root directory;
  AH=47h returns that empty relative path, and rejects letters beyond A:/B:.
  Explicit drive prefixes do not change the current drive.
- AH=33h gets/sets the break-check flag. This implements flag state, not complete
  Ctrl-C checking or interruption semantics.
- AH=1Ah/2Fh set/get the current DTA pointer. EXEC starts children with PSP:0080h.
  PC DOS reference execution leaves a child-selected DTA active after termination;
  the kernel now matches that observation, and the parent probe restores its own
  DTA explicitly. The initial save/restore assumption was rejected by the oracle.

The read-only FAT12 layer selects A:/B: when resolving a path and when reading
an existing handle, reloading the appropriate FAT and invalidating the sector
cache on a drive switch. A failed drive selection also invalidates cached state,
so subsequent reads on the other drive can recover. Both media must currently
use standard 1.44 MB geometry; hard disks and other FAT layouts are not supported.

The conventional-memory arena starts at segment 2000h and ends at the BIOS limit,
capped at A000h to exclude video memory. Startup checks insufficient base memory.
Each child environment is now a separate MCB allocation owned by the child PSP,
allocated before choosing the program block and released on failed load or
termination. The root shell's small environment is reserved below the kernel.
This removes the prior 320 KB cap and fixed per-depth environment area.

## Verification

`SYSQUERY.COM` and `SYSCHILD.COM` exercise version layout, root/current-drive
queries, invalid-drive handling, break-flag state, default/set DTA behavior and
child/parent DTA lifetime. The exact same binaries pass on the supplied PC DOS
reference and GPLDOS. They check a valid DOS version layout rather than requiring
both products to claim the same version. The main process probe also verifies
that the child's environment has an MCB owned by that child's PSP.

`tests/volumes.py` mounts different file content and FAT layouts on two drives.
It checks interleaved handles, reads across 64 KB, relative/explicit path selection,
and recovery of an A: handle after an absent B: returns an I/O error. This is a
native two-drive test, separate from the single-drive PC DOS oracle. Existing
memory and malformed-EXE probes continue to check reclamation and rollback,
including the newly allocated environment blocks.

Run `make test reference-test`. Query/interface references are Microsoft's
[MS-DOS system-call documentation](https://www.pcjs.org/documents/books/mspl13/msdos/encyclopedia/section5/);
DTA termination behavior above is specifically a runtime observation of the
supplied PC DOS version, not a claim about every DOS implementation.

## BIOS console input

AH=01h/06h/07h/08h/0Ah/0Bh/0Ch now have a shared `CONSOLE.COM` probe.
The identical binary passes on GPLDOS and PC DOS using BIOS AH=05h to seed
keystrokes, avoiding host keyboard timing. It checks echoed and unechoed reads,
nonblocking ZF results, input availability, a two-call F1 sequence, flush followed
by a nonblocking read, backspace editing, capacity including the final CR, and
a zero-capacity buffer that remains untouched. The native harness also checks
BEL output when the line fills. Queue head/tail flushing preserves interrupt
flags and excludes keyboard interrupts during the update.

These are BIOS-backed console services. Redirection, Ctrl-C/INT 23h dispatch,
full DOS line editing/recall, and extended keys within buffered lines remain
unfinished. This probe does not establish those behaviors. The API contract is
from Microsoft's [MS-DOS Encyclopedia system-call reference](https://www.pcjs.org/documents/books/mspl13/msdos/encyclopedia/section5/).

AH=52h now has an initial list-of-lists implementation and shared reference probe;
see [SYSVARS.md](SYSVARS.md) for the supported fields and limits.

### InDOS state (AH=34h)

AH=34h returns ES:BX to a stable byte with a preceding critical-error byte,
following the DOS 3.x layout described in [RBIL](https://fd.lod.bz/rbil/interrup/dos_kernel/2134.html).
INT21 entry increments the busy count; normal return decrements it. Successful
EXEC drops its count before transferring to the child, and the child's exit
balances its own call while resuming the suspended parent. INT24 callbacks are
still unsupported; the critical-error byte stays clear.

`tests/indos.py` runs the identical original INDOST.COM under native and PC DOS.
It checks idle state, hooks INT10 to observe a nonzero busy count during DOS
character output, restores the vector, and checks idle state again. Both pass.

### No NetWare connection (AH=DCh)

Windows KRNL386 queries AH=DCh and saves AL as its NetWare connection state.
GPLDOS now returns AL=0 for the absent redirector, preserving AH. The shared
FCBTEST binary also checks this query; PC DOS and GPLDOS both pass. This is the
absent-service response described by [RBIL](https://delorie.com/djgpp/doc/rbinter/id/10/34.html),
not an implementation of NetWare networking.

AH=33h get/set/exchange has direct AX/DX/carry reference coverage in
`tests/breakmode.py`: valid requests preserve carry, setters normalize and return
DL's low bit, and exchange returns the previous state. CONFIG.SYS BREAK ON/OFF
now supplies the boot setting; [CONFIG.md](CONFIG.md) records the initial grammar
and actual extended-polling evidence. Full startup/driver semantics remain open.
