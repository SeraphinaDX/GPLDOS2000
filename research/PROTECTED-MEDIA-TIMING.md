# Protected-media cache timing

`probes/protectedtimeline.py` is an original 11-operation guest probe. It installs
an INT24 Fail handler, records API AX/carry, cumulative callback count, most recent
callback AX/DI and AH59 state through debug port E9, then restores INT24. Each
system boots a disposable read-only floppy seeded with LOCK.DAT and EMPTY.
The host verifies the complete disposable and supplied source images are unchanged.
This is a sequential experiment: later operations inherit earlier cached changes
and failures. It does not establish independent contracts for those operations.

Evidence: `build/protected-timeline-results.json` and
`build/protected-timeline.log`. Both systems execute the same probe binary
SHA256 c72f423f4569fc67c2f83ce6f8f14d034941ed09390b7b070a3f67b879ee34f2.
Native image is the isolated 729885 disk candidate, not the main build.

PC DOS accepts the one-byte overwrite (AX1/CF0), explicit timestamp setter
(AX1/CF0) and zero-length truncation (AX0/CF0) without a callback. Close fails
AX6/CF1 after four callbacks; the last callback is AX1D00/DI0 and extended
error is 83/class13/action4. Native overwrite immediately fails AX5/CF1 after
one AX3F00/DI0 callback; its timestamp setter succeeds, truncation returns raw
19 without a callback, and close fails AX6 with one additional AX1D00 callback.
This exposes missing data and allocation cache semantics, beyond the already
implemented deferred same-size metadata/timestamp behavior.

In the rest of this sequence, native create, mkdir, rename, rmdir, delete and
setattr each return raw19 without new callbacks. PC DOS produces further
metadata callbacks and API-specific failures. Those exact API outcomes can be
affected by its earlier cached truncation and failed flushes; fresh-operation
experiments are required before implementing individual mappings.

The legacy protected-media fixture's immediate-error19 assertions cannot serve
as a PC DOS compatibility contract. Replacing them with broad accepted error
sets would hide the gap. Preserve unchanged-media, public-SFT, allocation and
recovery checks while developing cache/metadata error paths. The candidate
integration suite remains useful for unrelated regressions but cannot close
these kernel requirements even if its current assertions pass.

Independent fresh-operation results (Fail handler, protected A:):

| Operation | PC DOS AX/CF/callbacks | Candidate AX/CF/callbacks |
|---|---|---|
| overwrite | 1/0/0 | 5/1/1 |
| settime | 1/0/0 | 22273/0/0 |
| truncate | 0/0/0 | 19/1/0 |
| create | 5/1/1 | 19/1/0 |
| mkdir | 5/1/1 | 19/1/0 |
| rename | 3/1/1 | 19/1/0 |
| rmdir | 5/1/3 | 19/1/0 |
| delete | 2/1/3 | 19/1/0 |
| setattr | 2/1/1 | 19/1/0 |

These are operation-boundary results, recorded before cleanup close. Each
operation boots a new disposable image. Open-handle operations close while
the custom handler remains installed, before restoring INT24. Probe cleanup
was corrected after a pending timestamp caused a default-handler prompt; that
failed log is preserved as `build/protected-fresh-cleanup-failure.log`.
