#!/usr/bin/env python3
"""Keep only the code of one package format (deb or rpm) in a shared source file.

Markers, in Python and shell alike:
  a line ending with "# only:deb" exists only in the DEB package;
  lines between "# begin only:deb" and "# end only:deb" exist only in the DEB package.
The same applies to "rpm". Blocks of the other format are removed together with
their markers; code of the kept format is copied unchanged.

Usage: package_variant.py {deb|rpm} SOURCE TARGET
"""
from pathlib import Path
import re
import sys

FORMATS = ('deb', 'rpm')
BLOCK = re.compile(r'^\s*# (begin|end) only:(deb|rpm)\s*$')
LINE = re.compile(r'\s# only:(deb|rpm)\s*$')


def strip(text, keep):
    if keep not in FORMATS:
        raise ValueError('unknown package format: %s' % keep)
    out = []
    block = None
    for number, line in enumerate(text.splitlines(keepends=True), 1):
        marker = BLOCK.match(line)
        if marker:
            kind, fmt = marker.groups()
            if kind == 'begin':
                if block is not None:
                    raise ValueError('line %d: nested only:%s block' % (number, fmt))
                block = fmt
            else:
                if block != fmt:
                    raise ValueError('line %d: unexpected end only:%s' % (number, fmt))
                block = None
            if fmt == keep:
                out.append(line)
            continue
        if block is not None and block != keep:
            continue
        single = LINE.search(line)
        if single and single.group(1) != keep:
            continue
        out.append(line)
    if block is not None:
        raise ValueError('unterminated only:%s block' % block)
    return ''.join(out)


def main():
    if len(sys.argv) != 4 or sys.argv[1] not in FORMATS:
        raise SystemExit('Usage: package_variant.py {deb|rpm} SOURCE TARGET')
    source, target = Path(sys.argv[2]), Path(sys.argv[3])
    target.write_text(strip(source.read_text(encoding='utf-8'), sys.argv[1]), encoding='utf-8')


if __name__ == '__main__':
    main()
