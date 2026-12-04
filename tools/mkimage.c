/* SPDX-License-Identifier: GPL-3.0-only
 * Original, C89-compatible FAT12 image builder; no IBM bytes are used.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define IMAGE_SIZE 1474560UL
#define FAT_OFFSET 512UL
#define ROOT_OFFSET (19UL * 512)
#define DATA_OFFSET (33UL * 512)
static unsigned char image[IMAGE_SIZE];
static char manifest[8192];
static char *manifest_args[452];

static void word(unsigned long offset, unsigned value)
{
    image[offset] = (unsigned char)value;
    image[offset + 1] = (unsigned char)(value >> 8);
}

static void fat(unsigned cluster, unsigned value)
{
    unsigned long offset = FAT_OFFSET + cluster + cluster / 2;
    if (cluster & 1) {
        image[offset] = (unsigned char)((image[offset] & 15) | (value << 4));
        image[offset + 1] = (unsigned char)(value >> 4);
    } else {
        image[offset] = (unsigned char)value;
        image[offset + 1] = (unsigned char)((image[offset + 1] & 240) |
                                           ((value >> 8) & 15));
    }
}

static void fail(const char *message)
{
    fprintf(stderr, "mkimage: %s\n", message);
    exit(1);
}

static unsigned next_cluster = 2;

static void add_file(unsigned entry, const char *name, const char *path,
                     unsigned long limit)
{
    FILE *input;
    unsigned char dosname[11];
    unsigned long offset;
    unsigned pos, dot, c, cluster, next;
    unsigned long size, count, i;
    long length;
    size_t part;
    memset(dosname, ' ', sizeof dosname);
    pos = dot = 0;
    for (i = 0; name[i]; ++i) {
        c = (unsigned char)name[i];
        if (c == '.') {
            if (dot || pos == 0) fail("invalid 8.3 image filename");
            dot = 1;
            pos = 8;
            continue;
        }
        if (c >= 'a' && c <= 'z') c -= 'a' - 'A';
        if (!((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_') ||
            pos >= (dot ? 11U : 8U)) fail("invalid 8.3 image filename");
        dosname[pos++] = (unsigned char)c;
    }
    if (!pos || (dot && pos == 8)) fail("empty image filename or extension");
    for (i = 0; i < entry; ++i)
        if (!memcmp(image + ROOT_OFFSET + i * 32, dosname, 11))
            fail("duplicate image filename");
    input = fopen(path, "rb");
    if (!input) fail("cannot open input file");
    if (fseek(input, 0, SEEK_END)) fail("cannot size input file");
    length = ftell(input);
    if (length < 0 || (unsigned long)length > limit || (!entry && !length))
        fail("input file has unsupported size");
    size = (unsigned long)length;
    rewind(input);
    count = (size + 511) / 512;
    if (count && next_cluster + (count - 1) * 3 > 2848) fail("image is full");
    offset = ROOT_OFFSET + entry * 32UL;
    memcpy(image + offset, dosname, 11);
    image[offset + 11] = 0x20;
    word(offset + 26, count ? next_cluster : 0);
    word(offset + 28, (unsigned)size);
    word(offset + 30, (unsigned)(size >> 16));
    for (i = 0; i < count; ++i) {
        cluster = next_cluster;
        next_cluster += 3;
        next = i + 1 == count ? 0xfff : next_cluster;
        fat(cluster, next);
        part = (size_t)(size - i * 512 < 512 ? size - i * 512 : 512);
        if (fread(image + DATA_OFFSET + (cluster - 2UL) * 512, 1, part, input) != part)
            fail("cannot read input file");
    }
    if (fclose(input)) fail("cannot close input file");
}

int main(int argc, char **argv)
{
    FILE *input, *output;
    size_t count;
    int arg;
    char *token;
    if (argc == 2 && argv[1][0] == '@') {
        input = fopen(argv[1] + 1, "rb");
        if (!input) fail("cannot open manifest");
        count = fread(manifest, 1, sizeof manifest - 1, input);
        if (ferror(input) || fgetc(input) != EOF) fail("manifest too large or unreadable");
        fclose(input);
        manifest[count] = 0;
        manifest_args[0] = argv[0];
        argc = 1;
        token = strtok(manifest, " \t\r\n");
        while (token) {
            if (argc >= 451) fail("too many manifest arguments");
            manifest_args[argc++] = token;
            token = strtok(NULL, " \t\r\n");
        }
        argv = manifest_args;
    }
    if (argc < 4 || (argc - 4) % 2 || (argc - 4) / 2 > 223)
        fail("usage: mkimage BOOT.BIN KERNEL.BIN OUTPUT.IMG [NAME FILE]...");
    input = fopen(argv[1], "rb");
    if (!input) fail("cannot open boot sector");
    count = fread(image, 1, 513, input);
    if (ferror(input)) fail("cannot read boot sector");
    fclose(input);
    if (count != 512 || image[510] != 0x55 || image[511] != 0xaa)
        fail("boot sector must be exactly 512 bytes with 55AA signature");
    image[FAT_OFFSET] = 0xf0;
    image[FAT_OFFSET + 1] = 0xff;
    image[FAT_OFFSET + 2] = 0xff;
    add_file(0, "KERNEL.SYS", argv[2], 57344UL);
    for (arg = 4; arg < argc; arg += 2)
        add_file((unsigned)(1 + (arg - 4) / 2), argv[arg], argv[arg + 1], IMAGE_SIZE);
    memcpy(image + FAT_OFFSET + 9UL * 512, image + FAT_OFFSET, 9UL * 512);
    output = fopen(argv[3], "wb");
    if (!output) fail("cannot create output image");
    if (fwrite(image, 1, IMAGE_SIZE, output) != IMAGE_SIZE)
        fail("cannot write output image");
    if (fclose(output)) fail("cannot close output image");
    printf("Created %s: %lu bytes; %d files\n", argv[3], IMAGE_SIZE,
           1 + (argc - 4) / 2);
    return 0;
}
