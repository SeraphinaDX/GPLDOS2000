/* SPDX-License-Identifier: GPL-3.0-only
 * Original FDISK reporting and initial interactive active-partition path.
 */
#include <stdio.h>
#include <string.h>
#include <i86.h>
#include <dos.h>
#include "mbr.h"

static unsigned char sector[512], primary_entries[64];
static unsigned char saved_mbr[512], pending_mbr[512];
static unsigned long visited[128];
static unsigned char preparation[512];
static unsigned logical_count;
static unsigned logical_begin[23], logical_size[23];
static unsigned char logical_before[23][512];
static unsigned long logical_base;
static unsigned char logical_deleted[23], logical_data[23][16], logical_anchor[512];
static int logical_imported, logical_dirty, logical_anchor_valid;
static char logical_labels[23][12];
static void dos_volume_label(unsigned letter, char *label)
{
    struct find_t found;
    union REGS in, out;
    struct SREGS segments;
    unsigned char access[2];
    char path[] = "D:\\????????.???";
    unsigned i, count = 0;
    path[0] = (char)letter; memset(label, 0, 12);
    /* Ask DOS before accessing an unformatted fixed volume.  The diagnostic
       kernel does not yet implement this IOCTL; only its invalid-function
       result permits the existing FindFirst path to run without the guard. */
    if (letter < 'C' || letter > 'Z') return;
    memset(&in, 0, sizeof in); segread(&segments);
    access[0] = access[1] = 0;
    in.x.ax = 0x440d; in.h.bl = (unsigned char)(letter - 'A' + 1);
    in.x.cx = 0x0867;
    segments.ds = FP_SEG(access); in.x.dx = FP_OFF(access);
    int86x(0x21, &in, &out, &segments);
    if (out.x.cflag ? out.x.ax != 1 : access[1] == 0) return;
    if (_dos_findfirst(path, _A_VOLID, &found)) return;
    for (i = 0; found.name[i] && count < 11; ++i)
        if (found.name[i] != '.') label[count++] = found.name[i];
}
static void put32(unsigned char *p, unsigned long value)
{
    unsigned i;
    for (i = 0; i < 4; ++i) { p[i] = (unsigned char)value; value >>= 8; }
}
static unsigned long get32(const unsigned char *p)
{
    return (unsigned long)p[0] | ((unsigned long)p[1] << 8) |
           ((unsigned long)p[2] << 16) | ((unsigned long)p[3] << 24);
}
static int geometry(unsigned drive, unsigned *cylinders, unsigned *heads,
                    unsigned *tracks, unsigned *count)
{
    union REGS in, out;
    memset(&in, 0, sizeof in);
    in.h.ah = 8; in.h.dl = (unsigned char)(0x80 + drive);
    int86(0x13, &in, &out);
    if (out.x.cflag) return 1;
    *cylinders = (unsigned)out.h.ch + (((unsigned)out.h.cl & 0xc0) << 2) + 1;
    *heads = (unsigned)out.h.dh + 1;
    *tracks = (unsigned)out.h.cl & 63;
    *count = out.h.dl;
    return !*tracks;
}
/* EDD capacity bounds the physical extents; BIOS08 reports its usable geometry. */
static unsigned long physical_sectors(unsigned drive, unsigned long fallback)
{
    union REGS in, out;
    struct SREGS segments;
    static unsigned char info[30];
    memset(&in, 0, sizeof in);
    in.x.ax = 0x4100; in.x.bx = 0x55aa;
    in.h.dl = (unsigned char)(0x80 + drive);
    int86(0x13, &in, &out);
    if (out.x.cflag || out.x.bx != 0xaa55 || !(out.x.cx & 1)) return fallback;
    memset(info, 0, sizeof info); info[0] = 30;
    memset(&in, 0, sizeof in); segread(&segments);
    segments.ds = FP_SEG(info); in.x.si = FP_OFF(info);
    in.x.ax = 0x4800; in.h.dl = (unsigned char)(0x80 + drive);
    int86x(0x13, &in, &out, &segments);
    if (out.x.cflag || get32(info + 20) || info[24] != 0 || info[25] != 2)
        return fallback;
    return get32(info + 16) >= fallback ? get32(info + 16) : fallback;
}
static int read_sector(unsigned drive, unsigned long lba, unsigned heads, unsigned tracks)
{
    union REGS in, out;
    struct SREGS segments;
    unsigned attempt;
    unsigned long cylinder = lba / ((unsigned long)heads * tracks);
    unsigned remainder = (unsigned)(lba % ((unsigned long)heads * tracks));
    if (cylinder > 1023) return 1;
    for (attempt = 0; attempt < 3; ++attempt) {
        memset(&in, 0, sizeof in); segread(&segments);
        in.x.ax = 0x0201;
        in.h.ch = (unsigned char)cylinder;
        in.h.cl = (unsigned char)((remainder % tracks + 1) | ((cylinder >> 2) & 0xc0));
        in.h.dh = (unsigned char)(remainder / tracks);
        in.h.dl = (unsigned char)(0x80 + drive);
        in.x.bx = FP_OFF(sector); segments.es = FP_SEG(sector);
        int86x(0x13, &in, &out, &segments);
        if (!out.x.cflag) return 0;
        memset(&in, 0, sizeof in);
        in.h.dl = (unsigned char)(0x80 + drive);
        int86(0x13, &in, &out);
    }
    return 1;
}
static int write_mbr(void)
{
    union REGS in, out;
    struct SREGS segments;
    memset(&in, 0, sizeof in); segread(&segments);
    in.x.ax = 0x0301; in.x.cx = 1; in.h.dl = 0x80;
    in.x.bx = FP_OFF(pending_mbr); segments.es = FP_SEG(pending_mbr);
    int86x(0x13, &in, &out, &segments);
    return out.x.cflag != 0;
}
/* BIOS input lets Esc cancel without requiring Enter, as in supplied FDISK. */
static int choice(int initial)
{
    union REGS in, out;
    int value = initial;
    for (;;) {
        memset(&in, 0, sizeof in);
        int86(0x16, &in, &out);
        if (out.h.al == 27) return -1;
        if (out.h.al == 13) { putchar('\n'); return value; }
        if (out.h.al >= '1' && out.h.al <= '4') {
            value = out.h.al - '0'; putchar(out.h.al);
        }
    }
}
static void wait_escape(void)
{
    while (choice(0) != -1) {}
}
static unsigned get16(const unsigned char *p)
{
    return (unsigned)p[0] | ((unsigned)p[1] << 8);
}
static int input_line(char *text, unsigned maximum)
{
    union REGS in, out;
    unsigned count = 0;
    for (;;) {
        memset(&in, 0, sizeof in); int86(0x16, &in, &out);
        if (out.h.al == 27) return -1;
        if (out.h.al == 13) { text[count] = 0; putchar('\n'); return 0; }
        if (out.h.al == 8 && count) { --count; fputs("\b \b", stdout); }
        else if (out.h.al >= 32 && out.h.al < 127 && count < maximum) {
            text[count++] = out.h.al; putchar(out.h.al);
        }
    }
}
static int prepare_track(unsigned cylinder, unsigned head, unsigned tracks)
{
    union REGS in, out;
    struct SREGS segments;
    unsigned operation, attempt;
    for (operation = 0; operation < 2; ++operation) {
        for (attempt = 0; attempt < 3; ++attempt) {
            memset(&in, 0, sizeof in); segread(&segments);
            in.x.ax = operation ? 0x0301 : 0x0400 | tracks;
            in.h.ch = (unsigned char)cylinder;
            in.h.cl = (unsigned char)(1 | ((cylinder >> 2) & 0xc0));
            in.h.dh = (unsigned char)head; in.h.dl = 0x80;
            in.x.bx = FP_OFF(preparation); segments.es = FP_SEG(preparation);
            int86x(0x13, &in, &out, &segments);
            if (!out.x.cflag) break;
        }
        if (attempt == 3) return 1;
    }
    return 0;
}
static int write_sector(unsigned long lba, unsigned heads, unsigned tracks)
{
    union REGS in, out;
    struct SREGS segments;
    unsigned cylinder = (unsigned)(lba / ((unsigned long)heads * tracks));
    unsigned remainder = (unsigned)(lba % ((unsigned long)heads * tracks));
    if (cylinder > 1023) return 1;
    memset(&in, 0, sizeof in); segread(&segments);
    in.x.ax = 0x0301; in.h.ch = (unsigned char)cylinder;
    in.h.cl = (unsigned char)((remainder % tracks + 1) | ((cylinder >> 2) & 0xc0));
    in.h.dh = (unsigned char)(remainder / tracks); in.h.dl = 0x80;
    in.x.bx = FP_OFF(preparation); segments.es = FP_SEG(preparation);
    int86x(0x13, &in, &out, &segments);
    return out.x.cflag != 0;
}
static void logical_entry(unsigned char *entry, unsigned begin, unsigned count,
                          unsigned heads, unsigned tracks, unsigned long relative,
                          int link)
{
    unsigned end = begin + count - 1;
    unsigned long length = (unsigned long)count * heads * tracks - (link ? 0 : tracks);
    memset(entry, 0, 16);
    entry[1] = link ? 0 : 1;
    entry[2] = (unsigned char)(1 | ((begin >> 2) & 0xc0)); entry[3] = (unsigned char)begin;
    entry[4] = link ? 5 : (length > 65536UL ? 6 : (length < 0x7fa9UL ? 1 : 4));
    entry[5] = (unsigned char)(heads - 1);
    entry[6] = (unsigned char)(tracks | ((end >> 2) & 0xc0)); entry[7] = (unsigned char)end;
    put32(entry + 8, relative); put32(entry + 12, length);
}
static void create_logical(unsigned heads, unsigned tracks, unsigned long limit)
{
    unsigned slot, begin, remaining, total, count, needed, i, head, cylinder;
    unsigned long base = 0, length = 0, per_cylinder = (unsigned long)heads * tracks;
    unsigned long value, candidate, maximum_mb, sectors;
    char size[12];
    if (logical_imported) goto unsupported;
    if (pending_mbr[510] != 0x55 || pending_mbr[511] != 0xaa) goto unsupported;
    for (slot = 0; slot < 4; ++slot) if (pending_mbr[450 + slot * 16] == 5) {
        base = get32(pending_mbr + 454 + slot * 16);
        length = get32(pending_mbr + 458 + slot * 16); break;
    }
    if (!base || base >= limit || !length || length > limit - base ||
        base % per_cylinder || length % per_cylinder) goto unsupported;
    if (!logical_count) {
        if (read_sector(0, base, heads, tracks)) goto unsupported;
        /* Existing nonempty chains need full import before they can be edited. */
        for (i = 0; i < 512 && sector[i] == 0xf6; ++i) {}
        if (i != 512) {
            for (i = 0; i < 510 && !sector[i]; ++i) {}
            if (i != 510) goto unsupported;
        }
        logical_base = base;
        memcpy(logical_anchor, sector, 512); logical_anchor_valid = 1;
    }
    if (logical_base != base) goto unsupported;
    total = (unsigned)(length / per_cylinder);
    begin = (unsigned)(base / per_cylinder);
    if (logical_count) begin = logical_begin[logical_count - 1] + logical_size[logical_count - 1];
    while (logical_count < 23) {
        remaining = (unsigned)((base + length) / per_cylinder) - begin;
        if (!remaining) {
            puts("All available space in the extended partition is assigned.\nPress Esc to continue.");
            wait_escape(); return;
        }
        sectors = (unsigned long)remaining * per_cylinder - tracks;
        candidate = sectors < 0x7fa9UL ? (sectors + 0xa8bUL) / 0xaadUL :
                                       (sectors + 0x3e0UL) / 0x402UL;
        needed = (unsigned)((candidate * 2 + 0x21UL + tracks - 1) / tracks);
        memset(preparation, 0xf6, 512); cylinder = begin; head = 1;
        for (i = 0; i < needed; ++i) {
            if (cylinder >= (base + length) / per_cylinder || prepare_track(cylinder, head, tracks))
                goto unsupported;
            if (++head == heads) { head = 0; ++cylinder; }
        }
        maximum_mb = ((unsigned long)remaining * per_cylinder + 1024) / 2048;
        printf("Create Logical DOS Drive in the Extended DOS Partition\n"
               "Enter logical drive size in Mbytes or percent (%%) [%lu]:\n", maximum_mb);
        if (input_line(size, 11)) return;
        count = remaining;
        if (size[0]) {
            value = 0; i = 0;
            while (size[i] >= '0' && size[i] <= '9') {
                if (value > 100000UL) goto unsupported;
                value = value * 10 + size[i++] - '0';
            }
            if (!value) goto unsupported;
            if (size[i] == '%' && !size[i + 1] && value <= 100)
                candidate = ((unsigned long)total * value + 99) / 100;
            else if (!size[i] && value <= maximum_mb) {
                if (value == maximum_mb) candidate = remaining;
                else if (value == 32) candidate = 65535UL / per_cylinder;
                else candidate = (value * 2048UL + per_cylinder - 1) / per_cylinder;
            } else goto unsupported;
            if (!candidate || candidate > remaining) goto unsupported;
            count = (unsigned)candidate;
        }
        if (read_sector(0, (unsigned long)begin * per_cylinder, heads, tracks)) goto unsupported;
        memcpy(logical_before[logical_count], sector, 512);
        logical_labels[logical_count][0] = 0;
        logical_begin[logical_count] = begin; logical_size[logical_count++] = count;
        logical_dirty = 1;
        begin += count;
        puts("Logical DOS drive created.");
    }
unsupported:
    puts("Cannot create this logical drive yet. Existing-chain editing and additional layouts remain unfinished.\n"
         "Press Esc to continue."); wait_escape();
}
static int logical_snapshot_changed(unsigned heads, unsigned tracks)
{
    unsigned i;
    unsigned long per_cylinder = (unsigned long)heads * tracks, lba;
    if (!logical_dirty) return 0;
    if (logical_anchor_valid && (read_sector(0, logical_base, heads, tracks) ||
        memcmp(sector, logical_anchor, 512))) return 1;
    for (i = 0; i < logical_count; ++i) {
        lba = (unsigned long)logical_begin[i] * per_cylinder;
        if (read_sector(0, lba, heads, tracks) || memcmp(sector, logical_before[i], 512)) return 1;
    }
    return 0;
}
static int commit_logical(unsigned heads, unsigned tracks)
{
    unsigned i, next, first;
    unsigned long per_cylinder = (unsigned long)heads * tracks, lba;
    if (!logical_dirty) return 0;
    for (first = 0; first < logical_count && logical_deleted[first]; ++first) {}
    for (i = 0; i < logical_count; ++i) {
        if (logical_deleted[i]) continue;
        memset(preparation, 0, 512);
        if (logical_imported) memcpy(preparation + 446, logical_data[i], 16);
        else logical_entry(preparation + 446, logical_begin[i], logical_size[i], heads, tracks, tracks, 0);
        for (next = i + 1; next < logical_count && logical_deleted[next]; ++next) {}
        if (next < logical_count)
            logical_entry(preparation + 462, logical_begin[next], logical_size[next], heads, tracks,
                          (unsigned long)logical_begin[next] * per_cylinder - logical_base, 1);
        preparation[510] = 0x55; preparation[511] = 0xaa;
        lba = (unsigned long)logical_begin[i] * per_cylinder;
        if (write_sector(lba, heads, tracks) || read_sector(0, lba, heads, tracks) ||
            memcmp(sector, preparation, 512)) return 1;
    }
    if (first == logical_count || (unsigned long)logical_begin[first] * per_cylinder != logical_base) {
        memset(preparation, 0, 512);
        if (first < logical_count)
            logical_entry(preparation + 462, logical_begin[first], logical_size[first], heads, tracks,
                          (unsigned long)logical_begin[first] * per_cylinder - logical_base, 1);
        preparation[510] = 0x55; preparation[511] = 0xaa;
        if (write_sector(logical_base, heads, tracks) || read_sector(0, logical_base, heads, tracks) ||
            memcmp(sector, preparation, 512)) return 1;
    }
    return 0;
}
static int import_logical(unsigned heads, unsigned tracks, unsigned long limit)
{
    unsigned slot, seen = 0, i, count = 0, letter = 'C';
    unsigned long base = 0, length = 0, current, next, size, start;
    unsigned long per_cylinder = (unsigned long)heads * tracks;
    const unsigned char *entry;
    if (logical_imported || logical_count) return 0;
    if (pending_mbr[510] != 0x55 || pending_mbr[511] != 0xaa) return 1;
    for (slot = 0; slot < 4; ++slot) if (pending_mbr[450 + slot * 16] == 5) {
        if (base) return 1;
        base = get32(pending_mbr + 454 + slot * 16);
        length = get32(pending_mbr + 458 + slot * 16);
    }
    if (!base || base >= limit || !length || length > limit - base ||
        base % per_cylinder || length % per_cylinder) return 1;
    current = base;
    while (seen < 128) {
        if (current < base || current >= base + length || current % per_cylinder) return 1;
        for (i = 0; i < seen; ++i) if (visited[i] == current) return 1;
        visited[seen++] = current;
        if (read_sector(0, current, heads, tracks)) return 1;
        if (current == base) memcpy(logical_anchor, sector, 512);
        if (sector[510] == 0x55 && sector[511] == 0xaa) {
            entry = sector + 446;
            if (entry[4]) {
                if (count == 23 || (entry[4] != 1 && entry[4] != 4 && entry[4] != 6)) return 1;
                start = get32(entry + 8); size = get32(entry + 12);
                if (start != tracks || start >= base + length - current || !size ||
                    size > base + length - current - start ||
                    (size + tracks) % per_cylinder) return 1;
                memcpy(logical_before[count], sector, 512);
                memcpy(logical_data[count], entry, 16);
                logical_begin[count] = (unsigned)(current / per_cylinder);
                logical_size[count++] = (unsigned)((size + tracks) / per_cylinder);
            }
        }
        for (slot = 0; slot < 4 && sector[450 + slot * 16] != 5; ++slot) {}
        if (slot == 4) break;
        entry = sector + 446 + slot * 16;
        next = get32(entry + 8); size = get32(entry + 12);
        if (!next || next >= length || !size || size > length - next) return 1;
        current = base + next;
    }
    if (seen == 128) return 1;
    logical_base = base; logical_count = count; logical_imported = 1;
    logical_anchor_valid = 1;
    for (slot = 0; slot < 4; ++slot)
        if (pending_mbr[450 + slot * 16] == 1 || pending_mbr[450 + slot * 16] == 4 ||
            pending_mbr[450 + slot * 16] == 6) { letter = 'D'; break; }
    for (i = 0; i < count; ++i) dos_volume_label(letter + i, logical_labels[i]);
    return 0;
}
static int create_primary(unsigned cylinders, unsigned heads, unsigned tracks,
                          unsigned disk_count, unsigned long limit)
{
    unsigned first[4], last[4], entries = 0, free_slot = 4, slot, i, j, temp;
    unsigned begin = 0, available = 0, cursor = 0, count, head, cylinder, needed;
    unsigned long per_cylinder = (unsigned long)heads * tracks, start, length, end;
    unsigned long maximum_mb, value, candidate, gap_sectors;
    unsigned char *entry;
    char answer[2], size[12];
    int maximum, extended, have_primary = 0;
    int signature = pending_mbr[510] == 0x55 && pending_mbr[511] == 0xaa;
    puts("Create DOS Partition or Logical DOS Drive\n"
         "1. Create Primary DOS Partition\n"
         "2. Create Extended DOS Partition\n"
         "3. Create Logical DOS Drive\nEnter choice: [1]");
    i = choice(1);
    if (i == (unsigned)-1) return 0;
    if (i == 3) { create_logical(heads, tracks, limit); return 0; }
    if (i != 1 && i != 2) {
        puts("This operation is unfinished. Press Esc to continue."); wait_escape(); return 0;
    }
    extended = i == 2;
    if (extended) cursor = 1;
    if (!signature) free_slot = 0;
    for (slot = 0; signature && slot < 4; ++slot) {
        entry = pending_mbr + 446 + slot * 16;
        if (!entry[4]) { if (free_slot == 4) free_slot = slot; continue; }
        if (entry[4] == 1 || entry[4] == 4 || entry[4] == 6) {
            have_primary = 1;
            if (!extended) {
                puts("A primary DOS partition already exists. Press Esc to continue.");
                wait_escape(); return 0;
            }
        }
        if (extended && entry[4] == 5) {
            puts("An extended DOS partition already exists. Press Esc to continue.");
            wait_escape(); return 0;
        }
        start = get32(entry + 8); length = get32(entry + 12);
        if (!length || start >= limit || length > limit - start) goto invalid;
        first[entries] = (unsigned)(start / per_cylinder);
        last[entries++] = (unsigned)((start + length - 1) / per_cylinder);
    }
    if (extended && !have_primary) {
        puts("Create a primary DOS partition first. Press Esc to continue.");
        wait_escape(); return 0;
    }
    if (free_slot == 4) goto invalid;
    for (i = 0; i < entries; ++i) for (j = i + 1; j < entries; ++j)
        if (first[j] < first[i]) {
            temp = first[i]; first[i] = first[j]; first[j] = temp;
            temp = last[i]; last[i] = last[j]; last[j] = temp;
        }
    for (i = 0; i <= entries; ++i) {
        temp = i == entries ? cylinders : first[i];
        if (temp > cursor && temp - cursor > available) {
            begin = cursor; available = temp - cursor;
        }
        if (i < entries && last[i] + 1 > cursor) cursor = last[i] + 1;
    }
    if (!available) goto invalid;
    gap_sectors = (unsigned long)available * per_cylinder - (begin == 0 ? tracks : 0);
    candidate = gap_sectors < 0x7fa9UL ? (gap_sectors + 0xa8bUL) / 0xaadUL :
                                       (gap_sectors + 0x3e0UL) / 0x402UL;
    needed = (unsigned)((candidate * 2 + 0x11bUL + tracks - 1) / tracks);
    if (begin != 0) ++needed;
    memset(preparation, 0xf6, 512);
    while (available) {
        cylinder = begin; head = begin == 0 ? 1 : 0;
        for (i = 0; i < needed; ++i) {
            if (cylinder >= begin + available || prepare_track(cylinder, head, tracks)) break;
            if (++head == heads) { head = 0; ++cylinder; }
        }
        if (i == needed) break;
        temp = cylinder - begin + 1;
        if (temp > available) temp = available;
        begin += temp; available -= temp;
    }
    if (!available) goto invalid;
    if (!extended && (unsigned long)available * per_cylinder > 4194304UL) {
        available = (unsigned)(4194304UL / per_cylinder);
        if (available) --available;
    }
    maximum = 0;
    if (!extended) {
        puts("Do you wish to use the maximum available size for a Primary DOS Partition\n"
             "and make the partition active (Y/N)? [Y]");
        if (input_line(answer, 1)) return 0;
        maximum = !answer[0] || answer[0] == 'Y' || answer[0] == 'y';
        if (!maximum && answer[0] != 'N' && answer[0] != 'n') return 0;
    }
    count = available;
    if (!maximum) {
        maximum_mb = ((unsigned long)available * per_cylinder + 1024) / 2048;
        printf("Enter partition size in Mbytes or percent (%%) [%lu]:\n", maximum_mb);
        if (input_line(size, 11)) return 0;
        if (size[0]) {
            value = 0; i = 0;
            while (size[i] >= '0' && size[i] <= '9') {
                if (value > 100000UL) goto invalid;
                value = value * 10 + size[i++] - '0';
            }
            if (!value) goto invalid;
            if (size[i] == '%' && !size[i + 1] && value <= 100)
                candidate = ((unsigned long)cylinders * value + 99) / 100;
            else if (!size[i] && value <= maximum_mb) {
                if (value == maximum_mb) candidate = available;
                else if (value == 32) candidate = 65535UL / per_cylinder;
                else candidate = (value * 2048UL + per_cylinder - 1) / per_cylinder;
            } else goto invalid;
            if (!candidate || candidate > available) goto invalid;
            count = (unsigned)candidate;
        }
    }
    start = (unsigned long)begin * per_cylinder + (begin == 0 ? tracks : 0);
    length = (unsigned long)count * per_cylinder - (begin == 0 ? tracks : 0);
    end = start + length;
    if (!count || !length || start >= limit || length > limit - start) goto invalid;
    if (!signature) memcpy(pending_mbr, original_mbr, 512);
    entry = pending_mbr + 446 + free_slot * 16; memset(entry, 0, 16);
    entry[0] = maximum ? 0x80 : 0;
    if (maximum) for (slot = 0; slot < 4; ++slot)
        if (slot != free_slot && pending_mbr[446 + slot * 16] == 0x80)
            pending_mbr[446 + slot * 16] = 0;
    entry[1] = begin == 0 ? 1 : 0;
    entry[2] = (unsigned char)(1 | ((begin >> 2) & 0xc0)); entry[3] = (unsigned char)begin;
    entry[4] = extended ? 5 : (end >= 65536UL ? 6 : (length < 0x7fa9UL ? 1 : 4));
    entry[5] = (unsigned char)(heads - 1);
    cylinder = begin + count - 1;
    entry[6] = (unsigned char)(tracks | ((cylinder >> 2) & 0xc0));
    entry[7] = (unsigned char)cylinder;
    put32(entry + 8, start); put32(entry + 12, length);
    puts(extended ? "Extended DOS partition created." : "Primary DOS partition created.");
    if (maximum && disk_count == 1) return 1;
    puts("Press Esc to continue."); wait_escape();
    if (extended) {
        create_logical(heads, tracks, limit);
    }
    return 0;
invalid:
    puts("Cannot create the requested partition. Press Esc to continue."); wait_escape(); return 0;
}
/* FAT12/16 root directory label; never infer an absent label from a read error. */
static int partition_label(unsigned long start, unsigned long length,
                           unsigned heads, unsigned tracks, char *label)
{
    unsigned reserved, fats, entries, fat_size, i, index;
    unsigned long root, blocks, total;
    if (read_sector(0, start, heads, tracks) || get16(sector + 11) != 512) return 1;
    reserved = get16(sector + 14); fats = sector[16];
    entries = get16(sector + 17); fat_size = get16(sector + 22);
    total = get16(sector + 19); if (!total) total = get32(sector + 32);
    root = reserved + (unsigned long)fats * fat_size;
    blocks = ((unsigned long)entries * 32 + 511) / 512;
    if (!reserved || !fats || !fat_size || !entries || !total || total > length ||
        root >= total || blocks > total - root) return 1;
    label[0] = 0;
    for (i = 0; i < blocks; ++i) {
        if (read_sector(0, start + root + i, heads, tracks)) return 1;
        for (index = 0; index < 512; index += 32) {
            if (!sector[index]) return 0;
            if (sector[index] == 0xe5 || sector[index + 11] != 8) continue;
            memcpy(label, sector + index, 11); label[11] = 0;
            for (index = 11; index && label[index - 1] == ' '; --index) label[index - 1] = 0;
            return 0;
        }
    }
    return 0;
}
static int extended_has_logical(unsigned long base, unsigned long length,
                                unsigned heads, unsigned tracks, unsigned long limit)
{
    unsigned count = 0, i, slot;
    unsigned long current = base, end, next, size;
    const unsigned char *entry;
    if (!length || base >= limit || length > limit - base) return -1;
    end = base + length;
    while (count < 128) {
        if (current < base || current >= end) return -1;
        for (i = 0; i < count; ++i) if (visited[i] == current) return -1;
        visited[count++] = current;
        if (read_sector(0, current, heads, tracks)) return -1;
        if (sector[510] == 0x55 && sector[511] == 0xaa)
            for (slot = 0; slot < 4; ++slot)
                if (sector[450 + slot * 16] && sector[450 + slot * 16] != 5) return 1;
        for (slot = 0; slot < 4 && sector[450 + slot * 16] != 5; ++slot) {}
        if (slot == 4) return 0;
        entry = sector + 446 + slot * 16;
        next = get32(entry + 8); size = get32(entry + 12);
        if (!next || next >= length || !size || size > length - next) return -1;
        current = base + next;
    }
    return -1;
}
static void delete_extended(unsigned heads, unsigned tracks, unsigned long limit)
{
    unsigned slot, found = 0, i;
    int state;
    char answer[2];
    if (pending_mbr[510] != 0x55 || pending_mbr[511] != 0xaa) return;
    for (slot = 0; slot < 4; ++slot) if (pending_mbr[450 + slot * 16] == 5) {
        found = 1;
        state = extended_has_logical(get32(pending_mbr + 454 + slot * 16),
                                     get32(pending_mbr + 458 + slot * 16), heads, tracks, limit);
        if (logical_imported || logical_count) {
            state = 0;
            for (i = 0; i < logical_count; ++i) if (!logical_deleted[i]) state = 1;
        }
        if (state) {
            puts(state < 0 ? "Cannot inspect this extended partition safely." :
                 "Cannot delete Extended DOS Partition while logical drives exist.");
            puts("Press Esc to continue."); wait_escape(); return;
        }
    }
    if (!found) { puts("No extended DOS partition. Press Esc to continue."); wait_escape(); return; }
    puts("Delete Extended DOS Partition\n"
         "WARNING! Data in the deleted Extended DOS Partition will be lost.\n"
         "Do you wish to continue (Y/N)? [N]");
    if (input_line(answer, 1) || (answer[0] != 'Y' && answer[0] != 'y')) return;
    for (slot = 0; slot < 4; ++slot)
        if (pending_mbr[450 + slot * 16] == 5) memset(pending_mbr + 446 + slot * 16, 0, 16);
    logical_count = 0; logical_dirty = logical_imported = logical_anchor_valid = 0;
    memset(logical_deleted, 0, sizeof logical_deleted);
    puts("Extended DOS partition deleted. Press Esc to continue."); wait_escape();
}
static int nondos_type(unsigned type)
{
    return type && type != 1 && type != 4 && type != 5 && type != 6;
}
static void delete_nondos(void)
{
    unsigned slots[4], count = 0, eligible = 0, slot;
    unsigned char *entry;
    int selected;
    char answer[2];
    if (pending_mbr[510] != 0x55 || pending_mbr[511] != 0xaa) return;
    for (slot = 0; slot < 4; ++slot) {
        entry = pending_mbr + 446 + slot * 16;
        if (!entry[4]) continue;
        slots[count++] = slot;
        if (nondos_type(entry[4])) ++eligible;
    }
    if (!eligible) {
        puts("No Non-DOS partition to delete. Press Esc to continue."); wait_escape(); return;
    }
    puts("Delete Non-DOS Partition");
    for (slot = 0; slot < count; ++slot) {
        entry = pending_mbr + 446 + slots[slot] * 16;
        printf("Partition %u type %02X: start %lu, sectors %lu\n",
               slot + 1, (unsigned)entry[4], get32(entry + 8), get32(entry + 12));
    }
    puts("WARNING! Data in the deleted Non-DOS Partition will be lost.\n"
         "What Non-DOS partition do you want to delete..? [1]");
    selected = choice(1);
    if (selected == -1) return;
    if (selected < 1 || selected > count) {
        puts("Invalid partition number. Press Esc to continue."); wait_escape(); return;
    }
    entry = pending_mbr + 446 + slots[selected - 1] * 16;
    if (!nondos_type(entry[4])) {
        puts("This is a DOS partition. Press Esc to continue."); wait_escape(); return;
    }
    puts("Do you wish to continue (Y/N)? [N]");
    if (input_line(answer, 1) || (answer[0] != 'Y' && answer[0] != 'y')) return;
    memset(entry, 0, 16);
    puts("Non-DOS partition deleted. Press Esc to continue."); wait_escape();
}
static void delete_logical(unsigned heads, unsigned tracks, unsigned long limit)
{
    unsigned cylinders, h, t, disks, i, available, changed = 0, letter;
    unsigned char letters[23];
    int selected;
    char input[3], label[12], entered[12], answer[2];
    if (geometry(0, &cylinders, &h, &t, &disks) || disks != 1 ||
        import_logical(heads, tracks, limit)) {
        puts("This logical-drive layout is not supported yet. Press Esc to continue."); wait_escape(); return;
    }
    letter = 'C';
    for (i = 0; i < 4; ++i)
        if (pending_mbr[450 + i * 16] == 1 || pending_mbr[450 + i * 16] == 4 ||
            pending_mbr[450 + i * 16] == 6) { letter = 'D'; break; }
    for (i = 0; i < logical_count; ++i)
        letters[i] = logical_deleted[i] ? 0 : (unsigned char)letter++;
    for (;;) {
        puts("Delete Logical DOS Drive(s) in the Extended DOS Partition");
        available = 0;
        for (i = 0; i < logical_count; ++i) if (!logical_deleted[i]) {
            ++available;
            printf("%c: %lu sectors\n", letters[i], (unsigned long)logical_size[i] * heads * tracks - tracks);
        }
        if (!available) {
            puts("No logical drives defined. Press Esc to continue."); wait_escape(); return;
        }
        puts("What drive do you want to delete? [ ]");
        if (input_line(input, 2)) break;
        letter = (unsigned char)input[0]; if (letter >= 'a' && letter <= 'z') letter -= 'a' - 'A';
        selected = -1;
        for (i = 0; i < logical_count; ++i)
            if (!logical_deleted[i] && letters[i] == letter) selected = (int)i;
        if (selected < 0) { puts("Invalid logical drive."); continue; }
        memcpy(label, logical_labels[selected], 12);
        puts("Enter Volume Label: [           ]");
        if (input_line(entered, 11)) break;
        if (strcmp(label, entered)) { puts("Volume label does not match."); continue; }
        puts("Are you sure (Y/N)? [N]");
        if (input_line(answer, 1)) break;
        if (answer[0] == 'Y' || answer[0] == 'y') {
            logical_deleted[selected] = 1; logical_dirty = 1; changed = 1;
            puts("Logical drive marked for deletion.");
        }
    }
    if (changed) {
        puts("Drive letters have been changed or deleted. Press Esc to continue."); wait_escape();
    }
}
static void delete_primary(unsigned heads, unsigned tracks, unsigned long limit)
{
    int selected;
    unsigned char *entry;
    unsigned long start, length;
    char label[12], entered[12], answer[2];
    puts("Delete DOS Partition or Logical DOS Drive\n"
         "1. Delete Primary DOS Partition\n"
         "2. Delete Extended DOS Partition\n"
         "3. Delete Logical DOS Drive\n"
         "4. Delete Non-DOS Partition\nEnter choice: [ ]");
    selected = choice(0);
    if (selected == -1) return;
    if (selected == 2) { delete_extended(heads, tracks, limit); return; }
    if (selected == 4) { delete_nondos(); return; }
    if (selected == 3) { delete_logical(heads, tracks, limit); return; }
    if (selected != 1) {
        puts("This operation is unfinished. Press Esc to continue."); wait_escape(); return;
    }
    if (pending_mbr[510] != 0x55 || pending_mbr[511] != 0xaa) return;
    puts("Delete Primary DOS Partition\n"
         "WARNING! Data in the deleted Primary DOS Partition will be lost.\n"
         "What primary partition do you want to delete..? [1]");
    selected = choice(1);
    if (selected == -1) return;
    entry = pending_mbr + 446 + (selected - 1) * 16;
    start = get32(entry + 8); length = get32(entry + 12);
    if ((entry[4] != 1 && entry[4] != 4 && entry[4] != 6) || !start ||
        start >= limit || !length || length > limit - start ||
        partition_label(start, length, heads, tracks, label)) {
        puts("Cannot read a valid primary DOS partition. Press Esc to continue.");
        wait_escape(); return;
    }
    puts("Enter Volume Label: [           ]");
    if (input_line(entered, 11)) return;
    if (strcmp(entered, label)) {
        puts("Volume label does not match. Press Esc to continue."); wait_escape(); return;
    }
    puts("Are you sure (Y/N)? [N]");
    if (input_line(answer, 1) || (answer[0] != 'Y' && answer[0] != 'y')) return;
    memset(entry, 0, 16);
    puts("Primary DOS partition deleted. Press Esc to continue."); wait_escape();
}
static int interactive(void)
{
    unsigned cylinders, heads, tracks, count, slot, eligible;
    unsigned long limit, start, length;
    unsigned char *entry;
    int selected, action;
    if (geometry(0, &cylinders, &heads, &tracks, &count)) {
        puts("No fixed disks present."); return 0;
    }
    if (read_sector(0, 0, heads, tracks)) {
        fputs("FDISK: cannot read disk 1.\n", stderr); return 4;
    }
    memcpy(saved_mbr, sector, 512); memcpy(pending_mbr, sector, 512);
    limit = physical_sectors(0, (unsigned long)cylinders * heads * tracks);
    for (;;) {
        puts("\nFDISK Options\nCurrent fixed disk drive: 1\n"
             "1. Create DOS partition or Logical DOS Drive\n"
             "2. Set active partition\n"
             "3. Delete partition or Logical DOS Drive\n"
             "4. Display partition information\nEnter choice: [1]\n"
             "Press Esc to exit FDISK");
        action = choice(1);
        if (action == -1) break;
        if (action == 3) { delete_primary(heads, tracks, limit); continue; }
        if (action == 1) {
            if (create_primary(cylinders, heads, tracks, count, limit)) break;
            continue;
        }
        puts(action == 2 ? "Set Active Partition" : "Display Partition Information");
        eligible = 0;
        for (slot = 0; slot < 4; ++slot) {
            entry = pending_mbr + 446 + slot * 16;
            if (!entry[4]) continue;
            printf("Partition %u %c type %02X: start %lu, sectors %lu\n",
                   slot + 1, entry[0] == 0x80 ? 'A' : ' ', (unsigned)entry[4],
                   get32(entry + 8), get32(entry + 12));
            if (entry[4] != 5 && entry[4] != 0xff) ++eligible;
        }
        if (action == 4 || !eligible || pending_mbr[510] != 0x55 || pending_mbr[511] != 0xaa) {
            puts("Press Esc to continue."); wait_escape(); continue;
        }
        if (eligible == 1) {
            for (slot = 0; slot < 4; ++slot) {
                entry = pending_mbr + 446 + slot * 16;
                if (entry[4] && entry[4] != 5 && entry[4] != 0xff && entry[0] == 0x80) break;
            }
            if (slot < 4) {
                puts("The only startable partition on Drive 1 is already set active.\n"
                     "Press Esc to continue."); wait_escape(); continue;
            }
        }
        puts("Enter the number of the partition you want to make active: [ ]");
        selected = choice(0);
        if (selected == -1) continue;
        if (!selected) continue;
        entry = pending_mbr + 446 + (selected - 1) * 16;
        start = get32(entry + 8); length = get32(entry + 12);
        if (!entry[4] || entry[4] == 5 || entry[4] == 0xff ||
            !start || start >= limit || !length || length > limit - start) {
            puts("This partition cannot be made active. Press Esc to continue.");
            wait_escape(); continue;
        }
        for (slot = 0; slot < 4; ++slot)
            if (pending_mbr[446 + slot * 16] == 0x80) pending_mbr[446 + slot * 16] = 0;
        entry[0] = 0x80;
        printf("Partition %d made active\nPress Esc to continue.\n", selected);
        wait_escape();
    }
    if (!memcmp(saved_mbr, pending_mbr, 512) && !logical_dirty) return 0;
    if (read_sector(0, 0, heads, tracks) || memcmp(sector, saved_mbr, 512)) {
        fputs("FDISK: disk changed; pending changes were not written.\n", stderr); return 4;
    }
    if (logical_snapshot_changed(heads, tracks)) {
        fputs("FDISK: logical partition sectors changed; pending changes were not written.\n", stderr); return 4;
    }
    if (memcmp(saved_mbr, pending_mbr, 512) &&
        (write_mbr() || read_sector(0, 0, heads, tracks) || memcmp(sector, pending_mbr, 512))) {
        fputs("FDISK: partition table write or verification failed.\n", stderr); return 4;
    }
    if (commit_logical(heads, tracks)) {
        fputs("FDISK: logical partition write or verification failed.\n", stderr); return 4;
    }
    puts("Partition table updated. Restart before using the changed disk.");
    return 0;
}
/* EBR data starts relative to its EBR; links are relative to the container. */
static int logical_partitions(unsigned drive, unsigned long base, unsigned long length,
                              unsigned long total, unsigned heads, unsigned tracks)
{
    unsigned count = 0, i, logical_number = 0;
    unsigned long current = base, end, start, size, next;
    const unsigned char *entry;
    if (!length || base >= total || length > total - base) goto invalid;
    end = base + length;
    while (count < 128) {
        if (current < base || current >= end) goto invalid;
        for (i = 0; i < count; ++i) if (visited[i] == current) goto invalid;
        visited[count] = current;
        if (read_sector(drive, current, heads, tracks)) goto invalid;
        entry = sector + 446;
        start = get32(entry + 8); size = get32(entry + 12);
        /* The supplied reader imports data only from signed EBRs, but follows
         * a next link even when that EBR has no valid signature. */
        if (sector[510] == 0x55 && sector[511] == 0xaa && entry[4] && entry[4] != 5) {
            if (!start || start > end - current || !size || size > end - current - start)
                goto invalid;
            printf("  Logical %u type %02X: start %lu, sectors %lu\n",
                   ++logical_number, (unsigned)entry[4], current + start, size);
        }
        ++count;
        for (i = 0; i < 4 && sector[450 + i * 16] != 5; ++i) {}
        if (i == 4) return 0;
        entry = sector + 446 + i * 16;
        next = get32(entry + 8); size = get32(entry + 12);
        if (!next || next >= length || !size || size > length - next) goto invalid;
        current = base + next;
    }
invalid:
    fputs("FDISK: invalid or cyclic extended partition chain.\n", stderr);
    return 1;
}
int main(int argc, char **argv)
{
    unsigned cylinders, heads, tracks, count, drive, slot, ignored;
    unsigned long total, limit, used, total_mb, used_mb, free_mb, usage;
    const unsigned char *entry;
    int signature, failed = 0;
    if (argc == 1) return interactive();
    if (argc == 2 && !stricmp(argv[1], "/?")) {
        puts("FDISK [/STATUS]\nDisplays fixed disk and partition information.\n"
             "Disk 1: primary/extended/new logical creation, active flags, primary/empty extended/non-DOS deletion.\n"
             "Existing logical edits, logical deletion and full compatibility remain unfinished.");
        return 0;
    }
    if (argc != 2 || stricmp(argv[1], "/STATUS")) {
        fputs("FDISK: use /STATUS to display disk information.\n", stderr);
        return 4;
    }
    if (geometry(0, &cylinders, &heads, &tracks, &count)) {
        puts("No fixed disks present."); return 0;
    }
    if (!count) count = 1;
    if (count > 8) count = 8;
    puts("Fixed Disk Drive Status\nDisk   Mbytes   Free   Usage");
    for (drive = 0; drive < count; ++drive) {
        if (geometry(drive, &cylinders, &heads, &tracks, &ignored) || read_sector(drive, 0, heads, tracks)) {
            printf("FDISK: cannot read disk %u.\n", drive + 1); failed = 1; continue;
        }
        total = (unsigned long)cylinders * heads * tracks; used = 0;
        limit = physical_sectors(drive, total);
        memcpy(primary_entries, sector + 446, 64);
        signature = sector[510] == 0x55 && sector[511] == 0xaa;
        if (signature) {
            for (slot = 0; slot < 4; ++slot) {
                unsigned long start, length;
                entry = primary_entries + 16 * slot;
                start = get32(entry + 8); length = get32(entry + 12);
                if (entry[4] && start < limit && length <= limit - start) {
                    if (length > total - used) used = total;
                    else used += length;
                }
            }
        }
        total_mb = (total + 1024) / 2048; used_mb = (used + 1024) / 2048;
        free_mb = total_mb - used_mb;
        usage = total_mb ? used_mb * 100 / total_mb : used * 100 / total;
        printf("%4u %8lu %6lu %6lu%%\n", drive + 1, total_mb, free_mb, usage);
        if (!signature) { puts("  No valid MBR partition table."); continue; }
        for (slot = 0; slot < 4; ++slot) {
            entry = primary_entries + 16 * slot;
            if (!entry[4]) continue;
            printf("  Partition %u %c type %02X: start %lu, sectors %lu\n",
                   slot + 1, entry[0] == 0x80 ? '*' : ' ', (unsigned)entry[4],
                   get32(entry + 8), get32(entry + 12));
            if (entry[4] == 5 && logical_partitions(drive, get32(entry + 8),
                    get32(entry + 12), limit, heads, tracks)) failed = 1;
        }
    }
    puts("(1 MByte = 1048576 bytes)");
    return failed ? 4 : 0;
}
