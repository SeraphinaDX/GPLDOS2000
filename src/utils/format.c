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
static int quick, automatic, floppy_size;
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
    puts("Formats a disk for GPL-DOS 2000.\n"
         "FORMAT drive: [/Q] [/U] [/F:1.44] [/V:label] [/AUTOTEST]\n"
         "This prototype supports 1.44 MB floppies and bounded fixed-volume layouts.");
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
/* Fixed transfers use physical CHS relative to a primary disk or logical EBR.
 * The DOS BPB hidden field supplies the data offset within that origin. */
static unsigned fixed_spt, fixed_heads, fixed_total;
static unsigned long fixed_hidden;
static unsigned long long_at(const unsigned char *p)
{ return (unsigned long)word_at(p) | ((unsigned long)word_at(p + 2) << 16); }
static int fixed_transfer(unsigned function, unsigned lba)
{
    unsigned long position = fixed_hidden + (unsigned long)lba;
    unsigned long cylinder;
    if (lba >= fixed_total || position < fixed_hidden) return 1;
    cylinder = position / ((unsigned long)fixed_spt * fixed_heads);
    if (cylinder > 1023) return 1; /* The development track backend is CHS. */
    memset(packet, 0, sizeof packet);
    put_word(packet + 1, (unsigned)((position / fixed_spt) % fixed_heads));
    put_word(packet + 3, (unsigned)cylinder);
    put_word(packet + 5, (unsigned)(position % fixed_spt));
    put_word(packet + 7, 1);
    put_word(packet + 9, FP_OFF(sector));
    put_word(packet + 11, FP_SEG(sector));
    return ioctl(function, packet);
}
/* DOS buffered input requires Enter and flushes stale queued keys, matching
 * the observed hard-disk confirmation boundary. */
