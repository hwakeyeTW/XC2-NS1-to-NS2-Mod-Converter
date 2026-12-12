# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared format limits and failure contract."""

LIMIT = 256 * 1024**2
STREAM0_LIMIT = 64 * 1024**2


class Failure(ValueError):
    def __init__(self, message, code='FAILED', *, published=False):
        self.code = code
        self.published = published
        self.result = None
        suffix = '; artifact already published' if published else ''
        super().__init__((code + ': ' if code != 'FAILED' else '') + message + suffix)


def require(ok, message, code='FAILED'):
    if not ok: raise Failure(message, code)
