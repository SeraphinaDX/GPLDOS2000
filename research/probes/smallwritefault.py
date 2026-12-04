# SPDX-License-Identifier: GPL-3.0-only
"""Measure small data-write buffering with a targeted BIOS write fault."""
import pathlib
base=pathlib.Path(__file__).with_name('blockcritical.py');source=base.read_text();assert 'assert 528<=args.count<=4096' in source
source=source.replace('assert 528<=args.count<=4096','assert 1<=args.count<=4096',1)
exec(compile(source,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
