# Disk-query error state: measured candidate

`research/probes/diskqueryerrors.py` seeds a missing-file error before each disk
query, then records the API result, carry and AH=59h AX/BX/CX/carry. Run it with
argument 0 or 1 to control incoming carry. It builds original probes and drivers
and boots disposable copies of PC DOS and the native image. DS/ES are explicitly
preserved around APIs such as AH=32h that return segment pointers.

The main kernel leaves stale extended code 2 after invalid-drive AH=1Ch/36h;
PC DOS records code 15, class 8, action 3, locus 2, while preserving incoming carry.
Invalid AH=32h retains the earlier error code/class/action but changes locus to 1.
Invalid AH=0Eh and AH=19h also enter locus 1. AH=19h preserves incoming carry;
the main kernel clears it. Valid geometry queries retain locus 2 in this fixture.
Invalid cwd and drive IOCTL already match. Successful cwd has different AX values;
this exploratory probe does not treat that undocumented register as a requirement.

An isolated candidate applies `research/probes/diskquery-candidate.patch` to copies
of disk.inc and system.inc. It records error 15 on invalid legacy allocation/free
space, sets the observed locus for invalid DPB and drive selection/query, and
preserves carry for AH=19h. All 24 measured cases agree on carry and extended-error
metadata. All API AX values also agree except the excluded successful cwd result.
The disk-only validation is superseded by
`build/systemstate-candidate-validation.json`, which verifies these 24 cases again
on the combined disk/system-state candidate and records current report hashes.
Set GPLDOS_QUERY_CANDIDATE to an isolated kernel path to overlay it in the disposable
native test disk; the ordinary build image remains untouched.

The candidate has not yet been integrated: the main build's 82-script regression
run must finish before source/build inputs change. This is measured progress on
legacy disk-query state, not complete filesystem or block-device critical errors.

The combined system-state patch has since been integrated; the stale main-kernel
behaviors described above refer to the measurement baseline. The new formal
48-case test is `tests/systemerrorstate.py`; see [SYSTEM-ERROR-STATE.md](SYSTEM-ERROR-STATE.md).
