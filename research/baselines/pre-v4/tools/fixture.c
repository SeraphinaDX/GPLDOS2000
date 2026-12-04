/* SPDX-License-Identifier: GPL-3.0-only */
#include <stdio.h>
int main(int argc, char **argv)
{
    FILE *file;
    unsigned long i;
    if (argc != 3) return 1;
    file = fopen(argv[1], "wb");
    if (!file) return 1;
    for (i = 0; i < 70037UL; ++i)
        if (fputc((int)(((i >> 8) ^ (i * 37)) & 255), file) == EOF) return 1;
    if (fclose(file)) return 1;
    file = fopen(argv[2], "wb");
    if (!file) return 1;
    return fclose(file) ? 1 : 0;
}
