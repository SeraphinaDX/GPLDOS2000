# Type-05 extended partitions and logical volumes

The first BIOS hard disk now supports discovery through one type-05 extended
container. Discovery exposes the preferred supported primary as C:, follows
the EBR chain, then adds remaining supported primaries in table order. With no
supported primary, the first logical volume becomes C:. Logical FAT12/16 volumes
use the existing supported BPB profiles; this does not generalize those profiles.

Each data entry's offset is relative to its current EBR. Each link's offset is
relative to the original extended-container base. Both are translated to 32-bit
absolute LBAs before becoming a drive mapping. Filesystem/block-driver sectors
remain relative to the mapped volume, using the same EDD transfer path as primary
volumes. EBR and MBR sectors are not written by discovery.

## Reference fixtures and ordering

`tests/logicalparts.py` compares original probe binaries on PC DOS and GPLDOS.
Two primaries plus two logical volumes expose IDs `ALMB` when primary A is active
and `BLMA` when primary B is active. An extended-only fixture exposes `LM` as
C:/D:. Changing the container/link type to 0Fh leaves only the two primaries in
the tested PC DOS runtime; GPLDOS also skips that container type. Complete read
return words, carry and bytes match. AH=0Eh LASTDRIVE capacity now also matches through the initial startup reader
documented in [CONFIG.md](CONFIG.md); the earlier return difference is resolved. Disk images are checked completely unchanged.
Results and kernel hash are in `build/logicalparts-results.json`.

The reference fixtures need internally consistent CHS and LBA metadata. The
initial synthetic table ended a primary partway through a cylinder. An IDE trace
then showed PC DOS reading sector 16800 for the intended EBR at 100800. Aligning
partition extents to cylinder boundaries, with end CHS head 15/sector 63, made
reference traversal reach the intended records. This supports BIOS-inferred
geometry affecting PC DOS type-05 traversal; it is not proof that arbitrary
CHS/LBA disagreements are compatible with GPLDOS's EDD/LBA traversal.

The fixtures use the recognized OEM field `GPL  3.3` so PC DOS uses the intended
BPB layout even when the partition extent includes padding. The earlier OEM
fallback finding also matters for these FAT16 fixtures: using `GPLDOS C` did not
expose the intended files after the extent was padded. Logical BPBs contain 63
hidden sectors relative to their EBR, and primary BPBs contain absolute starts.
Alternate hidden-sector conventions still need isolated tests. The extended-only
fixture starts its container at cylinder boundary LBA 1008; its earlier LBA-63
variant did not expose the intended files in PC DOS. The precise legacy alignment
and OEM recognition rules remain unrecovered compatibility work.

## Persistence and per-drive state

`tests/logicalwrites.py` exercises both an extended-only disk and a disk combining
primaries and logical volumes. The original WRTTEST.COM and a D:-path variant
create, write more than 64 KiB, seek, alias, truncate/extend, timestamp and read
files. After a write to one selected volume, the other must remain byte-for-byte
unchanged. Independent host inspection checks data, FAT mirrors and existing ID
files. A second probe checks separate C:/D: DPBs, fixed-media queries, independent
current directories and relative create/read operations. Further boots verify
persistence without any disk changes. MBR/EBR sectors, padding and all unselected
volumes are compared unchanged. Both runtimes pass; results are in
`build/logicalwrites-results.json`.

## Native validation policy

The EBR walker requires a 55AAh record signature and supported data type 01h/04h/06h.
Container and entry starts/counts must be nonzero, and arithmetic must not
wrap. Records and data extents must fit the enclosing extended container. A
forward link into its current data extent stops discovery. Unsupported data
entries can be skipped while continuing a valid type-05 link. Invalid or missing
links stop the chain; already discovered volumes remain available.

Visited EBR addresses are recorded so repeated nodes stop without duplicate
volumes. A separate 128-record limit bounds long chains of unsupported entries.
The A:..Z: drive-slot limit is checked both while walking and in the common
mapping insertion routine, including later primary insertion. These are current
GPLDOS safety policies, not recovered PC DOS responses for malicious layouts.

`tests/logicalbad.py` checks 15 malformed/cyclic cases, including bad signatures,
self-links, overflowing/outside links, excessive lengths, zero/unsupported data,
overlap with a following EBR, and a bad logical BPB followed by usable volumes.
It checks the expected valid prefix/recovery and the entire disk unchanged.
`tests/logicalcapacity.py` reads every drive through Z: on an over-capacity chain
and bounds a chain of 129 unsupported nodes, also checking unchanged disks.
Results are in `build/logicalbad-results.json` and
`build/logicalcapacity-results.json`. These tests do not compare malformed-chain
error policy with PC DOS.

## Remaining work

Multiple BIOS disks/containers and full cross-disk ordering, type-0F support policy,
arbitrary geometries/BPBs, 32-bit volume-relative sectors, actual BIOS capacity
validation, inconsistent CHS/LBA fields, non-cylinder-aligned containers,
additional active/invalid-primary combinations, legacy OEM/hidden-sector rules,
remaining CONFIG.SYS startup/allocation behavior, critical errors, partition changes and hard-disk
boot installation remain open. This is initial logical-volume support, not a
completed disk subsystem or kernel.
