# SPDX-License-Identifier: GPL-3.0-only
AS = as
LD = ld
CC = gcc
CFLAGS = -std=c89 -Wall -Wextra -Werror -O2

.PHONY: all test reference-test windows-probe watcom-test setup-disks setup-test clean
all: build/gpldos.img build/highmz.bin build/command.com
.PHONY: boot-floppy boot-floppy-test
boot-floppy:
	python3 tools/buildbootfloppy.py
boot-floppy-test: boot-floppy
	python3 tests/bootfloppy.py
.PHONY: command-directory-test
command-directory-test: command boot-floppy
	python3 research/probes/commanddirsreference.py
	python3 research/probes/commanddirsreference.py build/command.com
	python3 tests/commanddirs.py
.PHONY: command-environment-test
command-environment-test: command boot-floppy
	python3 research/probes/commandsetreference.py
	python3 tests/commandenv.py
	python3 tests/commandenvcapacity.py
.PHONY: command-path-test
command-path-test: command boot-floppy
	python3 research/probes/commandpathreference.py
	python3 tests/commandpath.py
	python3 tests/pathlookup.py --reference
	python3 tests/pathlookup.py
.PHONY: command-dir-test
command-dir-test: command boot-floppy
	python3 research/probes/commanddirreference.py
	python3 tests/commanddir.py
.PHONY: media-id-test command-dir-reference
media-id-test: boot-floppy
	python3 tests/mediaid.py
command-dir-reference: command boot-floppy
	python3 research/probes/commanddirreference.py
.PHONY: command-if-test search-device-test
command-if-test: command boot-floppy
	python3 research/probes/commandifreference.py
	python3 tests/commandif.py
search-device-test: boot-floppy
	python3 tests/searchdevices.py
.PHONY: command-call-test
command-call-test: command boot-floppy
	python3 research/probes/commandcallreference.py --skip-badgoto
	python3 tests/commandcall.py
.PHONY: command-goto-test
command-goto-test: command boot-floppy
	python3 research/probes/commandgotoreference.py
	python3 tests/commandgoto.py
.PHONY: command-batch-test
command-batch-test: command boot-floppy
	python3 research/probes/commandbatchreference.py
	python3 tests/commandbatch.py
.PHONY: diagnostic-disks diagnostic-test
diagnostic-disks:
	python3 tools/builddiagnostic.py
diagnostic-test: diagnostic-disks
	python3 tests/diagnostic.py
.PHONY: diagnostic-setup-disks diagnostic-setup-test
diagnostic-setup-disks: diagnostic-disks
	python3 tools/buildsetup.py --diagnostic-package build/diagnostic --output build/setup-diagnostic
diagnostic-setup-test: diagnostic-setup-disks
	python3 tests/setup.py --diagnostic-package build/diagnostic --setup-dir build/setup-diagnostic
.PHONY: command command-test
command: build/command.com
command-test: all build/command.com
	python3 tests/command.py
	python3 tests/commandpermanent.py
	python3 research/probes/commandoptions.py build/command.com
build/command.o: src/command.s src/commandchdir.inc src/commandtruename.inc src/commandprompt.inc src/commandvol.inc src/commandchcp.inc src/commanddatetime.inc src/commandfor.inc src/commandctty.inc src/commandpause.inc src/commandcls.inc src/commanderase.inc src/commandrename.inc src/commandcopy.inc src/commandonoff.inc src/commanddir.inc src/commandif.inc src/commandargs.inc src/commandbatch.inc src/commandpath.inc src/commandenv.inc src/commanddirs.inc src/shellexec.inc src/shellio.inc | build
	$(AS) --32 -o $@ $<
build/command.com: build/command.o src/command.ld
	$(LD) -T src/command.ld -o $@ $<
build:
	mkdir -p build
build/boot.o: src/boot.s | build
	$(AS) --32 -o $@ $<
build/kernel.o: src/kernel.s src/critical.inc src/process.inc src/shellexec.inc src/shellio.inc src/fs.inc src/mount.inc src/config.inc src/driver.inc src/ebr.inc src/memory.inc src/handles.inc src/exe.inc src/system.inc src/console.inc src/conread.inc src/iostatus.inc src/search.inc src/disk.inc src/path.inc src/truename.inc src/write.inc src/fwrite.inc src/rename.inc src/fcb.inc src/sft.inc src/rmdir.inc src/fcbio.inc src/fcbblock.inc src/fcbdelete.inc src/fcbsearch.inc src/fcbrename.inc src/tempfile.inc src/calendar.inc src/fileclock.inc | build
	$(AS) --32 -o $@ $<
build/boot.bin: build/boot.o src/boot.ld
	$(LD) -T src/boot.ld -o $@ $<
build/kernel.bin: build/kernel.o src/kernel.ld
	$(LD) -T src/kernel.ld -o $@ $<
