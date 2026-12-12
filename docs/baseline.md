# Initial baseline import / 初始開發基準

Date: 2026-12-12

Repository: hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter (ID 1493742836). Owner selected this name, created the private repository and requested the initial import. The older candidate name in the original R4 documents is superseded; the R4 files are retained byte-for-byte for traceability. Their proposed implementation tasks have not all been approved or completed.

## Provenance

- Original tool package: XC2_Mod_Converter_0.1.0-alpha.1.zip
- SHA-256: 08ccbbd399dc47e8b129ef34c6596d9171b182d7370b1bdeda7d5c48f0514661
- Original plan package: XC2_Mod_Converter_Development_Plan_R4.zip
- SHA-256: b6a73c79aab72ff9f85e8427d5f34a8f16621b6949c9b03e895558fa663d7952
- All seven source, launcher, test and license/documentation files are imported unchanged from alpha.1. The two R4 documents are imported unchanged. The source ZIPs themselves are not committed.
- Original sample-analysis.json and test-results.txt are not imported as raw evidence, per R4. This document records the sanitized baseline test summary instead.
- Upstream attribution remains in NOTICE.md; upstream historical commit pinning is pending XC2-002.

## Verification

Command: `python -m unittest discover -s tests -v`

Environment: Linux, Python 3.13.5.
Result: 18 passed, 0 failed, 0 skipped. Synthetic tests only. This result was obtained again from the original alpha.1 source before initial import.

The Owner reported successful real-data conversion. Detailed local validation logs and actual in-game behavior were not independently verified in this environment; do not generalize to all appearance mods.

## Current scope and next work

The initial release targets normal appearance mods for XC2 NS2 Recomp 3.0.1, not physical Switch 2 hardware compatibility. No game executable, original or modified game assets, user mod archive, stock shaders, screenshots or dump are included. All game data remains local.

XC2-019 (preserve passive attachments byte-for-byte and emit a single named mod root) is a known pending P0 change, not a feature of alpha.1. Keep the existing working conversion algorithm unchanged in that task. The R4 plan and checklist remain the source of the proposed work packages until tracker issues are established.

This import does not create a tag, release, CI workflow or issue. XC2-002 and XC2-003 remain pending.
