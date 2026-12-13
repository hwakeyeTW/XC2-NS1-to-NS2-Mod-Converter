# Windows x64 Portable（XC2-016）

本文件描述工程候選，不是正式發行或已完成乾淨 Windows 驗收的承諾。版本沿用程式 VERSION；目標 Windows 10/11 x64（最低實際支援版本待 P3 確認）。

## 使用
從成功的 Portable build Actions artifact 取得內層 XC2-NS1-to-NS2-Mod-Converter_v..._win64.zip、SHA256SUMS.txt、對應源碼 ZIP 與驗證資訊。用 Get-FileHash -Algorithm SHA256 檢查 ZIP；完整解壓到獨立資料夾，不要拆走 _internal 或其中的 archive-runtime。直接雙擊 XC2ModConverter.exe。CLI 在終端執行 .\xc2mod.exe --help、--version、analyze、convert、batch，參數及 RC 與 README 原 CLI 相同。無需 Python、Tk、7-Zip、libarchive 安裝或 XC2_LIBARCHIVE/PATH 設定。GUI 設定仍只寫使用者 LOCALAPPDATA。合法自備遊戲資料、Mod 及獨立輸出資料夾；勿把輸出指定至來源或目標 dump，不覆蓋原成品。程式只做靜態轉換，不證成遊戲內相容。

## 建置
Windows x64 CPython 3.14.10（含 Tk），在 repo 根目錄以乾淨 venv 執行：

    python -m pip install --only-binary=:all: --require-hashes -r packaging/requirements-win64.txt
    python packaging/prepare_runtime.py build/portable-deps
    python packaging/build_portable.py build/portable-deps

build_portable.py 使用同一固定原始碼、PyInstaller spec、MSYS2 套件 lock；建置可連網，使用階段不連網。使用 git SHA-256 repo checkout 並核對 event SHA。CI 在來源 focused/full regression 後執行實際 EXE smoke，對解壓後 Unicode/空白路徑、ZIP/7z/folder、拒絕及 no-replace 驗證。成品內含兩個 EXE、私有 Python/Tk/runtime、libarchive DLL closure、LICENSE/NOTICE、第三方授權及 provenance；對應源碼 ZIP 隨同 artifact，非 runtime。無遊戲資料、測試輸出、工具安裝程式或完整 MSYS2。重新建置時以新 hash 識別，不宣稱 byte-for-byte reproducibility。Windows runner smoke 與乾淨 Windows P3 驗收分開。正式 Release 另依 #18 授權。