build/kernel.o: $(wildcard src/*.inc)
build/mkimage: tools/mkimage.c | build
	$(CC) $(CFLAGS) -o $@ $<
PROGRAMS = build/probe.com build/parent.com build/return.com build/memory.com build/fileio.com build/fhchild.com build/loaderr.com build/sysquery.com build/syschild.com build/voltest.com build/console.com build/jfttest.com build/jftchild.com build/sysvars.com build/dirquery.com build/findtest.com build/memstrat.com build/dskquery.com build/mkdtest.com build/bigread.com build/wrttest.com build/wrtfail.com build/rendel.com build/fcbtest.com build/envpath.com build/indost.com build/sfttest.com build/dirgrow.com build/dirren.com build/wprotect.com build/dskwrite.com build/media.com build/bpbtest.com build/fcbio.com build/fcblife.com build/fcbkid.com build/fcbblock.com build/fcbedge.com
build/highmz.bin: build/highmz.o src/kernel.ld
	$(LD) -T src/kernel.ld -o $@ $<
PROGRAMS += build/fcbdel.com
build/envpath.o: build/envchild.com
build/%.o: tests/programs/%.s tests/programs/check.inc | build
	$(AS) --32 -o $@ $<
build/%.com: build/%.o tests/programs/com.ld
	$(LD) -T tests/programs/com.ld -o $@ $<
build/fixture: tools/fixture.c | build
	$(CC) $(CFLAGS) -o $@ $<
build/file.dat: build/fixture
	build/fixture $@ build/empty.dat
build/empty.dat: build/file.dat
	test -f $@ || build/fixture build/file.dat $@
build/mkexe: tools/mkexe.c | build
	$(CC) $(CFLAGS) -o $@ $<
build/mzprobe.bin: build/mzprobe.o src/kernel.ld
	$(LD) -T src/kernel.ld -o $@ $<
build/mzprobe.exe: build/mzprobe.bin build/mkexe
	build/mkexe mz $< $@
build/alias.exe: build/alias.com build/mkexe
	build/mkexe alias $< $@
build/CONFIG.SYS: tools/DEVCONF.SYS | build
	cp $< $@
build/gpldos.img: build/CONFIG.SYS build/boot.bin build/kernel.bin build/command.com build/mkimage $(PROGRAMS) build/file.dat build/empty.dat build/mzprobe.exe build/alias.exe tools/image.lst
	cd build && ./mkimage @../tools/image.lst
test: all build/fcbdel.com
	python3 tests/kernelimits.py
	python3 tests/lastdrive.py
	python3 tests/configstate.py
	python3 tests/configfiles.py
	python3 tests/driverload.py
	python3 tests/driverstatus.py
	python3 tests/driverstatuserror.py
	python3 tests/driverioerror.py
	python3 tests/drivercriticalflags.py
	python3 tests/driverextended.py
	python3 tests/systemerrorstate.py
	python3 tests/driverdefaultoracle.py
	python3 tests/driverdefaultabort.py
	python3 tests/driverdefaultcolumn.py
	python3 tests/drivernotifyoracle.py
	python3 tests/drivernotifystate.py
	python3 tests/closecount.py
	python3 tests/driverabort.py
	python3 tests/configbreak.py
	python3 tests/breakmode.py
	python3 tests/primaryboot.py
	python3 tests/consoleout.py
	python3 tests/consolein.py
	python3 tests/consoleline.py
	python3 tests/consolebreak.py
	python3 tests/consolebreakexit.py
	python3 tests/linebreak.py
	python3 tests/keylinebreak.py
	python3 tests/breakpoll.py
	python3 tests/hwbreak.py
	python3 tests/consoleeof.py
	python3 tests/conread.py
	python3 tests/conmode.py
	python3 tests/nulmode.py
	python3 tests/devaccess.py
	python3 tests/conwrite.py
	python3 tests/writebreak.py
	python3 tests/iostatus.py
	python3 tests/mzerrors.py
	python3 tests/volumes.py
	python3 tests/partitions.py
	python3 tests/partselect.py
	python3 tests/partmulti.py
	python3 tests/logicalparts.py
	python3 tests/logicalwrites.py
	python3 tests/logicalbad.py
	python3 tests/logicalcapacity.py
	python3 tests/partitionbad.py
	python3 tests/searches.py
	python3 tests/diskinfo.py
	python3 tests/allocinfo.py
	python3 tests/mkdirs.py
	python3 tests/dirgrowth.py
	python3 tests/bigvol.py
	python3 tests/writes.py
	python3 tests/exclusive.py
	python3 tests/tempfiles.py
	python3 tests/verifyflag.py
	python3 tests/clocktime.py
	python3 tests/clockset.py
	python3 tests/dates.py
	python3 tests/rollover.py
	python3 tests/livemidnight.py
	python3 tests/fileclock.py
	python3 tests/aliasclock.py
	python3 tests/exitclock.py
	python3 tests/fcbclock.py
	python3 research/probes/bufferverifycontinuous.py .
	python3 tests/floppywritable.py
	python3 tests/bufferedprotection.py .
	python3 tests/protectedmetadata.py
	python3 tests/mediabuffered.py
	python3 tests/bpbs.py
	python3 tests/sfts.py
	python3 tests/highmz.py
	python3 tests/indos.py
	python3 tests/envpaths.py
	python3 tests/shelllookup.py
	python3 tests/fcbs.py
	python3 tests/fcbio.py
	python3 tests/fcbdeletes.py
	python3 tests/fcbsearches.py
	python3 tests/fcbrenames.py
	python3 tests/renames.py
	python3 tests/dirrenames.py
reference-test: all
	python3 tests/reference.py
windows-probe: all
	python3 tools/winprobe.py
watcom-test: all build/wattools.com
	python3 tests/watcomtools.py
setup-disks: build/boot.bin build/kernel.bin build/command.com build/mkimage
	python3 tools/buildsetup.py
setup-test: setup-disks
	python3 tests/setup.py
.PHONY: utility-test
utility-test: all setup-disks
	python3 tests/findutility.py
	python3 tests/fcutility.py
.PHONY: shell-test
shell-test: all setup-disks
	python3 tests/shelllookup.py
	python3 tests/shellredirect.py
clean:
	rm -rf build
