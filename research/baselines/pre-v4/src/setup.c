/* SPDX-License-Identifier: GPL-3.0-only
 * Initial GPL-DOS 2000 floppy installer, Open Watcom 16-bit C89.
 * Explicitly copies BIOS floppy A to B; never addresses hard disks.
 */
#include <stdio.h>
#include <string.h>
#include <i86.h>
#include <conio.h>

static unsigned char sector[512], verify[512], boot_sector[512];

static int transfer(unsigned drive, unsigned lba, unsigned operation,
                    unsigned char *buffer)
{
    union REGS in, out;
    struct SREGS segments;
    unsigned retry;
    for (retry = 0; retry < 3; ++retry) {
        memset(&in, 0, sizeof in);
        segread(&segments);
        segments.es = FP_SEG(buffer);
        in.x.bx = FP_OFF(buffer);
        in.h.ah = (unsigned char)operation;
        in.h.al = 1;
        in.h.ch = (unsigned char)(lba / 36);
        in.h.cl = (unsigned char)(lba % 18 + 1);
        in.h.dh = (unsigned char)((lba / 18) % 2);
        in.h.dl = (unsigned char)drive;
        int86x(0x13, &in, &out, &segments);
        if (!out.x.cflag) return 0;
        memset(&in, 0, sizeof in);
        in.h.dl = (unsigned char)drive;
        int86(0x13, &in, &out);
    }
    return 1;
}

static void message(const char *text)
{
    /* Mirror results for emulator automation as well as the DOS console. */
    const char *p;
    fputs(text, stdout);
    fflush(stdout);
    for (p = text; *p; ++p) {
        /* Console printing above handles VGA; debug port is independent. */
        outp(0xe9, (unsigned char)*p);
    }
}

int main(int argc, char **argv)
{
    union REGS in, out;
    unsigned lba;
    int automatic;
    if (argc < 2 || argc > 3 || stricmp(argv[1], "B:") ||
        (argc == 3 && stricmp(argv[2], "/YES"))) {
        message("Usage: SETUP B: [/YES]\r\nOverwrites a 1.44 MB floppy in B: from setup disk A:.\r\n");
        return 1;
    }
    automatic = argc == 3;
    memset(&in, 0, sizeof in);
    in.h.ah = 0x19;
    int86(0x21, &in, &out);
    if (out.h.al != 0) {
        message("SETUP requires A: as the current drive.\r\n");
        return 1;
    }
    if (transfer(0, 0, 2, boot_sector) ||
        memcmp(boot_sector + 3, "GPLDOS  ", 8) ||
        memcmp(boot_sector + 11, "\x00\x02\x01\x01\x00\x02\xe0\x00\x40\x0b\xf0\x09\x00\x12\x00\x02\x00", 17) ||
        boot_sector[510] != 0x55 || boot_sector[511] != 0xaa) {
        message("SETUP source is not a supported GPL-DOS floppy.\r\n");
        return 1;
    }
    memset(&in, 0, sizeof in);
    in.h.ah = 8;
    in.h.dl = 1;
    int86(0x13, &in, &out);
    if (out.x.cflag || out.h.bl != 4 || out.h.ch != 79 ||
        (out.h.cl & 63) != 18 || out.h.dh != 1) {
        message("SETUP requires a 1.44 MB BIOS floppy drive B:.\r\n");
        return 1;
    }
    if (!automatic) {
        message("All contents of floppy B: will be overwritten. Press Y to install: ");
        memset(&in, 0, sizeof in);
        int86(0x16, &in, &out);
        if (out.h.al != 'y' && out.h.al != 'Y') {
            message("\r\nInstallation cancelled.\r\n");
            return 1;
        }
    }
    message("\r\nInstalling GPL-DOS 2000 development floppy...\r\n");
    /* Commit the boot sector only after all other sectors verify. */
    for (lba = 1; lba < 2880; ++lba) {
        if (transfer(0, lba, 2, sector) || transfer(1, lba, 3, sector) ||
            transfer(1, lba, 2, verify) || memcmp(sector, verify, 512)) {
            message("SETUP FAIL: disk read, write or verification error.\r\n");
            return 1;
        }
    }
    if (transfer(1, 0, 3, boot_sector) || transfer(1, 0, 2, verify) ||
        memcmp(boot_sector, verify, 512)) {
        message("SETUP FAIL: boot sector write or verification error.\r\n");
        return 1;
    }
    message("SETUP PASS: remove disk B: and boot it as A:.\r\n");
    return 0;
}
