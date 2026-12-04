# Process and memory investigation

An isolated dynamic-environment candidate is retained under
`build/candidates/exec-environment-v1/`, built by `research/probes/buildexecenv.py`.
Saved native EXEC decompilation at0006:97FF..983B scans up to8000h bytes for
the terminating double NUL, sizes an environment allocation from that extent
and pathname metadata, then copies the strings and appends the trailer. The
candidate replaces the clone's fixed36-paragraph/512-byte path with bounded
preallocation measurement and a rounded allocation including canonical pathname
space. Its kernel is57152bytes, within the unchanged56KiB limit. The change is now integrated into main kernel sources and the dedicated
boot floppy after the environment matrix, core API sequence and full primary
boot checks passed. `build/exec-environment-integration.json` binds those checks
and the archived prior sources. The packaged kernel matches the candidate hash
exactly. The separate, older full regression continues against its prior
development runtime; it is not validation of the newly integrated kernel.

`tests/execenvironment.py` compares explicit absolute-path EXEC cases on PC DOS
and the candidate.512,513,1024,4096 and32768 string bytes succeed;32769 is
rejected with error10 on both. Valid cases check the exact double-NUL extent,
trailer count/path, child ownership and sufficient MCB capacity. Twelve results
are in `build/exec-environment-v1-validation-v4/validation.json`. Early attempts
failed the test's relative-path assumption and assembler escaping; generated
probe sources/binaries remain in the earlier validation directories. Relative
EXEC trailer behavior remains a separate compatibility question, not proven by
switching the size tests to an explicit absolute name.

The candidate API image retains all existing fixture programs. Its core API
sequence passes SYSQUERY/SYSVARS, directory/DPB queries, allocation policies,
console, expanded handles, nested COM/MZ execution, status, file handles and
INT20 return. Full primary-boot checks also pass. The older main-kernel regression
remains a separate running check. Allocation failures, zero-segment environment
semantics, further layout/ownership lifetimes and full kernel equivalence are
not established by the environment matrix alone.

Post-integration tests on `build/bootfloppy/gpldos-boot.img` pass boot/reboot,
directory persistence, SET native-case comparisons and environment overflow
atomicity. The enlarged SET test fills a string region beyond512 bytes, rejects
an additional assignment without mutation, and verifies an identical listing in
a child COMMAND. This exercises the integrated kernel's removed512-byte limit
through the public shell rather than only the standalone loader probe. The
package reproduces from a second isolated build. Exact hashes and test reports
are bound in `build/exec-environment-integration.json`. SET's static2034-byte
limit remains distinct from the kernel's tested32768-byte boundary.

The original reference is `images/pcdos2000/disk01.img`, SHA-256
`9024f618aafb2f72c1f972a2b27477602dc218609fafa827d36a7f39fd22c3d6`.
Reference tests modify only a temporary copy, replace AUTOEXEC, and add the
original COM probes. QEMU uses read-only media. No IBM machine code is reused
in GPLDOS source or generated images.

## Observations

The standalone process probe passes on the reference and on GPLDOS. Its checks
include a COM stack with a zero return word, DS/ES/SS matching the program
segment, the PSP's INT 20h instruction, allocation limit and environment pointer,
command-tail handling, current-PSP query, interrupt-vector installation/invocation,
and the missing-file EXEC error. The parent probe passes a default FCB, verifies
restoration of the parent's PSP and Ctrl-C vector, and consumes the child's
termination status. The status is cleared after being read.

The first reference nested-EXEC attempt failed while the parent retained all
DOS-assigned memory. Resizing the parent block before EXEC made the same probe
pass. The original fixed-slot prototype concealed this requirement; it has been
replaced with initial MCB allocation/free/resize services. COM EXEC now allocates remaining available memory; MZ EXEC respects header
allocation limits. The COM stack is capped at 64 KB, following DOS conventions.

The memory probe exercises out-of-memory reporting, allocation, blocked growth,
freeing an adjacent block, successful growth preserving data, shrinking, freeing,
coalescing and invalid-segment errors. For invalid resize it accepts the
documented memory/MCB errors 7 or 9; it does not assert identical error selection.
A child deliberately leaves an allocation outstanding; the parent verifies that
the maximum free block is restored after each of two child runs.

## Reproduction and bounds

Run `make test` and `make reference-test`. Inspect `build/boot-results.json` and
`build/reference-results.json` for console output and hashes. These are recreated
by tests and removed by `make clean`. The reference runner refuses nonstandard
floppy geometry or differing source FAT copies. Source-image bytes are compared
after running the reference.

These results cover the explicit assertions, not all documented register
semantics, arbitrary programs, DOS filesystem compatibility, Windows setup, or
Windows enhanced-mode operation. The original Windows SETUP executable now displays setup screens on GPLDOS;
Windows enhanced-mode operation remains unverified.
Read-only handle access and MZ loading/relocation now have separate original
probes that also pass on PC DOS. Windows SETUP now loads its INF and reaches its XMS-manager installation stage
on GPLDOS, but Windows itself has not started; see [WINDOWS.md](WINDOWS.md).

### Executed pathname in the environment

The DOS environment trailer now contains the canonical full executed pathname,
including all parent directories. Previously it synthesized a root pathname from
only the final 8.3 component. `tests/envpaths.py` creates and executes
`EVPATH/CHILD.COM`; the child checks the trailer and returns its result through
AH=4Dh. The identical parent/child binaries pass under native C: and a disposable
PC DOS A:. Source images are checked unchanged.

The Windows loader trace exposed the impact: DOSX searched `C:\krnl386.exe`,
`C:\WINDOWS\krnl386.exe` and `A:\krnl386.exe`, despite the installed file being
`C:\WINDOWS\SYSTEM\KRNL386.EXE`. This was observed before the pathname fix;
installer completion still requires a new runtime observation.

### MZ /HIGH allocation and placement

An MZ image with both minimum and maximum extra-memory words zero requests the
LINK `/HIGH` layout. GPLDOS allocates the available conventional-memory block,
keeps the PSP at its low end, and places the load module near the upper end.
Placement uses the declared whole-page span minus the header, including unused
bytes at the end of the final 512-byte page. The module bytes actually read and
relocated still follow the declared exact file length. Overflow and minimum
allocation checks include the whole placement span.

`tests/highmz.py` runs the same original MZ on GPLDOS and PC DOS. Its 512-byte
module has a 32-byte header and a partially used second file page; it checks the
expected gap from the PSP, exact upper placement, relocated segment, initial
stack and termination. Both runtimes pass. The partial-page assertion caught a
first implementation that placed the module 30 paragraphs too high.

This is documented by Microsoft's [MS-DOS Encyclopedia, LINK /HIGH](https://msarchive.pcjs.org/mspl13/msdos/encyclopedia/section2/).
Windows KRNL386 requests this layout. The former low placement made its initial
heap and stack aliases collide; the first corrected placement passed the old
DOSX IRET fault and began opening the kernel and boot log. GUI acceptance still
requires observing the run with the exact final placement.
