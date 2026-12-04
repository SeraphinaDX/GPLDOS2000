# Small-write buffering boundary

`probes/smallwritefault.py` extends the original targeted data-write fault
fixture to permit count1..4096. It does not change the guest operation or
critical handler. The hook injects BIOS write-protection on the file's first
sector while AH40 runs, then restores INT13 before closing. Reports compare
PC DOS and isolated fatcache. This is temporary fault injection, distinct from
persistent backend protection.

Five reports in `build/smallwrite-buffer-findings.json` cover count1,511,512,513
at offset0, and512 at offset1. PC DOS returns successful1/511-byte writes without
BIOS failures or critical callbacks. Aligned512 and513 writes, and unaligned512,
reach the selected-sector fault and return API5/ext83 with one AX3F00/DI0
callback. Native reaches the fault for all cases. Thus partial-sector writes
can be deferred, but merely classifying every unaligned request as buffered
would be wrong. A dirty-sector eviction or another transfer policy may explain
the unaligned cross-sector result; that remains a hypothesis requiring more
observations. The data readback and final-file hashes in individual reports
capture effects after hooks are removed and close can flush normally.

Main source unchanged. Latest-hash integration is a separate frozen process,
with the known protected-floppy test excluded and explicitly unresolved.

Close-only injection (`build/bufferedclose-findings.json`) arms the selected
data-sector write fault after the one-byte AH40 returns, and keeps it armed
through AH3E. Reference AH40 succeeds without fault. Close invokes one
AX3F00/DI0 callback. Fail returns API6/extended83/class13/action4 and releases
the handle (reclose6/CF1). Recovering Retry closes successfully; reclose is
still6/CF1. Native writes immediately before arming and has no close callback.
This establishes a specific dirty-data flush/handle lifecycle contract. A cache
implementation must also account for own-read coherence, full-sector direct
transfers, buffer eviction, reset, raw writes and media/drive changes; simply
deferring a write until close is insufficient for general DOS compatibility.
