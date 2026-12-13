# SPDX-License-Identifier: GPL-3.0-or-later
# Build both original entry scripts against one shared onedir runtime.
from pathlib import Path
root = Path(SPECPATH).resolve().parent
a = Analysis([str(root/'gui.py')], pathex=[str(root)],
             binaries=[], datas=[],
             hiddenimports=[], hookspath=[], hooksconfig={}, runtime_hooks=[],
             excludes=[], noarchive=False)
b = Analysis([str(root/'xc2mod.py')], pathex=[str(root)], binaries=[], datas=[],
             hiddenimports=[], hookspath=[], hooksconfig={}, runtime_hooks=[],
             excludes=[], noarchive=False)
# Keep separate code archives but share the collected binaries and data.
gui_pyz = PYZ(a.pure)
cli_pyz = PYZ(b.pure)
gui_exe = EXE(gui_pyz, a.scripts, [], exclude_binaries=True,
              name='XC2ModConverter', console=False, upx=False, debug=False)
cli_exe = EXE(cli_pyz, b.scripts, [], exclude_binaries=True,
              name='xc2mod', console=True, upx=False, debug=False)
coll = COLLECT(gui_exe, cli_exe, a.binaries, a.datas, b.binaries, b.datas,
               strip=False, upx=False, name='XC2ModConverter')
