# Creation directory-write critical errors

The original `probes/createfault.py` changes the authored targeted block hook to
create a new CRFAULT.DAT. FAULT.DAT remains open as an independent control file.
The host captures whether the new pathname exists, its size, original file data,
callback/error state and source-image hashes. Root and subdirectory Fail/Retry
cases select directory sectors; inherited timestamp CLI names are only fixture
plumbing, and scenario.operation records the actual creation operation.

Baseline failed with raw29 and no callback. Separate createcritical candidate
adds metadata INT24, Retry of the same sector and Fail API5/extended83. Root
and subdirectory Fail callbacks are AX1D00/1F00, DI4 for injected BIOS CRC.
Parent Abort cleanup passed. Initial successful Retry exposed extended locus2
instead of reference1; the createcompletion candidate sets locus1 before opening
the newly created file. Four root/subdirectory Fail/Retry comparisons now match
API, extended state, callback state and final files. Retry returns handle7 and
creates a zero-byte file; Fail leaves no new pathname. BIOS retry counts differ.

Patches are sequential: `probes/createcritical-candidate.patch` relative to
attrread, then `probes/createcompletion-candidate.patch`. Reports are in
`build/createcritical-candidate-validation.json` and
`build/createcompletion-candidate-validation.json`. A malformed initial
subdirectory pathname was corrected to explicit bytes; earlier no-fault results
are preserved but excluded from validation.

Normal writes and fileclock pass on createcompletion. Systemstate initially
could not start because its isolated testroot lacked src/kernel.ld; that is a
host fixture failure, and the targeted rerun follows a source symlink fix.
Creation read errors, existing/exclusive creation faults, broader allocation
semantics and buffering are still incomplete. Main and frozen integration
checkout remain unchanged.

The next `createread` candidate handles initial lookup BIOS failures while
preserving non-I/O lookup errors: clear fs_io_status before lookup, require
AX30 plus a current BIOS error before invoking metadata-read INT24, Retry the
lookup, or record extended83 and return API5 after Fail. Four root/subdirectory
Fail/Retry comparisons, EXEC-parent read Abort and normal writes/fileclock plus
48 system-state cases pass. See `build/createread-candidate-validation.json`.
Patch: `probes/createread-candidate.patch`. This is initial lookup coverage only;
empty-slot scanning, entry-sector rereads, path traversal and existing/exclusive
faults require further work. Main and frozen integration remain unchanged.

Existing-file fault investigation: `build/create-existing-before-after.json`
records before/after disposable images. PC DOS starts with an eight-cluster
CRFAULT.DAT, then after Fail on its root directory write leaves the original
size4096 and first cluster in the directory, but the FAT chain ends after that
first cluster. Native leaves the entire chain. Both FAT mirrors agree. Thus
matching API5/extended83 does not establish matching failure side effects.
The reference pathname exists; the host read fails because chain capacity is
shorter than the directory size. Earlier unreadable results must not be described
as pathname deletion. Correct truncation/allocation ordering needs further work.

The `createorder` candidate frees the tail of an existing file and terminates
its first cluster before publishing a zero-size directory entry. Targeted root
write Fail then reproduces the measured first-cluster-only/size4096 state.
Retry succeeds; normal writes, exclusive creation and timestamps pass. Evidence:
`build/createorder-candidate-validation.json`. FAT-write failure timing remains
incomplete. A first FAT probe selected sector1 on both layouts, which did not
cover the high-cluster reference file; its no-fault reference result is not a
valid FAT-error comparison. Follow-up selects the sector from each fixture's
actual existing-file cluster. See createfatbaseline/createfattargeted reports.
