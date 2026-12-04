# Extended open/create (INT21 AH6C)

The kernel currently has no AH6C dispatch. Native COPY uses this service, so
it remains part of the kernel/COMMAND compatibility scope even though the
original COPY clone currently uses other handle APIs. No implementation is
claimed in this initial investigation.

## Recovered code inspected first

The saved whole-kernel resident export contains entry0006:AD1A, matching AH6C
in build/pcdos-re/dispatch.json. AD1A checks action bits, saves filename DS:SI,
mode/attributes, routes through open/create helpers and returns an action code
through the saved caller frame. Related exports AB78 (AH3C), AC5A (exclusive
creation), AAA6 and6784 were inspected. Register/flag models remain imperfect.

build/extended-open-decompilation-review-v1.json inventories135 saved named-call
dependency exports from AD1A, with no missing named files. This textual closure
is not a complete machine call graph or full semantic recovery: indirect paths,
overlapping instructions, segment/frame behavior and whole-kernel limitations
remain open. Vendor pseudocode stays research material; source must be original.

## Initial native measurements

research/probes/extendedopen.py runs28 sequential cases on disposable FAT12
images, closing successful handles and observing named paths after completion.
It captures AX,CX,FLAGS, extended-error registers and close results. The same
probe runs on native PC DOS and the isolated GPL-DOS package. Supplied images
are unchanged. Evidence: build/extended-open-native-v1.json and
build/extended-open-gpldos-baseline-v1.json. The comparator retains98 field
mismatches in build/extended-open-baseline-comparison-v1.json, rather than
claiming unsupported-service baseline coverage as implementation.

Observed action low bytes:00 returns error1;01 opens existing/fails absent;
02 replaces existing/fails absent;10 creates absent/fails existing with80;
11 opens or creates;12 replaces or creates. Success CX is1(opened),2(created)
or3(replaced). Handle5 is reused after each fixture close. Existing replacement
truncates to zero bytes. Readonly existing files open with read access only;
replacement and write/read-write access return5. Invalid access3/FFFF returns12;
actionFFFF returns1. Hidden/system creation attributes are recorded. Four NUL
action cases succeed with the corresponding action result, including create-
only10 reporting2. These facts cover only the measured inputs.

The comparator checks AX/CX/CF, extended AX/BX/CH on failures, close carry and
observed content/attribute/size. It excludes undefined flags/registers, success
extended state, clock-dependent timestamps and physical allocation. Sharing,
inheritance, extended mode/action bits, malformed paths, custom devices,
critical errors, disk mutations/recovery and complete register ABI remain open.

## Original implementation and first paired comparisons

`src/extendedopen.inc` adds an original AH6C handler, dispatched by kernel.s.
It composes existing open/create/attribute services through a private dispatcher
call rather than a user INT21 vector, preserving public error recording. The
inner request temporarily replaces the outer InDOS count. Its action state
uses the saved PUSHA SP slot (skipped by POPA), avoiding global per-request
state leaking through nested callbacks/Abort. Creation adjusts handle access/
inheritance mode to the requested low-byte mode and returns CX1/2/3. Complete
InDOS, hooks and Abort behavior still require runtime verification.

Candidate-v1 matched observed errors and disk mutations but had15 handle-number
mismatches (native5, clone6), plus wrong NUL replacement result2 instead of3.
The extra handle comes from the clone's inherited AUTOEXEC batch handle, a
separate shell issue. The oracle now launches via keyboard after AUTOEXEC ends,
so both processes start with the same free JFT slots. This does not resolve or
exclude the batch inheritance issue from the project scope.

Candidate-v2 detects virtual/installed devices before ordinary attribute
existence checks, so NUL replacement reports3. The revised keyboard oracle
initially waited for a returning shell prompt although the probe intentionally
halts after its marker; both runs emitted complete results then timed out.
Completion now explicitly accepts the marker without another prompt. No
missing output is treated as an API failure.

Authoritative paired reports are build/extended-open-native-v3.json and
build/extended-open-gpldos-candidate-v3.json. All28 cases pass selected public
outputs, failure extended state, close carry and named file results in
build/extended-open-candidate-v3-validation.json. Packaged boot/COPY/reboot checks
also pass on build/candidates/extended-open-v2. This is not full AH6C or kernel
compatibility: high flags, sharing/inheritance, handle I/O, invalid parameters,
critical/network/custom-driver paths and recovery remain open. No promotion.

## Handle I/O and direct critical-error checks

The --io oracle profile adds36 cases spanning access0/1/2, open/open-create/
replace-create, absent ordinary/readonly creation attributes, and existing
ordinary/readonly files. Successful handles undergo read, write, seek, reread
and close; final contents and attributes are observed. All36 pass in
build/extended-open-io-validation-v1.json. Carry is compared for each I/O call;
undefined flag bits and clock-dependent timestamps remain excluded.

research/probes/extendedopencritical.py calls AH6C directly against read-only
FAT12 B:, chaining the original default INT24 handler through a recording hook.
It retains public/extended results, callback AX/DI/InDOS byte, visible screens
and unchanged protected-image proof. Existing-file FFF, new-file F and existing
RFFF match native in extended-open-critical-validation-v1.json and corresponding
new/retry-validation-v1 reports. Callback InDOS is0 on both systems. This
measured fact supersedes assumptions about what the private nested dispatcher
would expose; full reentrancy and Abort remain unverified. No full service or
kernel completion follows from these profiles.
