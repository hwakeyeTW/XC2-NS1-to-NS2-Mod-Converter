# XC2 Mod Converter — 工作包草案 R4

Owner 已指定第一版僅支援外觀模組，原樣保留非遊戲附加資料，且輸出採單一具名 Mod 根目錄；其他規劃待核准。以下是候選 Issue 索引，非已建立的 Issues。保留 R1 的工作包 ID：001–010、014–017、019 為 15 個核心工作包（019 在 005 後、006 前執行）；011–012 為條件式；013、018 延後至正式版後另案規劃。每一工作包單獨驗收；若涉及跨模組大量修改，拆成小 PR。路徑為候選，待基準提交後確定。

## M0：基準初始化

### XC2-001 — 固定 alpha.1 Baseline
- [ ] 驗收：保存原 ZIP SHA-256、核對來源檔案 byte 一致；只提交工具、合成測試及合規文件；無遊戲/Mod 資源。
- 驗證：`python -m unittest discover -s tests -v`（18 PASS）；`git ls-tree -r --name-only HEAD`；逐檔 hash 對照。
- 相依：Owner 核准 Repo。範圍：現有 7 個工具/授權/測試檔案的原樣匯入，另行處理兩個分析紀錄。不與新功能混合。

### XC2-002 — 專案治理與發行基本契約
- [ ] 驗收：README 與 NOTICE 更新可驗證基準及上游固定來源；.gitignore 排除遊戲/Mod/輸出/暫存；AGENTS.md 定義最小 PR、測試和發行邊界。
- 驗證：逐項審查文件及 `git check-ignore`；確認無附件資料或私有路徑。只在另有授權時發布 baseline tag。
- 相依：001。檔案：README.md、NOTICE.md、.gitignore、AGENTS.md、docs/release.md。M。

### XC2-003 — Windows/Linux CI
- [ ] 驗收：Python 3.12/3.13 雙平台回歸；CI 不需遊戲資料；測試失敗阻止合併。
- 驗證：Actions matrix 全綠，故障測試能令 job 失敗。不要把無視窗 CI 認定為 GUI 實測。
- 相依：001。檔案：.github/workflows/ci.yml。S。

**Checkpoint M0**：001–003 通過；Owner 確認 baseline 身分、Repo 設定及 tag/release 決策。

## M1：可靠性及可擴充核心

### XC2-004 — 本機 QA 紀錄與 Windows 基準
- [ ] 驗收：本機操作手冊與無資料上傳的 QA 模板；記錄 CLI/GUI、loose/archive、Build ID、工具版本、轉換/遊戲內狀態；至少原已成功路徑可重現或標明未重現。
- 驗證：Owner 於 Windows 執行基準命令及 GUI；保存去識別化摘要，不要求提供原版資源。
- 相依：001。檔案：docs/local-qa.md、docs/compatibility.md。S。

### XC2-005 — 轉換結果及發布狀態修正
- [ ] 驗收：區分缺參照、歧義、格式不支援、發布失敗；保留既有 RC 契約；ZIP 成功而報告失敗時有明確可恢復狀態，不覆寫既有文件。
- 驗證：注入報告 I/O 失敗、輸出衝突、缺參照、壓縮錯誤；原 18 測試全通過。
- 相依：003。檔案：xc2mod.py、tests/test_converter.py、README.md。M。

### XC2-019 — 附加資料原樣保留與標準 Mod 根目錄封裝（P0，R4 擴充）
- [ ] 驗收：有效外觀配對與安全被動附件共同輸入時可正常分析與轉換；ZIP/7z/folder 共用分類，保留相對於明確 Mod 根目錄的檔名（含大小寫與 Unicode）、子目錄及每個附件全部 bytes；只有模型及已支援相依資源進行二進位轉換；所有輸出位於唯一具名 Mod 根下（既有 wrapper 保名，平面壓縮檔/資料夾取安全 basename，明確合法 Title wrapper 正規化），含根及必要父目錄 entries，不重複包裝；`mod.json` 放於該根，既有 `--name` 顯示名稱不改變根名。
- [ ] 驗收：輸出逐項重讀，驗證唯一根、完整路徑集合、metadata 位置、附件 SHA-256 及必要 directory entries；報告分離 `PRESERVED_UNCHANGED` / `CONVERTED_STATIC` / `UNSUPPORTED` 或 `FAILED`，附件不要求 stock donor，不誤作遊戲相容性保證；既有 CLI/GUI、RC 及 no-replace 行為保留。
- [ ] 驗收：未支援遊戲載入路徑、未知或可執行資料、既有控制 metadata 衝突、路徑逃逸、大小寫/Windows 等價/檔案-目錄前綴衝突、模糊或多 Mod 根目錄、衍生根名不安全、僅附件或不完整模型組合皆有明確理由且不發布半成品；不靜默丟棄或覆寫。既有 `mod.json` 不是被動附件，首版保守停止待另立 metadata 規格。
- 驗證：`python -m unittest discover -s tests -v`；新增 `tests/test_attachments.py` 合成 fixtures（根目錄預覽、巢狀 docs/README/LICENSE、Unicode、大寫路徑、二進位與空文件；ZIP/folder 等價、具備 libarchive 時 7z，另於 Windows 實測；新增合成同型清單、rootless、Unicode wrapper、Title wrapper、雙根/雙重包裝、目錄 entries 與 metadata 根位置測試，`tar -tf` 核對可直接解壓至 mods）。以 ZIP 解包後 bytes/path 對照獨立輸入 oracle，檢查報告與拒絕案例無輸出；至少一個合法外觀 Mod 搭配附加資料的本機回歸。
- 相依：005、003。檔案：xc2mod.py、tests/test_attachments.py、README.md；若 GUI 需調整報告則加 gui.py。M。詳細契約：plan.md §3.1–3.2。保留單一工作包；若修改超過約 5 檔或無法單次驗收，將 root resolution 與 ZIP wrapper 分成同 Issue 的小 PR。不得修改 Shader 移植算法或新增一般資源 adapter。

