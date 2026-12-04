# DATE and TIME command compatibility

## Whole-program recovery reviewed before implementation

The supplied COMMAND table maps DATE to3234/file22692 and TIME to329E/file22798.
The saved whole export build/pcdos-command-copy-registers-v1 was inspected first:
3234,329E,3356,33B3,3310,5485,49B1 and558F, with the existing3B0B/date and05C4
interrupt-helper recovery. The handlers distinguish query/argument forms, call
the parser and DOS setters, and retry through buffered input on failure. The
saved C retains unknown register/FLAGS and shared-parser semantics. Supplied
assembly3356..33DE confirms AH0A buffered input and a following newline; DATE
also queries country information through AH38. Disassembly3234..33DF and
source/export/tool hashes are retained under build/datetime-analysis.
Existing whole-program coverage and recovery limitations remain open. No vendor
recovered code is compiled or supplied binary modified.

Supplied COMMAND SHA256:
6bdab428500f5d57d099e63d63f5e4f4f0c1c4708920618aa734e239d1c0f239.

## Native observations and authored tracing

research/probes/datetimereference.py sets the initial date to2000-01-02 and
time to03:04:05.06 through public DOS calls, checks setup status, then establishes
status7 before invoking DATE/TIME. Initial non-traced references contain23 DATE
and20 TIME forms. ENTER.DAT supplies blank input for cancellation. DATE's query
is stable under that setup; TIME's initial non-traced profile excludes no-argument
query because live hundredths vary.

The trace fixture installs an authored resident INT21 hook after clock setup.
It logs AH2B/AH2D requests (case ID,CX,DX) to the diagnostic port before delegating
to the original DOS handler. It restores the old vector when the containing
COMMAND terminates, preventing subsequent cases' clock setup from being logged
as command behavior. It also supplies a fixed AH2C return for deterministic TIME
queries. Native/clone tests use identical clock and trace COM bytes; raw group
logs and source/COM artifacts are retained per stem. This observes setter requests,
not every setter's full post-state, register return or BIOS/RTC mutation.

The traced profiles cover23 initial DATE cases,21 initial TIME cases,16 additional
forms for each command, four midnight/noon/afternoon query profiles and two retry
cases per command:84 total. Native streams/status and setter calls are retained
in build/command-date-trace-v1-reference.json, time-trace-v1, date-more-v1,
time-more-v1, date-retry-v1, time-retry-v1 and time-hour-{0,12,13,23}-v1 references.

Measured details include:

- DATE accepts slash, dash and dot separators, including the recorded mixed form.
  Short years79/80 map to2079/1980;01/99 map to2001/1999. Missing year in a two-field
  date is passed asFFFF to DOS. Byte-sized month/day values, invalid leap dates,
  year2100 andFFFF are submitted to the kernel rather than rejected by the frontend.
  Word overflow and oversized month/day components do not generate setter calls.
- TIME's `.6` is six hundredths, not60. Fraction100/255, hour24/25 and recorded
  minute/second99 values are submitted to DOS; oversized byte fields are rejected
  before a call. Optional AM/PM suffixes convert hour12 and reject recorded
  suffix-bearing hour13 forms. The recorded space before `pm` is invalid.
- TIME's default-US current-time display uses12-hour format and lowercase a/p;
  this differs from PROMPT $T's24-hour format. Queries at0,3,12,13,23 are compared.
- Invalid arguments print a newline, Invalid date/time and the input prompt.
  Blank input cancels. Bad input followed by a valid value repeats the measured
  prompt/error sequence and then submits the corrected value. Echo and CR/CRLF
  bytes are compared exactly. All recorded forms preserve status7.

## Original implementation and verification

src/commanddatetime.inc adds shared control/input code with separate DATE/TIME
parsers and display paths. Parsing prepares measured DOS fields and delegates
calendar/time validation to AH2B/AH2D. The default-US DATE display reuses the
authored PROMPT date formatter; TIME has a separate12-hour formatter. Public AH0A
reads retries. Makefile, HELP, command dispatch and packaged README expose both
commands. Earlier sources are retained under research/baselines/pre-command-datetime.

Candidate build/candidates/command-datetime-v1 matches all84 cases and their
recorded setter-call lists in the ten v2 validation reports. tests/datetime.py
compares exact stdout/stderr/status and traced setter fields, rejecting failed
clock setup. tests/datetimeinteractive.py separately checks primary-shell date
and time change/readback, invalid leap-date/time cancellation preserving the
previous value, and status7. Its live time check covers hour/minute/PM within a
minute, not exact live hundredths. Packaged boot/COPY/reboot and43 prior batch
cases pass. Kernel bytes are unchanged from command-chcp-v2. All seven payloads
match an independent isolated rebuild. Evidence hashes:
build/command-datetime-integration-v1.json.

## Empty fields and prompt input follow-up

The date/time-input-help v1 native and v2 clone reports match in four cases:
`/?` entered at the prompt is invalid input and prompts again, rather than
displaying command-line help. Comparisons are retained in
build/date-input-help-before-validation-v1.json and its time counterpart.

The --empty-fields probe records twelve additional forms for each command.
Native TIME accepts empty components as zero, a dot between hour/minute or
minute/second, and an empty hundredth component. Original optional-component
parsing now matches all twelve cases, including exact setter fields. The
previous candidate's nine differences are retained in
build/time-empty-fields-before-validation-v1.json. Candidate command-datetime-v2
passes these twelve cases and the prior21 initial and16 additional TIME cases;
the three v3 validation reports retain evidence hashes. Sources before this
change are in research/baselines/pre-datetime-empty-fields.

DATE initially had differences: native 1-2- and 1.2. use year2000 in the fixed
fixture, while 1/2/ is invalid. Native missing month/day fields can still reach
AH2B with zero fields. The earlier clone rejected these before calling DOS.
The twelve-case reference and failing comparison are retained as
build/command-date-empty-fields-v1-reference.json and
build/date-empty-fields-before-validation-v1.json.

The --date-empty-more sixteen-case profile and a second twelve-case profile
with --fixture-year2004 establish that empty years still map to2000, whereas
two-field dates submitFFFF. A slash without a following numeric field is
rejected in the recorded forms. command-datetime-v3 uses optional zero-valued
components and checks slash lookahead, matching all40 new DATE cases and the
prior23 initial and16 additional cases, including setter arguments. Evidence:
the date-empty-fields, date-empty-more, date-empty-year2004, date-trace and
date-more v3 validation reports. Baseline sources are retained under
research/baselines/pre-date-empty-fields. The saved whole-program export's
3234/5485/49B1 and prior command disassembly were reviewed before this change;
the shared native parser's indirect table handling remains incompletely
recovered. These runtime cases do not establish complete parser recovery.

## Remaining compatibility scope

This frontend currently implements the measured default-US formatting, not the
native AH38 country-driven formats. Other countries/locales, all grammar and
separator combinations, general interactive help, input recall/extended keys, maximum
lengths, disk-input EOF, Ctrl-C/Ctrl-Break, redirected/alternate devices and full
failure recovery remain unverified. All clock post-states, RTC persistence and
boundary rollover behavior are not established by the setter trace. The trace's
fixed AH2C results are fixture controls, not live clock validation. DATE/TIME,
kernel/COMMAND and whole-program recovery remain incomplete.
