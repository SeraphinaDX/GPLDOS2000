# SPDX-License-Identifier: GPL-3.0-only
"""Existing writable-floppy cases; buffered protection has its own oracle gate."""
import floppywrites


def main():
    floppywrites.main(writable_only=True)


if __name__=='__main__':main()
