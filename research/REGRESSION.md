# Kernel regression checkpoints

## Integrated system-state full checkpoint

The 47,217-byte kernel is SHA-256
`908441c458cb31f8429f0c304468393ddcb183825bd55b0b87c0e2218efa22e4`.
The combined disk/system query state changes are integrated. Forty-eight
carry/error-state comparisons pass, and directory-rename tests pass native
FAT12/16 checks plus immediate/delayed reference profiles. Setup installation,
reboot and Watcom tool checks pass; the development setup floppy contains this
kernel. `build/systemstate-integrated-validation.json` records the focused scope,
source/report/log hashes and setup manifest. Eight selected regression scripts also pass, including all 50 driver extended-error
cases; `build/systemstate-selected-regression.json` records completion. The full
83-script target passed with unchanged source/build inputs. Frozen inputs are in
`build/systemstate-full-start.json`, output in `build/systemstate-full-regression.log`,
and completion in `build/systemstate-full-regression.json`. The independent
`build/systemstate-full-verification.json` rechecks every input hash, all 83 logged
commands, the log hash and setup payload kernel identity.

The previous full-run failure was diagnosed as a timing-dependent PC DOS CWD
result, not a native failure. [DIRECTORY-CWD-TIMING.md](DIRECTORY-CWD-TIMING.md)
records the repeat experiment, corrected reference assertions and the native
CWD-cache behavior still missing. The grouped-read/block-critical candidates
remain isolated and are not included in this setup floppy.

## Earlier default critical-handler focused checkpoint

The 47,139-byte kernel has SHA-256
`9d937b30810158dc089a002621e1a5cc591db165e6229229373db9fd22709ffe`.
Seven interactive action cases, two Abort/parent-cleanup cases and two cooked
column cases compare successfully with PC DOS. Setup installation/reboot and
Watcom-built tool checks pass; the development setup floppy contains this kernel.
`build/default-focused-regression.json` records the reports and setup manifest;
`build/default-build-regression.log` contains setup/compiler output.

The expanded 82-script full run completed 81 scripts successfully, then failed
in the final dirrenames.py PC DOS reference run at stage J. The native cases
passed before that reference failure. A standalone rerun of the complete
dirrenames.py passed, using the same source-image hash. This is an intermittent
reference result requiring diagnosis, not a green full-suite invocation.
`build/default-full-regression.json` records the failure and passing recheck;
`build/default-dirrename-recheck.log` contains the recheck output. Frozen inputs are in
`build/default-full-start.json` and output in `build/default-full-regression.log`.
No source/build input hashes changed during that run.
[DEFAULT-CRITICAL.md](DEFAULT-CRITICAL.md) describes the implemented behavior and
remaining scope. No broad kernel completion gate is declared complete.

## Earlier character-driver extended-error checkpoint

The earlier 46,759-byte kernel is SHA-256
`9492ae9f9ddd8354fec9fbaa943c0218729f453930ea3c6b999b48d54d62c4c6`. It passed seventeen selected scripts, including fifty
extended-error comparisons with PC DOS across callbacks, API results, retries,
notifications, status queries and operation loci. Boot/EXEC/memory, SFT, InDOS,
existing console/driver/error/Abort checks and setup/Watcom checks also pass.
The rebuilt development setup floppy contains this exact kernel.

`build/extended-regression.json` records source/build/test/report hashes and the
selected scope. Logs are `build/extended-final-regression.log` and
`build/extended-build-regression.log`. The preceding notification kernel passed
all 78 scripts; the current full target contains 79 scripts and has not been
rerun in full after this change. [EXTENDED-DRIVER-ERRORS.md](EXTENDED-DRIVER-ERRORS.md)
records the measured behavior and limits. [DEFAULT-CRITICAL.md](DEFAULT-CRITICAL.md)
records the subsequently implemented default handler and its focused comparisons.


## Open/close notification checkpoint

The current 46,528-byte kernel has SHA-256
`64ec45dc2d044231e065dffab5bea3bb9c5cfb5cade6e47144b838d158881081`. Four focused scripts passed:
sixteen notification cases, six callback JFT/SFT-state cases, five close-count
profiles, and eight Abort/cleanup scenarios. Setup installation and Watcom-built
tools also pass, and the rebuilt development setup floppy contains this kernel.
`build/notify-regression.json` records the hashes and focused validation scope;
logs are `build/notify-focused.log` and `build/notify-build-regression.log`.

The expanded full target passed all 78 scripts.
`build/notify-full-start.json` records the frozen inputs,
`build/notify-full-regression.log` contains the output, and
`build/notify-full-regression.json` records successful completion with no changed
source or build hashes. The full run is specific to this kernel build. [DRIVER-NOTIFY.md](DRIVER-NOTIFY.md) describes implemented
notification behavior and the remaining kernel limitations.


## Character read/write critical-error checkpoint

The current 46,379-byte kernel has SHA-256
`1357e25c9139a2d975dda95e6b08b457f2703afe58c1e8aea2f18293d71c9ff0`. It passed thirteen selected scripts covering boot/EXEC/memory,
SFTs, InDOS, existing console/readiness behavior, installed-driver loading,
read/write critical actions, callback state and abort cleanup. The new I/O
matrix compares 29 cases with PC DOS, the critical-state probe compares four,
and the expanded parent/child abort probe compares six. Setup installation and
Watcom-built tools also pass, and the rebuilt development setup floppy contains
this exact kernel.

