# Console services

The original kernel now sends INT 21h AH=02h, AH=06h output and AH=09h through
standard handle 1 rather than unconditionally using BIOS video output. During
early startup, before the process handle environment exists, diagnostic output
retains a BIOS fallback. Redirected disk output uses the shared handle write
path. Character-device output still ultimately uses its existing device subset.

AH=02h and AH=09h apply a logical output column: carriage return resets it,
backspace decrements a nonzero column and line feed leaves it unchanged. Tabs
expand into spaces through the next multiple of eight. AH=02h returns AL=20h
for a tab, otherwise the supplied character. AH=09h returns AL=24h. AH=06h
output remains raw, including tabs, and returns the supplied character. These
handlers preserve the caller's flags on their tested successful paths.

`python3 tests/consoleout.py` runs an original COM probe on disposable PC DOS
and GPLDOS boot images. The probe saves stdout, replaces it with a disk file,
executes 12 output requests and restores stdout. It tests strings, single
characters, tabs, CR/LF/backspace column behavior, NUL and Ctrl-Z bytes and
empty strings. All output bytes, AL values and incoming carry clear/set match
on both runtimes. Host checks verify FAT mirrors and unchanged source images.
Captured bytes and source/probe hashes are in `build/consoleout-results.json`.
Existing boot/console/process/handle probes also pass with redirected output.

AH=01h/07h/08h and the input side of AH=06h now select standard handle 0.
CON retains BIOS keyboard handling; redirected disk input uses the shared byte
read path. AH=01h echoes through standard output with cooked expansion but
returns the original input byte, including a tab. AH=0Bh reports remaining disk
data without advancing the position. AH=06h clears ZF for an available byte,
including a literal NUL; EOF returns AL=00h with ZF set. Incoming carry is
preserved on the tested byte-input calls.

`python3 tests/consolein.py` runs identical original probes on both runtimes
with stdout and stdin redirected independently. Three four-byte fixtures test
ordinary characters, Ctrl-Z, FFh, NUL and tabs. It checks status before each
read and after physical EOF, AH=01h echo bytes, AH=06h nonblocking EOF, return
AL and CF/ZF with incoming carry clear/set. All 12 executions pass. The input
file, FAT mirrors and original images are checked, and captured results/hashes
are in `build/consolein-results.json`.

AH=01h/07h/08h now retry a zero-length redirected disk read rather than returning
a fabricated NUL byte. AH=06h keeps its nonblocking EOF result. The bounded
`tests/consoleeof.py` probe redirects stdin to an empty file, emits an entry
marker and invokes each function. Neither runtime emits its post-return marker
during the observation interval. The QEMU harness then terminates the disposable
guest and verifies its disk unchanged. All six runtime/function combinations
pass and record hashes in `build/consoleeof-results.json`. The harness accepts
an optional startup timeout, retaining its previous default for other tests.
These negative probes establish non-return during bounded observations, not
eventual completion, recovery when a file grows, or Ctrl-C responsiveness.

AH=0Ah now reads through standard input and echoes through standard output.
The editor stores a terminating CR, reserves that byte within the advertised
maximum, expands tab echo while retaining the tab byte, and erases the recorded
echo width on backspace. Full buffers discard additional characters with BEL.
LF echoes CR/LF without entering the buffer; Ctrl-Z is stored and echoed as
`^Z`. Normal line completion returns AL=0Dh and preserves incoming carry.

`python3 tests/consoleline.py` compares eight two-line fixtures with both carry
states on both runtimes: ordinary input, backspace, tabs, overflow, LF, Ctrl-Z,
and backspace over expanded tabs/caret echo. All 32 executions pass byte-exact
buffer and echo comparisons, including untouched buffer guards. Input files,
FAT mirrors and original images are checked. Captured buffers, echo and hashes
are in `build/consoleline-results.json`. Existing keyboard-console and boot
regressions also pass with the shared editor.

The expanded line suite adds advertised maximums
0, 1 and 255. Maximum zero returns AL=0 with carry preserved and consumes no
input; GPLDOS's former return path cleared carry and retained the caller's AL,
which is now corrected. Maximum one accepts only CR. Maximum 255 accepts 254
data bytes plus CR and rejects the excess with BEL. A 260-byte guarded fixture
checks the largest buffer and file-position queries verify input consumption
for every case, including zero consumption for maximum zero.

