# SPDX-License-Identifier: GPL-3.0-only
"""Full boot/API/media-failure suite through standalone primary COMMAND."""
import boot


def main():
    boot.main(primary_shell=True)


if __name__ == '__main__':
    main()
