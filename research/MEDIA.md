# Removable-media change handling

GPLDOS checks the PC/AT floppy controller's disk-change line before selecting
A: or B:, including the already-loaded-drive fast path. It preserves the DOR
motor/drive selection around the sample. A change invalidates the shared FAT and
sector caches, resets that drive's CWD/CDS to the root, and advances its search
generation. The next selection steps to cylinder 1 through a BIOS read to clear the latch,
then reads and validates the replacement BPB and FAT.

BIOS INT 13h AH=16h alone cannot implement this on the current emulator: SeaBIOS
returns DISK_RET_ECHANGED unconditionally for floppies. This is visible in
[SeaBIOS disk_1316](https://github.com/qemu/seabios/blob/master/src/disk.c).
The controller path is specific to the supported PC/AT hardware profile; it is
not evidence for USB floppy emulation, other controllers or all physical PCs.

Open SFTs on the removed disk are marked stale. Reads, writes, seeks, timestamps
and commits reject them with DOS error 34 (wrong disk). Closing and reopening is
required; reinserting the old disk does not revive the old handle. Duplicated or
inherited JFT entries share the stale SFT. A search begun on an older generation
returns error 18 from Find Next. These are explicit native policies, not a claim
that DOS critical-error/retry behavior has been reproduced. INT 24h callbacks,
volume identity and restoration of handles after reinsertion remain unfinished.
Direct edits to public DOS tables and generation wrap are not covered here.

`tests/media.py` runs `MEDIA.COM` on a disposable boot disk and swaps B: through
QMP while the COM program waits for a key. It never issues DOS disk reset or
reboots. The initial and replacement TEST.DAT files use different FAT clusters
and contents. The probe keeps an old handle, a search and a non-root CWD across
the swap, checks rejection of stale read/write/timestamp/commit operations, then
opens and writes the replacement through its reset relative path. It next swaps
to an unsupported BPB (error 30), then back to the modified disk protected
against writes (read succeeds, write returns 19).

Host checks require the old, invalid and boot images to remain byte-identical,
and require exactly the intended single data byte to change on the replacement.
`build/media-results.json` records the boot/program hashes and console. This is
a native QEMU regression, not a PC DOS comparison or REA Evidence. Automated
hot-swap coverage currently exercises B:; normal boot and writable A: regressions
exercise the shared selection and I/O paths but do not prove hot-swapping A:.

[Block-driver Media Check/Build BPB requests](BPB.md) now have direct tests.
Media removal with no replacement,
search-generation wrap, swaps during an individual operation, other geometries,
and filesystem recovery after interrupted writes remain separate work.

The cross-drive BPB work also fixed an overrun in the original stale-SFT scan;
see [BPB.md](BPB.md) for the observed assembler encoding and correction.
