# XC2 NS1 to NS2 Mod Converter

目前程式版本：`0.1.0-alpha.1`（開發基準，非正式發布）。

## 定位

將 Xenoblade Chronicles 2 的 NS1 外觀模組移植至 Nintendo Switch 2 Edition 3.0.1 的 Recomp 環境；Windows 優先，工具執行完全離線。針對一般合法服裝、模型資源的 WIMDO/WISMT 配對；不包含遊戲原始資料，也不包含附件內的模型或材質。不能宣稱支援實體 NS2 或全部模組。即使靜態驗證通過，仍須進遊戲確認效果。

### 已實作

- ZIP、資料夾及有本機 libarchive 時的 7z 讀取；不依照壓縮檔指定的路徑解包至磁碟。
- ZIP/7z/folder 共用單一 Mod 根判定及明確 Title wrapper 正規化；禁止相對逃逸、歧義、Windows 等價及檔案／目錄衝突、非一般檔案、大小超限等輸入。
- DRSM/XBC1/HCPS 與 DMXM Stream Header 分析、SHA-256 記錄。
- NS2 3.0.1 exefs/main 的 NSO0 Magic 與文件所列 20-byte Build ID 核對（不是完整遊戲資料真實性驗證）。
- 依完全相同的邏輯路徑自本機 RomFS loose files 或 bf2.arh/bf2.ard 取得 stock WISMT；拒絕不唯一的路徑。
- 保守的 Shader 移植：相同 SPCH slot 數量、每一 slot 均有可辨識名稱、NS1 名稱集合為 NS2 同索引名稱集合的子集。
- 重建 XBC1、更新 DRSM stream flags／entry／stream offsets、同步 WIMDO header、重新解壓驗證，保留非 Shader stream tail。
- XC2-019：有限被動附件原樣保留，輸出唯一具名 Mod 根（含 mod.json、romfs、附件及必要目錄 entries），逐項重讀路徑、CRC 與 bytes 後才 no-replace 發布。報告使用 CONVERTED_STATIC，不等於已實測可用。
- CLI 與繁體中文 Tkinter GUI（單件及批次操作）。

### 尚未實作／驗證

不同 Shader slot 數量、重排序 Shader slot、複雜命名重映射、ARC/SAR1、單一模型沒有配對 WISMT 的遷移、BDAT、ExeFS、金手指、其他資源類型、Windows 打包成 EXE 均不支援。現階段不做猜測或複製不相容資源。若某個項目不能確認，整包不轉換。

**封裝契約（XC2-019 開發候選）：** 只承諾經驗證的一般非性化角色外觀、服裝及必要相依資源。ARC/SAR1 視需求納入，其他資源格式延後。既有作者 mod.json、未知附件或遊戲載入區域一律明確拒絕；未實作 metadata 合併。

## 附件與 Mod 根目錄

