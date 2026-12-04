# Driver-loader reference completion synchronization

The isolated disk-kernel integration run stopped in a PC DOS reference call in
`tests/driverload.py`, before the native comparison. The combined assertion
checked result length, FAT mirror equality and source-image immutability. Its
failure did not identify which condition failed; the disposable disk was not
retained. The integration report and log remain preserved. This is not evidence
of a native kernel regression or conclusive evidence of a specific reference bug.

A focused diagnostic reran all 14 reference mode profiles. Every result was
208 bytes, both FAT copies matched and the supplied source image stayed
unchanged. Inspection nevertheless found a concrete synchronization defect:
`exit_cleanup` schedules DPROBE twice through reference AUTOEXEC, while the host
previously accepted the first `COUT PASS` marker and terminated QEMU. Depending
on scheduling, the second invocation could be interrupted while replacing
STATUS.BIN. The fixture now waits for `COUT PASS` repeated `runs` times.
Native runs continue to wait for each command completion and shell prompt.

Five focused reference repetitions with the new completion condition each
observed exactly two markers and passed the existing result, FAT, driver,
configuration and source-image checks. See
`build/driverload-twice-diagnostic.json` and
`build/disk-fixture-diagnostic.json`. This establishes that both invocations
finish under the corrected condition, without claiming to reproduce the
original failure. Complete driver-loader regression validation is separate.

The complete driver-loader script subsequently passed against the isolated
729885 candidate and PC DOS. Evidence: `build/disk-driverload-validation.json`
and `build/disk-driverload-two-completion.log`. Remaining integration scripts
run separately with a new frozen-input manifest.
