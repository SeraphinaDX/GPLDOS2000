/* SPDX-License-Identifier: GPL-3.0-only
 * Original DOS MZ test-executable builder, portable C89.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static unsigned char header[1024];
static void word(unsigned offset, unsigned value)
{
    header[offset] = (unsigned char)value;
    header[offset + 1] = (unsigned char)(value >> 8);
}
static void die(const char *message)
{
    fprintf(stderr, "mkexe: %s\n", message);
    exit(1);
}
int main(int argc, char **argv)
{
    FILE *input, *output;
    long length;
    unsigned long total, paragraphs;
    int c, alias;
    if (argc != 4) die("usage: mkexe mz|alias MODULE OUTPUT.EXE");
    alias = !strcmp(argv[1], "alias");
    if (!alias && strcmp(argv[1], "mz")) die("unknown layout");
    input = fopen(argv[2], "rb");
    if (!input || fseek(input, 0, SEEK_END)) die("cannot open/size module");
    length = ftell(input);
    if (length <= 0 || length > 200000L) die("invalid module size");
    rewind(input);
    total = (unsigned long)length + sizeof header;
    paragraphs = ((unsigned long)length + 15) / 16;
    word(0, 0x5a4d);
    word(2, (unsigned)(total % 512));
    word(4, (unsigned)((total + 511) / 512));
    word(8, sizeof header / 16);
    if (alias) {
        if (paragraphs + 16 > 4096) die("alias module is too large");
        word(10, (unsigned)(4096 - paragraphs - 16));
        word(12, 0xffff);
        word(14, 0xfff0);
        word(16, 0xfffe);
        word(20, 0x100);
        word(22, 0xfff0);
    } else {
        if (length != 0x11023L) die("segmented probe has unexpected layout");
        word(6, 3);
        word(10, 0x140);
        word(12, 0x140);
        word(14, 0x1200);
        word(16, 0x400);
        word(20, 0x20);
        /* The first relocation record straddles two disk sectors. */
        word(24, 510);
        word(510, 8); word(512, 0);
        word(514, 10); word(516, 0);
        word(518, 2); word(520, 0x1000);
    }
    output = fopen(argv[3], "wb");
    if (!output || fwrite(header, 1, sizeof header, output) != sizeof header)
        die("cannot write header");
    while ((c = fgetc(input)) != EOF)
        if (fputc(c, output) == EOF) die("cannot write module");
    if (ferror(input)) die("cannot read module");
    if (fclose(input) || fclose(output)) die("cannot close files");
    return 0;
}
