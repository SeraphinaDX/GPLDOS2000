# CTTY investigation and original implementation

## Decompilation and binary evidence

The existing whole COMMAND export build/pcdos-command-copy-registers-v1 was
inspected before implementation, especially transient2273,2469,2494. The
whole-program audit build/pcdos-recovery-audit.json retains unresolved regions
and indirect targets; this investigation does not establish full recovery.
build/ctty-analysis/command.asm retains2273..2316 disassembly from the saved
COMMAND[9840:] transient image. The analysis manifest records source/export
hashes and tool version. Recovered vendor code remains research material.

Native22A5 opens the parsed name with AX3D02,22B1 queries AH4400,22B6 checks
DL80,22D3 writes two bytes to the proposed device,22E4 issues AH4401 with
DH0 and DL OR3,22EF closes handles0..2,22F7..2301 duplicates the opened
device three times, and2303 closes its extra handle. The postamble also updates
resident state from PSP standard-handle entries; clone resident/transient
representation differs and equivalence beyond public handles remains open.
The decompiler's far return and segment/FLAGS model remain imperfect.

## Native comparisons

research/probes/cttyreference.py records16 command cases with exact stdout,
stderr and EXEC status. Blank/unknown/missing names and ordinary files or
directories print Invalid device on stdout. CON/NUL, lowercase colon forms,
root-qualified CON and drive-qualified CON succeed in the recorded cases.
Quoted NUL is invalid. Extra arguments print Parse Error1051 with two CRLFs;
/? displays exact help, including when it follows NUL. Prior status7 survives
all16 forms. Evidence: build/command-ctty-v1-reference.json and clone-v2;
build/ctty-v2-validation.json passes all16 cases.

Six auxiliary profiles run an original CINFO.COM before and after the command.
It emits all three AH4400 device words and carry flags, plus the child's JFT
slot bytes, through portE9. The probe compares alias relationships rather than
assuming equal SFT indices across different kernels. The observer source/COM,
raw logs and report hashes are retained. It exits0, so these six cases do not
establish CTTY status preservation. Native CON produces80D3 for all three
handles, NUL80C7, with all three handles aliasing one SFT. Failed selections
leave distinct handles. The clone matches those relationships and character
device words.

The full auxiliary comparison FAILS:16 disk-handle device words differ.
Native returns0040 for some inherited disk handles where GPL-DOS returns0000;
native output handle1 changes to0000 after some diagnostics while handle2
retains0040. No meaning for that transition is established here. The clone's
file_ioctl path currently zeroes DX for disk files. tests/ctty.py retains these
as failures without masking bits. See build/ctty-handles-v2-validation.json.
This kernel compatibility gap was subsequently investigated and fixed for these
profiles; see DISK-IOCTL-INFO.md and build/ctty-handles-v3-validation.json.
The earlier failed report remains retained evidence.

## Original implementation and integration

src/commandctty.inc parses a single device name, implements measured diagnostics
and help, and uses public DOS open/IOCTL/write/close/duplicate services to replace
standard handles. Makefile, dispatch, HELP and packaged README expose CTTY.
Original sources before the change are under research/baselines/pre-command-ctty.
The kernel is unchanged from for-control-v1.

tests/cttyinteractive.py checks a batch switching to NUL, suppressing terminal
output, switching back to CON, and accepting subsequent primary-shell input.
This and packaged boot/COPY/reboot pass. Independent isolated rebuild payloads
match. build/command-ctty-integration-v1.json records completed checks and the
known failing full handle comparison; its partial status is intentional.

## Remaining scope

CTTY remains partial. Beyond the recorded disk IOCTL fix, all grammar/help/quoting forms,
serial/printer/custom drivers, blocking/read/write faults, IOCTL failures,
full JFT/SFT metadata, handle exhaustion, resident state, command redirection,
Ctrl-C/Break, alternate-device input and recovery remain unverified. Full
kernel/COMMAND compatibility and whole-program recovery remain unfinished.