- 明確一層具名 wrapper 保留原名；平面 ZIP/7z 使用來源 basename 去除最後一層副檔名，直接資料夾使用 basename。外層包住唯一具名內層時採內層名。只接受 `romfs`、`<Title ID>/romfs`、`contents/<Title ID>/romfs`、`atmosphere/contents/<Title ID>/romfs` 的明確結構，可位於一層具名 Mod 之下。XC2-020 的來源 Title ID 僅允許 `0100E95004038000` 與 `0100E95004039001`（ASCII 大小寫不敏感）。拒絕多根、多個 romfs、其他 Title ID（含同族 ID）、多餘 wrapper、根外資料及不安全名稱。
- 來源 Title wrapper 只供輸入封裝識別，輸出仍為標準 `<Mod root>/romfs/...`。目標固定為 XC2 NS2 Recomp 3.0.1，仍依完整 Build ID 及原精確 logical path 查找 stock donor；不新增 DLC 專屬 donor namespace 或宣稱實體 NS2／所有 DLC 資源相容。缺少或歧義 donor、格式及 Shader 不相容仍拒絕。
- 可攜名稱限制：每個路徑元件（含副檔名、Mod 根與各層父目錄）必須同時不超過 255 UTF-16 code units 及 255 UTF-8 bytes；原始、canonical、最終 ZIP 與重讀均驗證。超限拒絕（PATH_COMPONENT_TOO_LONG；ZIP 重讀失敗保留 ZIP_PUBLICATION_FAILED 外層分類），不截斷或改名。UTF-8 上限可能拒絕部分 Windows 可接受名稱；不保證完整路徑長度、MAX_PATH／long-path 設定或所有檔案系統／別名相容性。
- 保守碰撞判定使用 NFC、upper、casefold 產生比較鍵（不改寫實際名稱），可能較實際檔案系統嚴格。資料夾輸入不支援 hard-linked regular file；任一 16 位十六進位元件現行視為控制名稱，普通附件子目錄亦可能因此被拒，例如 docs/1234567890123456/README；不表示該目錄必然是遊戲控制資料。
- 遊戲與控制區域之外，PNG/JPG/JPEG/WebP/GIF/BMP、TXT/MD/PDF、無副檔名 README/LICENSE/NOTICE/COPYING/CHANGELOG 可原樣保留，含空檔；保留相對邏輯根的大小寫、Unicode、空白及子目錄，完全不執行或渲染。未知、可執行、腳本、巢狀封包及 romfs、exefs、cheats、exefs_patches、.ard、opts 等區域的未支援資源不視為附件。
- 至少一組完整 NS1 模型配對且所有項目通過才轉換。既有根層 mod.json（包括大小寫／目錄碰撞）停止並回報 METADATA_CONFLICT。--name 僅設定新 metadata 顯示名稱，與根名及 --output 無關。來源資料夾不得作為輸出或報告目的地。
- 例如 Example.zip 包含 Example/romfs/...、Example/Preview.PNG、Example/docs/說明.txt，輸出 ZIP 含 Example/、Example/mod.json、Example/romfs/...、Example/Preview.PNG、Example/docs/說明.txt 及所有必要父目錄 entries；不再產生平面 ZIP。空目錄、容器時間戳及壓縮方法不保留。報告為外部 JSON。
- 報告 mod_root 及 files 的 input_path、logical_path、output_path 分別描述原 entry、邏輯路徑、規劃輸出路徑（分析不代表實際發布）；pairs 只記模型，attachments、unsupported 分列。分析附件使用 PRESERVE_ELIGIBLE；ZIP 完整重讀並發布後才標記 PRESERVED_UNCHANGED，附 input_sha256/output_sha256 及 bytes。原樣複製不代表遊戲資源相容性。

同索引的名稱比對是保守的靜態啟發式檢查，不能證明 Shader 語義完全相同；程式無法確認使用者提供的 main 與 RomFS 是否取自同一份 Dump，應由使用者確保。ARH raw/XBC1 分支具合成測試證據；Owner 已回報真實轉換成功，但沒有提供使用分支與詳細環境，故不宣稱所有真實 archive 分支已通過。GUI 提供單件及循序批次操作；headless／CI 測試不等同實際 Windows 視窗驗收。

## 安裝（完全離線）

Windows x64 Portable 工程候選使用內附 Python/Tk 及私有 libarchive，解壓後執行 XC2ModConverter.exe 或 xc2mod.exe，不需另裝依賴；請參閱 [Portable 使用及建置說明](docs/install.md)。實際驗收及發布依 Issue #17/#18。

**下列為 Python 原始碼執行方式。** Python 3.12+。合成回歸 CI 涵蓋 Linux／Windows 的 Python 3.12/3.13；本機 GUI、實際遊戲內及 Portable 驗收另行進行。ZIP 與資料夾不需第三方 Python 套件。GUI 需要 Python 的 Tkinter。7z 需要系統已安裝的 libarchive 動態函式庫（Linux 常見）；Windows 可先使用本機 7-Zip 手動解包，再指定解包後的資料夾，或自行提供相容 libarchive DLL 路徑：`XC2_LIBARCHIVE`。不會自動下載任何依賴。

