/* SPDX-License-Identifier: GPL-3.0-only
 * Original FC binary/text comparison subsets, C89 / Open Watcom.
 */
#include <stdio.h>
#include <string.h>
#include <ctype.h>
#include <errno.h>
#include <dos.h>
#include <limits.h>
static int literal_tabs, ignore_case, line_numbers, compress_space, abbreviated;
static unsigned line_buffer = 100, sync_lines = 2;
#include "fctext.h"

static int compare(char *first, char *second, int binary)
{
    FILE *left, *right;
    char *names[2];
    int i, a, b, different = 0;
    unsigned long offset = 0;
    names[0] = first;
    names[1] = second;
    left = fopen(names[0], "rb");
    if (!left) { printf("File(s) not found : %s\n", names[0]); return 0; }
    printf("Comparing files %s and %s\n", names[0], names[1]);
    right = fopen(names[1], "rb");
    if (!right) {
        int error = errno;
        fclose(left);
        printf("FC: cannot open %s - %s\n\n", names[1], strerror(error));
        return 0;
    }
    if (!binary) {
        int result = text_compare(left, right, names[0], names[1]);
        putchar('\n');
        fclose(left);
        fclose(right);
        return result;
    }
    for (;;) {
        a = fgetc(left);
        b = fgetc(right);
        if (a == EOF || b == EOF) break;
        if (a != b) {
            printf("%08lX: %02X %02X\n", offset, (unsigned)a, (unsigned)b);
            different = 1;
        }
        ++offset;
    }
    if (ferror(left) || ferror(right)) { fclose(left); fclose(right); return 2; }
    if (a != b) {
        printf("FC: %s longer than %s\n", a == EOF ? names[1] : names[0], a == EOF ? names[0] : names[1]);
        different = 1;
    }
    if (!different) printf("FC: no differences encountered\n");
    putchar('\n');
    i = fclose(left);
    if (fclose(right)) i = 1;
    if (i) return 2;
    return 0;
}

static unsigned prefix(const char *path)
{
    unsigned i, result = 0;
    for (i = 0; path[i]; ++i)
        if (path[i] == '\\' || path[i] == ':') result = i + 1;
    return result;
}

/* DOS 8.3 templates copy '?' positions and the remaining source at '*'. */
static int target(char *output, const char *pattern, const char *source)
{
    char input[11], result[11];
    unsigned i, pos = 0, start = prefix(pattern), component, limit;
    if (!strchr(pattern, '*') && !strchr(pattern, '?')) { strcpy(output, pattern); return 0; }
    memset(input, ' ', sizeof input);
    for (i = 0; source[i] && pos < 11; ++i) {
        if (source[i] == '.') pos = 8;
        else input[pos++] = source[i];
    }
    memset(result, ' ', sizeof result);
    pattern += start;
    for (component = 0; component < 2; ++component) {
        pos = component ? 8 : 0;
        limit = component ? 11 : 8;
        while (*pattern && *pattern != '.') {
            char value = *pattern++;
            if (value == '*') {
                while (pos < limit) { result[pos] = input[pos]; ++pos; }
                while (*pattern && *pattern != '.') ++pattern;
            } else if (pos < limit) {
                if (value == '?' && input[pos] == ' ') return 1;
                result[pos] = value == '?' ? input[pos] : value;
                ++pos;
            }
        }
        if (*pattern == '.') ++pattern;
    }
    /* The caller already copied the directory/drive prefix. */
    pos = start;
    for (i = 0; i < 8 && result[i] != ' '; ++i) output[pos++] = result[i];
    if (result[8] != ' ') output[pos++] = '.';
    for (i = 8; i < 11 && result[i] != ' '; ++i) output[pos++] = result[i];
    output[pos] = 0;
    return 0;
}

int main(int argc, char **argv)
{
    char *names[2], first[128], second[128];
    const char *extension;
    char *end;
    unsigned long value;
    struct find_t found;
    unsigned i, j, left_prefix, right_prefix;
    int count = 0, binary = 0, force_text = 0, result = 0;
    for (i = 1; i < (unsigned)argc; ++i) {
        if (argv[i][0] == '/') {
            if (!stricmp(argv[i], "/B")) binary = 1;
            else if (!stricmp(argv[i], "/L")) force_text = 1;
            else if (!stricmp(argv[i], "/T")) literal_tabs = 1;
            else if (!stricmp(argv[i], "/C")) ignore_case = 1;
            else if (!stricmp(argv[i], "/N")) line_numbers = 1;
            else if (!stricmp(argv[i], "/W")) compress_space = 1;
            else if (!stricmp(argv[i], "/A")) abbreviated = 1;
            else if (!strnicmp(argv[i], "/LB", 3)) {
                if (!isdigit((unsigned char)argv[i][3])) return 2;
                value = strtoul(argv[i] + 3, &end, 10);
                if (*end || !value || value > UINT_MAX / sizeof(char *) || value > UINT_MAX / sizeof(unsigned long)) return 2;
                line_buffer = (unsigned)value;
            } else if (isdigit((unsigned char)argv[i][1])) {
                value = strtoul(argv[i] + 1, &end, 10);
                if (*end || !value || value > UINT_MAX) return 2;
                sync_lines = (unsigned)value;
            }
            else return 2;
        } else {
            if (count == 2) return 2;
            names[count++] = argv[i];
            for (j = 0; argv[i][j]; ++j) argv[i][j] = (char)toupper((unsigned char)argv[i][j]);
        }
    }
    if (count != 2) return 2;
    extension = strrchr(names[0], '.');
    if (extension && (!strcmp(extension, ".BIN") || !strcmp(extension, ".EXE") ||
        !strcmp(extension, ".COM") || !strcmp(extension, ".SYS") ||
        !strcmp(extension, ".OBJ") || !strcmp(extension, ".LIB"))) binary = 1;
    if (force_text) binary = 0;
    left_prefix = prefix(names[0]);
    right_prefix = prefix(names[1]);
    if (_dos_findfirst(names[0], 0, &found)) {
        printf("File(s) not found : %s\n", names[0]);
        return 0;
    }
    do {
        if (left_prefix + strlen(found.name) >= sizeof first || strlen(names[1]) >= sizeof second || right_prefix + 13 > sizeof second) return 2;
        memcpy(first, names[0], left_prefix);
        strcpy(first + left_prefix, found.name);
        memcpy(second, names[1], right_prefix);
        if (target(second, names[1], found.name)) {
            printf("%s     %s\nCould not expand second filename so as to match first\n\n\n", first, names[1]);
            continue;
        }
        if (compare(first, second, binary)) result = 2;
    } while (!_dos_findnext(&found));
    return result;
}
