/* SPDX-License-Identifier: GPL-3.0-only
 * Original initial FORMAT implementation. Native 1.44MB floppy path.
 * Supplied vendor decompilation is research, not implementation source.
 */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <ctype.h>
#include <i86.h>
#include <conio.h>
#include "formatboot.h"

static unsigned char parameters[292], packet[13], sector[512];
static unsigned drive, last_error;
static int quick, automatic;
static char label[12] = "NO NAME    ";
static int have_label;

static unsigned word_at(const unsigned char *p)
{ return (unsigned)p[0] | ((unsigned)p[1] << 8); }
static void put_word(unsigned char *p, unsigned value)
{ p[0] = (unsigned char)value; p[1] = (unsigned char)(value >> 8); }
static int ioctl(unsigned function, unsigned char *buffer)
{
    union REGS in, out;
    struct SREGS segments;
    memset(&in, 0, sizeof in);
    segread(&segments);
    in.x.ax = 0x440d; in.x.bx = drive;
    in.x.cx = function; in.x.dx = FP_OFF(buffer);
    segments.ds = FP_SEG(buffer);
    int86x(0x21, &in, &out, &segments);
    last_error = out.x.ax;
    return out.x.cflag != 0;
}
static int write_sector(unsigned lba)
{
    memset(packet, 0, sizeof packet);
    put_word(packet + 1, (lba / 18) % 2);
    put_word(packet + 3, lba / 36);
    put_word(packet + 5, lba % 18);
    put_word(packet + 7, 1);
    put_word(packet + 9, FP_OFF(sector));
    put_word(packet + 11, FP_SEG(sector));
    return ioctl(0x0841, packet);
}
static int error(const char *message)
{
    fprintf(stderr, "FORMAT: %s\n", message);
    return 4;
}
static int usage(void)
{
    puts("Formats a floppy disk for GPL-DOS 2000.\n"
         "FORMAT drive: [/Q] [/U] [/F:1.44] [/V:label] [/AUTOTEST]\n"
         "This development version supports 1.44 MB A: and B: disks.");
    return 0;
}
static int volume_label(const char *text)
{
    unsigned i, length = (unsigned)strlen(text);
    if (!length || length > 11) return 1;
    memset(label, ' ', 11);
    for (i = 0; i < length; ++i) {
        unsigned char c = (unsigned char)text[i];
        if (c < 32 || strchr("*?/\\|.,;:+=[]<>\"", c)) return 1;
        label[i] = (char)toupper(c);
    }
    have_label = 1;
    return 0;
}
int main(int argc, char **argv)
{
    unsigned i, cylinder, head, lba;
    union REGS in, out;
    for (i = 1; i < (unsigned)argc; ++i) {
        char *arg = argv[i];
        if (!stricmp(arg, "/?")) return usage();
        if (strlen(arg) == 2 && arg[1] == ':' && isalpha((unsigned char)arg[0])) {
            if (drive) return error("Invalid parameter.");
            drive = (unsigned)(toupper((unsigned char)arg[0]) - 'A' + 1);
        } else if (!stricmp(arg, "/Q")) quick = 1;
        else if (!stricmp(arg, "/U") || !stricmp(arg, "/F:1.44")) { }
        else if (!stricmp(arg, "/AUTOTEST")) automatic = 1;
        else if (!strnicmp(arg, "/V:", 3)) {
            if (volume_label(arg + 3)) return error("Invalid volume label.");
        } else return error("Invalid switch.");
    }
    if (drive < 1 || drive > 2) return error("Invalid drive specification.");
    memset(parameters, 0, sizeof parameters);
    if (ioctl(0x0860, parameters)) return error("Cannot get disk parameters.");
    if (word_at(parameters + 7) != 512 || parameters[9] != 1 ||
        word_at(parameters + 13) != 224 || word_at(parameters + 15) != 2880 ||
        word_at(parameters + 18) != 9 || word_at(parameters + 20) != 18 ||
        word_at(parameters + 22) != 2)
        return error("Unsupported disk geometry.");
    if (!automatic) {
        printf("Insert disk in drive %c:. All data will be lost.\nProceed (Y/N)? ", 'A' + drive - 1);
        fflush(stdout);
        if (toupper(getch()) != 'Y') { puts("\nFormat cancelled."); return 0; }
        puts("");
    }
    parameters[0] = 0;
    put_word(parameters + 38, 18);
    for (i = 0; i < 18; ++i) {
        put_word(parameters + 40 + 4 * i, i + 1);
        put_word(parameters + 42 + 4 * i, 512);
    }
    if (ioctl(0x0840, parameters)) return error("Cannot set disk parameters.");
    if (!quick) {
        for (cylinder = 0; cylinder < 80; ++cylinder) {
            for (head = 0; head < 2; ++head) {
                memset(packet, 0, sizeof packet);
                put_word(packet + 1, head);
                put_word(packet + 3, cylinder);
                put_word(packet + 5, 1);
                if (ioctl(0x0842, packet)) return error("Track format or verification failed.");
            }
        }
    }
    /* Publish the original boot sector and two empty FAT12 copies. */
    memcpy(sector, format_boot, 512);
    memcpy(sector + 3, "GPLDOS  ", 8);
    memcpy(sector + 11, parameters + 7, 25);
    memset(sector + 36, 0, 26);
    sector[38] = 0x29;
    memcpy(sector + 43, label, 11);
    memcpy(sector + 54, "FAT12   ", 8);
    memset(&in, 0, sizeof in); in.h.ah = 0x2c;
    int86(0x21, &in, &out);
    put_word(sector + 39, out.x.dx); put_word(sector + 41, out.x.cx);
    if (write_sector(0)) return error("Cannot write boot sector.");
    for (lba = 1; lba < 33; ++lba) {
        memset(sector, 0, sizeof sector);
        if (lba == 1 || lba == 10) {
            sector[0] = 0xf0; sector[1] = sector[2] = 0xff;
        }
        if (lba == 19 && have_label) {
            memcpy(sector, label, 11); sector[11] = 8;
        }
        if (write_sector(lba)) return error("Cannot initialize allocation tables or directory.");
    }
    memset(&in, 0, sizeof in); in.h.ah = 0x0d;
    int86(0x21, &in, &out);
    puts("Format complete.\n1,457,664 bytes available on disk.");
    return 0;
}