在解壓本工具後的目錄執行：

```powershell
py -3 xc2mod.py --version
py -3 xc2mod.py analyze "D:\Mods\Example.7z"
```

Windows 若沒有 libarchive，先手動將來源 7z 解包至資料夾，然後：

```powershell
py -3 xc2mod.py analyze "D:\Mods\Example" --report "D:\Mods\analysis.json"
```

## 轉換一般模型 Mod

1. 準備自己的 NS2 3.0.1 dump。`--stock-romfs` 指向含 `bf2.arh`、`bf2.ard` 的目錄，或包含完整原版邏輯資源路徑的本機解包目錄；`--main` 指向同一 dump 的 `exefs/main`。注意要用 3.0.1 原版資源而不是舊版或其他 Mod 的資源。
2. 分析來源後，若狀態為 MISSING_REFERENCE，表示來源格式通過基本配對檢查，但尚未比對 NS2 參照資料。
3. 使用 CLI 轉換（以下是一般模型 Mod 的範例路徑，需替換成自己的路徑）：

```powershell
py -3 xc2mod.py convert "D:\Mods\ModelMod.zip" --stock-romfs "D:\XC2\dump\base\romfs" --main "D:\XC2\dump\base\exefs\main" --output "D:\Mods\ModelMod-NS2.zip" --report "D:\Mods\ModelMod-NS2.json" --name "Model Mod"
```

Linux 將 `py -3` 換成 `python3`。輸出與報告的父目錄應存在；不覆寫現有檔案。ZIP 與 JSON 報告各自在其目的目錄準備完整暫存檔，再以同磁碟區 hard link 進行 no-replace 發布。兩個目的位置都需要支援 hard link 的本機檔案系統（例如 NTFS/ext4）；FAT/exFAT 等不支援時明確回報發布失敗。兩份檔案不是同一個跨檔案原子交易。

GUI：Windows 執行 `start_gui.cmd` 或 `py -3 gui.py`，Linux 執行 `python3 gui.py`。需要 Tkinter。選擇共用 NS2 RomFS、exefs/main 後，在「單件」頁選擇來源與新輸出 ZIP，使用「分析」或「轉換」（Analyze／Convert）。分析只需要來源；既有輸出不覆蓋。

### 批次 GUI（XC2-015）

- 「批次」頁可加入多個 ZIP／7z、逐個加入資料夾，以「上移／下移」調整明確順序，或移除／清空。選擇既存且合法的輸出目錄，再開始批次。沒有遞迴搜尋、自動改名或平行轉換；7z 仍需要上述 libarchive。
- 共用 XC2-014 Batch API：顯示目前項目、完成／失敗／未執行數、原 reason_code、完整 JSON 摘要及重根／復原資訊。工作中鎖定兩頁的輸入與開始按鈕。「安全取消」只在下一件開始前生效，當前件完整處理 ZIP／報告後才停止；未執行項目為 NOT_RUN，已發布成品保留。忙碌關窗須確認並等待 worker 完成；單件工作不強制中止。最後一件已完成則不虛報取消。
- 批次結束後可指定新 JSON 檔名（預設建議 batch-summary.json），手動匯出完整摘要到該批次原輸出目錄。若已存在、Windows 等價名稱衝突、輸出目錄身分已變或來源／stock／dump 安全檢查失敗，拒絕匯出；摘要仍可在 GUI 查看。保留原每件 ZIP／JSON，不自動另存摘要。
- 設定僅於本機記住最近選擇／使用的兩個目標路徑，UTF-8 JSON 欄位為 stock、main。Windows：`%LOCALAPPDATA%/XC2-Mod-Converter/settings.json`（無 LOCALAPPDATA 時使用使用者家目錄 AppData/Local）；其他平台：`$XDG_CONFIG_HOME/XC2-Mod-Converter/settings.json` 或 `~/.config/XC2-Mod-Converter/settings.json`。不保存來源佇列、報告或資產、不連網；設定損毀／不可寫或與受保護路徑衝突時提示並允許繼續；不覆蓋既存非設定格式的檔案。若要恢復記憶功能，可由使用者先移開損毀設定檔。請勿提交本機設定。
- headless／CI 可驗證狀態、取消邊界和合成資料轉換；實際 Windows 操作、直接 7z 及遊戲內效果需另行驗收。

