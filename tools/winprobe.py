# SPDX-License-Identifier: GPL-3.0-only
"""Observe Windows disk 1 on B: under GPLDOS A:, without modifying either source."""
import argparse
import hashlib
import json
import pathlib
import os
import re
import select
import subprocess
import struct
import stat
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from reference import Fat12
from mkvol import blank


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--continue-setup", action="store_true",
                        help="press ENTER at Setup's welcome screen on read-only media")
    parser.add_argument("--express-setup", action="store_true",
                        help="also choose Express Setup on read-only media")
    parser.add_argument("--writable-destination", action="store_true",
                        help="attach a fresh disposable 24 MiB FAT16 C: volume")
    parser.add_argument("--settle-seconds", type=float, default=0.5,
                        help="bounded observation after an unsupported call (0..30 seconds)")
    parser.add_argument("--follow-media", action="store_true", help="supply requested Windows disks for up to ten minutes")
    parser.add_argument("--trace-interrupts", action="store_true", help="record QEMU interrupt and exception diagnostics")
    parser.add_argument("--gdb-pipe", type=pathlib.Path, help="expose QEMU debugging through filesystem FIFOs")
    parser.add_argument("--reference-boot", action="store_true", help="diagnostic PC DOS comparison, never a GPLDOS acceptance run")
    args = parser.parse_args()
    if not 0 <= args.settle_seconds <= 30:
        parser.error("--settle-seconds must be between 0 and 30")
    source = ROOT / "images/win311/Disk01.img"
    source_bytes = source.read_bytes()
    executable = Fat12(source_bytes).read("SETUP.EXE")
    kernel = (ROOT / "build/kernel.bin").read_bytes()
    boot_source = ROOT / ("images/pcdos2000/disk01.img" if args.reference_boot else "build/gpldos.img")
    boot_original = boot_source.read_bytes()
    boot_image = boot_original
    artifact_prefix = "windows-reference" if args.reference_boot else "windows"
    if args.reference_boot:
        disk = Fat12(boot_image)
        marker = b"REFREADY\r\n"
        code = b"".join(bytes((0xb0, byte, 0xe6, 0xe9)) for byte in marker) + bytes.fromhex("b8004ccd21")
        disk.replace("READY.COM", code)
        disk.replace("AUTOEXEC.BAT", b"@ECHO OFF\r\nREADY.COM\r\nB:\r\nSETUP.EXE\r\n")
        boot_image = bytes(disk.data)
    with tempfile.TemporaryDirectory(prefix="gpldos-win-") as tmp:
        tmp = pathlib.Path(tmp)
        image = tmp / "windows-probe.img"
        image.write_bytes(boot_image)
        windows_image = tmp / "windows-disk1.img"
        windows_image.write_bytes(source_bytes)
        destination = tmp / "destination.img" if args.writable_destination else None
        destination_before = bytes(blank((ROOT / "build/boot.bin").read_bytes(), size_mib=24)) if destination else None
        if destination:
            if args.reference_boot:
                volume = bytearray(destination_before)
                struct.pack_into("<I", volume, 28, 63)
                destination_before = bytearray(25 * 1024 * 1024)
                destination_before[63 * 512:63 * 512 + len(volume)] = volume
                struct.pack_into("<B3sB3sII", destination_before, 446,
                                 0x80, bytes((1, 1, 0)), 6, bytes((15, 63, 48)), 63, 49152)
                destination_before[510:512] = b"\x55\xaa"
                destination_before = bytes(destination_before)
            destination.write_bytes(destination_before)
        log = tmp / "debug.log"
        if args.gdb_pipe:
            for suffix in (".in", ".out"):
                pipe = pathlib.Path(str(args.gdb_pipe) + suffix)
                if pipe.exists():
                    if not stat.S_ISFIFO(pipe.stat().st_mode):
                        raise ValueError(f"refusing to replace non-FIFO debug path: {pipe}")
                    pipe.unlink()
                os.mkfifo(pipe)
        command = ["qemu-system-i386", "-machine", "pc", "-accel", "tcg", "-m", "16M",
                   "-display", "none", "-serial", "none", "-monitor", "none",
                   "-no-reboot", "-qmp", "stdio", "-boot", "a", "-drive",
                   f"file={image},format=raw,if=floppy,index=0,readonly=on",
                   "-drive", f"file={windows_image},format=raw,if=floppy,index=1,readonly=on,id=windowsmedia",
                   *(["-drive", f"file={destination},format=raw,if=ide,index=0"] if destination else []),
                   *(["-d", "int", "-D", str(ROOT / f"build/{artifact_prefix}-interrupts.log")] if args.trace_interrupts else []),
                   *(["-chardev", f"pipe,id=gdb,path={args.gdb_pipe}", "-gdb", "chardev:gdb"] if args.gdb_pipe else []),
                   "-debugcon", f"file:{log}"]
        process = subprocess.Popen(command, stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        pending = bytearray()

        def receive():
            end = time.monotonic() + 3
            while b"\n" not in pending:
                if time.monotonic() > end:
                    raise TimeoutError("QMP response deadline")
                if select.select([process.stdout], [], [], 0.1)[0]:
                    chunk = process.stdout.read1(4096)
                    if not chunk:
                        raise RuntimeError("QEMU monitor closed")
                    pending.extend(chunk)
            line, _, rest = pending.partition(b"\n")
            pending[:] = rest
            return json.loads(line)

        def request(execute, arguments=None):
            value = {"execute": execute}
            if arguments is not None:
                value["arguments"] = arguments
            process.stdin.write(json.dumps(value).encode() + b"\n")
            process.stdin.flush()
            while True:
                response = receive()
                if "error" in response:
                    raise RuntimeError(response)
                if "return" in response:
                    return response["return"]

        def monitor(command):
            return request("human-monitor-command", {"command-line": command})

        try:
            receive()
            request("qmp_capabilities")
            deadline = time.monotonic() + 12
            while time.monotonic() < deadline:
                if log.exists() and (b"REFREADY\r\n" in log.read_bytes() if args.reference_boot else log.read_bytes().endswith(b"A> ")):
                    break
                if process.poll() is not None:
                    raise RuntimeError("QEMU exited before shell")
                time.sleep(0.05)
            else:
                raise TimeoutError("GPLDOS shell did not start")
            start = len(log.read_bytes())
            for key in (() if args.reference_boot else ("b", "shift-semicolon", "ret", "s", "e", "t", "u", "p", "dot", "e", "x", "e", "ret")):
                monitor(f"sendkey {key} 1")
                time.sleep(0.03)
            deadline = time.monotonic() + 20
            stop_reason = "observation deadline"
            while time.monotonic() < deadline:
                emitted = log.read_bytes()[start:]
                if b"[INT21 unsupported" in emitted or emitted.endswith(b"B> ") and b"setup.exe" in emitted:
                    stop_reason = "unsupported DOS call or return to shell"
                    # Allow error text/exit handling to settle after the first call.
                    time.sleep(args.settle_seconds)
                    break
                if process.poll() is not None:
                    raise RuntimeError("QEMU exited while executing SETUP")
                time.sleep(0.1)
            video = tmp / "vga.bin"
            request("pmemsave", {"val": 0xb8000, "size": 4000, "filename": str(video)})
            raw = video.read_bytes()
            welcome_visible = b"Welcome to Windows for Workgroups" in raw[::2]
            continued = False
            if (args.continue_setup or args.express_setup) and welcome_visible:
                continued = True
                next_start = len(log.read_bytes())
                monitor("sendkey ret 1")
                deadline = time.monotonic() + 12
                stop_reason = "post-welcome observation deadline"
                while time.monotonic() < deadline:
                    emitted = log.read_bytes()[next_start:]
                    if b"[INT21 unsupported" in emitted or emitted.endswith(b"B> "):
                        stop_reason = "post-welcome unsupported DOS call or shell return"
                        time.sleep(args.settle_seconds)
                        break
                    if process.poll() is not None:
                        raise RuntimeError("QEMU exited while continuing SETUP")
                    time.sleep(0.1)
                request("pmemsave", {"val": 0xb8000, "size": 4000, "filename": str(video)})
                raw = video.read_bytes()
            express_selected = False
            if args.express_setup and continued and b"ENTER=Express Setup" in raw[::2]:
                express_selected = True
                next_start = len(log.read_bytes())
                monitor("sendkey ret 1")
                deadline = time.monotonic() + 12
                stop_reason = "express-setup observation deadline"
                while time.monotonic() < deadline:
                    emitted = log.read_bytes()[next_start:]
                    if b"[INT21 unsupported" in emitted or emitted.endswith(b"B> "):
                        stop_reason = "express-setup unsupported DOS call or shell return"
                        time.sleep(args.settle_seconds)
                        break
                    if process.poll() is not None:
                        raise RuntimeError("QEMU exited while observing Express Setup")
                    time.sleep(0.1)
                request("pmemsave", {"val": 0xb8000, "size": 4000, "filename": str(video)})
                raw = video.read_bytes()
            trace_limited = False
            media_actions = []
            media_hashes = {str(source): hashlib.sha256(source_bytes).hexdigest()}
            if args.follow_media and express_selected:
                deadline = time.monotonic() + 600
                last_disk = 1
                last_screen = None
                last_change = time.monotonic()
                while time.monotonic() < deadline:
                    trace_path = ROOT / f"build/{artifact_prefix}-interrupts.log"
                    if args.trace_interrupts and not trace_limited and trace_path.stat().st_size > 64 * 1024 * 1024:
                        monitor("log none")
                        trace_limited = True
                    request("pmemsave", {"val": 0xb8000, "size": 4000, "filename": str(video)})
                    raw = video.read_bytes()
                    text_screen = raw[::2].decode("cp437")
                    if text_screen != last_screen:
                        last_screen = text_screen
                        last_change = time.monotonic()
                    match = re.search(r"Windows for Workgroups 3.11 Disk\s+(\d+)", text_screen)
                    if match and "into Drive B:" in text_screen:
                        number = int(match.group(1))
                        if number != last_disk:
                            media_source = ROOT / f"images/win311/Disk{number:02}.img"
                            payload = media_source.read_bytes()
                            media_hashes[str(media_source)] = hashlib.sha256(payload).hexdigest()
                            replacement = tmp / f"windows-disk{number}.img"
                            replacement.write_bytes(payload)
                            request("blockdev-change-medium", {"device": "windowsmedia",
                                    "filename": str(replacement), "format": "raw",
                                    "read-only-mode": "read-only", "force": True})
                            media_actions.append({"disk": number, "screen": text_screen})
                            print(f"Supplied Windows disk {number}", flush=True)
                            last_disk = number
                            monitor("sendkey ret 1")
                            last_change = time.monotonic()
                    if log.read_bytes().rstrip().endswith(b"C>"):
                        stop_reason = "installer returned to DOS shell"
                        break
                    if time.monotonic() - last_change > 45:
                        stop_reason = "screen unchanged for 45 seconds"
                        break
                    if process.poll() is not None:
                        stop_reason = "QEMU exited"
                        break
                    time.sleep(0.5)
                else:
                    stop_reason = "media-following deadline"
                for media_path, digest in media_hashes.items():
                    assert hashlib.sha256(pathlib.Path(media_path).read_bytes()).hexdigest() == digest
            request("pmemsave", {"val": 0, "size": 16777216, "filename": str(ROOT / f"build/{artifact_prefix}-memory.bin")})
            screenshot = ROOT / f"build/{artifact_prefix}-screen.ppm"
            request("screendump", {"filename": str(screenshot)})
            memory = tmp / "base-memory.bin"
            request("pmemsave", {"val": 0x413, "size": 2, "filename": str(memory)})
            conventional_kib = int.from_bytes(memory.read_bytes(), "little")
            screen = "\n".join(raw[i:i + 160:2].decode("cp437").rstrip()
                               for i in range(0, 4000, 160)).rstrip()
            console = log.read_bytes()[start:].decode("ascii", errors="replace")
            record = {
                "target": "Windows for Workgroups 3.11 SETUP.EXE (DOS setup only)",
                "source": str(source.relative_to(ROOT)),
                "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
                "executable_sha256": hashlib.sha256(executable).hexdigest(),
                "executable_size": len(executable),
                "kernel_sha256": None if args.reference_boot else hashlib.sha256(kernel).hexdigest(),
                "interrupt_trace_limited": trace_limited,
                "media": "original GPLDOS A:; intact supplied Windows disk 1 as B:" +
                         ("; disposable writable FAT16 C:" if destination else ""),
                "derived_image_sha256": hashlib.sha256(boot_image).hexdigest(),
                "qemu_version": subprocess.check_output(["qemu-system-i386", "--version"], text=True).splitlines()[0],
                "machine": "pc, TCG, 16M RAM, two read-only floppies" +
                           (", writable 24 MiB IDE volume" if destination else ", no hard disk"),
                "qemu_status": request("query-status"),
                "stop_reason": stop_reason,
                "media_actions": media_actions,
                "media_sha256": media_hashes,
                "settle_seconds": args.settle_seconds,
                "welcome_observed": welcome_visible,
                "continued_from_welcome": continued,
                "express_selected": express_selected,
                "conventional_memory_kib": conventional_kib,
                "unsupported_int21_ax": re.findall(r"\[INT21 unsupported AX=([0-9A-F]{4})\]", console),
                "failed_int21": [{"input_ax": fn, "error_ax": err} for fn, err in
                                  re.findall(r"\[INT21 error FN=([0-9A-F]{4}) AX=([0-9A-F]{4})\]", console)],
                "console": console,
                "vga_text": screen,
                "screenshot": str(screenshot.relative_to(ROOT)),
                "registers": monitor("info registers"),
                "acceptance": "Observation only; Windows enhanced-mode operation is unverified.",
            }
            result_path = ROOT / ("build/windows-destination.json" if destination else
                                  "build/windows-express.json" if express_selected else
                                  "build/windows-continue.json" if continued else
                                  "build/windows-probe.json")
            record["runtime"] = "PC DOS diagnostic reference" if args.reference_boot else "GPLDOS"
            record["boot_source_sha256"] = hashlib.sha256(boot_original).hexdigest()
            if args.reference_boot:
                result_path = result_path.with_name(result_path.name.replace("windows-", "windows-reference-"))
                record["media"] = "disposable PC DOS A:; supplied Windows B:; partitioned writable FAT16 C:"
            result_path.write_text(json.dumps(record, indent=2) + "\n")
            print(console)
            print(screen)
            print(f"Recorded {result_path.relative_to(ROOT)}; this is not a Windows compatibility pass.")
        finally:
            process.terminate()
            try:
                _, errors = process.communicate(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                _, errors = process.communicate()
            if process.returncode not in (0, -15):
                raise RuntimeError(errors.decode(errors="replace"))
        if destination:
            destination_after = destination.read_bytes()
            snapshot = ROOT / f"build/{artifact_prefix}-destination.img"
            snapshot.write_bytes(destination_after)
            record["destination"] = {
                "layout": "24 MiB FAT16 partition at LBA 63, BIOS 80h" if args.reference_boot else "unpartitioned 24 MiB FAT16 volume, BIOS 80h",
                "before_sha256": hashlib.sha256(destination_before).hexdigest(),
                "after_sha256": hashlib.sha256(destination_after).hexdigest(),
                "snapshot": str(snapshot.relative_to(ROOT)),
            }
            result_path.write_text(json.dumps(record, indent=2) + "\n")
            print(f"Saved disposable destination snapshot: {snapshot.relative_to(ROOT)}")
    assert source.read_bytes() == source_bytes, "source Windows image changed"
    assert boot_source.read_bytes() == boot_original, "source boot image changed"


if __name__ == "__main__":
    main()
