# Source attribution

This project is distributed under GPL-3.0-or-later. The DRSM/SPCH/XBC1 migration and ARH radix trie parsing approaches are based on the public xc2-ns2-recomp source code. The original alpha.1 NOTICE recorded the identifier below as a tree; GitHub's commit endpoint identifies it as a commit, and its associated root tree is separately verified. The relevant entries in the original recursive-tree lookup and the commit's root-tree lookup have matching blob IDs.

- Upstream: https://github.com/weile10000/xc2-ns2-recomp
- Historical reference commit: `d51414e2e56a29e0c34b71480b549bc14b5c2b51` (2026-12-12 UTC)
- Root tree from the commit: `ab10c62a7a4abf031407691c784b8a02b6f68c0b`
- Repository and vendored fefw-recomp LICENSE at this reference: GNU GPL v3 text, blob `f288702d2fa16d3cdf0035b15a9fcbc552cd88e7`. The WISMT source and header declare SPDX GPL-3.0-or-later.

## Fixed references

| Source | Git blob |
|---|---|
| [docs/MODS.md](https://github.com/weile10000/xc2-ns2-recomp/blob/d51414e2e56a29e0c34b71480b549bc14b5c2b51/docs/MODS.md) | `2f80244948670d2fd61498c1714385d4dbe9fd40` |
| [wismt_patch.h](https://github.com/weile10000/xc2-ns2-recomp/blob/d51414e2e56a29e0c34b71480b549bc14b5c2b51/third_party/fefw-recomp/runtime/src/services/wismt_patch.h) | `3d7275857e6d10eb737cf26a38a00417c358a110` |
| [wismt_patch.cpp](https://github.com/weile10000/xc2-ns2-recomp/blob/d51414e2e56a29e0c34b71480b549bc14b5c2b51/third_party/fefw-recomp/runtime/src/services/wismt_patch.cpp) | `72a199857fb9f7ef1e896a63a3a7b0e065321f55` |
| [arh_index.py](https://github.com/weile10000/xc2-ns2-recomp/blob/d51414e2e56a29e0c34b71480b549bc14b5c2b51/tools/mods/arh_index.py) | `1a93171a912c8f4332c773cfbe087091c25e2847` |
| [tools/mods/README.md](https://github.com/weile10000/xc2-ns2-recomp/blob/d51414e2e56a29e0c34b71480b549bc14b5c2b51/tools/mods/README.md) | `b7b6fbcb9e42b52cf53c85e0c1bf059e539f5061` |

License references: [upstream LICENSE](https://github.com/weile10000/xc2-ns2-recomp/blob/d51414e2e56a29e0c34b71480b549bc14b5c2b51/LICENSE), [vendored runtime LICENSE](https://github.com/weile10000/xc2-ns2-recomp/blob/d51414e2e56a29e0c34b71480b549bc14b5c2b51/third_party/fefw-recomp/LICENSE).

The implementation is a conservative Python prototype, not an official upstream release. The complete tool source is provided here. No upstream game executable, stock shader, game asset, user mod asset, or 7z/libarchive binary is included. Stock resources must be read locally from the user's own game dump. Python/Tkinter and optional libarchive are provided by the user's local environment in alpha.1; future bundled dependencies must be documented with fixed versions and licenses.

## Windows x64 Portable engineering candidate

The source checkout does not contain redistributable binaries. The Portable build uses CPython 3.14.10 x64 from the official CPython distribution (PSF license and included third-party notices), bundled Tcl/Tk, and the app-local Microsoft runtime from that distribution. PyInstaller 6.22.3 (GPL-2.0-or-later with bootloader distribution exception) and the exact build-only wheel dependencies are pinned by SHA-256 in [packaging/requirements-win64.txt](packaging/requirements-win64.txt). The Windows libarchive 3.8.11-3 package and candidate transitive dependencies are pinned to MSYS2 official MinGW x64 packages in [packaging/archive-lock.json](packaging/archive-lock.json), including exact package source references, versions, and publisher SHA-256. Only the DLL import closure is collected; the actual package list, DLL hashes, imports, license texts and upstream source URLs are included in each candidate. The LZ4 library license is the upstream v1.10.0 lib/LICENSE (https://github.com/lz4/lz4/blob/v1.10.0/lib/LICENSE), included under packaging/licenses. The project corresponding source and build recipes are supplied as the separate same-commit source ZIP in the Actions artifact. The dynamically linked third-party libraries remain replaceable; their own licenses apply. Formal release and corresponding-source availability are subject to #18 review. No game assets are redistributed.
