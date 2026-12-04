# SPDX-License-Identifier: GPL-3.0-only
"""Media-swap lifecycle with measured deferred protected-write error timing."""
import media


def main():
    media.main(buffered=True)


if __name__ == '__main__':
    main()
