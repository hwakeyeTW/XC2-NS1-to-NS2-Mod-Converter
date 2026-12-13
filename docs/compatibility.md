# 相容性與多樣本驗收 — XC2-010（首版範圍 A）

現行證據快照及回執，非全面相容宣告、發布核准或第二套進度追蹤。[Issue #12](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/12)／[#1](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/1) 為工作包狀態權威。下方 XC2-004 原文保留作歷史基準，其待測/待實作描述不適用現行候選。

## XC2-010：候選、範圍與證據身分

| 項目 | 內容 |
|---|---|
| Repository | 1493742836 |
| QA Candidate | `ff8e292200093574bae82756f3f1e0c52f035556d50eff9995cb0fabd125d8b9` |
| Tree | `2bef4aedd5ed2361aa220f63eaac634e7ead76676e1f7ce400146e93841e568c` |
| 工具／目標 | 0.1.0-alpha.1 開發版／NS2 Recomp 3.0.1，預期 NSO0 Build ID 8BEF68ED1EEBC24BF7278040E63B83F6E417E2E2 |
| 依據 | [#12 R2](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/12#issuecomment-7662093774)、[Owner 核准](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/12#issuecomment-7662132841)、[正式派工](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/12#issuecomment-7668421702)、[#11 首版 A](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/11#issuecomment-7668410549) |
| 工程整合 | #31／#32 merged，#5／#11／#30 closed/completed |
| 主線 CI | [49083121501](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/actions/runs/49083121501)，push 固定 candidate，5/5 success；四組各 Ran 98 tests |
| CI 方法統計 | Linux 3.12/3.13 各 98 PASS；Windows 3.12/3.13 各 95 PASS、3 SKIP methods（各 17 skip events，包含 14 subTest，缺 libarchive）；386 PASS / 0 FAIL / 6 SKIP methods；新增 13 Shader methods ×4 = 52/52 PASS |
| 原始基準 | [baseline.md](baseline.md)，歷史匯入 18 合成 PASS；下方保留 XC2-004 初始手冊及矩陣 |

證據分類：VERIFIED_CI（實際 GitHub CI 結果）、VERIFIED_SYNTHETIC（合成資料）、OWNER_REPORTED（原始 Owner 現場回執及 Planner 採認，非 QA 代理獨立重演）、CODE_INSPECTED（程式契約）、NOT_VERIFIED（未取得證據）。本輪現場採 PASS / FAIL / NOT_RUN / N/A；未提供表示 NOT_VERIFIED，不假設已執行或通過。N/A 僅用確實不適用（例如 GUI 無 CLI RC 或無附件）；預期拒絕不等於相容 PASS。

## XC2-010：已核准能力及未驗證限制

| 能力 | 目前證據與限制 |
|---|---|
| legacy identity | #11 A / [獨立 AC-009-1～3 PASS](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/11#issuecomment-7668136193)，同 count/index/subset、精確唯一 donor、獨立資料完整性測試；既有流程成功只表示接受條件通過，不證明語義等同 |
| 不同 count、非 identity、未證重映射 | 仍拒絕；B1 未實作，條件式擴充、非 v0.1.0 阻擋。不承諾所有 Shader、多樣態映射或其他 donor |
| ZIP/7z/folder 封裝 | #7/#30，單一合法來源根及允許的 base/DLC Title wrapper；輸出唯一具名根、mod.json/romfs/合法附件。兩 DLC ZIP 具 Owner 現場封裝/轉換/匯入證據；Windows 直接 7z/乾淨系統仍未驗 |
| 附件 | 合法被動附件 bytes/大小寫/Unicode/相對路徑保留，原 B01 歷史現場 PASS；ZIP-A/B 附件未提供；既有作者 mod.json、未知或控制區域資源拒絕 |
| stock 與版本 | 固定 3.0.1 / Build ID、exact logical path，loose 優先、archive raw/XBC1 合成有證據；三樣本 archive 為 Owner 回報，實際 subtype/slot counts 未提供；無 DLC 專用 donor namespace |
| CLI／GUI／發布 | 單件 CLI/GUI；RC0/1/2 與 reason_code、publication_state、report_state、恢復結果；ZIP/report no-replace 各自發布。GUI 無 CLI RC/獨立 report；現場僅已有 GUI 證據，非完整 Windows CLI/GUI 矩陣 |
| 遊戲內 | B01 歷史 PASS；兩 DLC NOT_RUN。靜態轉換及 Launcher 匯入不能替代效果 |
| Portable/實體 NS2/其他資源 | #17/#18 Windows x64 EXE、乾淨環境及發行驗收未完成；不承諾實體 NS2；ARC/SAR1 條件式，UI/音效/地圖/BDAT/Cheats 等延後 |

## XC2-010：三樣本 Owner 證據（歷史實測與本輪適用性分列）

| 樣本／實測候選 | 輸入/參照 | Analyze | Convert | 解壓 | 附件 | Launcher | in-game |
|---|---|---|---|---|---|---|---|
| B01；`29982b86aa234a929bf7e63b46ef52563e0a5e0948fdd2a5fd17540a5b4e7b09` | ZIP/archive | 未提供 | PASS | PASS（與附件共用回執） | PASS | PASS | PASS |
| ZIP-A；`288d557b0fd91c00bacf10df3731304123397ddfdd5db3be7705fa8bf9f4079f` | ZIP/archive | PASS | PASS | PASS | 未提供 | PASS | NOT_RUN |
| ZIP-B；`288d557b0fd91c00bacf10df3731304123397ddfdd5db3be7705fa8bf9f4079f` | ZIP/archive | PASS | PASS | PASS | 未提供 | PASS | NOT_RUN |

- B01 [原回執](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/7#issuecomment-7653208842) 已採認 #7/#5；Windows 版本、Analyze、實際 donor subtype、RC、實際 --version/observed Build ID 等未提供。原成功案例作歷史 Owner PASS，**本次固定候選正常操作及重現均 NOT_RUN**，不因歷史 PASS 自動改為新版 PASS。
- ZIP-A/B [原回執](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/30#issuecomment-7667336517)／[#12 採收](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/12#issuecomment-7667339699)：Windows 11 26H2、Recomp/目標 3.0.1、GUI；實際 --version、RC、個別 donor subtype/slot count/附件未提供。當時自然遊戲進度尚不能觀察效果；兩個 in-game 都 NOT_RUN。
- [候選 compare](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/compare/288d557b0fd91c00bacf10df3731304123397ddfdd5db3be7705fa8bf9f4079f...ff8e292200093574bae82756f3f1e0c52f035556d50eff9995cb0fabd125d8b9) 已原生核對 ahead=3、behind=0，唯一新增 tests/test_shader_mapping.py（449 行），所有產品和原操作介面不變。依核准 R2，ZIP-A/B 各四階段既有 PASS 可重用（8 項），來源仍是上述實測候選；不寫成最新候選親測，不重做兩次轉換。若原成品保留，直接在可觀察時測各自 in-game；若條件改變，只補必要操作並記實際候選。
- 三個樣本不代表全部 Mod 或 DLC 相容；未取得實際效果不等於失敗或通過。現有成功轉換未提供觸發 B1 的證據，B1 非首版阻擋；如有新不相容按階段分流，不推定 Shader 原因。

## XC2-010：精簡 Owner 回執（貼 #12）

請依 [現行操作手冊](local-qa.md) 完成一次 B01 正常操作。以下為待填欄位，不代表已經通過。只回匿名結果，未提供/未測明示；不要上傳 Mod、NSO、遊戲資產、Shader、截圖、完整日誌、資產雜湊或私有路徑。

```text
TASK_ID=XC2-010-LOCAL-QA-R1
EVIDENCE_SOURCE=OWNER_REPORTED
CANDIDATE=ff8e292200093574bae82756f3f1e0c52f035556d50eff9995cb0fabd125d8b9
ACTUAL_COMMIT_OR_TOOL_PACKAGE=
TOOL_VERSION=
WINDOWS_VERSION_AND_ARCH=
PYTHON_VERSION=（如可取得）
RECOMP_TARGET_VERSION=3.0.1（請確認）
MAIN_ROMFS_SAME_DUMP=YES / NO / UNKNOWN
B01_ORIGINAL_CASE=YES / NO / UNAVAILABLE
B01_INPUT=ZIP（實際填寫）
B01_STOCK=archive（實際填寫）
B01_ANALYZE=NOT_RUN
B01_CONVERT=NOT_RUN
B01_EXTRACT=NOT_RUN
B01_ATTACHMENT=NOT_RUN / N/A
B01_LAUNCHER=NOT_RUN
B01_IN_GAME=NOT_RUN
B01_ORIGINAL_PATH_REPRODUCED=NOT_RUN
B01_NOTE_OR_FAILURE_STAGE=
ZIP_A_OUTPUT_SOURCE_CANDIDATE=288d557b0fd91c00bacf10df3731304123397ddfdd5db3be7705fa8bf9f4079f（實際使用成品來源）
ZIP_A_IN_GAME=NOT_RUN
ZIP_A_NOTE=
ZIP_B_OUTPUT_SOURCE_CANDIDATE=288d557b0fd91c00bacf10df3731304123397ddfdd5db3be7705fa8bf9f4079f（實際使用成品來源）
ZIP_B_IN_GAME=NOT_RUN
ZIP_B_NOTE=
LIMITATIONS=
```

若失敗或無法觀察，補 stage/匿名 reason、可取得 RC、donor 類型與 exact 命中、必要 counts/identity 或載入/畫面摘要；GUI 無 RC，未提供的欄位不用為此重跑。若使用原成功的兩 DLC 成品，只補效果或未測原因，不重複 Analyze/Convert/解壓/匯入。若發行前仍不可觀察，依核准範圍由 Owner 裁決可宣告支援的限制；#12 不因文件更新自動完成，#17/#18 實際 EXE、離線及發行驗收不被取消。

---

**以下全文為歷史 XC2-004 基準矩陣及模板，原文保留。** 僅反映當初 54e04128… 文件交付時的狀態；#5 已結案，舊欄位、待測及待實作描述不應當成現行結果。請使用上方 XC2-010 回執。

# 相容性基準矩陣及匿名本機 QA 回執（XC2-004）

依 [#5](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/5) 建立；操作見 [local-qa.md](local-qa.md)。此為可更新的驗收模板與目前證據分類，不是全產品相容性宣告、發行核准或第二套進度追蹤。當前工作包狀態以 Issue #5／#1 為準。

## 1. 證據身分

| 項目 | 已知值／證據 |
|---|---|
| 原始基準 | [XC2-001 #2](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/2) CLOSED；commit `208cb8ee8cde65ab4b9cdd88fe561d78e1e26937ebe109e2d2b556f1efdef6a7` |
| 手冊依據 | 已合併 main `54e04128e7bc82f8d995629b3b96abf3f802ee59f44ab4957d72253f0abe344a`；未將 #23/#24 尚未合併的差異算進現有程式 |
| 工具 | `0.1.0-alpha.1`（非正式發布） |
| 目標 | XC2 NS2 Recomp 3.0.1；預期 Build ID `8BEF68ED1EEBC24BF7278040E63B83F6E417E2E2` |
| 歷史合成證據 | [baseline.md](baseline.md)：Linux Python 3.13.5，18 PASS / 0 FAIL / 0 SKIP；[已合併 main CI](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/actions/runs/48972672009) 的既有四組回歸由 #4 結案紀錄記載成功；本文件不把歷史結果當本次現場執行 |
| 原真實案例 | Owner 已回報轉換成功（#2），具體來源類型、工具環境與完整遊戲內效果未提供／未獨立驗證 |
| 現場資料 | 尚未收到本工作包 Windows/真實遊戲回執；全部實際驗收欄預設 NOT_TESTED |

證據來源分類：VERIFIED_SYNTHETIC（合法合成測試），VERIFIED_CI（實際查核之 CI），OWNER_REPORTED（Owner 現場摘要，非代理獨立重演），CODE_INSPECTED（靜態程式契約，不是執行證據），NOT_VERIFIED（未驗證）。狀態採 PASS／FAIL／NOT_TESTED／BLOCKED／N/A；N/A 僅用於介面確實不提供的欄位或不適用條件，不得拿來替代未測。只有已執行的個別案例可填 PASS。未能確定實際 stock 來源時，使用 mixed/unknown，不猜測 raw/XBC1。

## 2. 基準能力與限制

| 項目 | 目前已知的證據 | Windows／真實案例狀態 |
|---|---|---|
| 來源 ZIP / folder | CODE_INSPECTED；基準合成測試涵蓋 ZIP 檢查及模型配對 | NOT_TESTED |
| 直接 7z | CODE_INSPECTED：需本機 libarchive；手動解包後為 folder 路徑，不等同直接 7z 支援通過 | NOT_TESTED |
| 版本／Build ID | CODE_INSPECTED：NSO0、指定 Build ID；合成錯誤版本拒絕 | NOT_TESTED；實際值待 Owner 核對 |
| stock loose | CODE_INSPECTED：完全相同邏輯路徑，優先 loose | NOT_TESTED |
| stock archive raw | VERIFIED_SYNTHETIC：基準 test_archived_raw | NOT_TESTED |
| stock archive XBC1 | VERIFIED_SYNTHETIC：基準 test_archived_zlib 與 test_package_and_no_replace | NOT_TESTED |
| 保守同索引模型配對 | VERIFIED_SYNTHETIC：基準轉換及不相容名稱／數量負例；原真實成功僅 OWNER_REPORTED | NOT_TESTED（原案例重現待回執） |
| CLI / 靜態 ZIP | VERIFIED_SYNTHETIC：模型及封包函式；CLI 參數經 CODE_INSPECTED | NOT_TESTED（Windows CLI） |
| GUI | CODE_INSPECTED：Tkinter 單件原型；非視窗環境的檢查不構成 GUI 驗收 | NOT_TESTED |
| Recomp 匯入與 in-game | 不由靜態轉換或 CI 證明 | NOT_TESTED |
| no-replace / 缺參照拒絕 | VERIFIED_SYNTHETIC：基準合成正反例；報告 I/O 失敗可能保留已發布 ZIP | NOT_TESTED（可選 Windows 負例） |
| 附件 bytes/path 與具名 Mod 根 | alpha.1 未支援，#7 XC2-019 待實作；平面 ZIP 不等同新契約 | N/A（後續工作包） |
| Windows x64 獨立 EXE | 尚未交付，#17/#18 | N/A（本工作不是 Portable 驗收） |
| 多樣態 shader、不同數量／重排序 | alpha.1 不支援，後續 #10/#11/#12 | N/A（本基準） |
| ARC/SAR1 | 條件式，未確證必要外觀相依前不承諾 | N/A（本基準） |
| UI、音效、地圖、BDAT、Cheats、其他資源 | 延後／不在首版範圍 | N/A |
| 實體 NS2 | 不承諾 | N/A |

## 3. Windows 回執模板（複製填寫至 Issue #5）

只貼去識別化的摘要，不上傳資產、截圖、完整 JSON、真實路徑、資源雜湊、帳號或敏感日誌。工具的 commit／發行封包 SHA-256 及預期／讀到的目標 Build ID 是本工作包允許的版本識別；不要貼其他 NSO/Mod/遊戲資源雜湊。個別 ZIP/成員雜湊比較只回報相同／不同；使用匿名 B01/B02 等，不填原 Mod 名稱、原檔名或場景細節中的敏感資訊。

```text
ROLE_ID=QA (Owner 本機回執)
TASK_ID=XC2-004-LOCAL-QA-R1
DATE=
CASE_ID=B01
ORIGINAL_SUCCESS_CASE=YES / NO / UNKNOWN
ORIGINAL_SUCCESS_REPRODUCED=NOT_TESTED
EVIDENCE_SOURCE=OWNER_REPORTED
TOOL_VERSION=
TOOL_COMMIT_OR_TOOL_PACKAGE_SHA256=
SOURCE_TREE_CLEAN=YES / NO / UNKNOWN / N/A
WINDOWS_VERSION_AND_ARCH=
PYTHON_VERSION=
TKINTER_VERSION=
SOURCE_KIND=ZIP / FOLDER / 7Z_DIRECT / 7Z_MANUAL_TO_FOLDER
LIBARCHIVE_AVAILABLE=YES / NO / UNKNOWN / N/A
TARGET_RECOMP_VERSION=
TARGET_GAME_VERSION=
EXPECTED_BUILD_ID=8BEF68ED1EEBC24BF7278040E63B83F6E417E2E2
OBSERVED_BUILD_ID=NOT_TESTED
NSO0_CHECK=NOT_TESTED
BUILD_ID_MATCH=NOT_TESTED
MAIN_ROMFS_SAME_DUMP=YES / NO / UNKNOWN (Owner 確認)
SYNTHETIC_REGRESSION=NOT_TESTED (RC / PASS / FAIL / SKIP)
LIMITATIONS=
```

對同一案例每種已執行的介面及參照根填一列。以下都是模板初始值；同一個 B01 用不同參照或 CLI/GUI 各產生不同的新 ZIP。Analyze 不讀 stock，可只填一次 CLI 與一次 GUI，之後在轉換列引用該次分析。缺少任何合法來源類型直接標示 NOT_TESTED／BLOCKED 及原因，不要求為了填滿表格另找資產。

| ID | 介面／操作 | 參照 | RC | Pair 狀態／數量 | ZIP／報告存在 | CRC／成員／metadata | 靜態結果 |
|---|---|---|---|---|---|---|---|
| B01-A | CLI Analyze | N/A | NOT_TESTED | NOT_TESTED | ZIP N/A／報告 NOT_TESTED | N/A | N/A |
| B01-L | CLI Convert | loose | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED |
| B01-R | CLI Convert | archive（raw/XBC1/unknown） | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED |
| B01-GA | GUI Analyze | N/A | N/A | NOT_TESTED | N/A | N/A | N/A |
| B01-GL | GUI Convert | loose | N/A | NOT_TESTED | ZIP NOT_TESTED／報告 N/A | NOT_TESTED | NOT_TESTED |
| B01-GR | GUI Convert | archive（raw/XBC1/unknown） | N/A | NOT_TESTED | ZIP NOT_TESTED／報告 N/A | NOT_TESTED | NOT_TESTED |

對 mixed/unknown 另列，不併入獨立 archive/loose 通過。GUI 無 CLI RC、無獨立 JSON report；記錄視窗顯示的結果。GUI 是否啟動、Browse/Folder、Analyze/Convert、完成後按鈕恢復與視窗正常關閉，於下方備註分開記錄。Analyze 預期 MISSING_REFERENCE 不是 CONVERTED_STATIC；RC0 也不必然表示完成轉換。Static PASS 要求成功操作、全部模型配對 CONVERTED_STATIC、預期 ZIP 完整性／成員／metadata 合格、CLI 若指定 report 則可讀且狀態一致。CLI RC2 須檢查 ZIP/report 各自狀態，不能推定 ZIP 不存在。

| 來源列 ID | 無 Mod 基準可運行 | Recomp 匯入／路徑警告 | 單獨啟用／載入 | 模型、材質、貼圖、動作 | 重載／穩定性／日誌 | in-game 結果 |
|---|---|---|---|---|---|---|
| B01-L | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED |
| B01-R | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED |
| B01-GL | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED |
| B01-GR | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED |

若已確認不同介面的模型配對及 stock 來源相同，可引用實際進遊戲測過的來源列作補充關聯，但其他未實際匯入/觀察的列仍 NOT_TESTED，不自動複製 PASS。遊戲效果僅限該版本、該案例、已觀察的場景。

| 補充觀察 | 實際結果 |
|---|---|
| 原成功案例是否可重現（同一來源／條件） | NOT_TESTED；歷史僅 Owner 回報 |
| Windows GUI 啟動、選擇、分析、轉換、按鈕恢復、正常關閉 | NOT_TESTED |
| CLI/GUI 同來源同 stock 模型配對內容一致性（排除 mod.json name 差異） | NOT_TESTED |
| loose/archive 同一 stock 的模型配對內容一致性 | NOT_TESTED |
| CLI report 與 ZIP 成員雜湊本機對照 | NOT_TESTED |
| no-replace（本次 QA 自有輸出）RC、原 ZIP 不變、report 不產生 | NOT_TESTED（可選） |
| 原始來源與 stock 未修改（本機確認） | NOT_TESTED |
| 錯誤分類、重現步驟、限制（匿名） | 無現場回報 |

## 4. 採認與範圍

- 原成功路徑應優先重現，若無法取得原條件或尚無回執，明確保留 NOT_TESTED／未重現；若實際失敗，回報原因而不是降低通過標準。單純文件準備完成不等於 #5 結案。
- 合成測試、CI、Windows CLI、GUI、靜態輸出、Recomp 匯入及 in-game 效果各自採認，不互相替代。多樣本覆蓋依 #12，Portable x64 及完整發行依 #17/#18；#7 的後續封裝契約不能反向套用到 alpha.1。
- 對其他版本／候選，另建案例回執並記錄實際 commit、版本、變更與限制，不把同版本字串的舊結果直接套用。只有取得對應工作包證據、文件 PR 經 Owner 核准合併並依治理完成回填後，才考慮 #5 驗收／結案。
