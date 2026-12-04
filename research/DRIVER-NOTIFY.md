# Character-device open/close notification errors

Installed character devices with header attribute 0800h receive command 13/14
notifications for opens and closes, including aliases and inherited handles.
A driver error now invokes INT24 with AX=BE1Fh, DI=the driver error code and
BP:SI=the resident header. The measured fixture uses error 3.

On PC DOS 2000, Ignore and Fail both allow the operation to succeed. Retry
resends the notification; a retry-once handler causes a second callback before
selecting Fail. `tests/drivernotifyoracle.py` now checks the native result against
the reference rather than merely recording the earlier mismatch. Its sixteen
cases cover open/close errors, Ignore/Fail/Retry, duplicate and inherited handles,
forced duplication to an empty or occupied alias, and character-device create.
It compares complete API return data, callback/register contracts and driver
read/write/notification counters. The report remains
`build/drivernotify-oracle.json` for continuity with the original experiment.

## Handle visibility and reserved references

A new handle is not published in its JFT until the open notification finishes.
A closing handle is removed before the close notification. During the callback,
the corresponding public SFT reference word is FFFFh, reserving that entry;
it is restored to the appropriate count afterward. This is directly observed
on PC DOS and checked in `tests/drivernotifystate.py` for six action cases.
The fixture verifies its selected SFT index rather than assuming the DOS-version
record stride is the same (53 bytes in GPLDOS, 59 in the PC DOS oracle).

The private SFT byte 31 marks an unpublished character open. If its notification
aborts the process, the provisional reference is released before ordinary exit
cleanup. Explicit close, forced replacement and exit cleanup remove character
references before notifying the driver. This prevents an already-closed handle
from producing a second close notification during critical Abort.

The expanded parent/child test in `tests/driverabort.py` includes open and close
notification aborts. It checks critical termination status 0200h, restored vectors,
idle critical/InDOS state, a subsequent successful EXEC, exact notification
counts, and equal active-SFT counts before and after the child. The eight abort
scenarios include the earlier readiness and read/write cases.

`tests/closecount.py` independently checks the observed successful-close AL:
the pre-decrement reference count. Closing four aliases returns AL=4,3,2,1 with
carry clear for plain/notifying character devices, CON, NUL and an ordinary file.
This value is captured in the notification comparisons as well.

## Remaining work

These measurements cover error 3 and custom handler actions 0..3. Error-code
coverage, default interactive policy, broader extended-error metadata, callback
reentry and error handling during more complex termination/inheritance sequences
remain kernel work. Generic device support and the kernel are not complete.

Character-driver extended state is now covered in
[EXTENDED-DRIVER-ERRORS.md](EXTENDED-DRIVER-ERRORS.md). Default handler mismatch
captures are recorded in [DEFAULT-CRITICAL.md](DEFAULT-CRITICAL.md).
