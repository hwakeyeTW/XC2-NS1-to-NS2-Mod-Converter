# 發行與版本規範

本文件只定義發行基本契約；不等於發行授權。Owner 核准後才建立 Tag 或 Release。

## 1. 版本與來源

採 SemVer 風格：現行基準 `0.1.0-alpha.1`，後續 alpha/beta 以可用功能增量為主；首個正式版 v0.1.0 僅支援已驗證的外觀 Mod。版本與里程碑以 Issue #1、相應工作包最新決策為準；條件式 ARC/SAR1 未獲核准納入時、其他延後資源不阻擋發行。

Tag 使用 `v<version>`，確認目標 commit/tree、版本字串、變更說明及相依證據；基準 alpha.1 的來源見 [baseline.md](baseline.md)，其固定 commit 為 `208cb8ee8cde65ab4b9cdd88fe561d78e1e26937ebe109e2d2b556f1efdef6a7`。若另選候選版本，須明確記錄。預發布用 pre-release；正式發布另取 Owner 核准，不改寫已發行 Tag 或靜默覆蓋舊產物。

## 2. 最小驗收

- 核對當前候選及對應 Issue 驗收；執行 `python -m unittest discover -s tests -v` 與必要正反例。若 CI 已建立，核對 Windows/Linux 實際結果；未建立、未執行或未通過不得標為 PASS。
- 靜態轉換、CI、Windows CLI/GUI、Portable 與 in-game 效果分開記錄。真實遊戲資料只在合法自備的本機環境操作；以去識別化摘要記錄工具/目標版本、路徑來源類型、結果及限制，不上傳原始或轉換後資產。
- 首個正式版需通過 XC2-017：原已成功外觀路徑、不同合法外觀案例、必要映射正反例、附件逐檔 bytes/path、唯一具名 Mod 根 ZIP 與 Recomp 匯入、Windows 乾淨環境離線使用。不宣稱未驗證格式或實體 NS2 相容；不因延後資源未實作而阻擋。

## 3. 成品與依賴

Windows Portable 由 XC2-016 實作，目標為無 Python 的乾淨 Windows 可離線執行，包含受支持的 ZIP/7z/folder 操作。打包依賴的名稱、來源、固定版本與授權須可追溯；提供 GPL 對應完整原始碼、LICENSE、NOTICE 和必要第三方授權。CI/建置可依規格取得合法依賴，成品執行不需網路。

工具發行封裝（不是 Mod 輸出）建議名稱 `XC2-NS1-to-NS2-Mod-Converter_v<version>_win64.zip`；依實際支援的平台標明。附 SHA-256、使用說明、已支援功能/限制及來源連結；核對下載的成品雜湊。不得含遊戲 Dump、NSO、Shader、原始/轉換後 Mod、截圖、私有路徑或敏感日誌。

## 4. 放行及交接

依 [AGENTS.md](../AGENTS.md) 執行必要審查；Owner 明確核准候選後才建立指定 Tag/Release，讀回目標、發行內容與雜湊。回填工作包與總控重要恢復點。發現問題以後續修正版處置，不將未驗證或未完成項目描述成已通過。無須為每個 alpha 增量額外建立 Release。
