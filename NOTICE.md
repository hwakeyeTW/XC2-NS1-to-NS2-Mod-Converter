# Source attribution

This prototype is distributed under GPL-3.0-or-later. The DRSM/SPCH/XBC1 migration and ARH radix trie parsing approaches are based on the public xc2-ns2-recomp source code, notably:

- https://github.com/weile10000/xc2-ns2-recomp/blob/main/docs/MODS.md
- https://github.com/weile10000/xc2-ns2-recomp/blob/main/third_party/fefw-recomp/runtime/src/services/wismt_patch.h
- https://github.com/weile10000/xc2-ns2-recomp/blob/main/third_party/fefw-recomp/runtime/src/services/wismt_patch.cpp
- https://github.com/weile10000/xc2-ns2-recomp/blob/main/tools/mods/arh_index.py
- https://github.com/weile10000/xc2-ns2-recomp/blob/main/tools/mods/README.md

Upstream recursive tree observed during development: d51414e2e56a29e0c34b71480b549bc14b5c2b51. This is a tree identifier, not a commit identifier. The implementation is a conservative Python prototype, not an official upstream release. The complete source is provided here. No upstream game executable, stock shader, game asset, user mod asset, or 7z/libarchive binary is included. The stock resources must be read locally from the user's own game dump.
