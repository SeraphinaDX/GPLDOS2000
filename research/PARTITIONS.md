# Primary partitions on the first BIOS hard disk

GPLDOS can now mount its supported FAT12/16 volume profiles inside a primary
MBR partition on BIOS drive 80h. Filesystem and DOS block-driver sectors stay
relative to the volume; the EDD read/write path adds a 32-bit partition base to
every transfer. The disk address packet is rewritten completely for each
operation, including its high LBA dword. General registers are preserved with
PUSHAD/POPAD in the EDD path. A base above sector 65535 therefore does not wrap
into the MBR or an earlier part of the disk.

Boot-time discovery first checks for a supported unpartitioned volume,
preserving the development-image format as C:. Otherwise it checks the MBR
signature and scans four entries for type 01h, 04h or 06h. Unsupported types are
skipped. A candidate needs boot indicator 00h/80h, nonzero start/count and no
32-bit extent overflow. The first active supported candidate becomes C:; if none
is active, the first supported table entry becomes C:. With no extended container, remaining supported
primaries follow in table order as D: through F:. Type-05 logical volumes now
come before those remaining primaries; see [LOGICAL.md](LOGICAL.md). Both-active and reversed-table
cases have direct reference coverage. Type 0Eh remains skipped: the supplied PC
DOS runtime did not expose the tested valid FAT16 partition of that type, while
the same layout with type 06h mounted successfully.

Every selected volume must have a supported BPB, fit its declared extent and
agree with its partition type's FAT width before its FAT is loaded. Each drive
has a resident base/size/type mapping. Selection reloads that drive's BPB and
FAT, with EDD using the selected base for every transfer. Failed BPB/FAT loads do
not become a loaded cache. Partition maps currently remain fixed until reboot.

DPB, CDS/current-directory, media-state and resident BPB storage now have 26
slots. The exposed DPB chain, block-driver units and namespace count are built
from discovered volumes. Public SFT disk pointers use each handle's actual drive
index, rather than mapping every hard-disk file to C:'s DPB. Free-space cache
invalidation targets the selected volume. IOCTL 4408h reports every exposed
hard-disk volume as non-removable. The present discovery path still covers only
four primary entries and one type-05 EBR chain on BIOS drive 80h, rather than
multiple physical disks.

FAT12 hard-disk volumes accept media F0h or F8h and BPB geometry within 1..63 sectors/track and
1..256 heads. EDD addresses do not use that geometry. Its other BPB fields still
use the existing 1.44 MiB profile. The PC DOS FAT12 partition fixture uses F8h,
63 sectors/track, 16 heads and OEM text `GPL  3.3`. Floppy validation remains the
existing F0h, 18-sector/two-head profile. FAT16 retains the existing 24 MiB,
four-sector-cluster profile. DPB media information follows the selected BPB.

## Evidence

`tests/partitions.py` runs the same original WRTTEST.COM on GPLDOS and PC DOS.
It creates, writes more than 64 KiB, seeks, duplicates handles, truncates, extends,
sets a timestamp, closes and reads the resulting files. A second boot verifies
persistence without changing the hard disk. Independent host inspection checks
content, timestamps, FAT mirrors and allocation, plus byte-for-byte preservation
of the MBR, sectors preceding the volume and trailing sectors. Source boot
images remain unchanged. The layouts are FAT16 at LBA 63, 2048 and 65536, a FAT
entry in the third table slot (index two) after a Linux entry, FAT12/type 01h, and FAT16/type 04h. All five layouts pass in both runtimes, including the second boot. Results
are in `build/partition-results.json`.

`tests/partitionbad.py` checks ten native safety cases: missing MBR signature,
empty/unsupported tables, invalid boot indicator, zero start/size, overflowing
extent, extent smaller than the BPB and an invalid BPB. It repeats the failed C:
queries, verifies that A: remains usable and checks the entire disk unchanged.
Only type-0Eh rejection is also compared with PC DOS; the other cases establish
GPLDOS's current validation policy rather than a recovered PC DOS error contract.
Results are in `build/partitionbad-results.json`.

`tests/partitionoem.py` records an additional reference-runtime behavior. With the
same FAT12 BPB, PC DOS preserves the intended layout for OEM `GPL  3.3`, but writes
a directory at relative sector 5 rather than the BPB's sector 19 for OEM
`GPLDOS C`, leaving the BPB-described FAT mirrors inconsistent. This supports an
OEM-dependent legacy-layout fallback; the exact recognition rule has not been
recovered. Evidence is in `build/partition-oem-results.json`. GPLDOS currently
honors the validated BPB in either case, so that legacy fallback remains an
explicit compatibility difference.

`tests/partselect.py` compares C:/D: file reads for six active-flag/table-order
combinations, then reads all four primaries as C:/D:/E:/F:. The complete records
now match, including AH=0Eh capacity. The earlier default-LASTDRIVE return
mismatch is fixed by the initial configuration reader documented in
[CONFIG.md](CONFIG.md). Evidence is in `build/partselect-results.json`.

`tests/partmulti.py` writes and verifies C: and D: independently with the active
partition second in the table. After each write, the other volume must remain
byte-for-byte unchanged. It verifies existing ID files, both FAT mirrors, data,
timestamps, outside-volume bytes and read-only verification on subsequent boots.
`tests/programs/partcwd.s` additionally checks separate C:/D: DPBs, hard-disk
removability queries, independent current directories and relative create/read
operations while both drive directories remain live. The same programs execute
under PC DOS and GPLDOS. Results are in `build/partmulti-results.json`.

The first multi-volume test caught a missed three-entry media-seek array: D:'s
index overwrote the next byte, the first opcode of `fs_name_from_path`, changing
C6h to 00h. A local QEMU/GDB instruction trace identified the corrupted byte.
Generation and seek arrays now use the full drive-slot count. The regression
returns to floppy file creation after hard-disk reads and also exercises four
primary entries, covering the path that exposed this defect.

## Remaining kernel work

This is volume mounting after floppy boot. Hard-disk MBR/VBR boot installation,
general logical-partition semantics, multiple BIOS disks and cross-disk drive ordering,
remaining CONFIG.SYS startup and allocation semantics, general BPB/FAT geometries, 32-bit
volume-relative sectors, BIOS capacity checks during mount, partition changes,
malformed/overlapping tables, selection with bad BPBs among valid primaries, and
complete error/INT 24h behavior remain open. Individual BIOS transfers still
enforce the physical device's limits. These tests do not establish completion
of the disk or kernel milestone.