AH=01h/08h now dispatch a consumed Ctrl-C byte through INT 23h, echoing
`^C` and CR/LF first. IRET and RETF with clear carry continue to the next
input byte. RETF with set carry terminates the process, returning AH=01h and
AL=00h through the parent's AH=4Dh status query. AH=07h and AH=06h retain raw
Ctrl-C input. A stacked callback anchor normalizes IRET/RETF stack layouts.

`tests/consolebreak.py` compares continuing handlers, including one that calls
DOS AH=09h itself, on PC DOS and GPLDOS. Callback counts, input positions,
echoed bytes and flags match. `tests/consolebreakexit.py` compares custom
terminating handlers and parent return/status on both runtimes, and separately
checks GPLDOS's default terminating handler. In the reference COMMAND default
handler experiments, no return to the probe parent was observed during the
bounded interval; this is recorded rather than counted as default-handler
compatibility. Result files are `build/consolebreak-results.json` and
`build/consolebreakexit-results.json`. Existing byte-input, boot, process,
memory and handle regressions pass with the dispatch path.

Redirected AH=0Ah now invokes INT 23h for Ctrl-C with BREAK either off or on.
An IRET-returning handler causes the partial line to be discarded; subsequent
bytes form a new line. Editing data is staged internally and only the final
line and terminator are copied into the caller's buffer. This fixes stale
cancelled/deleted characters beyond the returned line. `tests/linebreak.py`
compares four fixtures with BREAK off/on on both runtimes: ordinary partial
lines, a shorter replacement line, repeated Ctrl-C and cancellation after tab
expansion. All 16 runs match buffers, guards, callback counts, input positions
and echo. Results and hashes are in `build/linebreak-results.json`.
The complete expanded line-input matrix also passes all 48 executions after
staging was introduced, including an added multi-backspace guard test and the
0/1/255 limits. Keyboard-console and boot regressions pass as well.

Keyboard AH=0Ah uses the same cancellation path now. `tests/keylinebreak.py`
opens CON as stdin, queues known ASCII/scan-code pairs with BIOS INT 16h/AH=05h,
and captures output independently through redirected stdout. PC DOS calls
INT 23h for the queued Ctrl-C with BREAK off and on, discards the partial line
and returns the subsequent line after the handler's IRET. GPLDOS matches in all
four runtime/flag executions, including caller guards and exact echo. The probe
flushes leftover queued keys before returning. Results and hashes are recorded
in `build/keylinebreak-results.json`. Existing redirected cancellation and broad
boot/console/process/memory/handle probes also pass.

BREAK=ON now triggers a keyboard Ctrl-C check on application entry for the
general AH=0Dh..6Ch class, excluding AH=33h/50h/51h/59h/62h. AH=0Bh performs
its keyboard check with BREAK off as well. The check peeks at CON input,
consumes only queued Ctrl-C bytes, invokes INT 23h and leaves other keys queued.
Internal nested DOS calls skip the general entry check; otherwise redirected
AH=02h/09h output routed through AH=40h would spuriously consume input.

`tests/breakpoll.py` compares 34 service requests with BREAK off/on, CON stdin
and redirected stdout. It queues Ctrl-C followed by X before each request and
checks callback counts, the next queued byte and exact echoed output. The probes
cover general services, status/raw input, PSP/BREAK/extended-error exceptions
and an invalid function above the supported range. All 136 sampled requests
match. Raw service return words are recorded for context, but are not compared
as part of this polling contract; those services have separate compatibility
coverage. Results and hashes are in `build/breakpoll-results.json`. Byte-input,
callback reentry and broad boot/process/memory/handle regressions also pass.

The kernel now installs an INT 1Bh notification handler that latches a pending
BIOS Ctrl-Break event. CON byte reads consume that latch as byte 03h; checked
input and polling invoke INT 23h. AH=06h/07h raw reads return 03h without the
callback and leave queued ordinary keys intact. AH=0Ch flush clears the pending
latch. Repeated notifications before delivery coalesce into one event in the
tested reference and GPLDOS implementation. The handler preserves registers
and returns through IRET.

`tests/hwbreak.py` compares notification alone, BIOS 40h:71h flag alone, both,
and double notification with BREAK off/on across the same 34 requests. Setting
the BIOS flag alone produces no DOS callback; INT 1Bh notification does. All
16 executions (544 sampled requests) match callback counts, keyboard consumption
and echo. Raw input return bytes are also checked. Data files, FAT mirrors and
original images remain checked. Captured results and hashes are in
`build/hwbreak-results.json`. The ordinary Ctrl-C polling matrix and broad
boot/console/process/memory/handle regressions pass with the installed handler.
These are controlled BIOS protocol tests, not physical key-scan/IRQ9 tests.

