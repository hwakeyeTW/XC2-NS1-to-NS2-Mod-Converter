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
