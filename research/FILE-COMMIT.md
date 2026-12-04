# File commit behavior

The staged buffercommit implementation flushes pending data/metadata for AH68
and retains its handle after Fail, returning API6/extended83. The subsequent
commitclock patch preserves automatic timestamp/attribute pending state after
success, matching later single/duplicate closes. Explicit timestamp profiles
remain stable. Focused data Fail/Retry and Abort were rechecked on commitclock;
Abort preserves parent lifecycle and unchanged file contents.

`probes/commitedges.py` then measured fifteen handle cases with both incoming
carry states: standard0..4, invalid255/FFFF, clean disk read/write opens,
CON/NUL read/write opens, and the loaded GLTEST character driver. Reference
clean commits reset extended locus to1, while native often retained2. The
commitstate patch sets entry locus1 before validation/flush. All30 captured
AX/carry/extended-error/AH59-carry records now match exactly. Data fault
rechecks confirm hardware callbacks can override entry state, and Fail still
returns6/ext83. Successful Retry AX still differs and is recorded separately.

Evidence: `build/commitstate-candidate-validation.json`,
`build/commitedges-baseline-results.json`, `build/commitedges-fixed-results.json`,
and predecessor commitclock validation. Patch relative to commitclock:
`probes/commitstate-candidate.patch`. Replay root:
`build/candidates/commitstate` (main source/setup unchanged).

Initial commit validation still invokes file_refresh before its critical-read
helper; metadata-read failures in that stage need targeted investigation.
General media/cache semantics, protected-floppy behavior and latest-hash full
integration remain incomplete. The live selected integration run uses the
preceding directorycache hash and excludes protected-floppy testing explicitly.

Initial validation-read fault: BUFFERS1 plus a one-byte read evicts the
reference directory buffer before timestamp-only commit. Both systems reach
injected directory reads. Reference invokes INT24 AX1C00 and returns6/ext83;
native previously returned raw30 without callback. The commitread candidate
clears private BIOS status before validation, handles only a returned30 with a
current BIOS error through metadata INT24, retries validation after Retry, and
retains other errors. Root Fail/Retry and subdirectory Fail(AX1E00) pass tested
callback/error/carry/persistence checks. Successful commit AX remains different.

`probes/commitreadabort.py` compares metadata-only commit Abort through the
EXEC parent, including final file timestamp. Lifecycle and unchanged data match;
both retain explicit645C/5822 timestamp during cleanup. This differs from the
tested buffered-data Abort case, where the dirty byte is discarded. Blanket
metadata/data discard on Abort would therefore be unjustified. Normal
writes/fileclock pass. Evidence: `build/commitread-candidate-validation.json`;
patch relative to commitstate: `probes/commitread-candidate.patch`.
Main source/setup unchanged; earlier directorycache integration remains active.

Clean commit contrast: with no pending write/time change and BUFFERS1 directory
buffer eviction, reference does not reach an armed directory-read fault and
succeeds. Native validation formerly read the entry and failed. The commitclean
candidate skips entry reads when private pending flags are zero, while retaining
handle validation, disk selection and native stale-handle checks. Character
handles return through the clean path. The clean fault test now sees no BIOS
injection/callback and succeeds, preserving prior extended state except the
measured entry locus. Unseeded initial extended codes differ between runtimes;
that is not attributed to commit. All30 seeded handle/carry records remain
exact matches. A dirty timestamp commit still reaches AX1C00 Fail and returns
6/ext83, matching reference. Normal writes pass.

Evidence: `build/commitclean-candidate-validation.json`; patch relative to
commitread: `probes/commitclean-candidate.patch`. Explicit media/stale-policy
mismatches, protected truncation/metadata and broader cache contexts remain
incomplete. No main source/setup promotion; earlier integration stays frozen.