Handle reads (INT 21h AH=3Fh) from cooked CON now use a shared line
cache, include CR/LF, and retain unread bytes across partial requests and
separately opened CON handles. A Ctrl-Z at the beginning of a newly collected
line returns zero bytes, stores 1Ah in the first caller-buffer byte, and latches
EOF for that open file description. A fresh CON open can read the next line;
Ctrl-Z within a line remains data. Input echo goes directly to CON even when
standard output is redirected. Zero-length reads leave input queued.

`tests/conread.py` compares seven cases against the supplied PC DOS boot image:
partial reads, shared cache across opens, latched EOF and recovery by fresh open,
embedded Ctrl-Z at two request boundaries, and a zero-length request. All 28
read results, carry bits, complete 16-byte buffers and redirected output match.
Both FAT mirrors and unchanged source images are checked. Results and the kernel
hash are recorded in `build/conread-results.json`. The internal editor is limited
to 254 data characters per line. Long-line behavior, EOF reset by flush, recursive input, and break callbacks
during these handle reads remain unverified.

CON IOCTL AX=4401h now sets the low device-information flags and AX=4400h
reports them; the device bit remains set. A nonzero high input byte is rejected
with error 13 without changing the flags. The setter returns the previous low
flags in AL. The binary bit (20h) selects raw AH=3Fh reads: collect the requested
byte count without echo, CR/LF conversion, Ctrl-C dispatch or Ctrl-Z EOF. Extended
keys return the zero prefix and scan code. Clearing the EOF-ready bit (40h)
makes reads return zero; restoring it resumes input after a leading Ctrl-Z.
The NUL flag (04h) also makes a CON handle read return zero. These flags remain
attached to the shared SFT, and the public SFT device-information view exports
them. IOCTL adds 8000h to those public flags; that bit is not stored in the
public CON/NUL entry. AUX/PRN setters and direct public-SFT flag changes remain open.

All 13 scenarios in `tests/conmode.py` match the reference. They cover flag values, invalid high bytes, control/extended keys,
EOF reset, transitions between cooked/raw reads, and duplicated versus freshly
opened handles. It compares setter AX/carry, device information, all read results
and complete buffers with PC DOS, while checking no redirected echo, matching
FAT mirrors and unchanged source images. The evidence is recorded in
`build/conmode-results.json`. Arbitrary
flag combinations, blocking behavior with an incomplete raw request, BREAK=ON
polling and process inheritance still need dedicated probes.

IOCTL AX=4406h input readiness and AX=4407h output readiness now have
initial CON/NUL/disk-handle implementations. CON input status peeks the BIOS
keyboard or a pending extended scan byte without consuming it. It does not use
the cooked line cache, and the sampled binary/EOF/NUL mode flags do not suppress
keyboard readiness. NUL reports ready. Disk input status peeks the next file byte
without advancing position; an empty, exhausted, past-EOF or write-only disk
handle reports no readable byte. An embedded 1Ah remains a readable disk byte.
The reference return word also exposes the peeked byte in AH, or 1Ah for disk
EOF; CON empty returns AX=0000h. Output status returns AX=01FFh for the supported
handles even when they were opened read-only. Invalid handles return error 6.

All 20 scenarios (80 status queries per runtime) in `tests/iostatus.py` match
PC DOS. The test compares repeated input/output queries, full return words and
carry, untouched read buffers, current file positions, file contents, no redirected
echo, matching FAT mirrors, and unchanged source images. Its cases cover empty,
queued and extended keys, pending extended scan bytes, cached cooked tails,
latched EOF, modes, NUL, disk data/control bytes, EOF/seeks, write-only handles and
invalid handles. Evidence and kernel hash are in `build/iostatus-results.json`.
AUX/PRN readiness, physical serial/parallel flow control, pending Ctrl-Break and
BREAK=ON callback behavior during status queries, media faults, and status across
process changes remain unverified.

