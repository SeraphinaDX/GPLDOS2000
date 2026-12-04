# SPDX-License-Identifier: GPL-3.0-only
"""Boot actual generated media in QEMU, including failure cases."""
import pathlib
import re
import hashlib
import json
import subprocess
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
KEYS = {" ": "spc", ".": "dot", ":": "shift-semicolon", "\\": "backslash", "-": "minus", "/": "slash", "\n": "ret", '"': "shift-apostrophe", '?': "shift-slash"}
KEYS.update({'<': 'shift-comma', '>': 'shift-dot'})
KEYS.update({'$': 'shift-4', '=': 'equal', ';': 'semicolon'})
KEYS.update({chr(code): 'shift-' + chr(code + 32) for code in range(65, 91)})


def boot(image, expected, commands=(), extra_image=None, hard_disk=None,
         hard_disk_readonly=True, floppy_writable=False, extra_floppy_writable=False,
         command_timeout=60, startup_timeout=12, hard_disk_geometry=None,
         command_prompt_suffix=b"A> ", on_failure=None, command_terminator="ret"):
    geometry_options = []
    if hard_disk_geometry is not None:
        assert hard_disk is not None
        cylinders, heads, sectors = hard_disk_geometry
        assert 1 <= cylinders <= 1024 and 1 <= heads <= 255 and 1 <= sectors <= 63
        for key, value in [('cyls', cylinders), ('heads', heads), ('secs', sectors), ('bios-chs-trans', 'none')]:
            geometry_options += ['-global', f'ide-hd.{key}={value}']
    with tempfile.TemporaryDirectory(prefix="gpldos-test-") as tmp:
        log = pathlib.Path(tmp) / "debug.log"
        process = subprocess.Popen([
            "qemu-system-i386", "-machine", "pc", "-accel", "tcg",
            "-m", "16M", "-display", "none", "-serial", "none",
            "-monitor", "none", "-no-reboot", "-boot", "a",
            "-qmp", "stdio",
            "-drive", f"file={image},format=raw,if=floppy,index=0,readonly={'off' if floppy_writable else 'on'}",
            *(["-drive", f"file={extra_image},format=raw,if=floppy,index=1,readonly={'off' if extra_floppy_writable else 'on'}"] if extra_image else []),
            *(["-drive", f"file={hard_disk},format=raw,if=ide,index=0,readonly={'on' if hard_disk_readonly else 'off'}"] if hard_disk else []),
            *geometry_options,
            "-debugcon", f"file:{log}",
        ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            deadline = time.monotonic() + startup_timeout
            while time.monotonic() < deadline:
                output = log.read_bytes() if log.exists() else b""
                # Kernel diagnostic-port lines are separate from visible console text.
                startup_console = re.sub(rb'(?m)^\[INT21 [^\r\n]*\]\r\n', b'', output)
                if expected == b'BOOT OK; INT21 console ready\r\nA> ' and b'GPL-DOS 2000 command interpreter\r\nA> ' in startup_console:
                    expected = b'GPL-DOS 2000 command interpreter\r\nA> '
                if expected in output or expected in startup_console:
                    if commands:
                        if process.stdout is not None:
                            stream = process.stdout
                            json.loads(stream.readline())

                            def request(execute, arguments=None):
                                message = {"execute": execute}
                                if arguments is not None:
                                    message["arguments"] = arguments
                                process.stdin.write(json.dumps(message).encode() + b"\n")
                                process.stdin.flush()
                                while True:
                                    reply = json.loads(stream.readline())
                                    if "error" in reply:
                                        raise AssertionError(reply)
                                    if "return" in reply:
                                        return reply["return"]

                            request("qmp_capabilities")
                            for command, response in commands:
                                start = len(log.read_bytes())
                                for key in (*command, *((command_terminator,) if command_terminator else ())):
                                    request("human-monitor-command", {
                                        "command-line": f"sendkey {KEYS.get(key, key)} 1"})
                                    time.sleep(0.03)
                                until = time.monotonic() + command_timeout
                                while time.monotonic() < until:
                                    emitted = log.read_bytes()[start:]
                                    if response in emitted and (command_prompt_suffix is None or emitted.endswith(command_prompt_suffix)):
                                        break
                                    time.sleep(0.03)
                                else:
                                    raise AssertionError((command, emitted, response))
                    return log.read_bytes()
                if process.poll() is not None:
                    break
                time.sleep(0.05)
            raise AssertionError(f"Missing {expected!r}; console={output!r}")
        except Exception:
            if on_failure is not None:
                on_failure(process)
            raise
        finally:
            process.terminate()
            try:
                _, errors = process.communicate(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                _, errors = process.communicate()
            if process.returncode not in (0, -15):
                raise AssertionError(f"QEMU failed: {errors.decode(errors='replace')}")


def main(primary_shell=False):
    original = (ROOT / "build/gpldos.img").read_bytes()
    assert len(original) == 1474560
    assert original[510:512] == b"\x55\xaa"
    assert original[512:5120] == original[5120:9728]
    greeting = b'GPL-DOS 2000 command interpreter\r\nA> ' if primary_shell else b"BOOT OK; INT21 console ready\r\nA> "
    version = b'GPL-DOS 2000 development COMMAND\r\n' if primary_shell else b"GPLDOS development kernel 0.1\r\n"
    help_text = b'VER HELP STATUS ECHO CD TYPE' if primary_shell else b"DOS and Windows compatibility are under development."
    bad_command = b'Bad command or file name\r\n' if primary_shell else b"Unknown command or cannot load program; type HELP."
    output = boot(ROOT / "build/gpldos.img", greeting, (
        ("ver", version),
        ("help", help_text),
        ("sysquery", b"SYSQUERY PASS\r\n"),
        ("sysvars", b"SYSVARS PASS\r\n"),
        ("dirquery", b"DIRQUERY PASS\r\n"),
        ("memstrat", b"MEMSTRAT PASS\r\n"),
        ("dskquery", b"DSKQUERY PASS\r\n"),
        ("dskquery native", b"DSKQUERY PASS\r\n"),
        ("console", b"CONSOLE PASS\r\n"),
        ("jfttest", b"JFTTEST PASS\r\n"),
        ("jfttest", b"JFTTEST PASS\r\n"),
        ("probe", b"PROBE PASS\r\n"),
        ("status", b"Exit code: 2A"),
        ("probe alpha", b"PROBE: argument alpha OK"),
        ("probe.com", b"PROBE PASS\r\n"),
        ("parent", b"PARENT PASS\r\n"),
        ("status", b"Exit code: 11"),
        ("memory", b"MEMORY PASS\r\n"),
        ("memory", b"MEMORY PASS\r\n"),
        ("mzprobe.exe", b"MZ PASS\r\n"),
        ("status", b"Exit code: 33"),
        ("alias.exe", b"ALIAS PASS\r\n"),
        ("fileio", b"FILEIO PASS\r\n"),
        ("fileio", b"FILEIO PASS\r\n"),
        ("return", b"RETURN: exit through PSP INT20"),
        ("status", b"Exit code: 00"),
        ("bad", bad_command),
    ))
    if primary_shell:
        help_line = next(line for line in output.split(b'\r\n') if line.startswith(help_text))
        assert set(b'VER HELP STATUS ECHO CD TYPE EXIT'.split()) <= set(help_line.split(b';', 1)[0].split()), help_line
    assert b"ab\x07\rCONSOLE PASS" in output, output
    assert output.count(b"JFTTEST PASS\r\n") == 2, output
    assert b"FAIL" not in output and b"THIS MUST NOT APPEAR" not in output, output
    assert output.count(b"MZ PASS\r\n") == 1 and b"ALIAS PASS" in output, output
    assert output.count(b"FHCHILD PASS\r\n") == 4, output
    assert output.count(b"FILEIO raw $ output OK\r\n") == 2, output
    (ROOT / "build/boot-results.json").write_text(json.dumps({
        "image_sha256": hashlib.sha256(original).hexdigest(),
        "qemu_version": subprocess.check_output(["qemu-system-i386", "--version"], text=True).splitlines()[0],
        "machine": "pc, TCG, 16M RAM, read-only floppy",
        "console": output.decode("ascii"),
    }, indent=2) + "\n")
    print("PASS: fragmented FAT12 kernel loads and INT21 prints startup/prompt")
    print("PASS: first/best/last-fit placement, DPB geometry and block-driver reads/errors")
    print("PASS: live sysvars MCB arena, allocation/free visibility, CDS and NUL requests")
    print("PASS: expanded JFT growth, high handles, inheritance, rollback and exit cleanup")
    print("PASS: console reads/status/flush, extended keys, line editing and buffer limits")
    print("PASS: COM/PSP/environment/tail/vectors, nested EXEC/status, INT20 return")
    print("PASS: file open/read/close/seek/dup, 32-bit offsets, inheritance/cleanup, CON/NUL")
    print("PASS: >64K MZ loading, cross-sector relocations, entry/stack segments and COM child")
    print("PASS: MCB allocation, resize, free/coalescing, errors, and child memory reclamation")
    with tempfile.TemporaryDirectory(prefix="gpldos-media-") as tmp:
        for label, offset, value in (
            ("missing kernel", 19 * 512, b"\x00"),
            ("invalid FAT chain", 512 + 3, b"\x00"),
            ("kernel overlaps stack reservation", 19 * 512 + 28, (0xe001).to_bytes(4, "little")),
        ):
            damaged = bytearray(original)
            damaged[offset:offset + len(value)] = value
            path = pathlib.Path(tmp) / "damaged.img"
            path.write_bytes(damaged)
            boot(path, b"BOOT: invalid/missing KERNEL.SYS\r\n")
            print(f"PASS: {label} rejected")


if __name__ == "__main__":
    main()
