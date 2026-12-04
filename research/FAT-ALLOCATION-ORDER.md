# FAT allocation under one-buffer pressure

The experimental `fatlinkdirty-replay` candidate reserves FAT cache room and
marks a new cluster EOF before reserving its partial data sector. This makes
the measured Ignore path visit old data, primary FAT, secondary FAT, then the
later directory failure in the same phases as PC DOS. Allocation eviction
errors return through the existing write error path.

Retry exposed a separate durability bug in `fatallocorder-replay`: the file
size became 4097 but its on-disk chain still held only 4096 bytes. An earlier
FAT eviction had cleared `file_fat_dirty`; linking the previous cluster to the
new cluster could set the queue fallback without restoring that global flag.
The new patch marks the FAT pending immediately after this link update.

The failed native disposable image and context are preserved under
`build/blockcritical-readback-fatallocorder-b1-retry-evidence-native.*`.
The earlier console-only failure did not establish which runtime failed;
the preserved retry evidence identifies the native runtime.

Focused Retry, Ignore, Fail and Abort checks pass for the new candidate.
Retry produces identical 4097-byte content hashes on both kernels; Ignore
and Fail preserve the original 4096 bytes with matching API error and
critical callback phases. Abort preserves the original file and passes the
parent cleanup/subsequent EXEC probe. Successful close AX and physical BIOS
retry counts still differ and are not claimed equivalent.

Machine-readable evidence: `build/fatlinkdirty-candidate-validation.json`.
Candidate SHA-256:
`061383cc5ce56da5fe1d475dd50f53a2de3aa1dc1dce01b17d4a624ca1faaf2e`.
The separate `build/integration-fatlinkdirty` checkout originally stopped after
68 passing checks, on a wall-clock timestamp assertion in `tests/media.py`.
An unchanged-input rerun of that test passed. A hash-checked segmented resume
is recorded in `build/integration-fatlinkdirty/build/integration-resume.json`:
all14 resumed checks passed, completing segmented coverage of82 selected checks
with no changed frozen inputs. The original failed report and log remain intact;
the timestamp failure's cause is not established by the successful rerun.
The protected-floppy check remains excluded. Earlier FAT-read-cache
and FAT-queue candidates completed those 82 checks with unchanged inputs.

Main source and setup images have not been promoted. Metadata-read dirty
eviction, FAT12 words across sectors with a tiny cache, media identity,
subdirectories and broad DOS compatibility remain open.

## Cross-sector FAT12 mutation follow-up

`python3 research/probes/fatboundarywrite.py build/candidates/fatlinkdirty-replay`
passes with BUFFERS=1/2/3/15. It seeds cluster682 (FAT byte1023, straddling two
sectors), appends one byte, commits/closes and inspects persisted content and
the chain. A second boot truncates to one byte and verifies EOF, reclamation,
neighbor683 preservation and equal FAT mirrors. This is a native public-API
persistence check, without fault injection or a PC DOS comparison. Evidence:
`build/fatboundarywrite-results.json`.

The initial probe inherited a template that allocated STATUS.BIN after truncation,
reusing the freed cluster and invalidating its free-cluster assertion. The
corrected probe emits its pass marker without allocating that results file.
The retained `build/fatboundarywrite-buffers1-failure.*` artifacts describe that
test interference, not an established kernel defect. Dirty eviction failures
across this boundary still need separate coverage.
