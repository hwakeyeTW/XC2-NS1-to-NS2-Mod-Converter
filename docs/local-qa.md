# Windows 本機 QA — XC2-010 多樣本驗收（首版範圍 A）

**目前操作請使用本區。** 下方保留 XC2-004 的原始 alpha.1 歷史手冊；其平面 ZIP、舊報告及完整 CLI/GUI × loose/archive 矩陣不適用於本輪候選或 QA 精簡方案 A。

## XC2-010：固定候選及前提

- Candidate：`ff8e292200093574bae82756f3f1e0c52f035556d50eff9995cb0fabd125d8b9`；Tree：`2bef4aedd5ed2361aa220f63eaac634e7ead76676e1f7ce400146e93841e568c`；工具仍為 `0.1.0-alpha.1`（開發版本，非正式發布）。版本字串不等於來源 commit。
- 依 [正式派工](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/12#issuecomment-7668421702)、[R2](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/12#issuecomment-7662093774)／[Owner 核准](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/12#issuecomment-7662132841) 及 [#11 首版 A](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/11#issuecomment-7668410549)。只需原成功 B01 一次最新候選正常回歸；兩個 DLC 包裝樣本 ZIP-A/B 既有 Analyze/Convert/解壓/Launcher PASS 沿用，待可觀察時補 in-game。非本輪完整排列矩陣或負例重演。
- 核准的 Shader 範圍：NS1 WIMDO/WISMT 完整配對、NS2 同邏輯路徑唯一 exact donor、同 SPCH slot count、同 index、每個 Mod slot 有可辨識名稱且其集合為同索引 donor 的子集（legacy identity）。這是保守的靜態接受條件，不保證 Shader 語義或全部外觀效果。不同 count、非 identity/未證映射仍拒絕；B1 條件式擴充非 v0.1.0 阻擋項。
- 只使用自行合法取得的原版資料及一般非性化外觀/服裝 Mod，完全離線、來源唯讀、新輸出；不提交原版/Mod/Shader、截圖、完整報告、實際資產雜湊或私有路徑。原版 RomFS 與 exefs/main 必須由 Owner 確認同一 3.0.1 dump，工具無法證明整份 dump 一致。
- Windows 以目前 Python 3.12+（CI 3.12/3.13）及 Tkinter 原型操作；本輪是來源版而不是獨立 EXE。若已取得固定候選工具，在本機解壓/開啟該版本資料夾；不使用未知版本或覆蓋既有工具。直接 7z 需相容 libarchive（可設 XC2_LIBARCHIVE），手動解包改 folder 不等同直接 7z；本輪既有樣本為 ZIP，無須另做 7z/folder 測試。

在固定工具目錄開 PowerShell，記錄實際工具 commit（Git checkout 才可使用 git 命令；若是固定來源封包，記其來源 commit 及工具封包 SHA-256，如有）、Windows 版本與 Python：

```powershell
py -3 --version
py -3 xc2mod.py --version
# 若為 Git 工作目錄且已安裝 git：
git rev-parse HEAD
git status --short
```

預期版本仍是 0.1.0-alpha.1；若使用不同 commit 或本地修改版本，明示，不把它當固定候選。預期 NS2 Recomp/目標版本 3.0.1、NSO0、20-byte Build ID `8BEF68ED1EEBC24BF7278040E63B83F6E417E2E2`。Convert 會核對 NSO0 與完整 Build ID；Analyze 的 target_build_id 是預期值，並未讀取 main。若需本機唯讀核對，可選用歷史手冊的 3 節 Build ID 指令（不需額外提供原始 NSO）。記錄實際結果，不猜測觀測 ID。

## XC2-010：B01 一次正常操作

1. 選與 [B01 原成功回執](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/7#issuecomment-7653208842) 相同的原始 ZIP、日常 archive 參照（含 bf2.arh/bf2.ard 的 RomFS 根）及同一 dump 的 exefs/main。若另有 loose 檔優先被取用，應記 mixed/unknown 或實際 stock_source_type，不能以混合根冒充純 archive。沒有原案例就記未重現及原因，不以其他 Mod 冒充。不要移動或刪除來源。
2. 執行 `start_gui.cmd` 或 `py -3 gui.py`。NS1 Mod 選原 ZIP，按 Analyze，等視窗完成。至少一對完整模型、各 pair MISSING_REFERENCE 且 reference_checked=false、unsupported 為空才是正常 NS1 正例（附件可為 PRESERVE_ELIGIBLE）；這只表示基本配對，尚未查 donor。UNVERIFIED/FAILED/UNSUPPORTED 或其他錯誤須先記錄，不強迫 Convert。
3. NS2 RomFS 選原版參照根，NS2 exefs/main 選對應 main，Output ZIP 選新的、父目錄存在且支援 hard link 的本機 NTFS 目的地。按 Convert 一次，等完成。正常 GUI 轉換：所有 pair CONVERTED_STATIC、reference_checked=true、publication_state=PUBLISHED；有附件則 PRESERVED_UNCHANGED。GUI 是單件介面，以來源 stem 作 metadata name，無 CLI RC 或獨立 report；記 N/A，不假定 GUI 錯誤包含 CLI 的全部結構欄位。
4. 直接以本機解壓工具解壓至新資料夾，確認沒有錯誤，只有一個具名 Mod 根、內含 mod.json、romfs 與合法附件（有附件才核對）。mod.json 的 game=3.0.1，version=工具版本。檢查原預覽圖/說明等合法附件的原名、大小寫、Unicode、相對路徑及內容保留；如需確認 bytes 可本機比較，回執只填結果。不以 CRC OK 或檔名存在代替全部轉換驗證。
5. 在 Recomp Launcher 匯入，確認無路徑錯誤；單獨啟用 B01，進入能觀察該 Mod 的場景，檢查實際模型、服裝、材質/貼圖與載入結果，記匿名異常。匯入與遊戲內效果分開記錄；不可觀察則 NOT_RUN（原因），不視為 PASS。
6. 回報是否重現原成功路徑；不要求再以 CLI、loose、不同壓縮格式或錯誤 Build ID 重複。若失敗，保留來源及已存在輸出，按下節分流。所有後續尚未執行階段填 NOT_RUN。

現行封裝由 #7/#30 定義，合法來源可包含唯一具名 Mod 根及明確 romfs / Title wrapper（允許來源 ID 0100E95004038000、0100E95004039001，ASCII 大小寫不敏感）。輸出範例：

```text
Example/
  mod.json
  romfs/...
  Preview.PNG
  docs/...
```

根名按合法來源根或 basename 決定，不由 Output ZIP 檔名或 CLI --name 改寫；來源 Title wrapper 不保留為遊戲資源路徑。不得出現根外散檔或平面 mod.json；空目錄、容器時間戳與壓縮方法不保證保留。既有作者 mod.json、未知/遊戲控制區域資源、不安全路徑與歧義不自動清除或猜測。附件支援清單與限制見 [README.md](../README.md)。

## XC2-010：ZIP-A / ZIP-B 只補可觀察效果

保留 [原 #30 回執](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/30#issuecomment-7667336517) 所對應的既有匯入成品（實測候選 `288d557b0fd91c00bacf10df3731304123397ddfdd5db3be7705fa8bf9f4079f`）。至本輪固定候選只有新增 tests/test_shader_mapping.py，產品 bytes 未變；原四階段結果有效沿用，不改寫為新版親測。兩樣本都因遊戲進度不能觀察而 NOT_RUN。待自然遊戲進度到達可觀察場景，各自單獨啟用、觀察模型/材質/貼圖/載入及穩定性，再記 in-game PASS/FAIL/NOT_RUN 及實際成品來源候選。無須為 QA 強行推進進度或重複轉換。若成品不再可用或條件改變，只補必要操作並另記版本。未取得附件檢核、實際 donor subtype、slot count 不補寫為 PASS。

## XC2-010：可選 CLI 與診斷（不增加 Owner 測試負擔）

若日常以 CLI 操作或 GUI 失敗需要現有 reason_code，可使用與固定候選一致的單件命令。範例請替換成自己的合法本機路徑，所有目的地使用新檔名；ZIP 與 report 均需支援 hard link 的目的檔案系統。若已有 B01 正常 GUI 回執，無須再執行以下命令。

```powershell
$src = 'D:\Mods\Example.zip'
$stock = 'D:\XC2\dump\base\romfs'
$main = 'D:\XC2\dump\base\exefs\main'
$qa = Join-Path $env:TEMP ('XC2-QA-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $qa -ErrorAction Stop | Out-Null
$analysis = Join-Path $qa 'B01-analysis.json'
py -3 xc2mod.py analyze "$src" --report "$analysis"
$analyzeRC = $LASTEXITCODE
# 先核對分析合格才執行以下轉換
$zip = Join-Path $qa 'B01-convert.zip'
$report = Join-Path $qa 'B01-convert.json'
py -3 xc2mod.py convert "$src" --stock-romfs "$stock" --main "$main" --output "$zip" --report "$report" --name "QA B01"
$convertRC = $LASTEXITCODE
```

CLI RC0 仍須查實際 pairs 與 unsupported、RC1 為分析包含 FAILED/UNSUPPORTED、RC2 為輸入/轉換/發布等失敗。成功 CLI Convert：publication_state=PUBLISHED、指定 report 則 report_state=PUBLISHED；Analyze 為 publication_state=NOT_REQUESTED。RC2 時查 reason_code、publication_state、report_state；ZIP 已發布、report 未發布可由 stderr result 復原至新報告，保留已發布 ZIP，不盲目覆寫或重跑。兩個產物不構成跨檔原子交易。狀態描述本次發布，不表示同名檔案一定不存在。

如需唯讀 CRC 檢查，對自己的新 ZIP 執行：

```powershell
py -3 -c "import sys,zipfile; z=zipfile.ZipFile(sys.argv[1]); bad=z.testzip(); z.close(); print('CRC PASS' if bad is None else 'CRC FAIL'); sys.exit(0 if bad is None else 1)" "$zip"
$zipTestRC = $LASTEXITCODE
```

現行報告的 pairs.wimdo/wismt 是**邏輯路徑**；files.output_path 與 attachments.output_path 是包含 mod_root 的 ZIP 路徑。若做可選成員雜湊比對，模型使用 mod_root + '/' + pair 邏輯路徑對 output_wimdo_sha256/output_wismt_sha256，附件使用 output_path 比較 input_sha256/output_sha256 與實際 bytes。不要使用下方歷史平面 ZIP 的成員定位指令。僅回報一致與否，不上傳報告。

失敗按核准 R1/R2 分流：

| 階段 | 接續方式 |
|---|---|
| INVALID_MOD_ROOT／封裝 | #30 契約；區分其他 metadata、路徑或未知資源錯誤，不自動修改輸入 |
| 缺/歧義 exact donor、版本、REFERENCE_CHANGED | #9，確認合法本機參照，不能用 basename 或跨 donor 猜測 |
| UNSUPPORTED_FORMAT 的 count/index/subset 不相容 | 首版 A 預期拒絕；若有具體必要外觀需求才依 #11 觸發 B1 研究，不以拒絕當相容 PASS |
| DRSM/HCPS/WIMDO/非 Shader 或 ZIP/報告發布錯誤 | 按實際 reason/stage 分流；不推定都是 mapping 問題 |
| Launcher/game 不正常 | 記錄實際 stage、匿名 reason/載入與可觀察症狀；不預判 Shader 原因 |

必要時記現有 donor 類型、是否 exact 命中、匿名 Mod/stock slot count 及 identity 判斷；沒有就填未提供。新增診斷工具/介面須另核准。原始資源和輸出只留本機。

## XC2-010：回執

使用 [compatibility.md](compatibility.md) 的 XC2-010 精簡回執貼至 [Issue #12](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/12)。現場證據尚未取得者仍為 NOT_RUN/NOT_VERIFIED。文件交付不等於現場驗收結案。若發行前仍不能觀察 DLC 效果，交 Owner 依原發布條件裁決可宣告範圍；#17/#18 乾淨 Windows x64 EXE、7z/ZIP/folder 及成品驗收仍須完成，不新增重複 gate。

---

**以下全文為歷史 XC2-004 手冊，原文保留。** 僅適用歷史 main 54e04128…，不應當作現行候選操作步驟；#5 已結案。舊版平面 ZIP、舊 report 欄位及全排列模板已由上方現行區取代。

# Windows 本機 QA 基準操作手冊（XC2-004）

本手冊依 [#5](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/5) 與已結案的 [#2](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/2) 編寫。目標是重現原已成功的一般非性化外觀／服裝模型配對轉換，分開記錄靜態、Windows 操作與遊戲內效果。此文件不是實測完成報告；相容性矩陣及匿名回執見 [compatibility.md](compatibility.md)。

## 1. 基準與安全邊界

- 原始 alpha.1 匯入 commit：`208cb8ee8cde65ab4b9cdd88fe561d78e1e26937ebe109e2d2b556f1efdef6a7`；來源封包及歷史合成 18 PASS 見 [baseline.md](baseline.md)。
- 本手冊核對的 main：`54e04128e7bc82f8d995629b3b96abf3f802ee59f44ab4957d72253f0abe344a`，工具版本 `0.1.0-alpha.1`，目標 NS2 Recomp `3.0.1`，預期 20-byte Build ID `8BEF68ED1EEBC24BF7278040E63B83F6E417E2E2`。版本字串相同不代表程式碼相同，另記實際 commit 或原工具封包 SHA-256。
- 本手冊描述已合併的 alpha.1 行為。#6 / PR #23 尚未納入基準；不假定存在 reason_code、publication_state、report_state 或 recovery 等後續欄位。#7 XC2-019 的附件原樣保留與單一具名 Mod 根目錄仍待實作；EXE 由 #17/#18 驗收。後續候選須重新核對契約並另外記錄結果。
- 使用自行合法取得的原版資料及一般外觀 Mod；main 與 RomFS 必須由 Owner 確認來自同一份 3.0.1 dump。工具只核對 NSO0/Build ID 與使用到的參照，無法證明整份 dump 一致。
- 全程離線執行，不修改原版資料、來源 Mod 或已有輸出。請只在本機保留真實路徑、報告與輸出 ZIP；不要上傳或提交原始／轉換後資產、NSO、Shader、截圖、完整日誌、原版資源雜湊、私有路徑或帳號資訊。Issue #5 只接收匿名案例 ID、版本、分類及結果摘要。

## 2. Windows 前置檢查

使用 Windows x64、Python 3.12 或 3.13（工具要求 3.12+）、含 Tkinter 的 Python；ZIP/folder 不需第三方 Python 套件。7z 直接讀取須有本機相容 libarchive，若無，使用已安裝的 7-Zip 手動解包可信來源至獨立資料夾，保留原始封包；以 folder 方式測試，不算直接 7z 通過。不需另裝 Python 的 Windows EXE 尚未交付。

在工具程式目錄開啟 PowerShell，先確認使用正確的 Python 及版本。下列命令可在離線環境執行；若未提供 `py` 啟動器，使用已確認的同一 Python 直譯器（`python`）替換 `py -3`。不要自動下載依賴。

```powershell
[Environment]::Is64BitOperatingSystem
py -3 --version
py -3 xc2mod.py --version
py -3 xc2mod.py analyze --help
py -3 xc2mod.py convert --help
py -3 -c "import tkinter; print(tkinter.TkVersion)"
# 僅在 Git 工作目錄且 git 已安裝時
git rev-parse HEAD
git status --short
# 若使用原始工具 ZIP，改記其本機 SHA-256
# Get-FileHash -Algorithm SHA256 -LiteralPath 'D:\Tools\XC2_Mod_Converter_0.1.0-alpha.1.zip'
```

預期版本為 `0.1.0-alpha.1`；Git 工作目錄有修改時，不將其結果歸於乾淨 commit。若版本／參數不一致，先記錄實際版本，勿將不同候選混入同一驗收。Tkinter import 通過不等於 GUI 視窗已可用。

全量合成回歸（不使用遊戲資料）及可選針對性回歸：

```powershell
py -3 -m unittest discover -s tests -v
$testRC = $LASTEXITCODE
"Regression RC=$testRC"
py -3 -m unittest discover -s tests -v -k archived
$archiveTestRC = $LASTEXITCODE
py -3 -m unittest discover -s tests -v -k package_and_no_replace
$packageTestRC = $LASTEXITCODE
```

核對 unittest 的 Ran/OK/FAILED 與實際 RC，記錄 PASS/FAIL/SKIP 數量。核對基準為 18 項，後續候選依實際測試數，不固定為 18；archive 兩項與 package 一項只是既有合成測試，不能替代真實來源或遊戲內驗收。

## 3. 準備同一個原成功案例

優先選原先已成功轉換的一般外觀 Mod，以匿名 `B01` 代表。保留原始 ZIP/folder，應含完整 WIMDO/WISMT 模型配對；alpha.1 不接受額外預覽圖或說明等資源。若原案例包含額外資源而拒絕，照實記錄；不可刪除原始附件後宣稱重現同一原包。可另用獨立合法案例檢查受支援路徑。

分開設定兩類 stock 根目錄（如已具備，不要求重新解包或另製遊戲資料）：

| 來源 | 選擇方式 | 判定 |
|---|---|---|
| loose | 已有的原版解包 RomFS 根，具備該案例所有完全相同的邏輯相對路徑 | 確認所需參照皆是普通 loose 檔；不要選到其父目錄 |
| archive | 已有的原版 RomFS 根，包含 bf2.arh 及 bf2.ard | 先確認該根沒有同一案例的 loose 參照；兩檔皆存在才可測 archive |
| mixed/unknown | 兩者混合或不能確定 | 工具優先 loose；不得把混合根轉換成功算成獨立 archive PASS |

沒有某類合法資料就填 NOT_TESTED，不要求複製、上傳或提供資產；不同參照根須確保相同版本，不能以別的 Mod 作 stock。

設定以下範例變數，替換本機路徑；不需要上傳變數值。用新 NTFS 測試目錄，輸出及報告不得已存在，且不得與來源／stock 路徑重疊。alpha.1 ZIP 發布需 hard link，FAT/exFAT 或部分網路磁碟不適用。

```powershell
$src = 'D:\Mods\ModelMod.zip'
$main = 'D:\XC2\dump\base\exefs\main'
$stockLoose = 'D:\XC2\stock-loose'
$stockArchive = 'D:\XC2\dump\base\romfs'
$qa = Join-Path $env:TEMP ('XC2-QA-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $qa -ErrorAction Stop | Out-Null
```

選用實際存在且與 main 同版本的參照。下列命令僅在本機以唯讀方式檢查指定 main 的識別欄位，不輸出其他內容或修改檔案：

```powershell
py -3 -c "import sys; f=open(sys.argv[1],'rb'); h=f.read(96); f.close(); print('NSO0=',len(h)>=96 and h[:4]==b'NSO0'); print('Build ID=',h[64:84].hex().upper())" "$main"
$buildCheckRC = $LASTEXITCODE
```

只有讀取成功、NSO0=True、Build ID 完整吻合才繼續。注意 RC0 只表示上述讀取命令成功，不表示比對通過；分析報告的 `target_build_id` 是工具的預期常數，不是讀取結果。失配或無法確認來源版本就停止此案例，記錄 FAIL 或 BLOCKED。

## 4. Windows CLI：Analyze、Convert、輸出檢核

### 4.1 分析（同一來源做一次）

```powershell
$analysis = Join-Path $qa 'B01-analysis.json'
py -3 xc2mod.py analyze "$src" --report "$analysis"
$analyzeRC = $LASTEXITCODE
"Analyze RC=$analyzeRC"
```

使用新報告檔名。合格的 NS1 模型配對在 Analyze 應為 `MISSING_REFERENCE`、RC0，僅表示尚未比對 stock，並非成功轉換。`UNVERIFIED` 表示 NS2-like flags；即使 RC0 也不是可遷移證明。`FAILED`/`UNSUPPORTED` 或 RC1/RC2 先記錄並停止正常正例；不要猜測更改資源。可在本機查看 JSON 的 tool、target、pairs/status，完整報告不要貼上 Issue。

### 4.2 分別轉換 loose 與 archive

對每個已準備好的參照類型執行一次。以下兩次執行要使用各自存在的參照根，缺少其中之一便跳過對應命令，並在矩陣填 NOT_TESTED。來源、main、版本保持相同；兩次使用不同新目的地。

```powershell
$looseZip = Join-Path $qa 'B01-loose.zip'
$looseReport = Join-Path $qa 'B01-loose.json'
py -3 xc2mod.py convert "$src" --stock-romfs "$stockLoose" --main "$main" --output "$looseZip" --report "$looseReport" --name "QA B01"
$looseRC = $LASTEXITCODE
"Loose RC=$looseRC"

$archiveZip = Join-Path $qa 'B01-archive.zip'
$archiveReport = Join-Path $qa 'B01-archive.json'
py -3 xc2mod.py convert "$src" --stock-romfs "$stockArchive" --main "$main" --output "$archiveZip" --report "$archiveReport" --name "QA B01"
$archiveRC = $LASTEXITCODE
"Archive RC=$archiveRC"
```

正常成功須 RC0、ZIP 與報告均存在、報告所有 pair 均為 CONVERTED_STATIC。RC2 是輸入、轉換或發布錯誤；alpha.1 報告寫入失敗時 ZIP 可能已完整發布，須分別記錄 ZIP 與報告存在與否及檢核結果，勿直接重跑或刪除已有檔。失敗不能當成功，也不可依 RC2 一律斷言沒有 ZIP。

### 4.3 靜態 ZIP 檢核及 no-replace

只對已存在的結果做唯讀檢核。選擇實際測試的 ZIP/JSON；若兩種參照都測，分別執行。以下直接呼叫 `ZipFile.testzip()`，以 RC 及 CRC PASS/FAIL 判定完整性（避免 `-m zipfile -t` 在某些 CRC 錯誤下仍回傳 RC0）；另列成員與 mod.json，並對照 CLI 報告中的成員 SHA-256（僅在本機查看，不上傳輸出）。

```powershell
$zip = $looseZip
$report = $looseReport
py -3 -c "import sys,zipfile; z=zipfile.ZipFile(sys.argv[1]); bad=z.testzip(); z.close(); print('CRC PASS' if bad is None else 'CRC FAIL'); sys.exit(0 if bad is None else 1)" "$zip"
$zipTestRC = $LASTEXITCODE
py -3 -c "import sys,zipfile,json; z=zipfile.ZipFile(sys.argv[1]); print('Members:',z.namelist()); print('Metadata:',json.loads(z.read('mod.json'))); z.close()" "$zip"
$metaRC = $LASTEXITCODE
$r = Get-Content -LiteralPath "$report" -Raw -Encoding UTF8 | ConvertFrom-Json
$r.tool
$r.target
$r.pairs | Group-Object status | Select-Object Name, Count
# 僅對全部 pair 均 CONVERTED_STATIC 且 report/ZIP 均存在的 CLI 結果執行
py -3 -c "import sys,zipfile,json,hashlib; r=json.load(open(sys.argv[2],encoding='utf-8')); z=zipfile.ZipFile(sys.argv[1]); bad=[p[k] for p in r['pairs'] for k in ('wimdo','wismt') if hashlib.sha256(z.read(p[k])).hexdigest()!=p['output_'+k+'_sha256']]; z.close(); print('Hash mismatches:',len(bad)); sys.exit(1 if bad else 0)" "$zip" "$report"
$hashCheckRC = $LASTEXITCODE
```

對照來源所預期的完整模型配對，確認每對 WIMDO/WISMT 均存在、路徑可對應、無額外或遺漏成員、mod.json 位於 ZIP 根且 game=3.0.1、version 與工具一致。alpha.1 現行成員為根的 mod.json 與 romfs/...，不是 #7 尚未交付的單一具名根。ZIP CRC OK 只表示封包可讀；與全部配對狀態及預期結構一致才填 STATIC PASS。CLI report 成員雜湊檢查須 Hash mismatches: 0 且 RC0；讀取例外或不相符即 FAIL；不要公開這些實際資產雜湊。若兩種 stock 是同一原版內容，兩次配對輸出可在本機按 member 雜湊比較；不一致須保留觀察，不武斷宣稱等價。

可選 no-replace 檢查：僅針對本次 QA 自己生成且已確認成功的 ZIP，使用同一來源、main、原參照根及同一 output，再提供一個新 report 路徑；不要對真實既有重要輸出做負例。預期 RC2、原 ZIP 的 SHA-256 不變，新 report 不應產生。

```powershell
# 範例為 loose 成功案例；archive 成功者替換為對應變數
$before = (Get-FileHash -Algorithm SHA256 -LiteralPath "$looseZip").Hash
$retryReport = Join-Path $qa 'B01-retry.json'
py -3 xc2mod.py convert "$src" --stock-romfs "$stockLoose" --main "$main" --output "$looseZip" --report "$retryReport" --name "QA B01"
$retryRC = $LASTEXITCODE
$after = (Get-FileHash -Algorithm SHA256 -LiteralPath "$looseZip").Hash
"RC=$retryRC ZIP unchanged=$($before -eq $after) Report exists=$(Test-Path -LiteralPath $retryReport)"
```

測試缺參照／錯誤 Build ID／不完整配對等負例可採既有 unittest，不必修改真實遊戲資料或來源 Mod。保留結果及錯誤分類即可。

## 5. Windows GUI 實際操作

1. 在同一工具目錄雙擊 `start_gui.cmd`，或 PowerShell 執行 `py -3 gui.py`。確認視窗標題顯示 XC2 Mod Converter 0.1.0-alpha.1，視窗可操作；只做 import 或語法檢查不算 GUI PASS。
2. `NS1 Mod` 的 Browse 選 ZIP（或具備 libarchive 的 7z）；Folder 選來源資料夾。按 Analyze，等待 Processing locally... 結束，記錄 JSON 的 pair 狀態及按鈕恢復。正常 NS1 應為 MISSING_REFERENCE。
3. `NS2 RomFS` 選同案例已確認的 loose 或 archive 根，`NS2 exefs/main` 選同一 main，`Output ZIP` 選新檔（例如 QA 目錄內 B01-gui-loose.zip）。四欄齊備後按 Convert。若要測另一參照根，改 stock 與新輸出名，不覆寫。
4. 等待完成，確認 JSON 所有 pair CONVERTED_STATIC、無錯誤、視窗回應，兩按鈕恢復。GUI 以來源 stem 作 Mod name，沒有 CLI `--name` 欄位、沒有獨立 report 檔，且沒有每次操作的 CLI RC；記為 N/A。視窗內結果勿整份上傳。
5. 對 GUI 輸出做 `4.3` 的 ZIP CRC/成員/metadata 檢核（以視窗 JSON 代替 report）。如同一參照及來源的 CLI 結果可比對，檢查模型配對成員與內容雜湊一致；mod.json 的 name 可不同，不以整包 ZIP SHA 相同當必要條件。GUI 顯示完成但 ZIP 不完整不算 PASS。

## 6. Recomp 3.0.1 遊戲內驗收（Owner）

僅測已通過靜態檢核的單一新結果。確認 Recomp 及遊戲目標版本，保留原環境備份，先確認無 Mod 的基準可正常進入遊戲。在 Recomp 的 Mods 頁面匯入／選擇輸出 ZIP，記錄匯入是否成功及路徑或載入警告，單獨啟用該 Mod，避免其他 Mod 干擾。進入可觀察該角色／服裝的場景，檢查模型顯示、材質、貼圖、動作及明顯錯誤；離開場景或重新載入一次，退出後本機查看載入紀錄，最後停用測試 Mod。若無法觀察到目標效果或無法進入對應場景，填 NOT_TESTED/BLOCKED，不算通過。若匯入成功但顯示錯誤、崩潰或載入失敗，分別填對應 FAIL 與匿名症狀。

不要因 CONVERTED_STATIC、CRC OK 或匯入成功就判定遊戲內效果 PASS；不需要截圖、上傳 Mod 或修改遊戲檔案。只回報實際觀察、Recomp 版本及匿名案例 ID，不推論實體 NS2 或所有 Mod 兼容。測到回歸時保留本機原始證據，先回報 #5 並由 Planner 判斷後續修正。

## 7. 回執與後續

將 [compatibility.md](compatibility.md) 的回執模板複製到 Issue #5，填寫實際完成的列及各自證據層級。未測明示、失敗如實記錄，原已成功案例是否重現另列。此工作只建立 Windows 基準，不取代 #12 多樣本與 #17/#18 Portable/發行驗收。文件 PR 需 Owner 核准合併，現場證據及工作包驗收後才可結案。參照 [release.md](release.md)、[README.md](../README.md) 及 [AGENTS.md](../AGENTS.md)。