static int confirm_fixed(const char *prompt)
{
    static unsigned char answer[4];
    union REGS in, out;
    struct SREGS segments;
    for (;;) {
        fputs(prompt, stdout); fflush(stdout);
        answer[0] = 2; answer[1] = 0;
        memset(&in, 0, sizeof in); segread(&segments);
        in.x.ax = 0x0c0a;
        in.x.dx = FP_OFF(answer); segments.ds = FP_SEG(answer);
        int86x(0x21, &in, &out, &segments);
        puts("");
        if (answer[1] == 1 && toupper(answer[2]) == 'Y') return 1;
        if (answer[1] == 1 && toupper(answer[2]) == 'N') return 0;
    }
}
static int format_fixed(void)
{
    unsigned spc, fats, roots, root_start, data_start, clusters, bits, lba, i;
    unsigned long total, start, available;
    unsigned char access[2];
    int valid_old;
    unsigned label_time = 0, label_date = 0;
    union REGS in, out;
    memset(&in, 0, sizeof in);
    in.x.ax = 0x4408; in.x.bx = drive;
    int86(0x21, &in, &out);
    if (out.x.cflag || out.x.ax != 1) return error("Invalid fixed drive.");
    memset(&in, 0, sizeof in);
    in.x.ax = 0x4409; in.x.bx = drive;
    int86(0x21, &in, &out);
    if (out.x.cflag || (out.x.dx & 0x9200)) return error("Unsupported drive mapping.");
    memset(parameters, 0, sizeof parameters);
    if (ioctl(0x0860, parameters)) return error("Cannot get disk parameters.");
    spc = parameters[9]; fats = word_at(parameters + 18);
    roots = word_at(parameters + 13);
    fixed_spt = word_at(parameters + 20); fixed_heads = word_at(parameters + 22);
    fixed_hidden = long_at(parameters + 24);
    total = word_at(parameters + 15);
    if (!total) total = long_at(parameters + 28);
    start = 1UL + 2UL * fats + (roots + 15UL) / 16;
    if (word_at(parameters + 7) != 512 || word_at(parameters + 10) != 1 ||
        parameters[12] != 2 || parameters[17] != 0xf8 || !spc ||
        (spc & (spc - 1)) || !roots || roots > 512 || (roots & 15) ||
        !fats || fats > 56 || !fixed_spt || fixed_spt > 63 ||
        !fixed_heads || fixed_heads > 256 || total > 65535UL || start >= total)
        return error("Unsupported fixed-disk geometry.");
    fixed_total = (unsigned)total; data_start = (unsigned)start;
    root_start = 1 + 2 * fats;
    clusters = (fixed_total - data_start) / spc;
    bits = clusters < 4086 ? 12 : 16;
    if (!clusters || clusters > 65524 ||
        (unsigned long)clusters + 2 > (unsigned long)fats * 512 * (bits == 12 ? 2 : 1) / (bits == 12 ? 3 : 2))
        return error("Invalid allocation-table geometry.");
    /* Test the existing boot record before a requested quick format. */
    if (fixed_transfer(0x0861, 0)) return error("Cannot read fixed volume.");
    valid_old = word_at(sector + 510) == 0xaa55 && word_at(sector + 11) == 512;
    if (!automatic) {
        printf("All data on drive %c: will be lost.\n", 'A' + drive - 1);
        if (!confirm_fixed("Proceed with Format (Y/N)? ")) return 5;
    }
    if (quick && !valid_old) {
        puts("Invalid existing format.\nThis disk cannot be QuickFormatted.");
        if (!confirm_fixed("Proceed with Unconditional Format (Y/N)? ")) return 5;
        quick = 0;
    }
    memset(&in, 0, sizeof in); in.h.ah = 0x0d;
    int86(0x21, &in, &out); /* Flush old filesystem state before raw writes. */
    /* Publish every physical sector descriptor before using track indices.
     * The native default layout contains only 36 entries, even on 63-SPT disks. */
    parameters[0] = 0;
    put_word(parameters + 38, fixed_spt);
    for (i = 0; i < fixed_spt; ++i) {
        put_word(parameters + 40 + 4 * i, i + 1);
        put_word(parameters + 42 + 4 * i, 512);
    }
    if (ioctl(0x0840, parameters)) return error("Cannot set fixed track layout.");
    access[0] = access[1] = 0;
    if (ioctl(0x0867, access)) return error("Cannot query volume access.");
    access[1] = 0;
    if (ioctl(0x0847, access)) return error("Cannot disable volume access.");
    if (!quick) {
        for (lba = 0; lba < fixed_total; ++lba)
            if (fixed_transfer(0x0861, lba)) return error("Fixed-volume verification failed.");
    }
    memcpy(sector, format_boot, 512);
    memcpy(sector + 3, "GPLDO5.0", 8);
    memcpy(sector + 11, parameters + 7, 25);
    memset(sector + 36, 0, 26);
    sector[36] = 0x80; sector[38] = 0x29;
    memcpy(sector + 43, automatic ? "NO NAME    " : label, 11);
    memcpy(sector + 54, bits == 12 ? "FAT12   " : "FAT16   ", 8);
    memset(&in, 0, sizeof in); in.h.ah = 0x2c;
    int86(0x21, &in, &out);
    put_word(sector + 39, out.x.dx); put_word(sector + 41, out.x.cx);
    if (fixed_transfer(0x0841, 0)) return error("Cannot write fixed boot sector.");
    if (have_label && !automatic) {
        memset(&in, 0, sizeof in); in.h.ah = 0x2c;
        int86(0x21, &in, &out);
        label_time = (out.h.ch << 11) | (out.h.cl << 5) | (out.h.dh / 2);
        memset(&in, 0, sizeof in); in.h.ah = 0x2a;
        int86(0x21, &in, &out);
        label_date = ((out.x.cx - 1980) << 9) | (out.h.dh << 5) | out.h.dl;
    }
    for (lba = 1; lba < data_start; ++lba) {
        memset(sector, 0, sizeof sector);
        if (lba == 1 || lba == 1 + fats) {
            sector[0] = 0xf8; sector[1] = sector[2] = 0xff;
            if (bits == 16) sector[3] = 0xff;
        }
        if (lba == root_start && have_label && !automatic) {
            memcpy(sector, label, 11); sector[11] = 0x28;
            put_word(sector + 22, label_time); put_word(sector + 24, label_date);
        }
        if (fixed_transfer(0x0841, lba)) { fprintf(stderr, "LBA=%u AX=%04X\n", lba, last_error); return error("Cannot initialize fixed filesystem."); }
    }
    access[1] = 1;
    if (ioctl(0x0847, access)) return error("Cannot enable formatted volume.");
    memset(&in, 0, sizeof in); in.h.ah = 0x0d;
    int86(0x21, &in, &out);
    available = (unsigned long)clusters * spc * 512;
    printf("Format complete.\n%lu bytes available on disk.\n", available);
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
        else if (!stricmp(arg, "/U")) { }
        else if (!stricmp(arg, "/F:1.44")) floppy_size = 1;
        else if (!stricmp(arg, "/AUTOTEST")) automatic = 1;
        else if (!strnicmp(arg, "/V:", 3)) {
            if (volume_label(arg + 3)) return error("Invalid volume label.");
        } else return error("Invalid switch.");
    }
    if (drive < 1 || drive > 26) return error("Invalid drive specification.");
    if (drive > 2) {
        if (floppy_size) return error("Unsupported fixed-disk size option.");
        return format_fixed();
    }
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
