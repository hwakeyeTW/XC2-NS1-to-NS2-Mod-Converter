# XC2 NS1 to NS2 Mod Converter

目前程式版本：`0.1.0-alpha.1`（開發基準，非正式發布）。

## 定位

將 Xenoblade Chronicles 2 的 NS1 外觀模組移植至 Nintendo Switch 2 Edition 3.0.1 的 Recomp 環境；Windows 優先，工具執行完全離線。針對一般合法服裝、模型資源的 WIMDO/WISMT 配對；不包含遊戲原始資料，也不包含附件內的模型或材質。不能宣稱支援實體 NS2 或全部模組。即使靜態驗證通過，仍須進遊戲確認效果。

### 已實作

- ZIP、資料夾及有本機 libarchive 時的 7z 讀取；不依照壓縮檔指定的路徑解包至磁碟。
- Atmosphere/romfs 多層目錄正規化，禁止相對逃逸、重複路徑、非一般檔案、大小超限等輸入。
- DRSM/XBC1/HCPS 與 DMXM Stream Header 分析、SHA-256 記錄。
- NS2 3.0.1 exefs/main 的 NSO0 Magic 與文件所列 20-byte Build ID 核對（不是完整遊戲資料真實性驗證）。
- 依完全相同的邏輯路徑自本機 RomFS loose files 或 bf2.arh/bf2.ard 取得 stock WISMT；拒絕不唯一的路徑。
- 保守的 Shader 移植：相同 SPCH slot 數量、每一 slot 均有可辨識名稱、NS1 名稱集合為 NS2 同索引名稱集合的子集。
- 重建 XBC1、更新 DRSM stream flags／entry／stream offsets、同步 WIMDO header、重新解壓驗證，保留非 Shader stream tail。
- 產生含 mod.json 與 romfs 的平面 ZIP（alpha.1 現行格式）；全部配對成功才發布，拒絕覆寫已有輸出。報告使用 CONVERTED_STATIC，不等於已實測可用。
- CLI 與單件操作的 Tkinter GUI 原型。

### 尚未實作／驗證

不同 Shader slot 數量、重排序 Shader slot、複雜命名重映射、ARC/SAR1、單一模型沒有配對 WISMT 的遷移、BDAT、ExeFS、金手指、其他資源類型、批次 GUI、Windows 打包成 EXE 均不支援。現階段不做猜測或複製不相容資源。若某個項目不能確認，整包不轉換。

**已知封裝限制：** alpha.1 會拒絕包含預覽圖片或說明文件等額外資源的套件，輸出未保留具名 Mod 根目錄。後續 [XC2-019 / #7](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/7) 將修正附件原樣保留、路徑大小寫與單一具名 Mod 根目錄；目前仍未實作。v0.1.0 只承諾經驗證的一般非性化角色外觀、服裝及必要相依資源，ARC/SAR1 視需求納入，其他資源格式延後。

同索引的名稱比對是保守的靜態啟發式檢查，不能證明 Shader 語義完全相同；程式無法確認使用者提供的 main 與 RomFS 是否取自同一份 Dump，應由使用者確保。ARH raw/XBC1 分支具合成測試證據；Owner 已回報真實轉換成功，但沒有提供使用分支與詳細環境，故不宣稱所有真實 archive 分支已通過。GUI 僅具原型及語法檢查，尚無獨立視窗驗收紀錄。

## 安裝（完全離線）

Python 3.12+。目前在 Linux Python 3.13.5 驗證，Windows 尚未實測。ZIP 與資料夾不需第三方 Python 套件。GUI 需要 Python 的 Tkinter。7z 需要系統已安裝的 libarchive 動態函式庫（Linux 常見）；Windows 可先使用本機 7-Zip 手動解包，再指定解包後的資料夾，或自行提供相容 libarchive DLL 路徑：`XC2_LIBARCHIVE`。不會自動下載任何依賴。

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

Linux 將 `py -3` 換成 `python3`。輸出與報告的父目錄應存在；不覆寫現有檔案。ZIP 原子發布使用同磁碟區 hard link，因此輸出位置需為支援 hard link 的本機檔案系統（例如 NTFS/ext4），不建議 FAT/exFAT。

GUI：Windows 執行 `start_gui.cmd` 或 `py -3 gui.py`。Linux 執行 `python3 gui.py`。選擇來源、stock RomFS、main 和新輸出 ZIP，再按 Analyze 或 Convert。GUI 未在有視窗的環境測試。

## 結果狀態

| 狀態 | 含義 |
|---|---|
| MISSING_REFERENCE | 來源為有效 NS1 配對，但未完成目標比對 |
| UNVERIFIED | 看似 NS2 flags，未判定版本相容性 |
| CONVERTED_STATIC | 已完成 Shader 移植和輸出結構驗證，尚未遊戲內驗收 |
| UNSUPPORTED | 第一版不支援此類資源 |
| FAILED | 配對、解析、版本、路徑或轉換驗證失敗 |

CLI exit code：0 = 指令完成（分析的 MISSING_REFERENCE 不表示已轉換）；1 = 分析含失敗/未支援項目；2 = 輸入、轉換或發布錯誤。失敗不發布部分轉換的 ZIP。若 ZIP 已成功發布但另外指定的報告寫入因 I/O 錯誤失敗，ZIP 仍可能存在，請檢查 stderr。

將成功產生的 ZIP 匯入 Recomp 的 Mods 頁面，檢查路徑警告並單獨啟用，確認畫面／材質等正常、退出後檢查 Mods 載入紀錄。原始資源請保留備份。

## 開發與驗收

```powershell
py -3 -m unittest discover -s tests -v
```

[初始基準紀錄](docs/baseline.md) 保存來源封包校驗值及 18 項合成測試摘要；原始分析報告、遊戲與 Mod 資料不提交。Owner 已確認真實遊戲資料可正常轉換；完整遊戲內效果、Windows GUI 和所有資源分支未獨立驗證。

CLI 核心為 `xc2mod.py`，Tkinter 入口為 `gui.py`，Windows 啟動器為 `start_gui.cmd`，合成測試位於 `tests/`。開發以小步交付為原則，詳見 [AGENTS.md](AGENTS.md) 與 [發行規範](docs/release.md)。正式任務與交接入口為 [Issue #1](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/1)；`tasks/plan.md`、`tasks/todo.md` 為 R4 歷史基準，不另維護進度。

參考來源及授權詳見 `NOTICE.md` 與 `LICENSE`。