**Checkpoint M1-A**：005、019 通過；原 18 測試及新增附加資料回歸通過；確認輸出 bytes/path、唯一 Mod 根目錄、無半成品，再進入重構。

### XC2-006 — 分離共用格式與 Model adapter
- [ ] 驗收：格式解析與模型轉換有獨立介面；舊 CLI/GUI 仍可運作；相同合成輸入的模型輸出及報告語義不變（以已通過 XC2-019 的封裝契約為比較基準，而非 alpha.1 的平面 ZIP）。
- 驗證：重構前後比較模型與附件 hash、R4 ZIP 路徑及全部回歸（舊平面 ZIP 斷言依 XC2-019 有意更新）；可執行 `python xc2mod.py --version`。
- 相依：019、005。檔案：xc2mod.py、xc2mod_core/formats.py、xc2mod_core/model.py、xc2mod_core/__init__.py、tests/test_converter.py。M。

### XC2-007 — 版本 Profile 與 ARH 快取
- [ ] 驗收：每份 dump 一次建立完整路徑索引；版本不符、同路徑歧義、變更索引拒絕舊快取；記錄 donor 來源類型及 hash。
- 驗證：多路徑合成 archive、兩份 dump、索引改變、raw/XBC1 回歸；比較重複索引次數而非無根據速度承諾。
- 相依：006。檔案：xc2mod.py、xc2mod_core/catalog.py、xc2mod_core/profiles.py、tests/test_catalog.py。M。

**Checkpoint M1 / alpha.2**：004–007、019、全部 CI、Windows 基準 QA；未證實項目明示，不阻擋已明確支援的路徑。

## M2：Shader 映射擴充

### XC2-008 — Shader 多樣態研究及規格
- [ ] 驗收：固定上游實作與測試；釐清同索引、唯一子序列、唯一重排序與歧義、空名字、超量 Shader；建立人工合成案例矩陣及原版參照需求。
- 驗證：規格審查，不實作猜測式 fallback；候選同名集合不等於相同 Shader 語義。
- 相依：006。檔案：docs/shader-mapping.md。S。

### XC2-009 — 唯一子序列與唯一重排序映射
- [ ] 驗收：通過具充分結構證據的唯一映射才轉換；保留目標 Shader arena 與原資源非 Shader 資料；歧義、缺少參照或超量拒絕。
- 驗證：同數量基準、少量順序、重排序、重複簽名、損毀表、header/offset 負例；人工對照 fixture oracle。
- 相依：008、007。檔案：xc2mod_core/model.py、xc2mod_core/formats.py、tests/test_shader_mapping.py。M。

### XC2-010 — 模型轉換多樣本驗收
- [ ] 驗收：原成功路徑回歸；不同一般非性化角色/服裝模型樣本覆蓋新增映射類別；沒有對實際未覆蓋類別作相容保證。
- 驗證：本地報告記錄映射類型、入遊戲效果與載入日誌；合成與真實結果分開。
- 相依：009、004。檔案：docs/compatibility.md、docs/local-qa.md。S。

**Checkpoint M2 / beta.1**：008–010，新增映射必須有正反例及本機證據，不能以格式成功取代畫面驗收。

## M3：外觀相依資源（條件式，不作正式版必要前提）

### XC2-011 — 外觀相依 ARC/SAR1 格式研究（條件式）
- [ ] 驗收：先以合法一般非性化外觀樣本確認 ARC/SAR1 或獨立角色貼圖的必要性，再以固定上游實作確定最小相依關聯、必要欄位與不支援結構；若無需求或未證成，記錄 DEFERRED，不開始轉換實作。
- 驗證：獨立人工 fixture 與預期欄位表；先審查規格再修改。
- 相依：006。檔案：docs/arc-adapter.md。S。