NUL now accepts IOCTL AX=4401h mode changes with the same high-byte validation
and previous-flag return convention. Its ordinary read returns zero and clears
the EOF-ready flag (40h); a zero-length read leaves the flags unchanged. If the
NUL flag (04h) is cleared and EOF-ready remains set, PC DOS reports the requested
read count while leaving the caller buffer untouched, in both sampled binary
and cooked modes. GPLDOS now reproduces that behavior. Duplicates share flags;
a fresh NUL open starts with C4h. The public CON/NUL SFT flags and post-read
IOCTL report now agree with the reference, including leading Ctrl-Z and a CON
handle configured with the NUL flag.

All 17 scenarios in `tests/nulmode.py` match PC DOS. The test compares mode
setters, queries before/after reads, all read
counts/carry and complete buffers, duplicates/fresh opens, zero-length reads,
and the public SFT device-information field. The lookup follows the process JFT
and linked SFT list, selecting the advertised DOS-version stride for each runtime.
It also checks FAT mirrors and unchanged source images. Evidence is recorded in
`build/nulmode-results.json`. Boundary buffers, process inheritance of these flags,
direct SFT flag edits and other NUL operations remain open.

Access-mode checks for character handles now have a dedicated reference matrix
in `tests/devaccess.py`: CON and NUL opened read-only, write-only or read/write,
AH=3Fh/40h, and zero/two-byte requests. The four additional disk controls cover
reads on write-only files and writes on read-only files. All 28 cases match:
forbidden access returns error 5 even for a zero-length request. Complete read
buffers, unchanged disk payload and redirected output, FAT mirrors and source
images are checked. Evidence is in `build/devaccess-results.json`.

CON AH=40h writes now distinguish cooked and binary modes. Cooked writes expand
tabs to the next eight-column stop, maintain the DOS output-column state, and
stop before Ctrl-Z, returning the number of source bytes preceding it. Binary
writes send controls literally and do not update that cooked column state.
Clearing EOF-ready does not suppress output, nor does setting the NUL flag turn
a CON write into a discarded NUL write in the sampled reference. NUL device
writes still discard data and return the requested count. Internally generated
legacy output bypasses a second cooking pass, preserving AH=02h/06h/09h semantics.

All 16 scenarios in `tests/conwrite.py` match PC DOS. The test compares AX/carry,
BIOS cursor coordinates and 32 text cells
across two rows. Cases cover tabs, Ctrl-Z in the middle/at the start, empty writes,
CR/LF, backspace, NUL, mode flags and subsequent AH=02h tab/AH=09h output through
a CON stdout alias. It checks that explicit CON output leaves the redirected
file empty, matching FAT mirrors and unchanged source images. Evidence and kernel
hash are in `build/conwrite-results.json`. Output Ctrl-C/Break, screen wrapping,
long writes and boundary buffers, physical display differences, device errors,
and more combinations of flags remain open.

`tests/writebreak.py` checks queued Ctrl-C during CON writes and legacy output.
All 28 cases compare callback counts, remaining keyboard byte, AX/carry, cursor,
32 video cells and redirected echo, with unchanged source images and matching
FAT mirrors. Sampled AH=40h writes poll with BREAK on, including zero-length
writes; BREAK off leaves the queued byte untouched in both cooked and binary
modes. AH=02h/06h/09h in the tested CON-stdout cases also leave it untouched with
BREAK off/on. Results are in `build/writebreak-results.json`. This does not cover
physical key interrupts, Ctrl-Break notifications, callbacks during a long write,
or all callback return conventions/context.

This is initial coverage. Full line-editor controls/recall, segment boundaries, edits across LF or screen wrapping, full Ctrl-C/Break behavior, closed/read-only/full
stdout errors, devices beyond the existing CON/NUL subset, process interactions,
unsampled column synchronization and direct BIOS output and all flags beyond the
sampled flag behavior remain open. AH=01h/07h/08h EOF recovery/error behavior, invalid
stdin, redirected flush semantics and device input beyond CON still need probes.
In particular, unsampled BREAK=ON services/subfunctions, redirected-stdin polling,
CON-output polling, physical Ctrl-Break scan/IRQ9 delivery, default
COMMAND-handler flow, recursive break callbacks and complete callback context
contracts and recursive buffered input remain open.
AH=09h currently writes one character at a
time; the probe establishes behavior rather than bulk-output performance.

CONFIG.SYS BREAK ON/OFF now initializes extended checking before the command loop.
`tests/configbreak.py` verifies the startup state through a real Ctrl-C callback,
not only a flag query. Runtime AH=33h carry and normalized-DL behavior is covered
by `tests/breakmode.py`. See [CONFIG.md](CONFIG.md) for grammar, captures and the
remaining startup gates.
