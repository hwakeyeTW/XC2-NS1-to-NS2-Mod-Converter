# SPDX-License-Identifier: GPL-3.0-or-later
"""Focused frozen loader contract. Actual packaged execution is a separate smoke."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import xc2mod as x
from xc2mod_core import Failure


class TestPortable(unittest.TestCase):
    def test_frozen_private_library_ignores_external_environment(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            dll=root/'archive-runtime'/'libarchive-13.dll'
            dll.parent.mkdir()
            dll.write_bytes(b'synthetic')
            with mock.patch.object(x.sys,'platform','win32'), \
                    mock.patch.object(x.sys,'frozen',True,create=True), \
                    mock.patch.object(x.sys,'_MEIPASS',str(root),create=True), \
                    mock.patch.dict(os.environ,{'XC2_LIBARCHIVE':'external.dll'}), \
                    mock.patch.object(x.ctypes.util,'find_library') as find, \
                    mock.patch.object(x.C,'CDLL') as load:
                self.assertIs(x._load_libarchive(),load.return_value)
                find.assert_not_called()
                load.assert_called_once_with(str(dll),winmode=0x100|0x800)
                dll.unlink()
                load.reset_mock()
                with self.assertRaisesRegex(Failure,'Portable private libarchive is missing'):
                    x._load_libarchive()
                load.assert_not_called()
                find.assert_not_called()

    def test_source_library_discovery_preserved(self):
        with mock.patch.object(x.sys,'frozen',False,create=True), \
                mock.patch.dict(os.environ,{'XC2_LIBARCHIVE':'source.dll'}), \
                mock.patch.object(x.ctypes.util,'find_library') as find, \
                mock.patch.object(x.C,'CDLL') as load:
            self.assertIs(x._load_libarchive(),load.return_value)
            load.assert_called_once_with('source.dll')
            find.assert_not_called()
            load.reset_mock()
            os.environ.pop('XC2_LIBARCHIVE')
            find.return_value='system.dll'
            x._load_libarchive()
            load.assert_called_once_with('system.dll')
