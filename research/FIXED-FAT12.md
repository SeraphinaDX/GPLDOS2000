# Fixed-volume FAT12 and FAT-width boundaries

The main track-v11 runtime and packaged FORMATv4 remain the tested distribution.
This investigation extends the original kernel in isolated candidates. It does
not complete the kernel/diagnostic milestone or authorize its requested pause.

## Native evidence and original implementation

The main filesystem parser restricted fixed FAT12 to the standard2880-sector,
SPC1/root224/FAT9 profile. Four modern stored-BPB type01 primary fixtures prove
native PC DOS accepts wider FAT12 layouts. Native free-space queries, independent
file writes/truncation/alias/timestamp checks and fresh reboot verification pass;
main rejects all four. Raw results and hashes:
`build/fixed-fat12-main-reference/validation.json`.

| Total sectors | Sectors/cluster | FAT sectors | Root entries | Data clusters |
| --- | --- | --- | --- | --- |
| 5985 | 2 | 9 | 512 | 2967 |
| 3969 | 1 | 12 | 512 | 3912 |
| 16065 | 4 | 12 | 512 | 4002 |
| 2880 | 2 | 5 | 512 | 1418 |

Every fixture preserves the source disk except the selected primary extent and
its partition entry. Disposable disks use QEMU PC/TCG16MiB and100/16/63 BIOS IDE
geometry. Supplied media/executables remain unchanged. The probe is
`research/probes/fixedfat12view.py`; fixture images, assembly, raw API results,
console output and file payloads are retained in each capture directory.

Before changing the clone, saved decompilation of original boot-stage0070:1C34,
its15E4 trampoline and06A4/07FB overlay helpers was inspected. A fresh15E4 export
is retained at `build/pcdos-fixed-fat-classification-15e4/`. It resolves only
PUSH/PUSH/PUSH/RETF indirection, not the filesystem width decision; its manifest
states that limitation. The original1C34 export's fallback threshold is not
sufficient proof of the stored-BPB filesystem cutoff. Runtime boundary evidence
below supplies that proof. Recovered code remains research material; the clone
changes are original assembly using existing geometry/cache paths.

## Boundary and partition-type findings

Native filesystem writes use FAT12 at4084 data clusters and FAT16 at4085/4086.
The probe independently decodes resulting WRITE.DAT chains as12- or16-bit FAT
entries and requires exactly one interpretation to reproduce the defined file
contents. Captures also verify immediate free-space counts and fresh reboot.
An initial4085 FAT12-encoded fixture gave a different native free-space count;
it is retained as a failed/control experiment, not acceptance evidence.
Corrected type01/type04 boundary fixtures expose candidatev1's off-by-one check.

The supplied FORMAT has a distinct measured boundary behavior: quick formatting
the4150-sector, SPC1/FAT16-sector boundary fixture emits the FAT12 type string
and F8/FF/FF reserved bytes, and changes primary type04 to01. The resulting BPB
still has4085 data clusters. After fresh boot, native filesystem writes use
FAT16 on that native-formatted volume. Raw evidence:
`build/fat4085-format-native-reference/` and
`build/fat4085-native-formatted-filesystem-view/`.

Original FORMATv4's FAT initialization cutoff matches the supplied utility on
this fixture, but it does not perform the supplied utility's partition-type
update. An experimental FORMATv5 cutoff change emits FAT16 instead and therefore
mismatches this native output. It remains unpromoted at `build/format-fixed-v5/`
with its source preserved in candidatev2. The main FORMAT source is unchanged.
General partition-type updates during formatting remain an identified API gap;
this investigation has not established the full update/failure contract.

Native DOS also accepts the four FAT12 BPBs when the recognized primary type is
04 or06. Thus the type byte does not impose the clone's previous strict FAT12
versus FAT16 mount restriction. The original enumeration at0070:1C34 selects
01/04/06; the measured filesystem behavior establishes the width semantics.
Native/reference mismatches of the old restriction are retained in
`build/fixed-fat12-type{4,6}-native-reference/`.

## Current isolated candidate

`build/candidates/fixed-fat12-v5/` changes only fs.inc and mount.inc relative to
main. It accepts general fixed F8 BPBs within existing sector/FAT/root bounds,
selects FAT12 below4085 clusters and FAT16 otherwise, and checks packed FAT12
capacity including reserved entries. Both widths use the existing fixed FAT
scratch. Mounting still enforces the partition extent, while recognized DOS
types01/04/06 can carry either width according to the BPB.

The original raw F0 1.44MB hard-disk extension is preserved. Candidatev3 lost
that route, and targeted tests/bpbs.py failed; candidatev4 restored it and that
suite passed. The earlier v3/v4 full regressions were deliberately interrupted
(exit130) after those versions were superseded; their terminal reports say so.
They are not85-test passes.

Candidatev5 kernel:57127bytes, SHA256
`bcb1dc7e4b1858844b77f567e5c402b455c8d73e64eee6c4ce57d648c5c686e1`.
The unchanged56KiB limit has217bytes remaining. Twenty-three native/clone pairs
(46 runs) pass geometry, defined file contents, writes, outside-volume
preservation and reboot verification:
`build/fixed-fat12-v5-expanded-comparison-validation.json`. Its reusable validator binds
raw result bytes to captured semantic records. Reports cover normal type01,
type04 and type06 layouts,4084/4085/4086 boundaries and the native-formatted4085
volume, plus four logical FAT12 layouts and their4084/4085/4086 boundaries. Seek-past-EOF gap bytes are undefined in native DOS and are excluded
from cross-runtime payload equality.

The full85-command regression is running at
`build/candidates/fixed-fat12-v5/build/full-validation.json`. No source or media
promotion has occurred. Additional primary/logical root/FAT/cluster layouts,
malformed/capacity/overflow cases, faults, formatting partition-type updates,
and the wider milestone requirements remain open.


## FAT12 formatting and immediate-use follow-up

`build/format-fat12-v5-same-session/validation.json` adds primary quick and
initially unformatted logical full FORMAT tests with the unchanged original
FORMATv4 under PC DOS and candidatev5. The primary quick case first allocates
OLD.DAT, primes FAT/root state, and checks its disappearance and recovered space.
Both cases query space, execute the independent write/truncate/alias/timestamp
probe immediately, and verify persistence on fresh reboot. All four runs pass.

The full logical case uses native/default SPC8, FAT3, root512 and743 data clusters
on a5985-sector extent. Unmodified supplied FORMAT was independently captured on
the same input. Original FORMAT under both runtimes produces identical BPBs and
empty FAT/root structures, changing only selected-volume metadata:
`build/logical-fat12-full-format-validation.json`. This is additional bounded
formatting evidence, not a claim that partition-type updates or fault recovery
are implemented. Main diagnostic/setup media remain unchanged pending regression.
