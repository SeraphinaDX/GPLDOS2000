# System-call error-state observations

`research/probes/systemerrorstate.py` runs twelve operations after seeding a
missing-file error, with incoming carry clear and set. It captures API AX/carry
and the next AH=59h error code, class, action, locus and carry. Segment registers
are preserved around returned-pointer services. Results and probe/kernel hashes
are in `build/system-error-oracle-{0,1}.json`.

PC DOS retains code 2/class 8/action 3 but sets locus 1 for version, DTA set/get,
InDOS pointer, list of lists, date/time get and verify get. PSP query and break
query retain locus 2. These successful services preserve incoming carry. The
main kernel retains locus 2 in all these cases and clears carry for version,
DTA set/get, PSP query, InDOS pointer and list of lists. Invalid memory free returns
code 9/class 7/action 4/locus 5; the main kernel incorrectly gives locus 1.
The allocation call in this fixture fails with code 8/locus 5 on both systems:
the unresized COM parent occupies its arena, so it is not a successful-allocation
coverage claim.

An isolated candidate extends the disk-query changes with the measured system
entry loci, preserves carry in the affected returns and uses memory locus 5 for
error 9. Both incoming-carry sets match on API carry and all sampled extended-error
fields (24 comparisons). The experiment deliberately does not assert API AX:
version reporting differs intentionally, date/time are live, and several services
retain unused AX bits. Their functional return values require their existing
subsystem tests as well.

`research/probes/systemstate-candidate.patch` preserves the exact source changes;
`build/systemstate-candidate-validation.json` records the candidate and report
hashes. The combined candidate also passes the 24 disk-query comparisons with the same
kernel hash (48 cases total). The candidate is not integrated while the main full-suite inputs are
frozen. All 50 character-driver extended-error regression cases pass on it,
with output in `build/system-candidate-driverextended.log` and a separate report
so it cannot replace the main suite's evidence.

## Integrated system-state checkpoint

The combined disk/system-state patch is now integrated in the main source.
`tests/systemerrorstate.py` consolidates the 24 operations under both incoming
carry states, yielding 48 reference/native cases. It asserts carry and extended
metadata for all operations, and API AX only where defined and stable. Version,
live time and pointer services retain their existing functional subsystem tests.
The kernel hash is
`908441c458cb31f8429f0c304468393ddcb183825bd55b0b87c0e2218efa22e4`.
The focused test passes; selected regressions and setup/compiler checks are being
recorded separately. This integration excludes the experimental grouped-read and
block-critical patches.
