# Kernel layout candidate

The renamev5 kernel occupied 57341 bytes, leaving 3 bytes below the E000
near-code guard. The isolated kernel-layout-v1 candidate occupies 52732
bytes, leaving 4612. The E000 guard, F000 stack top and upper scratch areas
are unchanged.

B's 4608-byte FAT buffer now uses the existing segment/offset abstraction
at 0620:0000 (physical 6200..73FF), instead of occupying the kernel image.
The synthetic parent environment moved from 0700 to 0760 (7600..76FF).
Its PSP environment pointer was updated. The buffer is populated by the
normal FAT read before use; no supplied binary is changed.

Reserved ranges inspected in source:

| Region | Physical bytes |
|---|---|
| Public SFT, maximum255 entries | 2000..54D0 |
| Verification scratch | 6000..61FF |
| B FAT | 6200..73FF |
| Initial environment reservation | 7600..76FF |
| Synthetic parent PSP | 8000..80FF |
| Fixed-disk FAT scratch | 9000..FFFF |
| Kernel load address | 10000 |
| Kernel stack reservation | 1E000..1EFFF |
| Existing kernel config/console scratch | 1F000 and above |
| First MCB | 1FFF0 |

Assembler checks protect the B FAT/scratch/environment/PSP boundaries.
The initial environment is a fixed short template; its future growth needs
an explicit bound. Bootloader transient buffers are consumed before the
kernel initializes the public SFT. The kernel switches to its own stack
before using these reservations.

`build/kernel-layout-ab-validation-v1.json` records alternating A/B writes
with VERIFY ON, B rename, host FAT-mirror/content checks, child launch and
reboot persistence. The packaged boot acceptance also passes. Broader API,
fixed-media, drivers and low-memory behavior remain validation requirements;
this candidate has not replaced the promoted renamev5 package.

FAT12/FAT16 FCB rename API regressions and reboot checks also pass:
`build/kernel-layout-fcb-regression-v1.json`.

Independent guarded-source rebuild `build/candidates/kernel-layout-v1-repro`
is byte-identical across all seven packaged payloads. The compile-time
initial-environment size check now rejects growth beyond256bytes.
`build/kernel-layout-exec-environment-v1/validation.json` retains12 native/clone
observations for six string extents512,513,1024,4096,32768,32769, checking
copy extent, executed pathname trailer, child MCB ownership/allocation and
invalid-environment error10. All pass. Rename regressions on the relocated
kernel are still running; this evidence does not prove all low-memory users.

Layout integration gates now pass: original32 plus expanded68 rename cases,
12 explicit EXEC-environment observations, FAT12/FAT16 FCB rename/reboot,
A/B VERIFY writes and persistence, packaged boot, and byte-identical clean
rebuild. `build/kernel-layout-integration-v1.json` binds the evidence. Latest
validated development package is `build/candidates/kernel-layout-v1-repro`.
Its52732-byte kernel has4612bytes belowE000; stack/scratch guards unchanged.
Full driver/minimum-memory/API behavior and whole compatibility remain open.
