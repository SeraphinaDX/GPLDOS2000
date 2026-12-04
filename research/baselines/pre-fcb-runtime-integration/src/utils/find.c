/* SPDX-License-Identifier: GPL-3.0-only
 * Original FIND utility. Files and redirected input, Open Watcom C89.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <dos.h>
#include <i86.h>
#include <io.h>
#include <fcntl.h>

static char command[128], term[128];
static char *filenames[64];
static int invert, count_only, numbered, ignore_case, recursive, help;

static int usage(void)
{
    fputs("Searches for a text string in a file or files.\n\n"
          "FIND [/V] [/C] [/N] [/I] [/S] \"string\" [[drive:][path]filename[ ...]]\n\n"
          "  /V        Displays all lines NOT containing the specified string.\n"
          "  /C        Displays only the count of lines containing the string.\n"
          "  /N        Displays line numbers with the displayed lines.\n"
          "  /I        Ignores the case of characters when searching for the string.\n"
          "  /S        Search subdirectories also.\n"
          "  \"string\"  Specifies the text string to find.\n"
          "  [drive:][path]filename\n"
          "            Specifies a file or files to search.\n\n"
          "If a pathname is not specified, FIND searches the text typed at the prompt\n"
          "or piped from another command.\n", stdout);
    return 1;
}

static char *spaces(char *p)
{
    while (*p == ' ' || *p == '\t') ++p;
    return p;
}

static char *option(char *p)
{
    int value = toupper((unsigned char)*p);
    if (!*p || (p[1] && p[1] != ' ' && p[1] != '\t' && p[1] != '/')) return NULL;
    if (value == 'V') invert = 1;
    else if (value == 'C') count_only = 1;
    else if (value == 'N') numbered = 1;
    else if (value == 'I') ignore_case = 1;
    else if (value == 'S') recursive = 1;
    else if (value == '?') help = 1;
    else return NULL;
    return p + 1;
}

static int matches(const char *line, unsigned length)
{
    unsigned i, j;
    if (!term[0]) return 0;
    for (i = 0; i < length; ++i) {
        for (j = 0; term[j]; ++j) {
            unsigned char a;
            unsigned char b = (unsigned char)term[j];
            if (i + j >= length) break;
            a = (unsigned char)line[i + j];
            if (ignore_case) { a = (unsigned char)toupper(a); b = (unsigned char)toupper(b); }
            if (a != b) break;
        }
        if (!term[j]) return 1;
    }
    return 0;
}

static int raw_output(const char *data, unsigned length)
{
    unsigned written;
    if (fflush(stdout)) return 2;
    while (length) {
        if (_dos_write(1, data, length, &written) || !written) return 2;
        data += written;
        length -= written;
    }
    return 0;
}

static int scan(const char *name, int *selected)
{
    FILE *file;
    char *line, *grown;
    unsigned used = 0, capacity = 256;
    unsigned long number = 0, count = 0;
    int c, found, eof = 0;
    file = name ? fopen(name, "rb") : stdin;
    if (!file) { fflush(stdout); fprintf(stderr, "File not found - %s\n", name); return 2; }
    if (!name && setmode(fileno(stdin), O_BINARY) == -1) return 2;
    line = malloc(capacity);
    if (!line) { fclose(file); return 2; }
    if (name) {
        printf("\n---------- %s", name);
        if (!count_only) putchar('\n');
    }
    while (!eof) {
        used = 0;
        while ((c = fgetc(file)) != EOF && c != '\n' && c != 26) {
            if (used + 1 == capacity) {
                if (capacity >= 32768U) { free(line); fclose(file); return 2; }
                capacity *= 2;
                grown = realloc(line, capacity);
                if (!grown) { free(line); fclose(file); return 2; }
                line = grown;
            }
            line[used++] = (char)c;
        }
        if (c == EOF || c == 26) eof = 1;
        if (!used && eof) break;
        line[used] = 0;
        ++number;
        found = matches(line, used);
        if (found) *selected = 1;
        if (found != invert) {
            ++count;
            if (!count_only) {
                if (numbered) printf("[%lu]", number);
                if (raw_output(line, used) || raw_output(c == '\n' ? "\n" : "\r\n", c == '\n' ? 1 : 2)) {
                    free(line);
                    if (name) fclose(file);
                    return 2;
                }
            }
        }
    }
    if (count_only) printf(name ? ": %lu\n" : "%lu\n", count);
    c = ferror(file);
    free(line);
    if (name && fclose(file)) c = 1;
    return c ? 2 : 0;
}

static int walk(const char *pattern, int result, unsigned depth, int *any_file)
{
    struct find_t found;
    char path[128], child[128];
    unsigned prefix = 0, i;
    int selected;
    for (i = 0; pattern[i]; ++i)
        if (pattern[i] == '\\' || pattern[i] == ':') prefix = i + 1;
    if (!_dos_findfirst(pattern, _A_HIDDEN | _A_SYSTEM, &found)) do {
        *any_file = 1;
        if (prefix + strlen(found.name) >= sizeof path) return 2;
        memcpy(path, pattern, prefix);
        strcpy(path + prefix, found.name);
        selected = 0;
        if (scan(path, &selected)) result = 2;
        else if (selected) result = 0;
    } while (!_dos_findnext(&found));
    if (recursive) {
        if (prefix + 4 >= sizeof path || depth >= 16) return 2;
        memcpy(path, pattern, prefix);
        strcpy(path + prefix, "*.*");
        if (!_dos_findfirst(path, _A_SUBDIR, &found)) do {
            if (!(found.attrib & _A_SUBDIR) || !strcmp(found.name, ".") || !strcmp(found.name, "..")) continue;
            if (prefix + strlen(found.name) + 1 + strlen(pattern + prefix) >= sizeof child) return 2;
            memcpy(child, pattern, prefix);
            strcpy(child + prefix, found.name);
            strcat(child, "\\");
            strcat(child, pattern + prefix);
            result = walk(child, result, depth + 1, any_file);
        } while (!_dos_findnext(&found));
    }
    return result;
}

static int search(const char *pattern, int result)
{
    int any_file = 0;
    result = walk(pattern, result, 0, &any_file);
    if (!any_file) {
        fflush(stdout);
        fprintf(stderr, "File not found - %s\n", pattern);
        return 2;
    }
    return result;
}

int main(void)
{
    unsigned i, length;
    char far *tail = MK_FP(_psp, 0x80);
    char *p, *start, delimiter;
    int selected = 0, result = 1, files = 0, have_term = 0, index;
    length = (unsigned char)tail[0];
    if (length > 127) return 2;
    for (i = 0; i < length; ++i) command[i] = tail[i + 1];
    command[length] = 0;
    p = spaces(command);
    if (!*p) {
        fputs("FIND: Required parameter missing\n", stderr);
        return 2;
    }
    while (*p) {
        if (*p == '/') {
            p = option(p + 1);
            if (!p) goto bad_switch;
            if (help) return usage();
            p = spaces(p);
            continue;
        }
        if (!have_term) {
            if (*p++ != '"') goto bad_format;
            i = 0;
            while (*p && *p != '"') term[i++] = *p++;
            if (*p != '"') goto bad_format;
            term[i] = 0;
            have_term = 1;
            p = spaces(p + 1);
            continue;
        }
        if (*p == '"') goto bad_format;
        start = p;
        while (*p && *p != ' ' && *p != '\t' && *p != '/') ++p;
        delimiter = *p;
        if (*p) *p++ = 0;
        for (i = 0; start[i]; ++i) start[i] = (char)toupper((unsigned char)start[i]);
        filenames[files++] = start;
        if (delimiter == '/') {
            p = option(p);
            if (!p) goto bad_switch;
            if (help) return usage();
        }
        p = spaces(p);
    }
    if (!have_term) goto bad_format;
    if (!files) return scan(NULL, &selected) ? 2 : selected ? 0 : 1;
    for (index = 0; index < files; ++index) {
        result = search(filenames[index], result);
    }
    return result;
bad_switch:
    fputs("FIND: Invalid switch\n", stderr);
    return 2;
bad_format:
    fputs("FIND: Parameter format not correct\n", stderr);
    return 2;
}