### XC2-012 — 外觀 ARC/SAR1 相依組合支援（條件式）
- [ ] 驗收：僅在 011 證明必要性及具備正例時，對已證實的外觀相依結構更新必要索引、保留非目標內容；模型/stream/arc/必要貼圖作完整相依單位；未知格式或不一致拒絕發布。
- 驗證：配對、缺檔、索引超界、回歸及本機一般資源案例。
- 相依：011、009。檔案：xc2mod_core/formats.py、xc2mod_core/model.py、xc2mod_core/arc.py、tests/test_arc.py。M。

**Checkpoint M3（條件式）**：先確認實際外觀相依需求。若 011/012 納入發行，必須完成正反例及本機驗收；否則標示 DEFERRED，於相容矩陣列明不支援，不阻擋 M4。不得因通用 ARC 或獨立資源格式尚未完成而延遲正式版。

## M4：可交付產品

### XC2-014 — Batch CLI
- [ ] 驗收：每件獨立轉換/報告、共用同一驗證過的目標索引、不因一件失敗破壞其餘結果；名稱衝突不覆寫；每件各自具有唯一 Mod 根，報告提示同名根解壓時的衝突。
- 驗證：混合成功/失敗/重複名稱、附加資料保留、範圍外遊戲資源拒絕，資源用量與順序；既有單件 CLI 行為不變。
- 相依：007、005、019。檔案：xc2mod.py、xc2mod_core/batch.py、tests/test_batch.py。M。

### XC2-015 — Windows GUI 操作完善
- [ ] 驗收：繁中介面、來源佇列、目標記憶、進度與報告匯出；取消僅在安全邊界、未完成不發布；無網路呼叫。
- 驗證：本機 Windows 含 Unicode/空白路徑，GUI 與 CLI 產物比較、錯誤/取消測試。若要擴展更多 UI 需求另拆工作包。
- 相依：014。檔案：gui.py、xc2mod_core/batch.py、tests/test_gui_logic.py。M。

### XC2-016 — Portable 與 7z 依賴封裝
- [ ] 驗收：乾淨 Windows 無 Python 可啟動，7z/ZIP/folder 讀取，無需連網；打包依賴固定版及 GPL/第三方授權附帶，源碼可取得。
- 驗證：乾淨 VM/實機離線、中文路徑、Windows 7z、輸出失敗、ZIP 完整性；無遊戲資料包入。
- 相依：015、003。檔案：build/portable.spec、build/requirements.txt、.github/workflows/release.yml、docs/install.md、NOTICE.md。M。

### XC2-017 — v0.1.0 Release 驗收
- [ ] 驗收：宣告支援範圍與已知限制、全部 CI 通過、Windows 本機多種合法外觀樣本 QA、附加資料路徑及 SHA-256 保留驗收、標準單一根目錄 ZIP 及直接解壓/Launcher 匯入驗收、發行 SHA256 及源碼/授權檢查；Owner 明確核准後才 tag/release。
- 驗證：全回歸、下載成品 hash、安裝/轉換/匯入基本流程、清單無遊戲內容。
- 相依：010、已納入發行的 012（條件式）、016。檔案：README.md、CHANGELOG.md、docs/compatibility.md、docs/release.md。M。

**Checkpoint M4**：正式版本可交付外觀 Mod 使用，不要求在此完成 UI、音效、地圖、通用 ARC、BDAT 或金手指。

## Future：延後工作包（待正式版穩定後另案核准）

### XC2-013 — 一般 UI/獨立材質/音效等資源分析與輸出（DEFERRED）
- 啟動前提：v0.1.0 發布後另案核准，不是第一版 gate。
- [ ] 驗收：僅支援經格式與完整路徑確認的類型；逐項列 PASS/UNVERIFIED/UNSUPPORTED；明確排除且不破壞相依才可輸出子集，預設整包 fail-closed。
- 驗證：符合及不符合目標的 synthetic fixtures、混合 Mod、缺路徑；在實際遊戲中各類至少一個已支持正例，未取得時延後承諾。
- 相依：007、005。檔案：xc2mod_core/adapters/assets.py、xc2mod_core/conversion.py、tests/test_assets.py、docs/compatibility.md。M；不同資源族若複雜則拆分。

### XC2-018 — BDAT 三方差異遷移研究（DEFERRED）
- 啟動前提：v0.1.0 發布後另案核准，不是第一版 gate。
- [ ] 驗收：能區分 NS1 原版、NS1 修改、NS2 原版差異；定義欄位型別、主鍵、刪除/新增/衝突政策與 schema 驗證；不能將 844 表 common.bdat 直接覆蓋 926 表。
- 驗證：固定上游文件、人工資料表正反例與本地合法資源研究，Owner 核准後另拆實作工作包。
- 相依：017。檔案：docs/bdat-adapter.md。S。

其他未定項目：另案研究純離線遊戲數值 cheat 的目標版本映射，不自動改 BID、不移植舊 FPS/解析度補丁。未有規格前不作開發承諾。
