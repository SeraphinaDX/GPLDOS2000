# Extended state for character-driver errors

GPLDOS now records character-driver extended errors before invoking INT24.
AH=59h/BX=0 can therefore report the underlying error inside the callback,
independently of the eventual API return value.

For read/write Fail, the API returns AX=5/carry set, while AH=59h returns code
83, BH=13, BL=4, CH=1. The internal transfer layer reports code 83 and the
read/write return path translates the API result to 5 without replacing that
extended state. Ignore preserves the underlying hardware state. Readiness and
open/close Fail are accepted as measured previously and retain hardware state
rather than recording read/write failure 83.

## Measured metadata

The callback maps reported error bytes 0..12 to extended codes 19..31. The
numeric BH(class), BL(action), CH(locus) values are measured on PC DOS 2000:

| Driver byte | Extended code | BH | BL | CH |
|---|---|---|---|---|
| 0 | 19 | 11 | 7 | 2 |
| 1 | 20 | 4 | 5 | 1 |
| 2 | 21 | 5 | 7 | 4 |
| 3 | 22 | 4 | 5 | 1 |
| 4 | 23 | 11 | 4 | 2 |
| 5 | 24 | 4 | 5 | 1 |
| 6 | 25 | 5 | 1 | 2 |
| 7 | 26 | 11 | 7 | 2 |
| 8 | 27 | 11 | 4 | 2 |
| 9 | 28 | 2 | 7 | 4 |
| 10 | 29 | 5 | 4 | 4 |
| 11 | 30 | 5 | 4 | 4 |
| 12 | 31 | 13 | 4 | 4 |

Bytes 13/14 normalize to code 31; byte 15 maps to code 34 with BH=11/BL=7/CH=2.
The INT24 DI error is normalized to 12 for reported bytes above 12. Raw values
16 and above are retained as extended codes: hardware-range values 19..31 and
34 use the corresponding metadata above; the measured other raw codes use
BH=13/BL=5/CH=4. Tests explicitly include 16,18,19,22,31,34,83 and 255.

## Operation context and retries

Successful data I/O enters locus 4. Status and open/close enter locus 1, retaining
the existing error code/class/action. Hardware errors replace the locus using
the table. A retry within the same operation preserves that hardware state when
it succeeds; it does not restart the public operation's initial classification.
A zero-length read preserves the prior locus, while a zero-length write enters
locus 4. Subsequent descriptor close enters locus 1.

`tests/driverextended.py` seeds a known missing-file error, then samples AH=59h
inside the callback and after open, read, write, close and the first readiness
query. It checks AX, BX, CX (including preserved CL) and carry against PC DOS.
The sample helper preserves DI/DS/ES around the query rather than assuming those
registers can serve as unchecked storage pointers. Fifty cases cover canonical
and raw codes, cooked/binary I/O, successful zero/short requests, Ignore/Fail,
retry failure and recovery, readiness and notifications. Captures and binary
hashes are in `build/driverextended-results.json`.

This is character-driver extended-error coverage, not complete AH=59h support.
Ordinary filesystem/mode errors, block-device error contexts, wrong-disk label
pointers, process/error-state lifetime and broader DOS services still need
measurement or implementation. Default critical-error interaction remains open.
