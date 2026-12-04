# Writable floppy filesystem and block I/O

The supported 1.44 MiB FAT12 A:/B: profiles now use BIOS CHS writes. C: retains
its FAT12/FAT16 EDD path. Create, write/truncate, attributes, timestamps, directory
creation/growth/removal, file moves and directory renames use the selected drive
rather than an unconditional C: restriction. Current-directory and CDS updates
are also drive-specific. FAT changes invalidate the exposed free-count caches.

Media protection comes from the BIOS/backend. A write-protected medium returns
DOS error 19; opening a non-read-only file for writing is not by itself a disk
write. Source/reference media in the harness stay protected unless a disposable
copy is explicitly opened writable. Completed shared probes still run on PC DOS
copies; supplied inputs are checked unchanged.

Every newly selected/reset volume is BPB-validated before its FAT is interpreted.
Unsupported profiles are rejected before mutation. This does not yet generalize
the CHS mapper to other floppy sizes. BIOS failures invalidate FAT/sector caches;
reloading a volume clears aborted dirty-cache state. On a protected write/truncate
failure, handle metadata is refreshed from disk before being exported through
the SFT, preventing an unsuccessful truncate from advertising a zero-sized file.

## Block driver

Driver requests 8 and 9 now perform writes and read-after-write verification.
Transfers use a kernel bounce buffer, preserve the caller's direction flag,
validate packet size/buffer windows/units/sector bounds, and report completed
sectors on partial failure. Read-back comparison failure returns the CRC error.
The protocol follows Microsoft's [MS-DOS Encyclopedia, device-driver request
functions](https://www.pcjs.org/documents/books/mspl13/msdos/encyclopedia/section2/).

The block driver still lacks other required requests and full installation/media
management. These write paths do not establish a complete DOS block driver.

## Validation

`tests/floppywrites.py` boots disposable media with explicit QEMU backend flags.
It exercises writable A:, writable B: alongside protected A: and writable C:,
then reboots and verifies persistence. It reuses the independently authored
WRTTEST, DIRGROW and DIRREN probes, whose normal DOS behavior also has PC DOS
comparison tests. The tests cover the 72 KiB write workload, truncation, zeroed
gaps, timestamps, directory growth/removal/rename, allocation counts, FAT mirrors,
open descendants and repeated drive/FAT switching.

The native WPROTECT probe checks error 19 for protected data writes, truncation,
creation, MKDIR/RMDIR, file rename/delete, attributes and timestamp updates. It
then checks readable payload, free space and public SFT size/cluster consistency.
Entire protected images must remain byte-identical. The unsupported-BPB case
also remains byte-identical, and subsequent A: file I/O must work.

The native DSKWRITE probe obtains the public DPB, device header and SFT. It tests
verified sector writes through the actual strategy/interrupt pointers, visibility
through an existing file handle, last-sector partial completion, invalid units,
short packets, segment-window rejection and direction-flag preservation. It is
specific to the native DOS 3.3 structure layout and is not run on the vendor DOS
kernel. Independent host inspection verifies the resulting RAW.DAT payload,
last-sector data, allocation counts and FAT mirrors on B:/C:.

`build/floppy-write-results.json` records executable/boot hashes, emulator policy,
consoles and image hashes. `make test reference-test` includes these native cases
and the existing shared PC DOS probes.

## Remaining foundation work

Automatic PC/AT change-line detection and stale-handle/search rejection now have
[a separate swap probe](MEDIA.md). Broader floppy geometries, partition handling,
and INT 24h callbacks remain incomplete. [Media Check/Build BPB](BPB.md)
now have direct driver and hot-swap coverage.