`build/driverio-regression.json` records commands, hashes, captures, setup
metadata and limits. Logs are `build/driverio-final-regression.log` and
`build/driverio-final-build.log`. At the read/write checkpoint the full target contained 75 scripts and
was not rerun in full for that build. Earlier full-suite checkpoints below
are separate historical builds. [DRIVER-IO-ERRORS.md](DRIVER-IO-ERRORS.md)
records the measured contracts; [DRIVER-NOTIFY.md](DRIVER-NOTIFY.md) records
remaining native notification-error mismatches. The kernel and distribution
remain incomplete.


## Installed-driver I/O and readiness checkpoints

The driver-I/O build passed the full 70-script `make test` target. Its report is
`build/device-regression.json`, with output in `build/device-regression.log`.
That kernel is 46,030 bytes, SHA-256
`910bcd4fababe57a14695bf3eec541c774e2741fa4896d468b641428af370b42`.
Setup and Watcom checks also passed for that build.

The subsequent readiness/INT24 extension is 46,250 bytes, SHA-256
`2796cf4354b7101dfcdb74f57ae1975e0fb9458d69104aab9b125cdf4040149d`. It passed ten selected scripts covering kernel limits, boot,
EXEC/memory, public SFTs, existing readiness and console I/O, driver loading,
readiness packets, callback actions and critical-abort cleanup. There are eight
normal readiness cases, fourteen error/action cases and two abort scenarios,
all compared with PC DOS. The setup installer and Watcom checks also passed;
the rebuilt development setup floppy contains this same kernel.

`build/readiness-regression.json` records the selected commands, current source,
test/build/report hashes and the setup manifest. Logs are
`build/readiness-regression.log` and `build/readiness-build-regression.log`.
At the readiness checkpoint the full target included 73 scripts; it was not rerun in full
after this extension. The two checkpoints must not be described as one complete
73-script run. [DRIVER-STATUS.md](DRIVER-STATUS.md) records implemented behavior
and the remaining general critical-error, driver and kernel work.


## FILES and external-SFT checkpoint

The complete `make test` target passes all 69 scripts with configured FILES
capacity, shared standard CON descriptions and the external public SFT. The
script list, current source/test/build hashes, completion time and full log hash
are recorded in `build/files-regression.json`; output is in
`build/files-regression.log`.

Tested kernel SHA-256:
`8b034e6ef05f675857d140108b49708cfd9df9bb6291eeabfb934b40be59cf86`

The kernel is 44,452 bytes and remains below the existing 56 KiB stack guard.
An independent linked-symbol guard also checks that the external maximum SFT
fits between BIOS memory and the root environment. The focused FILES oracle
was rerun after adding highest-slot read and public-position/size assertions;
its current captures supplement the full-suite run, as noted in the report.

`make setup-test` and `make watcom-test` also pass. The rebuilt development
setup image contains this same kernel hash. Their logs are
`build/files-setup-regression.log` and `build/files-watcom-regression.log`.
The development test disk explicitly configures FILES=128; the absent/empty
configuration default is the measured DOS value of 8. [FILES.md](FILES.md)
describes the capacity and memory-layout scope. DOS-hosted self-build, dynamic
resident allocation, sharing/locking, driver loading and the remaining full
distribution/kernel gates are still open.

## Earlier calendar and timestamp checkpoint

The complete `make test` target passed all 39 scripts after adding clock and
calendar services, rollover handling, automatic handle timestamps and deferred
FCB metadata publication. The run used QEMU 11.1.3.
`build/kernel-regression.json` records the successful command, test list,
completion time, source/test hashes, build hashes and successful log hash.
The complete output is in `build/kernel-regression.log`.

Tested kernel SHA-256:
`87660fdc477991800cacb82ac123e8e4707eb97db84fbcee877c2aff1538f383`

The initial run failed at the media-swap test's byte-exact expected image: it
allowed the data change but omitted the newly implemented close timestamp.
`tests/media.py` now explicitly configures a UTC RTC, decodes the packed FAT
time/date and verifies it lies within the run window at two-second resolution.
Only those four directory bytes and the expected payload byte may differ;
every other image byte remains checked exactly. That focused test and the
subsequent complete rerun pass. `build/kernel-regression-initial.log` preserves
the initial failure; no kernel behavior was weakened to satisfy that assertion.

The target includes boot and malformed-image guards, COM/MZ process lifecycle,
memory allocation, handles/SFT/JFT, console, directory and file mutations,
FAT12/FAT16 allocation, media changes, block requests, FCB services, shell
lookup, temporary/exclusive creation, date/time/RTC and live midnight probes,
file timestamp lifecycles and write-verification fault injection. Individual
runtime reports and research notes describe the exact assertions and PC DOS
oracle coverage. Some tests are GPLDOS-specific rather than comparisons.

This checkpoint establishes regression coverage for the tested behavior only.
It does not complete any broad gate in [FOUNDATION.md](FOUNDATION.md), establish
all DOS services as compatible, or validate Windows enhanced mode. Setup-media,
utility and DOS-hosted compiler tests are separate targets and were not part
of this run. Bundled application work remains deferred until the kernel milestone.

The staged buffered directorycache integration initially stopped after68 selected
scripts passed: media.py's final protected write still expected an immediate
AH40 failure. Failure/report and unchanged-input manifest remain in
`build/integration-directorycache/build/integration.*`. The new original fixture
`research/probes/media-buffered.s` requires AH40 success/count1/no callback,
then close6/ext83 with exactly one AX3F01/DI0 callback, and invalid second close.
Its old INT24 is restored afterward. All existing host media/configuration,
stale-handle/search/CWD, recovery, timestamp and image invariants are retained.
Complete media.py passed on the same directorycache kernel. Evidence:
`build/media-buffered-integration-validation.json`. Remaining scripts are run
with a separate frozen tail manifest; this is segmented validation, not a
full-suite pass. The protected-floppy test remains excluded and deferred
truncation is unresolved. Main source/setup remain unchanged.
