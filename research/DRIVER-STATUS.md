# Installed-device readiness and critical errors

GPLDOS routes INT 21h AX=4406h/4407h through an installed character driver's
strategy/interrupt interface. Input uses command 5 and a 14-byte request;
output uses command 10 and a 13-byte request. Each request starts with zero unit,
status and reserved fields. Input peeks without consuming the byte or advancing
the SFT position. The status request packet is separate from INIT, read/write,
and open/close packets.

For successful input, AL is FFh if ready and zero if the driver reports busy;
AH contains the driver's peek byte in either case. Output returns AH=1 and the
same ready/busy AL convention. These IOCTL calls clear carry. Cooked Ctrl-Z EOF
on the handle does not suppress the input peek: the next driver byte still
determines readiness. Binary mode uses the same readiness interface.

Legacy AH=0Bh now reaches the same path when handle 0 refers to an installed
character device. It returns AL readiness, retains AH=0Bh, and preserves the
caller's carry. The oracle redirects handle 0 using ordinary duplicate calls,
checks readiness before/between/after cooked and binary reads, and restores the
original handle afterward.

Driver error responses invoke the installed INT 24h handler. The measured
character-device entry uses AH=BEh for input and BFh for output, AL=1Fh, DI=the
driver error code, BP:SI=the resident header and DS=the header segment. Other
scratch-register addresses are not compared as constants. The callback helper
preserves the kernel's working registers and recovers its INT21 frame after the
user handler returns.

For these readiness services, Ignore (AL=0) and Fail (AL=3) both finish with a
successful ready result after the callback. Even a combined error/busy status
reports ready after the callback. Retry (AL=1) rebuilds and resubmits the request.
A retry-once handler produces six callbacks and four input requests rather than
five callbacks and three input requests across the measured sequence. Abort
(AL=2) terminates the application with AH=4Dh status 0200h. The parent sees the
status once, observes its INT24 vector restored, and can execute another child.
Both direct IOCTL and the nested legacy AH=0Bh route have abort coverage.

`tests/driverstatus.py` compares eight cooked/binary, ready/busy and legacy/IOCTL
cases against PC DOS 2000. It checks AX/carry, final IOCTL mode/EOF flags, exact
initial request bytes, request counts and requested read sizes. The driver
snapshots request packets and records peek/output/read operations independently.
`tests/driverstatuserror.py` compares fourteen callback/action cases, including
first input and last output register contracts, Ignore/Fail/Retry, legacy calls,
and combined busy/error responses. `tests/driverabort.py` checks direct and
legacy aborts through a parent/child EXEC pair. Reports are
`build/driverstatus-results.json`, `build/driverstatuserror-results.json` and
`build/driverabort-results.json`.

This is the initial critical-error path for installed-device readiness. The read/write path is now described in
[DRIVER-IO-ERRORS.md](DRIVER-IO-ERRORS.md). Open/close notification handling is described in
[DRIVER-NOTIFY.md](DRIVER-NOTIFY.md). Disk errors, broader extended-error state ([EXTENDED-DRIVER-ERRORS.md](EXTENDED-DRIVER-ERRORS.md)), default
interactive error policy, root-command abort behavior, callback reentrancy and
unsupported handler responses still need implementation or measurement. It is
not complete INT24 support, full device support, or a completed kernel.
