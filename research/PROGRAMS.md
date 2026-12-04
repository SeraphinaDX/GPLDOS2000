# Bundled-program completion checklist

The active goal includes original replacements for **all programs bundled
with PC DOS 2000**, including optional bundles. Supporting drivers, scripts,
configuration and help resources remain part of the required distribution.
The supplied IBM binaries are research inputs, not replacement deliverables.

The vendor catalog lists **433 bundle entries**: 188 program/script, 226 supporting-file, 19 driver/system-data.
Duplicate names across bundles are retained. No program is declared complete.

Rebuild this checklist with `python3 tools/programcatalog.py`.
`program-catalog.json` retains every entry, source line, declared size,
loose-file availability and implementation status. Missing loose files may
still be packed in supplied installation media; absence is not established.

The program/script and driver/system-data candidates follow. A SYS extension
alone does not establish a device driver. Per-program behavior, options,
error cases, dependencies and compatibility tests are still required.

| Bundle | Program or system file | Status | Catalog line |
| --- | --- | --- | --- |
| PEN1 | LIMREC.EXP | not implemented | 3 |
| PEN1 | PEN.EXE | not implemented | 4 |
| PEN1 | PINK.EXE | not implemented | 5 |
| PEN1 | VLOAD.EXE | not implemented | 6 |
| PEN1 | PKEYUS.EXE | not implemented | 7 |
| PEN1 | PMOUSE.EXE | not implemented | 8 |
| PEN1 | PSYS.EXE | not implemented | 9 |
| PEN1 | PWW.EXE | not implemented | 10 |
| PEN1 | PSETUP.EXE | not implemented | 11 |
| PEN1 | PENDEV.SYS | not implemented | 13 |
| REXX | REXX.EXE | not implemented | 36 |
| REXX | RXWRSCR.RX | not implemented | 37 |
| REXX | RXCLS.RX | not implemented | 38 |
| REXX | RXQSYS.RX | not implemented | 39 |
| REXX | RXSLEEP.RX | not implemented | 40 |
| REXX | RXSETPOS.RX | not implemented | 41 |
| REXX | RXSCRSIZ.RX | not implemented | 42 |
| REXX | RXRMDIR.RX | not implemented | 43 |
| REXX | RXNETDRV.RX | not implemented | 44 |
| REXX | RXMKDIR.RX | not implemented | 45 |
| REXX | RXISDIR.RX | not implemented | 46 |
| REXX | RXGETPOS.RX | not implemented | 47 |
| REXX | RXGETMEM.RX | not implemented | 48 |
| REXX | RXGETKEY.RX | not implemented | 49 |
| REXX | RXGETDRV.RX | not implemented | 50 |
| REXX | RXGETDIR.RX | not implemented | 51 |
| REXX | RXFINFO.RX | not implemented | 52 |
| REXX | RXDOSVER.RX | not implemented | 53 |
| REXX | RXDINFO.RX | not implemented | 54 |
| REXX | RXDELETE.RX | not implemented | 55 |
| REXX | RXCRSTAT.RX | not implemented | 56 |
| REXX | RXCREATE.RX | not implemented | 57 |
| REXX | RXCHDRV.RX | not implemented | 58 |
| REXX | RXCHDIR.RX | not implemented | 59 |
| REXX | RX.BAT | not implemented | 60 |
| REXX | REXXDUMP.EXE | not implemented | 61 |
| AV2 | IBMAVDQ.EXE | not implemented | 64 |
| AV2 | IBMAVSH.COM | not implemented | 69 |
| AV2 | IBMAVDR.BAT | not implemented | 71 |
| AV1 | IBMAVD.EXE | not implemented | 77 |
| AV1 | IBMAVSP.EXE | not implemented | 78 |
| BACKUP1 | CPBACKUP.EXE | not implemented | 110 |
| BACKUP1 | CPBDIR.EXE | not implemented | 119 |
| WBACKUP1 | WNBACKUP.EXE | not implemented | 128 |
| WBACKUP3 | WNSCHEDL.EXE | not implemented | 151 |
| DOS1 | DEFRAG.EXE | not implemented | 177 |
| DOS1 | DATAMON.EXE | not implemented | 178 |
| DOS1 | ACALC.EXE | not implemented | 179 |
| DOS1 | BACKUP.COM | not implemented | 180 |
| DOS1 | CRC.EXE | not implemented | 182 |
| DOS1 | DISKCOMP.COM | not implemented | 183 |
| DOS1 | APPEND.EXE | not implemented | 184 |
| DOS1 | ANSI.SYS | not implemented | 186 |
| DOS1 | DELTREE.EXE | not implemented | 187 |
| DOS1 | CPSCHED.EXE | not implemented | 188 |
| DOS1 | ASSIGN.COM | not implemented | 189 |
| DOS1 | DDPOPUP.EXE | not implemented | 191 |
| DOS1 | BROWSE.COM | not implemented | 194 |
| DOS1 | CMOSCLK.SYS | not implemented | 195 |
| STAC3 | SCREXEC.EXE | not implemented | 197 |
| STAC3 | SCREXEC2.EXE | not implemented | 198 |
| STAC3 | SDIR.EXE | not implemented | 199 |
| STAC3 | WINSWAP2.EXE | not implemented | 201 |
| STAC3 | DPMS.EXE | not implemented | 202 |
| STAC3 | WINSWAP.EXE | not implemented | 205 |
| STAC3 | SGROUP.EXE | not implemented | 207 |
| - | QCONFIG.EXE | not implemented | 211 |
| - | E.EXE | not implemented | 213 |
| - | KEYBOARD.SYS | not implemented | 214 |
| - | COMMAND.COM | partial | 215 |
| - | IBMBIO.COM | partial | 217 |
| - | UNPACK2.EXE | not implemented | 219 |
| - | IBMDOS.COM | partial | 220 |
| - | XDFCOPY.EXE | not implemented | 222 |
| - | FDISK.COM | partial | 225 |
| - | FORMAT.COM | partial | 226 |
| - | COUNTRY.SYS | not implemented | 227 |
| - | MEM.EXE | not implemented | 228 |
| - | MODE.COM | not implemented | 229 |
| - | DEBUG.COM | not implemented | 230 |
| - | DISPLAY.SYS | not implemented | 231 |
| - | CHKDSK.COM | not implemented | 232 |
| - | KEYB.COM | not implemented | 233 |
| - | DISKCOPY.COM | not implemented | 235 |
| - | SYS.COM | not implemented | 236 |
| - | ATTRIB.EXE | not implemented | 237 |
| - | SETUP.COM | partial | 238 |
| - | XDF.COM | not implemented | 240 |
| - | CHOICE.COM | not implemented | 241 |
| - | FIXCHGLN.COM | not implemented | 245 |
| - | CONFIG.SYS | not implemented | 246 |
| - | AUTOEXEC.BAT | not implemented | 247 |
| STAC2 | STACWIN.EXE | not implemented | 249 |
| STAC2 | SDEFRAG2.EXE | not implemented | 250 |
| STAC2 | RESIZE2.EXE | not implemented | 251 |
| STAC2 | STACKER.EXE | not implemented | 252 |
| STAC2 | SYSINFO.EXE | not implemented | 253 |
| STAC2 | STAC2.EXE | not implemented | 254 |
| STAC2 | STACKER.COM | not implemented | 255 |
| STAC2 | DBLSPACE.COM | not implemented | 257 |
| STAC2 | RESIZE.COM | not implemented | 260 |
| STAC2 | UNCOMP.COM | not implemented | 261 |
| STAC2 | STAC.COM | not implemented | 262 |
| STAC2 | SDEFRAG.COM | not implemented | 263 |
| STAC2 | REMOVDRV.COM | not implemented | 264 |
| STAC2 | HCONVERT.COM | not implemented | 265 |
| STAC2 | DCONVERT.COM | not implemented | 266 |
| STAC2 | CREATE.COM | not implemented | 267 |
| STAC2 | AUTORCVR.COM | not implemented | 268 |
| STAC1 | UNCOMP2.EXE | not implemented | 269 |
| STAC1 | HCONVRT2.EXE | not implemented | 270 |
| STAC1 | CHECK.EXE | not implemented | 271 |
| STAC1 | REPORT.EXE | not implemented | 272 |
| STAC1 | DCONVRT2.EXE | not implemented | 273 |
| STAC1 | AUTOSAVE.EXE | not implemented | 274 |
| STAC1 | SETUP.EXE | not implemented | 276 |
| STAC1 | TUNER.EXE | not implemented | 277 |
| STAC1 | REPAIR.EXE | not implemented | 278 |
| STAC1 | CONFIG.EXE | not implemented | 279 |
| STAC1 | PASSWD.EXE | not implemented | 280 |
| STAC1 | SSETUP.EXE | not implemented | 281 |
| STAC1 | STACHIGH.SYS | not implemented | 282 |
| STAC1 | SCREATE.SYS | not implemented | 283 |
| DOS2 | FILEUP.EXE | not implemented | 287 |
| DOS2 | EMM386.EXE | not implemented | 290 |
| DOS2 | INTERSVR.EXE | not implemented | 291 |
| DOS2 | HELP.COM | not implemented | 292 |
| DOS2 | INTERLNK.EXE | not implemented | 293 |
| DOS2 | JOIN.EXE | not implemented | 294 |
| DOS2 | FC.EXE | partial | 295 |
| DOS2 | HIMEM.SYS | not implemented | 296 |
| DOS2 | DRVLOCK.EXE | not implemented | 299 |
| DOS2 | FIND.EXE | partial | 300 |
| DOS2 | EJECT.EXE | not implemented | 302 |
| DOS2 | LABEL.COM | not implemented | 303 |
| DOS2 | DOSKEY.COM | not implemented | 304 |
| DOS2 | EGA.SYS | not implemented | 305 |
| DOS2 | DRIVER.SYS | not implemented | 306 |
| DOS2 | DYNALOAD.COM | not implemented | 307 |
| DOS2 | DOSDOCK.COM | not implemented | 308 |
| DOS4 | UNDELETE.EXE | not implemented | 335 |
| DOS4 | VIEW.EXE | not implemented | 336 |
| DOS4 | SMARTDRV.EXE | not implemented | 340 |
| DOS4 | UNFORMAT.COM | not implemented | 341 |
| DOS4 | XCOPY.EXE | not implemented | 342 |
| DOS4 | SUBST.EXE | not implemented | 343 |
| DOS4 | SHARE.EXE | not implemented | 345 |
| DOS4 | SETVER.EXE | not implemented | 346 |
| DOS4 | TREE.COM | not implemented | 347 |
| DOS4 | SORT.EXE | not implemented | 348 |
| DOS4 | UMBMONO.SYS | not implemented | 353 |
| DOS4 | UMBHERC.SYS | not implemented | 354 |
| DOS4 | UMBCGA.SYS | not implemented | 355 |
| DOS4 | UMBEMS.SYS | not implemented | 356 |
| DOS3 | RAMSETUP.EXE | not implemented | 358 |
| DOS3 | RAMBOOST.EXE | not implemented | 359 |
| DOS3 | RESTORE.COM | not implemented | 361 |
| DOS3 | MOUSE.COM | not implemented | 362 |
| DOS3 | MSCDEX.EXE | not implemented | 363 |
| DOS3 | MOVE.EXE | not implemented | 364 |
| DOS3 | REPLACE.EXE | not implemented | 365 |
| DOS3 | PRINT.COM | not implemented | 366 |
| DOS3 | POWER.EXE | not implemented | 367 |
| DOS3 | NLSFUNC.EXE | not implemented | 368 |
| DOS3 | RAMDRIVE.SYS | not implemented | 371 |
| DOS3 | MORE.COM | not implemented | 372 |
| DOS3 | LOADFIX.COM | not implemented | 375 |
| DOS3 | SCHEDULE.EXE | not implemented | 376 |
| WINAV | IBMAVW.EXE | not implemented | 378 |
| WINAV | F_LOG.EXE | not implemented | 380 |
| SHELL2 | DOSSHELL.EXE | not implemented | 387 |
| SHELL2 | DOSSWAP.EXE | not implemented | 389 |
| SHELL2 | DOSSHELL.COM | not implemented | 390 |
| PCM2 | PCMSETUP.EXE | not implemented | 391 |
| PCM2 | PCMRMAN.EXE | not implemented | 392 |
| PCM2 | PCMWIN.EXE | not implemented | 393 |
| PCM2 | PCMSCD.EXE | not implemented | 394 |
| PCM2 | PCMSSIT.EXE | not implemented | 395 |
| PCM2 | PCMSSRC.EXE | not implemented | 396 |
| PCM2 | PCMSSDB.EXE | not implemented | 397 |
| PCM2 | PCMSSCL.EXE | not implemented | 398 |
| PCM2 | PCMRMAN.SYS | not implemented | 400 |
| PCM2 | PCMWARN.EXE | not implemented | 403 |
| WUNDEL | WNUNDEL.EXE | not implemented | 404 |
| PEN2 | TDTP9545.EXE | not implemented | 410 |
| PEN2 | TDW510C.EXE | not implemented | 411 |
| PEN2 | TDTP2523.EXE | not implemented | 412 |
| PEN2 | TDSEIKO.EXE | not implemented | 413 |
| PEN2 | TDSAMSNG.EXE | not implemented | 414 |
| PEN2 | TDPL100V.EXE | not implemented | 415 |
| PEN2 | TDPBTOP.EXE | not implemented | 416 |
| PEN2 | TDMOUSE.EXE | not implemented | 417 |
| PEN2 | TDKURTA.EXE | not implemented | 418 |
| PEN2 | TDEWAC.EXE | not implemented | 419 |
| PEN2 | TDCALCMP.EXE | not implemented | 420 |
| PEN2 | TDACE5X5.EXE | not implemented | 421 |
| PEN2 | TD3125.EXE | not implemented | 422 |
| PCM1 | PCM.EXE | not implemented | 423 |
| PCM1 | PCMINST.EXE | not implemented | 424 |
| PCM1 | PCMCS.EXE | not implemented | 425 |
| PCM1 | PCMFDISK.EXE | not implemented | 426 |
| PCM1 | PCMFFCS.EXE | not implemented | 427 |
| PCM1 | PCMDINST.EXE | not implemented | 428 |
| PCM1 | PCMATA.SYS | not implemented | 429 |
| PCM1 | PCMRESET.EXE | not implemented | 430 |
| PCM1 | CNFIGNAM.EXE | not implemented | 434 |
| PS1 | RSSTUB.COM | not implemented | 435 |

## Distribution completion requirements

Every program needs an original implementation, compatible user-visible
behavior backed by reference observations, a modern DOS-open-source-compiler
build, and inclusion in the setup disk payload with its required resources.
The setup installer must deploy the complete set. Existing kernel probes and
the initial floppy-copy installer do not fulfill these program requirements.
Shell builtins, additional media-only files, DOS-hosted build validation and
the existing DOS/Windows acceptance gates also remain open.
