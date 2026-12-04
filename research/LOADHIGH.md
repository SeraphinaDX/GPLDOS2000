# LOADHIGH/LH investigation

## Whole-program recovery context

Before implementation, the existing whole COMMAND export in
build/pcdos-command-copy-registers-v1 was inspected. LOADHIGH and LH both
dispatch to transient64FA. Reviewed functions include64FA,6512,653C,6579,
659E,5E1A,5ED1,5F16,5F73,5F96,6048,5FC5,60B6 and618B. Saved pseudocode
retains FLAGS/segment uncertainty, stack-pointer warnings and an unresolved
indirect dispatch at64FA. It does not establish complete LOADHIGH recovery.
The whole-program coverage audit remains build/pcdos-recovery-audit.json.
build/loadhigh-analysis retains parser/entry disassembly and source/export
hashes. Recovered vendor code remains research material only.

The entry prepares parser/region state, separates the executable and tail,
then enters allocation-region handling before execution. 5FC5 checks the AL
region value against0F;6048 includes decimal/hex numeric conversion and overflow
paths;60B6 shifts the parsed minimum size. These static findings motivate
further tests, not unrestricted assumptions about accepted numeric syntax.

## Native no-UMB-provider observations

research/probes/loadhighreference.py records16 command forms for each alias,
17 LH region/parser cases, and5 child/parent allocation-state cases:54 cases
total. The native fixture uses PC DOS with FILES40 and no UMB provider, QEMU
pc/TCG16MiB, disposable1.44MiB FAT12 copies. Original runtime/image bytes
remain preserved. commandmatrix retains exact stdout/stderr/status and VGA
captures. Each ordinary command case first runs ERR7 to establish prior status.

Both aliases behave identically in the recorded forms. Missing operands print
Required parameter missing; /X prints Unrecognized switch. A missing target
or ECHO builtin prints File not found. A named batch target prints Cannot
Loadhigh batch file. Those diagnostics go to stderr and preserve7. ERR0 runs
and changes status to0; ERR7 preserves7. Basic /L:0, /L:1, /L:0;1, /S and
combined /L:1 /S forms accept the external program despite no UMB provider.
/? displays exact help, including after the executable name. The help text
does not enumerate /S even though the recorded /S form is accepted.

Region diagnostics are measured separately. /L and malformed minimum sizes
produce LoadHigh: Invalid argument. Empty, negative,16,255 and trailing-empty
region forms produce A bad UMB number has been specified. The recorded65536
region value is accepted, as are minimum sizes0,65535,65536, repeated region0,
lowercase /l and adjacent /S/L:0 or /L:0/S. /Sx is parsed far enough to yield
File not found rather than Unrecognized switch. No general modulo/range rule
is established solely by these cases; full numeric grammar remains open.

An original LHSTATE.COM queries AX5800 and5802 before LOADHIGH, inside the child
and afterward. It records four bytes per invocation, encoding a failed query
asFFFF. All five profiles have three complete records, each showing strategy0
and UMB-link state0. This proves child execution and unchanged observed policy
for these no-provider/default-policy forms; nondefault policies and UMB-enabled
allocation are unverified. Fixture source/COM are in loadhigh-state-v1-artifacts.

Native evidence is in command-loadhigh-lh-v1-reference.json,
command-loadhigh-long-v1-reference.json, command-loadhigh-regions-v1-reference.json
and command-loadhigh-state-v1-reference.json under build. The earlier GPL-DOS
had no LH/LOADHIGH implementation. Baseline comparisons for the32 alias cases
are retained as loadhigh-lh-before-validation-v1 and its long counterpart.
No clone or image was changed during that initial investigation.

## Original frontend and conventional fallback

src/commandloadhigh.inc now supplies the shared LH/LOADHIGH frontend. It parses
the measured /S and /L forms with a32-bit numeric accumulator, preserves the
observed low-byte region check, and executes external targets through shared
lookup/EXEC. The shell's batch-target path rejects a LOADHIGH target before
opening a batch reader. Builtins do not dispatch as builtins in this path.
Help and diagnostics match the recorded native bytes; successful child status
is obtained through AH4D and measured parser/lookup errors preserve prior status.
Dispatch, Makefile, HELP and packaged README list both aliases. Sources before
this extension are in research/baselines/pre-command-loadhigh.

The --launch profile adds8 native cases using original LHTAIL.COM to emit its
actual PSP argument tail. It covers plain and /S or /L launches, qualified paths,
quoted-target failure, literal quoted/punctuation arguments, output creation and
append. Append intentionally observes the file created by the preceding case
in the same fixture group. The first clone passed an extra space for redirected
output; that failure is retained in loadhigh-launch-before-validation-v1.json.
The corrected path removes only parser-inserted redirection gaps before making
the child tail. Full filesystem metadata and all redirection positions remain
unverified by these stream comparisons.

Candidate command-loadhigh-v2 matches all62 native cases in the five
loadhigh-{lh,long,regions,state,launch}-validation-v2 reports. This includes the
three complete before/child/after allocation records in each measured state
case. tests/loadhighinteractive.py checks both typed aliases, exact child tail,
status7, batch rejection, missing-file diagnostics and console recovery.
Boot/COPY/reboot and independent isolated builds pass. Kernel bytes are unchanged
from disk-ioctl-info-v1. build/command-loadhigh-integration-v1.json retains final
checks and hashes.

This is the frontend and measured no-UMB fallback, not completed LOADHIGH.
No upper-memory arena exists, and parsed region/minimum-size/shrink options
cannot yet select upper memory. Nondefault policy handling and upper-memory
placement remain unfinished. The frontend currently maps unclassified EXEC
errors to File not found; complete native error mapping/recovery also remains
unfinished. Adjacent keyword switches, numeric hex/overflow boundaries beyond
the recorded forms, redirection errors and all remaining grammar require further
native investigation. Passing no-provider cases does not fulfill UMB behavior.

## Implementation requirements and remaining investigation

The clone must implement the shared alias frontend and exact measured help,
parser diagnostics and status behavior; invoke external programs through normal
lookup/EXEC while rejecting batch files and builtins; preserve argument and
redirection behavior; and implement actual upper-memory policy/region behavior
with correct fallback and restoration. The frontend release's kernel supported
only conventional policies0..2. Later policy-bit work is in UPPER-STRATEGIES.md;
no UMB arena exists yet. A conventional EXEC wrapper alone would not fulfill
LOADHIGH compatibility.

Open work includes whole parser recovery, numeric overflow/hex/duplicate-region
rules, target lookup and error recovery, executable arguments, redirection,
nondefault policy restoration, child memory placement, UMB providers/region
selection/minimum sizes/shrinking, low-memory errors and cleanup, resident state,
Ctrl-C/Break, devices/redirectors, locale/DBCS and full register contracts.
LOADHIGH, LH, kernel/COMMAND and whole-program recovery remain unfinished.