## 批次轉換（XC2-014）

先建立獨立輸出目錄，明確列出各 ZIP、7z 或資料夾；依參數順序逐件轉換，不遞迴搜尋、不並行。每件沿用單件轉換的驗證、附件保留、no-replace 與 JSON 報告契約。

```powershell
py -3 xc2mod.py batch "D:\Mods\Mod A.zip" "D:\Mods\Mod B.7z" "D:\Mods\Mod C" --stock-romfs "D:\XC2\dump\base\romfs" --main "D:\XC2\dump\base\exefs\main" --output-dir "D:\Converted"
```

- `--output-dir` 必須是已存在且可發布 hard link 的合法目錄，位於所有本批來源資料夾及 stock RomFS／已識別的 dump 之外。不要在執行期間改動來源、參照、目的目錄或其別名。每件依確認的 `mod_root` 原名產生 `<mod_root>-NS2.zip` 及 `<mod_root>-NS2.json`；ZIP 內仍是原根，metadata 顯示名稱取同一根（等同單件 `--name <mod_root>`）。不截斷、不自動改名、不覆寫；同名／Windows 等價名稱或既有目的檔拒絕，即使首次取得根名的項目失敗也不轉讓該名稱。根名及碰撞提示不代表解壓時可混用。已明確列出的來源檔名即使尚不存在，也不能被前一件成品佔用。
- 同一 ReferenceContext 共用一次 lazy ARH 索引（全 loose 為零次）。一般單件輸入、格式、donor、目的衝突或發布錯誤會記錄並續辦；`REFERENCE_CHANGED` 或共同 context 失效停止後續，保留已發布成品，不自動改換 context。共通初始化／不安全目的目錄錯誤不開始轉換。每件成功後不保留大型 payload 或完整成功報告在摘要。
- 合法 batch 呼叫的 stdout 是單一 JSON summary：`total`、`completed`、`failed`、`not_run`、`rc`、`error`（共通原因或 null）、`duplicate_roots`（根名與 1-based 輸入序號）、`items`（原輸入順序）。各 item 有 `input`、`mod_root`、`output`、`report_path`（未知為 null）、`status`（COMPLETED／FAILED／NOT_RUN）、`rc`（0／2／null）、`reason`、`reason_code`、`publication_state`、`report_state`。目的路徑已知不代表已發布；狀態只描述本次執行。全部成功 RC0，任一失敗／未執行或共通錯誤 RC2。參數語法錯誤仍由 argparse 回報。
- 若 ZIP 已發布而報告或清理失敗，該 item 仍為 FAILED／RC2，保留 ZIP，摘要的 `recovery` 與 `result` 提供復原資訊；不能把既有同名檔案視為本次發布，也不要刪除 ZIP 後盲目重試。沒有整批交易或回滾。Batch 不代表已完成遊戲內驗收，Batch CLI 不提供取消或並行功能；GUI 的合作式安全取消不改變既有 CLI 契約。

## 結果狀態

