# Original FC comparison utility

`src/utils/fc.c` and `fctext.h` implement original C89 binary and text comparison subsets
of PC DOS FC. Open Watcom builds it as a 16-bit DOS executable. The setup
builder and `MKSETUP.BAT` include `FC.EXE`; DOS-hosted compiler execution is
still unverified. `/B` selects binary mode explicitly; the tested BIN, EXE, COM,
SYS, OBJ and LIB extensions also select it by default. Other tested text names
select line comparison, and `/L` forces that mode. Full option/error compatibility
is incomplete, so the bundled-program catalog marks FC **partial**.

## Reference evidence

`tests/fcutility.py`, included in `make utility-test`, runs 90 command tails
against the supplied `DOS/FC.EXE` on PC DOS, then the original replacement on
PC DOS and GPLDOS. The standalone EXEC runner captures stdout and stderr
separately and records each termination status. Output uses a lossless byte
mapping for host comparison. These are QEMU observations, not decompilation.

The tested cases cover identical files, two empty files, differing bytes,
unequal lengths in either direction, an empty file paired with a nonempty file,
a difference at byte offset 65536, and a missing first or second file. Binary
fixtures include all byte values, including NUL, Ctrl-Z and FFh. The replacement
matches both output streams and all statuses byte for byte. Inputs and executable
bytes are checked unchanged, and FAT mirrors must agree.

The supplied PC DOS FC returns **0** for these tested comparisons, including
differences and the two missing-file cases. The replacement follows that
observed contract rather than assuming a different FC implementation's statuses.
A missing first file prints `File(s) not found : ...`; a missing second file
prints the comparison header and a runtime open-error message. Both go to
stdout in these cases. Other errors and options require their own probes.

Wildcard tests enumerate the first filename in directory order, then expand the
second as a DOS 8.3 template against each source name. `*` copies the remaining
source component and `?` copies one position. A second-operand question mark
whose source position is padding produces the tested expansion-failure message
and comparison continues with subsequent matches. Tests cover multiple source
matches, missing templates, extension changes, repeated/mid-command `/B`, and
explicit drive prefixes. The expansion diagnostic uses five literal separating
spaces rather than padding the first path to a fixed width.

First-operand enumeration excludes hidden and system files, even for an exact
name; read-only files remain selectable. A hidden file named as the second
operand can be opened. The host verifies unchanged attribute bits as well as
file contents. This differs from FIND's observed search mask and is kept as a
separate utility contract.

## Initial text mode

Text comparison streams through bounded windows (100 lines by default) instead of loading
whole files. Current probes cover identical text, changed/inserted/deleted lines,
truncation, empty files, multiple hunks, isolated matching lines, a shared final
line and 250-line inputs. The initial resynchronizer looks for two consecutive
matching lines and emits the observed difference blocks with adjacent context.
At the tested 100-line boundaries the prior context line is omitted, matching
the supplied utility. This is an observed output rule, not a decompilation claim
about PC DOS's internal buffers.

Tabs expand to eight-column stops for normal comparison. `/T` makes tabs literal
for matching, while the observed difference-block display still expands them.
Separate previous-line buffers retain each operand's context.

`/C` now compares lines without ASCII case distinctions during both ordinary
matching and resynchronization. Displayed text retains each operand's original
case, including the context lines. `/N` prefixes displayed lines with their
one-based original line number in a five-column field followed by a colon and
two spaces. Each input has its own streaming line counter, so insertions retain
different numbers on the two sides. Tests cover combined `/C /N`, `/N /T`,
truncation, empty input, resynchronization after a case-folded insertion and
numbering across the tested 100-line window boundaries.

`/W` trims leading/trailing spaces, compresses internal runs for matching, and
skips blank lines. It does not erase word boundaries: `alpha beta` differs from
`alphabeta`. Original text remains unchanged in difference blocks. Physical
line numbers are stored separately from filtered-window positions, so `/W /N`
retains the input's original numbering after blank lines. Tests cover combined
`/W /C /N`, whitespace-only input, and 500 physical lines with intervening blank
lines. Context at the observed buffer boundaries follows original physical
positions. With `/W /T`, literal tabs remain significant despite whitespace
compression; their display still expands to spaces.

`/A` abbreviates difference blocks longer than three displayed lines to the
first line, an unnumbered `...` line, and the final line. Context lines count
toward this threshold. Short blocks remain unchanged. The probes cover
insertions, three-line truncation, exactly four lines without context, empty
operands, numbered blocks and resynchronization failure. Original physical line
numbers remain on the first and last lines when `/N` is selected.

`/LBn` now selects the window capacity and `/n` selects the number of matching
lines used for resynchronization. Probes cover capacities 1, 2, 3, 4, 101 and
128 and matching counts 1 and 3 in addition to the default 2. One matching line
splits differences around an isolated matching line; a larger matching count
can keep them together. Aligned EOF can end the matching run in tested cases.
Context occupies a displayed block slot, which matters when a candidate would
exceed a small configured buffer. Failure output respects that capacity.

Line-pointer and physical-number arrays are allocated for the requested window,
with checked 16-bit allocation-size arithmetic and cleanup on allocation failure.
Only positive values representable by those allocations are currently accepted.
Zero, out-of-range values, memory-exhaustion diagnostics and complete parser/error
semantics still need reference tests; validation alone is not conformance.

If no resynchronization is found within a full window, the replacement prints
the observed resynchronization-failed message and the buffered lines, then stops
that comparison. Tests cover 100-, 101- and 150-line mismatching inputs and an
empty operand paired with 150 lines. The exactly-100-line case also reports
failure even when EOF is known. Like the other tested cases, these return 0 on
the supplied PC DOS FC. The tests compare full output, not just the diagnostic.

`build/fc-results.json` records command tails, outputs, statuses, executable/
probe/fixture hashes and source-image hashes. Environment: QEMU pc/TCG,
16 MiB, disposable writable FAT12 copies. Supplied images remain unchanged.
The shared executable runner creates a `LOGS` subdirectory for per-case stdout
and stderr, allowing the suite to grow beyond the FAT12 root-directory limit.
This capture change passed the existing FIND and FC probes before adding `/W`
cases and exercises directory growth on both runtimes. STATUS.BIN remains at
the root; host inspection follows the log directory's FAT chain.
The setup test runs both binary and default text comparison of README.TXT after
installing and booting the destination floppy.

## Remaining work

Remaining default-mode, resynchronization and buffer-limit rules,
remaining whitespace/option combinations, wildcard/path/device cases, help, localization,
remaining syntax/error cases, Ctrl-C and output failures remain open. Current
unsupported syntax returns 2 without a compatible diagnostic. File comparisons
stream data and use 32-bit offsets, but maximum-size and offset-wrap behavior
have not been established. Text lines use at most 32 KiB of temporary storage
each; memory exhaustion, byte-level text input edge cases and complete error
diagnostics need further work. Successful cross-compilation does not prove a
complete DOS-hosted build.
