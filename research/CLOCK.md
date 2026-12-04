# Clock services

INT 21h AH=2Ch now routes to an original time-query implementation in
`src/system.inc`. It reads the BIOS tick count with INT 1Ah/AH=00h and converts
it to hundredths, seconds, minutes and hours. CX contains hour/minute and DX
second/hundredth. The tested PC DOS behavior returns AX=2C00h and preserves
incoming carry; GPLDOS now does the same.

`python3 tests/clocktime.py` assembles one original COM probe per incoming carry
state. Inside disposable QEMU images it masks IRQ0 in the PIC, saves the BIOS
count and rollover byte, writes controlled tick counts, and calls DOS. It then
restores those BIOS values and the original PIC mask before performing disk I/O
and exiting. The original supplied images are checked unchanged.

Both PC DOS and GPLDOS pass all eight tick values with incoming carry clear
and set: 0, 1, 2, 18, 19, 65536, 1000000 and 1573039. These include a second
boundary and a value close to midnight. PC DOS returns 15:15:25.49 for tick
1000000 and 23:59:59.94 for tick 1573039. Source/probe hashes and captured bytes
are recorded in `build/clocktime-results.json`.

The integer expression `ticks * 6553600 / 1193180`, truncated, fits these measured
results. The implementation uses a 64-bit intermediate through EDX:EAX. This
formula is an inference from runtime observations, not a recovered internal
PC DOS algorithm or proof for every possible tick count.

AH=2Dh now validates hour <24, minute/second <60 and hundredth <100 before
changing the BIOS tick count. The reverse integer conversion truncates
`hundredths * 1193180 / 6553600`. `python3 tests/clockset.py` compares nine inputs
on both runtimes with carry clear and set. Successful calls return AX=2D00h;
invalid fields return AX=2DFFh, preserve carry and leave the controlled starting
tick count unchanged. Valid cases include zero, one and 99 hundredths,
12:34:56.78 and 23:59:59.99. Read-back time is quantized to BIOS ticks, matching
the reference measurements. Captured ticks, registers and hashes are recorded
in `build/clockset-results.json`.

The setter now also writes the RTC through BIOS INT 1Ah/AH=03h using packed-BCD
hour/minute/second and daylight flag zero. Expanded probes query BIOS RTC time
after every DOS setter call. PC DOS and GPLDOS both return 00:00:00 for the
first three valid samples, 12:34:56 for the fourth, and 23:59:59 for the fifth.
All four rejected calls leave that last RTC value unchanged. Both carry states
pass, alongside the earlier tick-count and DOS read-back assertions. These are
QEMU RTC observations; the probe changes only the disposable guest clock.

AH=2Ah/2Bh now have an original calendar implementation in `src/calendar.inc`.
Startup initializes from the BIOS RTC date; a valid setter updates the
cached calendar and RTC date. Tested years are limited to 1980..2099. Month
lengths and leap years are validated before changing either state. A query
returns the Sunday-based weekday in AL, retains AH=2Ah and returns year in CX
and month/day in DH/DL. A setter returns AL=00h or FFh, retaining AH=2Bh.

`python3 tests/dates.py` checks RTC initialization before any DOS date setter,
then 11 valid/invalid dates on PC DOS and GPLDOS with both incoming carry states.
Valid cases cover 1980-01-01, 2000-02-29, 2024-02-29 and 2099-12-31. Rejected
years, non-leap February 29, April 31, invalid months and day zero leave both
calendar and RTC unchanged. Weekdays are independently checked with Python's
calendar implementation. All cases pass and record hashes/registers in
`build/date-results.json`.

A shared tick reader now consumes the BIOS midnight count and advances the
calendar before returning time or date. `python3 tests/rollover.py` injects
controlled rollover indicators with IRQ0 masked. Ten scenarios compare both
runtimes: date-first and time-first queries, leap/non-leap February, year end,
indicator count two, no rollover, the 2099-12-31 cap, and pending rollovers
before date/time setters. A second query returns the same date, confirming the
indicator is consumed once. Synthetic rollover alone leaves the RTC unchanged;
time setting subsequently synchronizes its date with the advanced calendar,
while date setting replaces the calendar and RTC date. Both systems pass.
Hashes and captured results are in `build/rollover-results.json`.

Startup reads the RTC calendar and clears the pre-boot BIOS rollover indication,
so the first application time query does not discard a pending day before the
calendar has been initialized. Boot/process/memory/handle regression probes
pass with this startup initialization.

`python3 tests/livemidnight.py` now also tests actual guest IRQ0 rollover. It
sets the BIOS tick count two ticks before midnight with the day indicator
clear, then uses HLT to wait for BIOS timer interrupts to set that indicator.
No day flag is injected. It queries date/time twice, waiting another three
real ticks between snapshots. Both dates must agree, time must progress and
the BIOS indicator must be consumed. Cases cover leap and non-leap February,
year end and the 2099-12-31 cap, with date-first and time-first queries on both
runtimes. All 16 boots pass. Captured tick counts, dates/times and hashes are in
`build/livemidnight-results.json`. The probe restores the saved BIOS count and
rollover byte before writing its result file. The guest RTC date is changed
through DOS only inside disposable QEMU runs.

This is initial coverage. Absent/failing RTC hardware and daylight-saving rules
remain unverified. The calendar uses 1980-01-01 as its fallback if the initial
RTC date cannot be accepted; that failure path has no PC DOS oracle coverage.
Races while reading the RTC during boot, BIOS read failures, malformed tick
values, other software consuming the BIOS day indication, and cross-process
clock changes remain open. Positioning the guest BIOS count near midnight and
testing timer interrupts does not establish every RTC or hardware configuration.