| 狀態 | 含義 |
|---|---|
| MISSING_REFERENCE | 來源為有效 NS1 配對，但未完成目標比對 |
| UNVERIFIED | 看似 NS2 flags，未判定版本相容性 |
| CONVERTED_STATIC | 已完成 Shader 移植和輸出結構驗證，尚未遊戲內驗收 |
| PRESERVE_ELIGIBLE | 已識別有限被動附件，尚未發布 |
| PRESERVED_UNCHANGED | 已發布 ZIP 中的附件路徑及 bytes 重讀一致 |
| UNSUPPORTED | 第一版不支援此類資源 |
| FAILED | 配對、解析、版本、路徑或轉換驗證失敗 |

CLI exit code：0 = 指令完成（分析的 MISSING_REFERENCE 不表示已轉換）；1 = 分析含失敗/未支援項目；2 = 輸入、轉換或發布錯誤。既有命令列參數與 RC 不變。分析中的 MISSING_REFERENCE 保留原語意，reference_checked=false 表示尚未查找目標；實際找不到參照的轉換錯誤則由 stderr reason_code=MISSING_REFERENCE 識別。

### 錯誤分類與發布狀態

| reason_code | 含義 |
|---|---|
| MISSING_REFERENCE | 找不到完全相符的原版參照 |
| AMBIGUOUS_REFERENCE | 目標 archive 存在多個相符路徑，拒絕猜測 |
| MISSING_PAIR | 缺少配對資源 |
| UNSUPPORTED_FORMAT | 尚未支援的資源、來源格式或 Shader 配對 |
| INVALID_MOD_ROOT / METADATA_CONFLICT | 無法明確決定安全的唯一 Mod 根或既有 metadata 衝突 |
| OUTPUT_CONFLICT / REPORT_CONFLICT | 目的檔已存在或發布競爭，不覆寫 |
| ZIP_PUBLICATION_FAILED / REPORT_PUBLICATION_FAILED | ZIP／JSON 準備、驗證、發布或暫存清理錯誤 |

其他未細分錯誤以 FAILED 或階段錯誤碼回報，reason 保留具體原因。成功報告與 RC=2 stderr 增加 publication_state（ZIP）及 report_state（JSON）。各值為 NOT_REQUESTED、NOT_PUBLISHED、PUBLISHED，描述本次執行是否要求或成功發布，不代表同名檔案一定不存在。

若 ZIP 已發布而報告失敗，RC 仍為 2，但 publication_state=PUBLISHED、report_state=NOT_PUBLISHED，stderr 包含 output、recovery 及已計算的 result。請保留已通過靜態驗證的 ZIP，可從 result 保存報告到新檔；不要刪除或覆寫成品後盲目重試。若暫存清理在發布後失敗，對應發布狀態仍為 PUBLISHED。報告與 ZIP 都先完成準備再發布，不公開寫入一半的目的檔案；若目的檔競爭則保留其他寫入者的內容。CONVERTED_STATIC 仍不代表遊戲內驗收。

將成功產生的 ZIP 匯入 Recomp 的 Mods 頁面，檢查路徑警告並單獨啟用，確認畫面／材質等正常、退出後檢查 Mods 載入紀錄。原始資源請保留備份。

## 開發與驗收

```powershell
py -3 -m unittest discover -s tests -v
```

[初始基準紀錄](docs/baseline.md) 保存來源封包校驗值及 18 項合成測試摘要；原始分析報告、遊戲與 Mod 資料不提交。Owner 已確認真實遊戲資料可正常轉換；完整遊戲內效果、Windows GUI 和所有資源分支未獨立驗證。

CLI 核心為 `xc2mod.py`，Tkinter 入口為 `gui.py`，Windows 啟動器為 `start_gui.cmd`，合成測試位於 `tests/`。開發以小步交付為原則，詳見 [AGENTS.md](AGENTS.md) 與 [發行規範](docs/release.md)。正式任務與交接入口為 [Issue #1](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/1)；`tasks/plan.md`、`tasks/todo.md` 為 R4 歷史基準，不另維護進度。

參考來源及授權詳見 `NOTICE.md` 與 `LICENSE`。
