# XC2 Mod Converter — GitHub 開發計畫 R4

狀態：PROPOSED（Owner 已指定 v0.1.0 僅支援外觀模組，原樣保留非遊戲附加資料，並指定常見單一 Mod 根目錄封裝結構；其他規劃待核准）；本文件不授權建立 Repo、推送、Tag 或發行。
修訂：R4 延續 R3，擴充 XC2-019 的 Mod 根目錄與輸出封裝契約；19 個工作包 ID、里程碑及外觀限定範圍不變。
日期：2026-12-12

## 1. 目標與基準

將已可實際轉換的 alpha.1 保存為可追溯基準，建立獨立、完全離線、Windows 優先的 XC2 NS1 → NS2 Recomp 3.0.1 Mod 工具。第一個正式版本僅以一般非性化角色模型、服裝及直接相依材質/貼圖為用途。獨立 UI、音效、地圖、通用資源轉換、BDAT、金手指及執行檔補丁均延後。不把 Recomp 的相容性推論為 NS2 實體主機的相容性。

- 來源封包：`XC2_Mod_Converter_0.1.0-alpha.1.zip`（29,081 bytes）。
- SHA-256：`08ccbbd399dc47e8b129ef34c6596d9171b182d7370b1bdeda7d5c48f0514661`。
- ZIP 內 9 個檔案與本次檢查的工作目錄檔案逐一 byte-for-byte 相同。
- `python -m unittest discover -s tests -v`：本次重新執行 18 PASS，0 FAIL，0 SKIP。
- Owner 回報真實遊戲資料轉換成功；目前未收到實測細節、報告或執行環境，未獨立重現實際遊戲效果。不能擴張為所有 Shader 配對、所有 archive 分支或所有 Mod 類型均通過。
- 目標：NS2 3.0.1、Title ID `0100E95004038000`、完整 Build ID `8BEF68ED1EEBC24BF7278040E63B83F6E417E2E2`。
- 基準入口：`xc2mod.py`、`gui.py`、`start_gui.cmd`；`tests/test_converter.py`；`README.md`、`NOTICE.md`、`LICENSE`。
- 上游：[MODS.md](https://github.com/weile10000/xc2-ns2-recomp/blob/main/docs/MODS.md)、[WISMT patch](https://github.com/weile10000/xc2-ns2-recomp/blob/main/third_party/fefw-recomp/runtime/src/services/wismt_patch.cpp)、[ARH index](https://github.com/weile10000/xc2-ns2-recomp/blob/main/tools/mods/arh_index.py)。原 NOTICE 紀錄 tree `d51414e2e56a29e0c34b71480b549bc14b5c2b51`（非 commit）。初始化時核對上游對應 commit 及授權，不把最新 main 當作歷史基準。

### v0.1.0 產品邊界

| 類別 | 範圍 |
|---|---|
| 必須 | NS1 `.wimdo` / `.wismt` 配對、模型內材質與 Shader、必要貼圖、精確目標資源查找、完整路徑與輸入驗證 |
| 必須 | ZIP/7z/folder、批次 CLI、繁中 GUI、離線 Windows Portable、標準單一 Mod 根目錄 ZIP、可追溯結果 |
| 必須 | Mod 附加資料 passthrough：合法預覽圖、截圖、說明文件、作者/授權資料，不轉換內容、不改大小寫，保留相對於確認之 Mod 根目錄的路徑 |
| 優先 | Shader 數量不同或重排序，僅在映射有充分證據時輸出；不承諾所有自訂 Shader |
| 條件式 | ARC/SAR1 或獨立角色貼圖，只有在已確認為模型/服裝的直接相依資源且有本地正例時才納入；無法證實者列不支援 |
| 排除 | 獨立 UI、音效、地圖、動畫通用轉換、資料表、Cheats/ASM/IPS、其他通用資源、NS2 實體主機保證 |

未辨識的遊戲資源或不能完整驗證的相依組合預設整包拒絕，不靜默丟棄任何檔案；不將未知內容直接標示相容。非遊戲附加資料不需要 donor 或遊戲格式驗證，應原樣保留，不算作已轉換的遊戲資源。v0.1.0 發行不依賴一般資源 adapter、BDAT 或 cheat 研究。保留對未來擴充的介面邊界，但不提前實作未授權功能。

## 2. Repo 與發行建議

候選 `hwakeyeTW/XC2-Mod-Converter`；名稱可用性尚未查證。預設建議 Private、main、GPL-3.0-or-later；公開前再檢查授權與來源。保留 README/NOTICE/LICENSE，建立小型 AGENTS.md、.gitignore、Issues 與 CI。Tag `v0.1.0-alpha.1` 只在 baseline 審查完成且 Owner 授權後建立；來源 ZIP 保留於本機作原始證據，不直接把整包及附件推上 Repo。原始 sample-analysis.json/test-results.txt 不原樣提交，僅保留無遊戲資料的測試摘要。不得提交 game dump、main NSO、bf2.arh/ard、遊戲/Mod 資產、含原版 Shader 的產出、私有絕對路徑或含本機資源索引的日誌。GitHub Actions 僅使用合成測試資料與工具原始碼。

流程：Issue（目標＋範圍＋驗收）→ feature branch → 實作＋回歸 → PR（差異與測試摘要）→ Owner 合併。初期不採用多角色強制簽核、固定檔數或每步人工批准；涉及二進位規則或發布安全性時加強獨立審查。任何實際 Repo 建立、visibility、初次推送、Tag/Release 皆在 Owner 明確核准後執行。

## 3. 架構決策

保留既有 CLI 與 GUI 呼叫契約及 RC 0/1/2；依 R4 明確修正輸出 ZIP 由平面 romfs 改為單一 Mod 根目錄封裝，屬有意的輸出契約變更，不要求 ZIP 路徑與 alpha.1 相同。分階段將目前單檔核心拆分為可測試模組，不做一次性重寫。

```text
xc2mod.py                  # 相容入口
 gui.py                    # 相容 GUI 入口
 xc2mod_core/
   formats/                 # DRSM/XBC1/SPCH/DMXM，未來 SAR1
   intake.py                # archive / folder
   catalog.py               # exact path / cached ARH index
   profiles.py              # NS2 Build ID / version contract
   adapters/                # model，其他 adapter 僅預留擴充邊界
   conversion.py            # 計畫、執行、狀態、報告
   packaging.py             # 原子發布、manifest
 tests/                     # 合成資料及可選本地 QA harness
 docs/                      # 安裝、相容矩陣、版本紀錄
 tasks/                     # 計畫與 issue 索引
 .github/workflows/         # CI 與後續 release
```

目錄僅為建議，允許逐步建立。所有新 adapter 必須有格式/版本入口檢查、可追溯決策及靜態驗證，不能將檔名匹配等同於相容性。失敗預設不發布半成品；不修改來源、遊戲 dump 或既有輸出。將 `CONVERTED_STATIC` 與使用者的 in-game 驗收分開；既有 RC 不隨意改變。

具體風險（已從 alpha.1 原碼與 README 觀察）：
- `patch_pair` 僅支援同數量、同索引且具可辨識名稱的 Shader；名字集合匹配是啟發式，不足以證明材質/Shader 語義。候選映射不唯一時拒絕，不採無證據最佳猜測。
- `stock_file` 每次查找會重讀與走訪 ARH；多配對/批次成本偏高。快取以本機 dump 身分、版本、索引內容校驗區隔，不信任舊快取。
- `intake()` 目前使用 `normalize(n).lower()` 作輸出鍵，會遺失原始大小寫；`inspect_mod()` 將非配對檔案放入 `pairs` 並標記 UNSUPPORTED；`convert()` 以 `allowed == set(files)` 等條件拒絕額外檔案。XC2-019 須分開原始安全路徑、Mod 邏輯根、遊戲查找鍵與輸出路徑；`normalize()` 目前移除 romfs 前綴外的 wrapper，而 `write_zip()` 直接寫入檔案鍵，未建立單一輸出 Mod 根目錄，將被動附加資料從遊戲配對分離。混合含不支援遊戲資源的套件仍拒絕；相依模型/stream/ARC 不可拆散；通用資源子集輸出延後。
- 7z 依賴 libarchive；Windows DLL 發現、Unicode/長路徑、GUI 未經本次環境驗證。優先以實際 Windows 環境驗收，不假設 CI 等於桌面驗收。
- `write_zip` 以 hard link no-replace 發布；不支援 hard link 的檔案系統需明示失敗或提供同等保證的機制。現行 report 在 ZIP 後寫入；I/O 失敗可能出現 ZIP 已發布但 report 未發布，需清楚區分狀態並測試，不能宣稱多檔跨磁碟原子提交。
- `version_check` 只核對 NSO0 和 Build ID；不能證明 RomFS/main 同源。新增明確來源紀錄，不假稱已證明完整 Dump 來源。
- `safe_name` 等輸入驗證已有基礎，後續補測 Windows 路徑衝突、檔案/目錄衝突、損毀壓縮檔、輸入大小和運算資源上限。

### 3.1 附加資料原樣保留與 Mod 根目錄封裝契約（R4 / XC2-019）

- 預設自動處理，CLI、GUI、ZIP、7z、資料夾共用規則。先辨識 Mod 邏輯根目錄；分析時可以將明確共同 wrapper 從內部相對鍵分離（含合法 Atmosphere 佈局正規化），但輸出必須重新保留該 Mod 根目錄。保留附加檔相對 Mod 根目錄的名稱、大小寫、Unicode、子目錄及全部內容 bytes。不猜測多根/含歧義的套件，不任意搬移附件；無法無損決定根目錄時明示原因。
- 以路徑與用途分類，而非僅副檔名。`romfs/`、`exefs/`、`cheats/`、`exefs_patches/`、`.ard/`、`opts/` 等遊戲載入或控制區域及其 wrapper 中的內容不作被動附件；未知遊戲資源仍 fail-closed。外部一般圖片（PNG/JPEG/WebP/GIF/BMP）、文字與 Markdown、PDF 說明、README/LICENSE/NOTICE/COPYING/CHANGELOG、其他明確被動文件可原樣保留；初版分類規則可擴充。未知或可執行/腳本/巢狀模組封包不可盲目視為被動附件；不執行、渲染或修改附件，不將其複製到遊戲資源路徑。遇到無法分類的項目給出逐項原因，預設不發布。
- `mod.json` 為 launcher 控制文件而非被動附件：不得靜默覆寫。首版建議保守地對既有 `mod.json` 顯示明確衝突並停止，後續若有合法既有 metadata/opts 正例，另核准保留作者欄位與 options 語義、更新必要目標欄位的規則；此為尚待確認的例外。由工具生成的 `mod.json` 與輸入附件不得同名或碰撞。
- 路徑安全：原始及正規化後路徑均須安全；大小寫不敏感鍵僅用於查找/衝突檢測，不用於改寫附加資料名稱。拒絕重名、大小寫及 Windows 路徑等價衝突、檔案/目錄前綴衝突、路徑逃逸、連結、超出原限制及保留控制文件碰撞。輸出 ZIP 明確建立 Mod 根目錄及全部必要父目錄的 directory entries；原始空目錄、ZIP entry 排序、壓縮方法、時間戳及容器 metadata 不屬於 bytes 保留承諾。
- 報告：每個附件以 `PRESERVED_UNCHANGED` 記錄 input/output path、byte count、SHA-256；兩個 SHA-256 必須相同，不能把附件列為 `CONVERTED_STATIC` 或 `UNSUPPORTED`。`pairs` 保留模型驗證語義，另列附件與未支援資源；模型配對至少一組且全部成功才可輸出，不允許僅附件包產生成功轉換。輸出 ZIP 重讀驗證每個附件 bytes 及路徑，發現不符即不發布；保留原本 no-replace 與完整模型驗證要求。

### 3.2 單一 Mod 根目錄輸出契約（R4 / XC2-019）

Owner 提供的典型輸入是 `Homura.7z`，內有 `Homura/Screenshot_20260313_144300.png`、`Homura/Screenshot_20260501_005301.png`、`Homura/Screenshot_20260913_122010.png` 及 `Homura/romfs/model/bl/bl000101.{wimdo,wismt}`；另有目錄 entries。本例依 Owner 貼出的 `tar -tf` 清單制定，不聲稱已檢查這三張圖片或重新轉換此包。

- 有明確單一外層 Mod 資料夾時，保留其原始名稱（大小寫、Unicode、空格）作為唯一輸出根。平面 ZIP/7z 的根名由壓縮檔 basename 移除一層副檔名取得；直接輸入 Mod 資料夾時以資料夾 basename 為預設。若資料夾輸入本身明確包著單一具名 Mod，採該內層名稱，不重複包裝。所有衍生名稱皆須通過 Windows/ZIP 安全路徑驗證。多餘 wrapper 只在可無歧義識別時正規化；多個獨立 Mod、混合根層級、無法判定附件歸屬時停止，不盲目合併。
- 支援明確 `ModName/atmosphere/contents/0100E95004038000/romfs/...`（或同等已支援 title wrapper）正規化為 `ModName/romfs/...`，不把 `atmosphere`、`contents`、Title ID 或 `romfs` 當作 Mod 名；根外附件如無法無損歸屬則拒絕。其他 title ID 或遊戲載入區域不盲目視為支援。
- `mod.json` 及所有模型/附件皆位於同一根目錄內；ZIP 根層不能另有 `romfs/`、`mod.json` 或其他檔案/第二個 Mod。只產生一層邏輯 Mod 根，不形成 `Homura/Homura/romfs/...`。`--name` 繼續控制既有 metadata 顯示名稱，不默默改名 Mod 根；使用者指定輸出 ZIP 路徑依舊優先，建議預設輸出檔名 `<來源名>_NS2.zip`，但不在原根名附加 `_NS2`。未要求新增根目錄改名參數。
- 封裝前驗證全部輸出相對路徑及其前綴衝突；明確寫入根目錄及必要父目錄 entries，各目錄僅一次；ZIP 重讀確認唯一根、完整目標路徑集合、附件 SHA-256、metadata 位置及模型配對結果，全部通過才 no-replace 發布。報告另列原始/邏輯/輸出路徑與 `mod_root`；外部 report 不搬進 ZIP。保持舊 CLI/GUI、來源唯讀、無半成品及範圍外遊戲資源拒絕規則。

預期（非實際產物）：

```text
Homura_NS2.zip
  Homura/
    Screenshot_20260313_144300.png
    Screenshot_20260501_005301.png
    Screenshot_20260913_122010.png
    mod.json
    romfs/model/bl/bl000101.wimdo
    romfs/model/bl/bl000101.wismt
```

驗收採不含遊戲資料的合成對等結構。可於 Windows 以 `tar -tf .\Homura_NS2.zip` 核對根層及必要目錄；不得把清單檢查或合成資料結果等同於實際遊戲效果。實作完成後再驗證直接解壓至 Recomp `mods/` 與 launcher 匯入行為。

## 4. 開發路線

| 里程碑 | 目標 | 放行條件 |
|---|---|---|
| M0 / alpha.1 | Repo 初始化及原始基準固定 | 原始 byte 核對、18 回歸、合規檢查、Owner 核准 |
| M1 / alpha.2 | 附件原樣保留、Windows 可重複驗收、錯誤報告、最小模組化及索引效能 | 原有成功路徑保留、附加資料逐檔 hash 一致、唯一 Mod 根封裝驗收、CLI/GUI 本機證據、錯誤無不明半成品 |
| M2 / beta.1 | Shader 安全重映射；不同數量、重排序、否定案例 | 合成反例、映射歧義拒絕、不同合法模型樣本實測 |
| M3 / beta.2（條件式） | 外觀相依 ARC/SAR1 或必要獨立貼圖 | 實際合法外觀樣本證明需求、原版參照完整、跨檔案一致性；無需求或未證成則延後，不阻擋正式版 |
| M4 / v0.1.0 | 批次、繁中 GUI、Windows Portable、Release | 乾淨 Windows 離線啟動、不同合法外觀樣本及舊功能回歸；未驗證格式不作支援承諾 |
| Future / 未定 | 通用資源、UI/音效/地圖、BDAT、金手指等 | 各項另立規格及 Owner 核准；不作版本或時程承諾 |

詳細工作包見 `todo.md`。批准 Repo 後將工作包依需要轉成 Issues；以 Issues 為正式狀態來源，避免雙重維護。M0/M1 優先；M2 的研究可與 M1 後段並行。M3 僅在真實外觀樣本顯示必要性時啟動；M4 的批次及 GUI 可在 M1 完成後並行，正式發布仍須通過外觀轉換驗收。R1/R2 工作包 ID 不重編：15 個核心工作包（019 含根目錄封裝修正，排在 005 後、006 前）、2 個條件式工作包（011/012）、2 個延後工作包（013/018）；不以延後項目阻擋 v0.1.0。

## 5. 驗收策略

- 每個 PR：focused tests + 全部現有回歸（基準為 `python -m unittest discover -s tests -v`），無遊戲資料的 CI 在 Linux/Windows Python 3.12、3.13 執行，依賴安裝與 CI 可連網，但使用者工具執行不可連網。
- 附加資料保留：合成模型配對＋混合大小寫/Unicode 預覽圖、空白路徑、README/LICENSE 與子目錄文件；輸出原路徑及 SHA-256 逐項核對。ZIP/7z/folder 等價、清楚報告附件數；另測具名 wrapper、無 wrapper、資料夾、合法 Title wrapper、雙 Mod、目錄 entries、metadata 位置、名稱大小寫與 Unicode、根名衝突；輸出只有一個 Mod 根並以獨立 ZIP reader 核對；含未支援遊戲資源、模糊根目錄、路徑碰撞、僅附件、模型缺件/轉換失敗時不發布。7z 本機驗收須具備依賴；未測不宣稱通過。
- 二進位格式變更：對應 upstream 固定版本證據、人工正反例、非目標資料保留、offset/size/flags/header 驗證；不能僅以轉換程式自己的 parser 成功判定正確。
- 真實資料：本地測試矩陣，涵蓋至少一個原始成功案例及不同一般非性化角色/服裝外觀樣本、錯誤版本與不相容情況（同數量、子序列、重排序按實際取得樣本分類；未證實類別不列入支援矩陣）；記錄輸入/輸出 hash、工具版本、路徑來源類型（loose/raw/XBC1）、GUI/CLI、目標 Build ID、Recomp 版本、轉換與遊戲畫面/載入兩種結果。測試者不需上傳原始資料或轉換產物。
- 版本發布：保留原始可用 alpha；新版本先 pre-release。Windows EXE/portable 附完整對應 GPL 原始碼及第三方授權、雜湊、無遊戲資料檢查；不自動標示 in-game PASS。

## 6. Owner 待確認與本次界線

1. Repo 名稱、擁有者、Private/Public。若同意預設值，即可下一階段初始化；不需要為未來所有 milestone 預先批准細節。
2. 若方便，在首次 Issue 補充已成功的真實測試：OS、GUI/CLI、是否從 bf2.ard 讀取、是否已進遊戲確認；這不阻擋 baseline 建立。
3. 建議第一版只以可驗證的外觀 Mod 為對象，不承諾任意 Shader、全部角色或全部資源結構；ARC 與獨立貼圖的必要性待真實樣本確認。
4. 附件原樣保留及單一 Mod 根目錄已列入 M1；既有 `mod.json` 的處理、無 wrapper 命名、wrapper 歧義及被動附件分類規則採上述保守提案，待核准；不將其視為已完成實作。
5. 本次只制定計畫；沒有建立 Repo、修改原始碼、寫入 Issue、推送、建立 Tag 或 Release，也未執行真實遊戲驗收。名稱、版本拆分、GUI 與測試矩陣都是建議，待 Owner 決定。
