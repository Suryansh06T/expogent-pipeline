#!/usr/bin/env python3
"""Natural-order stem keys shared by the cramsheet toolchain.

The cramsheet project keeps its own tiny copy of the ordering helper instead of
importing the much larger note-completion one, so the two projects stay
decoupled. ``_stem_key`` orders stems the way a student reads them: ``CM2``
sorts before ``CM10`` just as ``CM02`` does.

Usage:
    from note_paths import _stem_key
"""
import re


def _stem_key(stem):
    """Order stems naturally: 'CM2' sorts before 'CM10' as well as 'CM02'."""
    match = re.match(r"^(.*?)(\d+)(\D*)$", stem)
    if match:
        return (match.group(1).lower(), int(match.group(2)),
                match.group(3).lower())
    return (stem.lower(), -1, "")
