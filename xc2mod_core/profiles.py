# SPDX-License-Identifier: GPL-3.0-or-later
"""The single supported target profile; no version guessing."""
from dataclasses import dataclass
from pathlib import Path
from . import require


@dataclass(frozen=True)
class Profile:
    version: str
    title_id: str
    build_id: bytes


TARGET = Profile('3.0.1', '0100E95004038000',
                 bytes.fromhex('8BEF68ED1EEBC24BF7278040E63B83F6E417E2E2'))


def identify(header):
    require(len(header)>=0x60 and header[:4]==b'NSO0' and
            header[0x40:0x40+len(TARGET.build_id)]==TARGET.build_id,
            'target NSO Build ID is not XC2 3.0.1')
    return TARGET


def version_check(main):
    with Path(main).open('rb') as f: identify(f.read(0x60))
