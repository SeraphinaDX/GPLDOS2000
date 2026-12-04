# CLS compatibility investigation

## Whole-program decompilation inspected first

The supplied COMMAND table in build/pcdos-re/shell-command-table.json dispatches
CLS to transient21D3, with flags0. Saved whole transient exports in
build/pcdos-command-copy-registers-v1 were reused before implementation:
2000:21D3,223E,2261 and the corresponding assembly listing. Source artifact SHA256
is6bdab428500f5d57d099e63d63f5e4f4f0c1c4708920618aa734e239d1c0f239.
The existing whole-program inventory, indirect-flow gaps and register/segment
limitations remain open; exporting these routines does not prove full recovery.

21D3 queries INT2F AX1A00, attempts console window IOCTL440C with CX037F, then
queries stdout device status through4400. Nonconsole output takes2261, which
emits the four bytes stored at96A9 (count4 followed by ESC[2J) using AH06. Console
text clearing uses dimensions from the window result or BIOS data, clears with
attribute07, and homes the active page's cursor. Graphics modes take a mode-reset
branch. These are static findings; the measurements below establish tested
behavior. No recovered source was copied into the original implementation.

## Recorded native behavior

research/probes/clsreference.py records ordinary arguments, help, invalid switches,
mixed help/invalid switches, help suffix text, slashes inside arguments/quotes,
adjacent CLS/?, comma/semicolon separators, redirected input, redirected output
and append. Native help takes precedence over invalid switches. Ordinary operands
are ignored in the recorded forms. Invalid switches write `Invalid switch` to
stderr. All16 profiles preserve ERRORLEVEL7. Redirected output emits exactly
ESC[2J with no newline. Target creation/append contents and attributes/size are
compared; clock timestamps are retained but excluded.

Reference: build/command-cls-v2-reference.json. Prior clone without CLS:
build/command-cls-v1-clone-gpldos.json (eight-case initial profile).
Candidate parsing/output comparison: build/cls-v4-validation.json.
The COPY comparator is reused for streams/status/logical files; its default
limitations text names COPY rather than this actual profile.

research/probes/clsconsolereference.py uses authored COM fixtures to select a
video mode, fill all visible cells with colored X characters and set a nonzero
cursor. CLS then runs with stdout redirected to CON. A second authored fixture
records mode, cursor, BIOS row count and every character/attribute byte through
the diagnostic port. The three profiles are80x25 color(mode3),80x50 color(mode3
with BIOS font selection), and80x25 mono(mode7). Native clears all measured cells
to space/attribute07 and sets cursor0 without changing the selected mode/height.

Raw reports: build/command-cls-console-v1-reference.json and clone-gpldos.json.
tests/clsconsole.py compares all snapshots and streams/status and asserts that
native snapshots actually contain cleared cells and a home cursor. Comparison:
build/cls-console-validation-v1.json.

## Original implementation

src/commandcls.inc implements the command through public DOS/BIOS calls. It scans
help before rejecting other switches, preserves the prior status, queries stdout
and console-window support, emits the redirected sequence, and clears text modes
using their reported dimensions. The command parser recognizes the recorded
adjacent CLS delimiters. Makefile dependencies, HELP and the packaged README list
the command. No supplied binaries or recovered code are packaged.

Candidate: build/candidates/command-cls-v2. It retains the preceding
exec-handle-capacity-v1 kernel and adds CLS to COMMAND. Full graphics behavior,
ANSI/window-driver paths, other pages/modes/column counts, malformed device replies,
device I/O failures and complete grammar remain unverified. This is partial CLS
compatibility, not a completed COMMAND milestone.
The packaged boot/COPY/reboot check passes, and an independent isolated rebuild
matches all payload bytes. build/command-cls-integration-v2.json binds the checks
to the candidate image.

## Additional video-mode and page observations

research/probes/clsdisplayreference.py extends native runtime observations to
40-column modes0/1,80-column mode2, mode3 active pages1/2, CGA graphics modes4/6,
and VGA256-color mode13h. Authored fixtures fill the observed video memory with
known colored text/byte patterns, set a nonzero cursor and select the active page
before CLS. A second fixture retains mode, column count, active page, cursor and
all sampled video bytes (including padding and surrounding text pages).

Both native and clone clear the active text region to space/attribute07, home
that page's cursor and leave surrounding pages/padding unchanged. The three
graphics profiles retain their mode, return to page0/cursor0 and clear the measured
video memory. These runtime results agree with the inspected21D3 graphics-mode
reset branch and223E text-page operations. No implementation change was needed.

Raw reports: build/command-cls-display-v1-reference.json and clone-gpldos.json.
The corresponding build/cls-display-v1-*-video.bin files retain complete sampled
bytes. tests/clsdisplay.py verifies trace hashes, re-extracts every sampled region,
compares exact native/clone bytes and metadata, and checks native results against
the known fill/clear patterns. build/cls-display-validation-v1.json passes all8.
This brings measured video profiles to11; it does not establish all video-mode,
palette, ANSI, window-driver or BIOS-fault behavior. All runs used QEMU's BIOS;
these particular display profiles have not been repeated in86Box.
