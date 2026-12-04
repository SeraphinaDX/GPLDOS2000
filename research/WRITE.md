# Initial writable C: and directory lifecycle

The kernel can now map an explicitly attached EDD hard disk (BIOS 80h) to C:.
The original stage used an unpartitioned 1.44 MB FAT12 test volume.
[BIGDISK.md](BIGDISK.md) records its expansion to a 24 MiB FAT16 destination;
partition discovery remains unfinished. Boot BPB fields are validated before
loading its FAT. A:/B: can now be writable on disposable media; see [FLOPPYWRITE.md](FLOPPYWRITE.md). C: I/O uses BIOS
extended reads/writes through a disk-address packet; existing floppy reads retain
their CHS path. DPBs, CDS records, drive counts and removable/fixed queries include
C: when that BIOS disk is present.

AH=39h creates directories on C:. It finds a vacant parent entry and free FAT12
cluster, initializes the directory, writes both FAT copies, and publishes the
parent entry. The new `.` entry refers to the directory itself and `..` refers
to its parent (zero for the root). The representation follows Microsoft's
[FAT directory specification](https://www.pcjs.org/documents/papers/microsoft/MS_FAT_OVERVIEW_103-2000-12-06.pdf).

Paths now have per-drive current directories, nested directory lookup, lexical
`.`/`..` normalization and a 63-character canonical-path limit. AH=3Bh/47h update
and report the selected drive's current directory without changing the default
drive. File lookup, attributes and DTA searches resolve parent directory chains;
search state saves the parent cluster as well as its original drive. AH=36h
counts real free FAT entries and returns sectors/cluster, free clusters, bytes
per sector and total clusters; invalid media returns AX=FFFFh.

AH=59h reports the most recently recorded DOS CF error, with an initial
class/action/locus mapping for missing paths, access, memory and media failures.
It does not reproduce every PC DOS extended-error classification. These service
interfaces follow Microsoft's [MS-DOS system-call reference](https://www.pcjs.org/documents/books/mspl13/msdos/encyclopedia/section5/).

## Verification and reproduction

Run `make test reference-test`. `tests/mkdirs.py` creates disposable C: volumes
from the original GPLDOS boot sector, boots the real kernel and runs
`MKDTEST.COM`. The test creates WTROOT and WTROOT/CHILD, checks attributes and
current-directory text, searches within WTROOT, verifies duplicate/missing-parent
errors through AH=59h, and checks that free space decreases by exactly two
clusters. Independent host inspection verifies both FAT copies, both allocated
clusters, the parent directory entries and `.`/`..` cluster links. A second boot
finds the same directories; its verify pass leaves the image byte-identical.

The same executable runs against PC DOS on an explicitly writable temporary A:
copy, using a drive argument rather than importing kernel symbols. The source
PC DOS image stays unchanged. This compares directory APIs and on-disk results;
it does not establish that PC DOS would mount GPLDOS's unpartitioned C: layout.

Other checks reject writes to native A:, reject directory creation on a full C:
without changing its bytes, and run existing A: handle I/O after C: operations.
`build/mkdir-results.json` records probe/source hashes, cluster numbers and console
results. `tools/mkvol.py OUTPUT.IMG` now creates a fresh 24 MiB FAT16 volume and refuses to
overwrite an existing file. It is a host investigation tool, not a new dependency
of `BUILD.BAT`.

## Limits

Ordinary file creation/writes now have the probes in [FILEWRITE.md](FILEWRITE.md).
Closed-file deletion/rename now have the probes in [RENAME.md](RENAME.md).
Directory removal and parent-directory chain growth are now tested in
[DIRGROW.md](DIRGROW.md). Partitioned volumes remain
unfinished.
New directory timestamps are currently zero. Existing directory chains are
bounded when read; full subdirectories can now grow, while root capacity stays fixed.
Lexical normalization and the current parser do not establish every DOS
path/error edge case. Free-cluster counts are recomputed, not trusted after writes.

The no-mutation checks cover read-only policy and full-disk preflight failures.
Partial device-write failures and interruption between FAT copies or parent
publication are not transactionally rolled back; crash recovery is unverified.
The public block-device request header now supports read/write/verify requests; C: directory writes use the filesystem's EDD path directly.

## Windows observation

Run:

```sh
python3 tools/winprobe.py --express-setup --writable-destination
```

The harness keeps GPLDOS A: and supplied Windows B: read-only and attaches a
fresh temporary writable C: (now 24 MiB FAT16; see [BIGDISK.md](BIGDISK.md)). It saves `build/windows-destination.json` and the
post-run destination snapshot `build/windows-destination.img`, with before/after
hashes. Only observed welcome/Express-selection screens authorize its simulated
ENTER keys; if those screens are absent it records the capture without advancing.

The original small-volume run reached an insufficient-disk-space dialog requiring
14,000,000 bytes. The 24 MiB destination now passes that check and reaches copying.
The snapshot is an investigation artifact, not a successful Windows installation.
Directory growth/removal are now tested; general disk layouts remain storage requirements; XMS/A20 and enhanced-mode acceptance remain unverified.
