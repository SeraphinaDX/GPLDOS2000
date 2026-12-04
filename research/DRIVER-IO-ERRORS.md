# Character-device read/write critical errors

Installed character-device AH=3Fh/40h errors now use the custom INT24 callback
path introduced for readiness. The driver status's low error byte is passed in
DI, AH is BEh for reads and BFh for writes, AL is 1Fh, and BP:SI identifies the
resident device header. During the callback the critical-error byte is one and
InDOS is zero, matching the reference. Both bytes are restored on normal return.
The callback helper preserves the kernel's working
registers and its INT21 frame.

The original fixtures in `tests/driverioerror.py` run on PC DOS 2000 and GPLDOS.
They report successful zero/short requests or error 3 with zero/partial counts,
fail after an earlier successful byte, and recover after a retry. The probe
records AX/carry, all caller-buffer bytes, public SFT position, callback count
and register contract, requested counts, reported written bytes and request
addresses. Nonzero-prefilled caller buffers distinguish copying a zero byte
from leaving a buffer untouched. No supplied IBM artifact is modified.

The measured behavior is:

- Fail (handler AL=3) returns DOS error 5 with carry set for both reads and writes.
  Earlier bytes may already have reached memory or the device, but a failed API
  call does not advance the public SFT position.
- Ignore (AL=0) in cooked mode accepts one logical byte even when the failed
  request reports count zero. Requests target the caller's buffer, and Ignore
  leaves bytes untouched when the driver supplied no data. Prefilled-buffer
  probes verify this explicitly. Ordinary successful zero-count requests
  instead return zero bytes.
- Binary Ignore uses the driver's reported count. A short accepted read/write
  advances the public position by that returned count.
- Cooked Retry (AL=1) resubmits the same one-byte request. Binary Retry advances
  the transfer pointer and reduces the remaining count by the partial count.
  A retry can resubmit a zero-length remainder when the failed request reported
  the full original count.
- Binary reads include the earlier partial count in a later successful return.
  Binary writes return only the final successful request's count. For example,
  after a reported one-byte partial failure, a read of four returns four after
  the remaining three succeed, while a write of five returns four after its
  remaining four succeed. The public SFT position follows these return values.
- Abort (AL=2) exits through normal process cleanup with AH=4Dh status 0200h.
  Parent probes check one-shot status, restored INT24 vectors and a subsequent
  successful EXEC for cooked/binary read and write aborts. The nested legacy
  readiness abort also checks that discarded DOS frames leave no busy-state leak.

Transfer addresses in both cooked and binary modes are compared as memory offsets relative to the caller's
segment. This permits PC DOS's normalized far pointers and GPLDOS's caller-based
representation while checking that retries target the same logical bytes.
The small offsets observed under PC DOS come from normalized far pointers, not
from a separate scratch buffer.

`tests/driverioerror.py` covers 29 read/write cases. `tests/driverabort.py` now
covers six abort scenarios: direct/legacy readiness plus cooked/binary reads and
writes. `tests/drivercriticalflags.py` separately checks the public critical/InDOS bytes
inside callbacks and after return for readiness, legacy readiness, cooked I/O
and binary I/O. Reports include fixture/probe hashes and the tested kernel hash.

Open/close notification handling is now covered in
[DRIVER-NOTIFY.md](DRIVER-NOTIFY.md). This remains initial custom-handler support;
other driver error codes and malformed responses, disk errors, default
interactive error policy, extended-error metadata and general callback/reentry
rules remain kernel work. This does not complete INT24 or device compatibility.
