# Resident character-driver loading

The kernel now recognizes DEVICE in its streaming CONFIG.SYS parser. This first
implementation loads a flat single-header character SYS file, invokes its strategy
and interrupt entry points with INIT, retains the returned resident memory, and
links the header immediately after NUL. Later drivers precede earlier drivers.
The original IBM runtime artifacts are not modified.

`tests/programs/testdrv.s` is an original GPL fixture, not a disassembly of an IBM
driver. `tests/driverload.py` builds it with GNU binutils and boots it on both PC
DOS 2000 and GPLDOS. The app traverses the public device chain and copies the
fixture's private INIT observations. PC DOS supplies a 24-byte request: length
18h, unit/command and reserved fields initially zero, status initially zero on the
first load (PC DOS retains DONE on a subsequent successful load; GPLDOS clears
the request before INIT), a command-line far
pointer at offset 18, first available drive at 22, and a zero byte at 23. The
filename and arguments are uppercased; DEVICE= is omitted. Pointer values and
entry DS/ES/BX differ between implementations and are not compared as constants.

GPLDOS reads the driver using its ordinary filesystem handles, allocates the
largest available conventional-memory block with system owner 8, and supplies
the allocation end in the INIT end pointer. It checks the returned end against
the allocation, retains enough paragraphs to contain it, and frees the remainder.
Invalid header chains, non-character images, out-of-file entry points, INIT
errors, and invalid returned ends are rejected and the allocation is released.
The loader currently accepts files from 18 through FFF0h bytes; full MZ relocation,
block-driver units, and linked headers within an image still need implementation.
Load errors currently continue configuration without a diagnostic.

The test checks the 24-byte packet structure, exact uppercase argument string,
resident MCB owner/size, and linkage back to built-in devices. A missing file and
an invalid header followed by a valid driver must reuse the same memory address.
Loading through two distinct filenames must retain both drivers in the expected
chain and adjacent MCBs; repeating the shadowed filename retains one instance.
Captures and kernel/fixture hashes are written to build/driverload-results.json.

Installed character devices can now be opened and created by name, with a
shared private/public SFT entry pointing to the actual resident header. Device
header addresses use separate fields from disk sizes and cluster numbers; public
SFT imports must not overwrite those addresses. The loader uses the same device-name lookup as ordinary opens. The oracle
shows that after GLTEST.SYS installs a device named GLTEST, another DEVICE for
GLTEST.SYS does not initialize a second copy. Loading the same driver through a
different filename, GLNEXT.SYS, initializes a second resident copy and links it
before the first. Both cases now have direct native/reference comparisons.

The exact driver and probe run on PC DOS and GPLDOS. A plain 8000h device reports
IOCTL flags 80C0h. A four-byte cooked read returns `A CR` via two one-byte driver
requests. The next read returns `B Ctrl-Z`, including Ctrl-Z, and sets shared EOF;
a following read returns zero without another request. A write of
`A TAB B Ctrl-Z C` returns three bytes via three one-byte requests: TAB is literal
and Ctrl-Z stops the write. Binary mode instead sends a single four-byte read
and a single five-byte write, preserving control bytes. The public position advances by returned byte counts.
For character devices, all three seek origins set the supplied absolute CX:DX
position and return it in DX:AX. Nonzero high-word seek probes then read/write
five bytes and observe public position 00010007h on both systems.
Counts, carry, caller
buffers, request counts, last requested read size and captured written bytes are
compared directly.

With the 0800h open/close attribute, DOS sends commands 13/14 for each handle
reference. The duplicate-handle probe measures two opens and two closes; the
plain 8000h device receives neither notification. Native notification hooks also
cover forced duplication, inheritance and process cleanup, and the focused
oracle verifies ordinary open/create/DUP/close, child inheritance, and automatic
cleanup by running a probe twice while leaving its device handle open. Critical-error and
notification-error policy still need work. Runtime requests use a separate packet
from INIT, and notifications use another packet. General driver reentrancy and
interrupt contracts remain unverified.

Public-SFT probing follows linked tables and selects the DOS-version stride
(53 bytes for the current GPLDOS DOS 3.3 view; 59 for the PC DOS 2000 oracle).
It checks the device pointer and zero disk cluster/size fields. Header attributes
8800h, C000h, A000h and 9000h are visible through IOCTL but do not add those high
bits to the public SFT device flags; the sampled public word remains 00C0h. Replacement
standard devices, full status/IOCTL requests, block/MZ/linked-image loading,
serial/printer I/O, critical errors, DEVICEHIGH, and broader device semantics
remain open. This is not complete DOS driver support or a completed kernel.

The rollback matrix also includes an INIT error status and a returned zero-length
resident region, each followed by a successful load at the original free address.
Focused validation passed: kernel placement limits, 18 FILES oracle comparisons,
five public configuration-state profiles, and the boot/EXEC/memory/filesystem
smoke suite. The full 70-script regression suite passed for the driver-I/O checkpoint before
the readiness extension; `build/device-regression.json` identifies that build.
The readiness extension has separate focused validation.

Installed-device input/output readiness and legacy input status now have direct
reference coverage, including initial custom INT24 handling for readiness
errors. [DRIVER-STATUS.md](DRIVER-STATUS.md) describes the request layouts,
ready/busy/EOF behavior, callback actions, abort cleanup and remaining critical
error work. The earlier device seek probes are now covered by
`tests/driverload.py`, including returned DX and subsequent public position.

Character read/write critical-error handling, partial-transfer retries and
callback/abort busy-state restoration are recorded in
[DRIVER-IO-ERRORS.md](DRIVER-IO-ERRORS.md). Open/close notification error handling, provisional handle visibility and
Abort cleanup now have native/reference coverage in
[DRIVER-NOTIFY.md](DRIVER-NOTIFY.md); broader policy remains incomplete.
