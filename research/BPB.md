# Block-driver Media Check and Build BPB

The original BIOS block driver now accepts request commands 1 and 2 alongside
its read/write/verify requests. The packet layouts and IBM-format buffer rule
come from the Microsoft MS-DOS Encyclopedia, Section II, Article 15,
[Figures 15-5/15-6 and Table 15-4](https://www.pcjs.org/documents/books/mspl13/msdos/encyclopedia/section2/).
Media Check returns its byte at offset 14; Build BPB returns a far pointer at
18. Their minimum packet lengths are 15 and 22 bytes respectively.

Media Check samples the supported PC/AT change line. A change stays pending
until a successful Build BPB, including across intervening filesystem reads.
It returns FFh for pending changes or a mismatched input media descriptor, and
01h otherwise. Initial state is pending on each unit. No optional volume-label
or open/close protocol is advertised. Critical errors are still separate work.

Build BPB forces a volume reload, validates the boot BPB and FAT access, and
copies the 25-byte BPB into a separate resident buffer for each unit. Those
addresses survive other drive selections and disk I/O; successful rebuilds on
the same unit update its buffer. Failed rebuilds leave the caller's output
pointer and the resident BPB untouched, with the change still pending. Invalid
profiles return driver status 8107h; BIOS read errors return 810Bh. Caller FAT
buffers remain untouched. Short packets return 8105h and invalid units 8101h;
these requests do not use the read/write transfer-count completion path.
Direct requests invalidate shared filesystem read caches on return.

The change latch needs a head step, not merely another track-zero read.
After detecting a change, selection now reads cylinder 1 through the BIOS
before returning to the boot sector. This uses the supported 18-sector,
two-head profile; it does not establish support for other geometries.

The new cross-drive probe also exposed a bug in the preceding media work.
`mov cx, SFT_COUNT` appeared before the equate definition, so GNU as encoded a
memory read from DS:0080h instead of the intended immediate 128. The resulting
scan could overwrite kernel code beyond the SFT. A QEMU/GDB hardware watchpoint
caught a driver instruction changing from 26h to 01h in that scan with CX=BE4Fh.
The source now forces an immediate with `OFFSET SFT_COUNT`; disassembly confirms
`B9 80 00`. This was local source debugging, not REA Evidence.

## Validation

`tests/bpbs.py` injects `BPBTEST.COM` into disposable boot copies and invokes the
native DOS 3.3 driver through its DPB pointer. Four runs cover A:/B:, FAT12 C:,
24 MiB FAT16 C:, invalid B: and absent B:. It compares every returned BPB byte,
checks A:'s resident pointer after B:/C: selections, wrong-descriptor reports,
short packets, bad units, unknown requests, preserved DF and the untouched
caller buffer. FILEIO runs after each probe to verify normal DOS access still
works. All images, including the writable disposable IDE backend, must remain
byte-identical. Results and hashes are in `build/bpb-results.json`.

`tests/media.py` also now calls the driver while B: is swapped under a running
program: repeated changed reports, successful rebuild/unchanged, invalid-profile
failure without acknowledgement, and recovery to protected valid media. Its
existing stale-handle/search, CWD and single-byte persistence assertions remain.
These are native tests; no vendor-driver comparison is claimed. Existing PC DOS
comparisons remain regression evidence for the shared DOS API probes only.

INT 24h callbacks/retry/abort, removal without replacement beyond the read-error
case, restoring old handles after reinsertion, other controller profiles,
partitions and broader disk formats remain unfinished.
