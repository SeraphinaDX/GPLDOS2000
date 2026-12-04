/* SPDX-License-Identifier: GPL-3.0-only
 * Bounded streaming text comparison for FC's initial line-mode subset.
 */
#include <stdlib.h>

#define FC_WINDOW line_buffer
struct text_window {
    FILE *file;
    char **line;
    unsigned long *number;
    unsigned count;
    unsigned long base;
    unsigned long physical;
    int eof;
};

static int white(int c)
{
    /* Normal tabs expand during input; /T-retained tabs remain significant. */
    return c == ' ';
}

static int fill(struct text_window *window)
{
    int c;
    unsigned used, capacity, repeat;
    char *line, *grown, *p;
    while (!window->eof && window->count < FC_WINDOW) {
        capacity = 256;
        used = 0;
        line = malloc(capacity);
        if (!line) return 2;
        while ((c = fgetc(window->file)) != EOF && c != '\n' && c != 26) {
            repeat = c == '\t' && !literal_tabs ? 8 - used % 8 : 1;
            do {
                if (used + 1 == capacity) {
                    if (capacity >= 32768U) { free(line); return 2; }
                    capacity *= 2;
                    grown = realloc(line, capacity);
                    if (!grown) { free(line); return 2; }
                    line = grown;
                }
                line[used++] = c == '\t' && !literal_tabs ? ' ' : (char)c;
            } while (--repeat);
        }
        if (c == EOF || c == 26) window->eof = 1;
        if (!used && window->eof) { free(line); break; }
        if (used && line[used - 1] == '\r') --used;
        line[used] = 0;
        ++window->physical;
        if (compress_space) {
            p = line;
            while (white((unsigned char)*p)) ++p;
            if (!*p) { free(line); continue; }
        }
        window->number[window->count] = window->physical;
        window->line[window->count++] = line;
    }
    if (!window->eof && window->count == FC_WINDOW) {
        c = fgetc(window->file);
        if (c == EOF || c == 26) window->eof = 1;
        else ungetc(c, window->file);
    }
    return ferror(window->file) ? 2 : 0;
}

static char *take(struct text_window *window)
{
    char *line = window->line[0];
    window->base = window->number[0];
    --window->count;
    memmove(window->line, window->line + 1, window->count * sizeof window->line[0]);
    memmove(window->number, window->number + 1, window->count * sizeof window->number[0]);
    return line;
}

static int same_line(const char *left, const char *right)
{
    int a, b;
    if (!compress_space) return ignore_case ? !stricmp(left, right) : !strcmp(left, right);
    while (white((unsigned char)*left)) ++left;
    while (white((unsigned char)*right)) ++right;
    for (;;) {
        if (white((unsigned char)*left)) {
            while (white((unsigned char)*left)) ++left;
            a = *left ? ' ' : 0;
        } else { a = (unsigned char)*left; if (a) ++left; }
        if (white((unsigned char)*right)) {
            while (white((unsigned char)*right)) ++right;
            b = *right ? ' ' : 0;
        } else { b = (unsigned char)*right; if (b) ++right; }
        if (ignore_case) { a = toupper(a); b = toupper(b); }
        if (a != b) return 0;
        if (!a) return 1;
    }
}

static void print_line(const char *line, unsigned long number)
{
    unsigned column = 0, spaces;
    if (line_numbers) printf("%5lu:  ", number);
    while (*line) {
        if (*line == '\t') {
            spaces = 8 - column % 8;
            column += spaces;
            while (spaces--) putchar(' ');
        } else { putchar((unsigned char)*line); ++column; }
        ++line;
    }
    putchar('\n');
}

static void release(struct text_window *window)
{
    while (window->count) free(take(window));
}

static void destroy(struct text_window *window)
{
    if (!window) return;
    release(window);
    free(window->line);
    free(window->number);
    free(window);
}

static void print_block(struct text_window *window, unsigned end, const char *previous)
{
    unsigned i, count = end + (previous != NULL);
    if (abbreviated && count > 3) {
        if (previous) print_line(previous, window->base);
        else print_line(window->line[0], window->number[0]);
        printf("...\n");
        print_line(window->line[end - 1], window->number[end - 1]);
    } else {
        if (previous) print_line(previous, window->base);
        for (i = 0; i < end; ++i) print_line(window->line[i], window->number[i]);
    }
}

static int text_compare(FILE *left, FILE *right, const char *first, const char *second)
{
    struct text_window *a, *b;
    char *previous_a = NULL, *previous_b = NULL;
    unsigned i, j, k, distance, end_a, end_b;
    int different = 0, result = 0, synchronized, exhausted;
    a = calloc(1, sizeof *a);
    b = calloc(1, sizeof *b);
    if (!a || !b) { free(a); free(b); return 2; }
    a->line = calloc(FC_WINDOW, sizeof a->line[0]);
    a->number = calloc(FC_WINDOW, sizeof a->number[0]);
    b->line = calloc(FC_WINDOW, sizeof b->line[0]);
    b->number = calloc(FC_WINDOW, sizeof b->number[0]);
    if (!a->line || !a->number || !b->line || !b->number) { destroy(a); destroy(b); return 2; }
    a->file = left;
    b->file = right;
    for (;;) {
        if (fill(a) || fill(b)) { result = 2; break; }
        if (a->base && a->base % FC_WINDOW == 0) { free(previous_a); previous_a = NULL; }
        if (b->base && b->base % FC_WINDOW == 0) { free(previous_b); previous_b = NULL; }
        if (!a->count && !b->count) break;
        if (a->count && b->count && same_line(a->line[0], b->line[0])) {
            free(previous_a);
            free(previous_b);
            previous_a = take(a);
            previous_b = take(b);
            continue;
        }
        different = 1;
        synchronized = 0;
        end_a = a->count;
        end_b = b->count;
        for (distance = 0; distance < a->count + b->count && !synchronized; ++distance) {
            for (i = 0; i <= distance; ++i) {
                j = distance - i;
                if (i + (previous_a != NULL) >= FC_WINDOW || j + (previous_b != NULL) >= FC_WINDOW) continue;
                if (i >= a->count || j >= b->count || !same_line(a->line[i], b->line[j])) continue;
                for (k = 0; k < sync_lines; ++k) {
                    if (k >= a->count - i || k >= b->count - j) break;
                    if (!same_line(a->line[i + k], b->line[j + k])) break;
                }
                if (k == sync_lines || (a->eof && b->eof && k == a->count - i && k == b->count - j)) {
                    end_a = i + 1;
                    end_b = j + 1;
                    synchronized = 1;
                    break;
                }
            }
        }
        exhausted = !synchronized && (a->count == FC_WINDOW || b->count == FC_WINDOW);
        if (exhausted) printf("Resync failed.  Files are too different\n");
        if (exhausted && previous_a && a->count && b->count) --end_a;
        if (exhausted && previous_b && a->count && b->count) --end_b;
        printf("***** %s\n", first);
        print_block(a, end_a, a->count && b->count ? previous_a : NULL);
        printf("***** %s\n", second);
        print_block(b, end_b, end_a && end_b ? previous_b : NULL);
        printf("*****\n\n");
        free(previous_a);
        free(previous_b);
        previous_a = previous_b = NULL;
        if (!synchronized) break;
        for (i = 1; i < end_a; ++i) free(take(a));
        previous_a = take(a);
        for (j = 1; j < end_b; ++j) free(take(b));
        previous_b = take(b);
    }
    if (!different && !result) printf("FC: no differences encountered\n");
    free(previous_a);
    free(previous_b);
    destroy(a);
    destroy(b);
    return result;
}
