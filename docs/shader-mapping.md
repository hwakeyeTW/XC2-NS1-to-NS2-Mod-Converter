# XC2-008 — Shader 多樣態研究與 XC2-009 建議規格 R1

- ROLE_ID: PROJECT_PLANNER / TASK_ID: XC2-008-RESEARCH-R1
- 狀態：研究成果；XC2-009 規格 **PROPOSED（未核准、未實作）**。本文件不代表工作包結案或產品相容性承諾。
- 正式來源：[研究計畫 R1](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/10#issuecomment-7656800800)、[核准](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/10#issuecomment-7656844570)、[派工](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/10#issuecomment-7656859478)、[XC2-006 結案](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/issues/8#issuecomment-7656849676)。
- 研究目標：保留目前正常外觀模型轉換，辨識少量與重排序 Shader 的可證明映射和拒絕邊界；僅合法公開程式、文件及人工合成示意。目標 NS2 Recomp 3.0.1，完全離線，不要求或攜帶遊戲資產。

## 1. 固定來源與證據等級

Repo ID 1493742836，研究 Base `ba33fd7fac6e9da260ca212949b7656a9091ced4d58bb91441f9af7fddfd437b`，Tree `9ed0e54c289907c964e26c2787723ee5b7086325bcf7430e22928cd935a0eaa3`，均經 GitHub 原生核對。#8 closed；#9/#10 可並行；#11 尚未解除相依。不使用 #9 開發中程式。

上游 commit `d51414e2e56a29e0c34b71480b549bc14b5c2b51`，root tree `ab10c62a7a4abf031407691c784b8a02b6f68c0b`，原生 commit/tree 一致；recursive tree 2,126 entries、truncated=false。沿用 [NOTICE.md](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/blob/ba33fd7fac6e9da260ca212949b7656a9091ced4d58bb91441f9af7fddfd437b/NOTICE.md)。LICENSE 與 vendored fefw-recomp/LICENSE blob 均為 `f288702d2fa16d3cdf0035b15a9fcbc552cd88e7`（GPL v3）；WISMT source/header 與相關 tests 為 GPL-3.0-or-later。未引入上游程式或新依賴。

| ID | 固定來源、blob（及定位） |
|---|---|
| L1 | [formats.py](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/blob/ba33fd7fac6e9da260ca212949b7656a9091ced4d58bb91441f9af7fddfd437b/xc2mod_core/formats.py) `8d70640e6044a23b3820a7a60c757f306a7d2e8a3a7da10f8f6cc9662ef88364`；parse_drsm、mx_offset、shader_names |
| L2 | [model.py](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/blob/ba33fd7fac6e9da260ca212949b7656a9091ced4d58bb91441f9af7fddfd437b/xc2mod_core/model.py) `7feac2a2a30c5e692f39f6ef708258c2c3a363820ecadf074348e675ba17ee09`；patch_pair |
| L3 | [xc2mod.py](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/blob/ba33fd7fac6e9da260ca212949b7656a9091ced4d58bb91441f9af7fddfd437b/xc2mod.py#L314-L370) `824cf731cbeb62d059a372a2f2699045338d05b3718d91d0e90a9115f5736a6f`；stock_file、inspect_mod、[convert](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/blob/ba33fd7fac6e9da260ca212949b7656a9091ced4d58bb91441f9af7fddfd437b/xc2mod.py#L443-L481)；[共用限制](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/blob/ba33fd7fac6e9da260ca212949b7656a9091ced4d58bb91441f9af7fddfd437b/xc2mod_core/__init__.py) |
| L4 | [test_converter.py](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/blob/ba33fd7fac6e9da260ca212949b7656a9091ced4d58bb91441f9af7fddfd437b/tests/test_converter.py#L15-L100) `1ee7920ea9fc64622ca9df4612c28c92c7886583608a0ecc17991919c9554ee3`；[固定 Base oracle](https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/blob/ba33fd7fac6e9da260ca212949b7656a9091ced4d58bb91441f9af7fddfd437b/tests/test_converter.py#L301-L352)、既有 CLI/封裝負例 |
| U1 | [wismt_patch.cpp](https://github.com/weile10000/xc2-ns2-recomp/blob/d51414e2e56a29e0c34b71480b549bc14b5c2b51/third_party/fefw-recomp/runtime/src/services/wismt_patch.cpp) `72a199857fb9f7ef1e896a63a3a7b0e065321f55`；L330–518、568–831 |
| U2 | [wismt_patch.h](https://github.com/weile10000/xc2-ns2-recomp/blob/d51414e2e56a29e0c34b71480b549bc14b5c2b51/third_party/fefw-recomp/runtime/src/services/wismt_patch.h) `3d7275857e6d10eb737cf26a38a00417c358a110`；L11–79 |
| U3 | [MODS.md](https://github.com/weile10000/xc2-ns2-recomp/blob/d51414e2e56a29e0c34b71480b549bc14b5c2b51/docs/MODS.md) `2f80244948670d2fd61498c1714385d4dbe9fd40`；L7–22、137–155 |
| U4 | [test_wismt_patch.cpp](https://github.com/weile10000/xc2-ns2-recomp/blob/d51414e2e56a29e0c34b71480b549bc14b5c2b51/xc2/tests/test_wismt_patch.cpp) `b3ef7a4d557ea55ee8f7f08bbff509dbe37f6ad4`；L157–211、213–401、403–474 |
| U5 | [test_wismt_patch.py](https://github.com/weile10000/xc2-ns2-recomp/blob/d51414e2e56a29e0c34b71480b549bc14b5c2b51/tools/tests/test_wismt_patch.py) `640bb1c1f1f819321aa3a979069fdefca5e5dc2a`；L18–64 |
| U6 | [fs_romfs.cpp](https://github.com/weile10000/xc2-ns2-recomp/blob/d51414e2e56a29e0c34b71480b549bc14b5c2b51/third_party/fefw-recomp/runtime/src/services/fs_romfs.cpp) `b8900b9414d5121eabd499030dcb3c8f25b6e2d0`；L617–646、730–747、1085–1101、1681–1705 |

證據分類：CODE_INSPECTED = 本次已讀固定公開/本專案程式；SYNTHETIC_GRAPH_CHECKED = 本次小型人工候選圖的獨立窮舉（非產品程式）；UPSTREAM_REPORTED = 上游註解描述的 loader/in-game 觀察，未取得遊戲或獨立重演；OWNER_REPORTED = 既有本機回執；INFERENCE = 根據上述資料的推論；NOT_VERIFIED = 未證實。U4/U5 是已定位及檢視的公開合成測試，不表示本次執行。未取得可合法直接驗證所有材質/Shader 語義的真實配對資料或完整反射格式規格；不把測試註解、fixture 或 importer 的宣告當成遊戲內驗收。

## 2. 現行與上游實際結構

### 2.1 現行 L1–L4

- DRSM magic/version = DRSM/10001，main offset 於 +0x0C；StreamHeader 0x1001，flags bits 0x30：Mod 必須全清、stock 必須全設。entry 20 bytes、stream 12 bytes；SPCH 必須位於 stream[0]，XBC1/zlib 解壓尺寸與邊界檢查。現行 entry/stream count 上限各 65,536，SPCH count 1..8192，stream0 解壓 64 MiB、一般讀取 256 MiB。
- HCPS +0x08 為 table offset T、+0x0C 為 count、+0x18 為 program pool base P、+0x1C 為 pool length L。L1 要求 T>=48、T+8*count<=P、P<P+L<=chunk size。以每 8 bytes row 的低 u32 為相對 offset，使用下一個 row（最後使用 pool end）劃定區間；全部嚴格遞增。高 32 bits 不讀取。正則掃描整段 bytes 得到去重、大小寫敏感的 g/v 大寫開頭、U_、s0..s99 類 token；並非完整反射/宣告解析。
- L2 僅當 m=n、每個 Mod slot 名稱集合非空且為同 index stock 集合子集時接受。直接移植完整 stock SPCH；不改材質引用，不改 program table 或重排實體程式。移植後重建 stream0 XBC1、對齊、entry/stream offsets，更新 DMXM（WIMDO）+0x24 指向的 StreamHeader 副本並重新核對。非 SPCH stream0 前後 bytes 與 stream1+ 原始尾端保持 Mod。這是現有已知可用的保守啟發式，**不是 Shader 語義證明**。
- L3 必須有相同邏輯路徑 stock，loose 優先，archive raw/XBC1；缺少、archive 路徑歧義各有既有錯誤；version_check 驗證 NSO0 及目標 Build ID。Analyze 不讀 stock，不能聲稱已映射；所有 pair 成功才封裝。#9 XC2-007 將提供 profile/context 與 donor provenance，#11 沿用核准結果而非複製或更改其契約。
- L4 合成正例驗證整段 donor、前後標記、後續 stream、WIMDO；不同名稱、超量、錯版本、缺參照、錯 header、截斷、封裝失敗有回歸。既有 test_fixed_base_payload_and_report 有固定模型/stream hash；#9 如核准報告新增欄位，使用 #9 採認的同版本報告 oracle，不能因新增合法欄位錯判，也不得擅改模型 oracle。

### 2.2 上游 U1–U6

| 已核實的程式行為 | 研究意義與限制 |
|---|---|
| U1 L330–391：依 HCPS count、8-byte row、pool range 掃描名稱；pool 長度無效會退回 chunk end；row 讀整個 u64，錯範圍停止，剩餘集合空。 | L1 對 pool/table 更嚴。不能引入 fallback 掃描 binary arena/const region，不能把部分解析當完整成功。 |
| U1 L396–417、658–683：同數量 census；strict=true 只有 mod_only 非零才走 best-match，strict=false 不做該拒絕。 | 空集合/部分失敗可能沒有 mod_only，故不證同 index 有效。L2 非空要求不得放寬。 |
| U1 L419–441、688–708：m<n 時先由左往右找第一個子集匹配，再嘗試 best-match。 | 可證存在保序解（若候選正確），不能證唯一；也不能由 m<n 推定實際 Mod 只刪除而未重排序。 |
| U1 L443–518：best-match 比較額外名稱數、未使用、距離；缺乏一般子集候選時另容許 U_Toon/gMatRim/gRimInf 至 U_Toon2 特例。 | 不是全域 injective matching；額外名稱數先於 used，甚至只有已使用候選也可選；平手選第一個。拒絕搬入此 fallback、猜測更名或距離排序。 |
| U1 L710–749：移植 stock SPCH，僅 count 及 active rows 改寫；row 註解為 {u32 blob_off,u16 id,u16 flags}，寫入低 32 bits，高半歸零，未使用 rows 留在原處。 | 靜態證明可保持 stock pool/arena/const 不搬移的 graft 形狀。高半欄位跨版本語義未獨立證實，不能直接推定任何高半都可清零。 |
| U1 L710–719：註解聲稱 loader 由 row 指向 blob，允許 alias/permute；SLCT+0x28 指向 binary arena（SPCH+0x28）；SLCT+0x30/+0x34 關聯 const 區（SPCH+0x20），不宜搬移程式；錯誤 identity 方案有畫面差異。 | UPSTREAM_REPORTED；支持保留整個 stock 內部布局的設計。沒有完整 SLCT、shader stage、binding、constant type/size 或材質使用的公開驗證契約。 |
| U1 L721–831、U2 L74–79：維持 SPCH slot 4096 alignment（原 size 整除時）、XBC1 16 alignment、修正表與 WIMDO header。 | 沿用本專案更嚴的 bounds、完整 source WIMDO header 相等與尾端驗證；不移植 runtime prefix-only 驗證降級。 |
| U3 目標版本與零遊戲資料原則；U6 runtime 有自選 donor、basename/base identity、第一個成功 donor 及失敗保留原檔的路徑。 | Runtime 政策不是本工具契約；不得將同 basename、跨模型 fallback、未轉換 NS1 或部分成功輸出引入。 |

U2 L59–68 的介面註解只列同數量/子序列，U1 實際另有重排序及特例；以固定 implementation 為行為證據。U1 同時有 rd64 offset 與 row 高半元資料的註解，兩者有解讀風險；L1 讀低 u32，不能以 U1 的 rd64 證實高半語義。

### 2.3 上游測試覆蓋與反證

- U4 L157–211：基本移植、尺寸縮減、offset shift、geo/lowtex 模式、NS2 Mod/不同數量負例。基本正例使用填充值而非完整有效 SPCH；因此不能採認為真實 shader 結構驗證。
- U4 L213–279：名稱 fixture 的 T=0x20、固定 program size 0x100、row offset、純字串，未設 pool length（依上游 fallback）及真實 SLCT/arena/const selector。與 L1 的 T>=0x30/有效 pool length 不同。不能直接拿該 fixture 當合法本工具資料或證明完整語義。
- U4 L300–372：四對五映射 [0,1,3,4]、缺候選/超量拒絕、vertex attribute 與 sampler 名稱可區分部分候選 [1,3]；只證合成字串/offset 期望。
- U4 L375–401：重排序重複簽名預期 [0,2,1]，但 [2,0,1] 同樣符合名稱集合及一對一；測試刻意驗證上游選擇偏好，不是唯一性。其實際遊戲案例註解屬 UPSTREAM_REPORTED。
- U4 L403–474/U5：WIMDO 同步、Adler 負例、額外 zlib 向量；wrapper 編譯 C++20 並執行合成測試。未在本次執行，沒有 PASS/FAIL 聲稱。固定 tree 已找到上述專用測試，未定位包含可獨立驗證跨版本材質/Shader 語義的合法公開 fixture；不聲稱全部其他測試都已讀完。

## 3. 映射模型、唯一性及證據門檻

令 m=Mod slot count、n=stock slot count，mod j 的非空 token 集 Mj，stock k 的 token 集 Sk。以 Mj⊆Sk 建立名稱候選邊 C(j,k)（只作必要條件；未核准任何更名）。同 index I(j)=j；保序映射 f(j)<f(j+1)；任意一對一映射 f 是從所有 Mod slots 到互異 stock slots 的全函數。m>n、空 Mod token、任一缺候選、零解或多解不進入新轉換路徑。stock 空名稱不可當通配符。

**候選唯一性不等於語義相容，也不等於實體引用安全。** 只有名稱集合，無法區分同名不同型別、binding、stage、陣列數、const layout、Shader 功能或材質變體；名稱也可能是 incidental bytes。token 集合丟掉重複及順序。不同 offset、相同 offset/size、SLCT 標記、相同 row id/flags 都不是已證實跨版本身份。

可驗證候選選擇（如後續證據足夠才啟用）：

1. 檢查輸入 stock/mod 的完整格式及來源，先建立原始物理 program ranges；每個候選除名稱必要條件外，必須有可重現且來源固定的結構/身份 witness（例如已驗證跨版本穩定的 program identity，或經公開結構定義驗證的 stage/binding/type/material slot 關聯）。不得假造欄位或把同名集合重新包裝為 witness。證據必須能排除具不同語義的候選，並說明可涵蓋的版本/模型形態。
2. 保序：同一候選圖可用由左/右求最早、最晚完整嚴格遞增映射；任一無解拒絕，兩者不同為多解。只有存在獨立可驗證「Mod 僅刪除 slots、保留相對順序」的證據才可把順序限制當前提；沒有此前提須檢查全部 injective maps，而非以優先保序忽略其它解。
3. 重排序：在完整候選圖尋找覆蓋全部 Mod slots 的一對一匹配；找到一解後，檢查任一已選邊移除是否仍存在完整匹配（有限規模的可驗證唯一性方法），或等價的交替路徑/環判定；也必須計入通往未使用 stock slot 的交替路徑。禁止 first/best/closest、重用或僅逐 slot 唯一檢查。不使用指數枚舉作產品算法。若後續實作候選搜尋，須有 deterministic work/memory bound；建議先提案 m*n<=1,048,576、累計 matching/比較工作上限（實作前定量核准）；超過直接拒絕、不降低標準、不影響既有 O(n) identity。研究中的小圖窮舉只是 oracle，不是此算法的實作或效能承諾。
4. 只有唯一且有足夠結構/身份證據的映射才有資格進入 graft；任何缺口保持 UNSUPPORTED_FORMAT。真實遊戲效果仍由 #12 驗收。現固定來源有 graft 結構依據及名稱候選案例，**尚不足以取得一般新映射的身份 witness**。不以 m<n、m=n 或上游曾顯示成功代替證據。

### 3.1 輸入解析與輸出 row 驗證必須分離

現行 shader_names 依下一個 active row 定界。若原 stock offsets [0,0x100,0x200] 選 [0,2]，輸出第一個範圍會誤含被跳過的 program；若選 [2,0] 則逆序直接失敗；count 減少時最後一列可能包含未選尾部。即使輸出 parse_drsm 成功，也不代表引用或名稱解析正確。

條件式 graft 設計：在未改寫 stock 上先驗證 T/P/L、每個原始 row 和物理 program span、arena/const 區段及已知 selector bounds；用原始 span map 驗證輸出 active rows 的指向。若 row 高半不為零、原始 rows alias/非單調、selector/區段無法可靠解碼或證明合法，**新映射拒絕**（不得把合法未知高半一概定義為損毀、或改變 legacy 已核准相容性）。對於證據已核准的 row layout，最小 graft 從原 stock bytes 複本改 +0x0C count 和 active 8-byte rows（初始僅高半為零的已證實形態；完整複製選定 row；非零另研究）。不得修改 stock table 剩餘 rows、header 其他欄位、pool、binary arena、const、padding；不得壓縮/裁切/搬移 pool 或引用，也不得改 Mod 的材質 slot indices。輸出 verifier 不對改寫後 row 重新用相鄰順序切片，而是驗證 count、row bytes、原 stock offset/span 與非白名單 bytes 完全相同。缺乏區段/selector 完整可驗證定義時，不發布新 graft。

## 4. 人工合成案例矩陣與獨立 oracle

A/B/C/X/Y/Z 表示相異合法 token（例如人工 gAa 等），AX 表示 {A,X}；索引 0-based。所有案例為人工抽象，不含真實遊戲 bytes。下列候選解以非空子集規則及不重用索引為準。本次用獨立小型窮舉所有 injective maps，再過濾嚴格遞增，得到 13 組候選圖結果；無 product algorithm、未運行二進位 fixture 或測試。實作測試 oracle 應固定下表預期，而非呼叫被測 matcher 產生期望。

| ID | Mod / stock | 保序解 / 全部一對一解（獨立預期） | R1 建議與證據 |
|---|---|---|---|
| M01 | A,B / AX,BX | 1:[0,1] / 1:[0,1] | legacy identity 靜態接受；L2/L4，語義未證 |
| M02 | A,C / AX,BX,CX | 1:[0,2] / 1:[0,2] | 唯一保序候選；U4 同形；缺身份 witness，R1 拒絕新轉換 |
| M03 | B,A / AX,BX | 0 / 1:[1,0] | 等量重排；graft 可描述，缺 witness 拒絕 |
| M04 | C,A / AX,BX,CX | 0 / 1:[2,0] | 少量重排；同上 |
| M05 | A / AX,AY | 2:[0],[1] / 2 同 | greedy 會選 [0]，歧義拒絕 |
| M06 | A,A / AX,AY | 1:[0,1] / 2:[0,1],[1,0] | 無獨立保序證據不能稱唯一；若原 identity 已接受，維持 legacy 路徑並標明非新映射證據，不自動擴張；新 remap 拒絕 |
| M07 | A,B / AB,AX | 0 / 1:[1,0] | 全域唯一不等於每列唯一；第一列多候選，逐列 greedy 可能錯；缺 witness 拒絕 |
| M08 | A,AB / AB,AC | 0 / 1:[1,0] | tightest/closest 可能先選 0 後重用 0；正確全域候選 [1,0]；缺 witness 拒絕 |
| M09 | A,B / BX,AB,AX | 0 / 3:[1,0],[2,0],[2,1] | 未用 stock slot 也是替代解來源；拒絕 |
| M10 | A,A / AX,BX | 0 / 0 | 每列有唯一候選但碰撞，不得重用；拒絕 |
| M11 | A,Z / AX,BX,CX | 0 / 0 | 缺參照 program；拒絕 |
| M12 | 空 / AX | 0 / 0 | 空集合非通配；拒絕 |
| M13 | A,B,C / AB,CX | 0 / 0 | m>n；拒絕 |

附加二進位/契約案例（設計 oracle，未執行；固定來源見 §1–2）：

| ID | 人工輸入及獨立預期 | 依據／拒絕原因 |
|---|---|---|
| S01 | U4 類 fixture：共有 uniforms，唯 stock[1] 有 vTex1、stock[3] 有 s2，Mod 要求兩者；候選 [1,3]。 | U4 L348–372；名稱更細仍不證 stage/type；未驗證 witness，不允許新 graft。 |
| S02 | 同名但假設不同 binding/type/variant，名稱候選唯一。 | 反例是邏輯示意，非已解碼遊戲欄位；證明名稱唯一不能推出語義；未知拒絕新路徑。 |
| S03 | 重複名、大小寫差異、名稱出現在 pool 後的 binary/const，或完整名稱不是宣告。 | L1/U1；不得大小寫折疊、用 chunk-end fallback 或把 incidental token 當證據；新路徑缺 witness 拒絕。 |
| S04 | 無效 HCPS、count=0/8193、截斷 header/table、T<48、table 與 pool 重疊、pool_len=0/越界。 | L1；拒絕，不允許 partial parse。用動態合成表大小測 8192 邊界，不直接重用 L4 固定 0x50 base。 |
| S05 | 原始 rows offset 重複/下降、offset 指向 pool 外、最後 span 空；高半不為零。 | L1 拒絕前四類；高半非零是未證欄位，不等於損毀；新路徑拒絕，legacy 不任意改。 |
| S06 | 合成 donor table T=0x30、P=0x60、3 rows offset [0,0x100,0x200]，L=0x300；每段有不同人工標記，arena/const 加 sentinel。選 [0,2] 或 [2,0]。 | 條件式 graft oracle：count=2；active row low32 分別 [0,0x200]/[0x200,0]；高半皆零；第三 row 與 P 之後所有 bytes 等 donor，chunk size 不變。原始物理 span 各 0x100；不得依改寫 table 算 span。R1 僅文檔/條件，不代表真實結構已證。 |
| S07 | donor row 指向無效 SLCT/arena/const selector、或未證欄位非零；name 集合正常。 | U1 L710–747 僅註解描述 loader，完整 bounds 未證；不得猜測；新路徑拒絕。 |
| S08 | 改 SPCH 大小後，原 stream0 prefix/suffix 與 later-stream bytes 使用不同標記；正/負 delta、4096 alignment 與非對齊。 | L2/U1；獨立預期見 §5.2；任何非白名單差異拒絕。 |
| S09 | SPCH 與其他 stream0 entry 重疊、壞 DRSM/XBC1、WIMDO header mismatch、尺寸/offset 溢出或超限。 | L1/L2；拒絕，不產生可發布 pair。覆蓋有效邊界及超限一單位。 |
| S10 | Mod pair 缺 WIMDO/WISMT，或 stock 缺失、歧義、錯版本/flags、不同邏輯路徑。 | L3/#9；原錯誤類別及查詢契約；無 basename 或替代 donor。 |
| S11 | 多 pair + 被動附件；一 pair 映射不確定；來源及既有 ZIP/report 標記。 | XC2-019/L3；無新 ZIP/成功報告，原來源/既有輸出不變；不得只發布成功 pair。 |
| S12 | 兩個實體 program 有同一 signature，或 Mod 高半 row metadata 未知而名稱唯一。 | U1/U4；拒絕新映射，不以 row ID/名稱/距離強行裁決；原 identity 政策分開。 |

## 5. XC2-009 最小實作規格建議（待採認及 Owner 核准）

### 5.1 範圍選擇

**推薦方案 A（目前可交付）：保持 legacy identity，強化不確定/不同數量/重排序的拒絕邊界與獨立合成 oracle；不啟用未有充分 witness 的新映射。** 不是宣稱 XC2-009 原始兩種新能力已交付。#11 若採 A，總控及 Owner 必須明確核准此縮限及 AC；先確認 #9 的最終契約，依結果決定最小程式差異是否必要。現有拒絕已滿足者以 regression 證明即可，不為形式重寫 matcher、不新增未被使用的 rewriter/graph engine。保持正常既有同數量/同索引（包括原可用重複 token/slot 名稱形態）的原 bytes、公開 signature、錯誤/RC 及報告語義；確定損毀而非未知格式可在核准範圍加檢查，任何會改變原成功路徑的額外拒絕須明列及採認。缺證據的新路徑全部 fail-closed。

**條件式方案 B（新映射）：** 只有新增可合法、固定、可重現的結構/身份 witness 與可驗證 selector/row 契約後，才依 §3、§3.1 實作唯一保序/重排與 graft，並對具體允許形態、budget、正反例提出可核准規格；不得用測試專用假 identity 或人工 slot map 作產品放行。可分別批准保序或重排，沒有必要為同時交付兩者降低證據門檻。僅在 Owner 核准 B 後加入真實正向新映射測試；若條件尚未成立則維持 A 或由 Owner 保留 #11 待研究。條件研究不擅自建立新工作包或更改首版相依。

不採上游完整 greedy/best-match、更名、strict=false、跨 donor fallback、允許 alias、搬移/裁切 stock body 或修改 Mod 材質等替代。這些方案可提高表面轉換率，卻無法以現有證據排除錯誤 program 或破壞資源。

### 5.2 不變量（A 適用 legacy；B 僅在核准後適用新路徑）

- Stock 為 XC2-007 核准的同 logical path、同 3.0.1 dump context，Build ID `8BEF68ED1EEBC24BF7278040E63B83F6E417E2E2`；保持 loose/raw/XBC1、來源 provenance、原版只讀。pair header 初始必須一致。flags Mod 0x30 清、stock 0x30 全設，只更新這兩 bits。
- 設 p=原 Mod SPCH offset、old=原 SPCH size、new=donor chunk size；slot = 原 old 為 4096 整數倍時向上 4096 對齊 new，否則 new。delta=slot-old。獨立預期 raw=原 Mod raw[:p]+expected SPCH+零 padding+原 raw[p+old:]。SPCH entry size=new 而非 slot；位於舊 SPCH 後的 stream0 entry offset +=delta；之前不變。任何非 SPCH entry 越界/重疊或無法安全表達 shift 則拒絕。stream0 <=64 MiB，其他既有 count/讀取上限不放寬；所有加減及 u32 寫入、table end 須安全。
- XBC1 新 header 尺寸、zlib payload size/完整解壓、16-byte alignment，依 L2 既有重封裝契約，允許壓縮表示改變（非 Shader 原始解壓內容不變）。保留 L2 的 XBC1 name/header 其他欄位；checksum 欄依 L2 原行為清零，不另推定 checksum 語義。後續 stream offset +=新 wrapped size−舊 comp size；stream1+ 的原始尾端包含 gap/padding 均 byte-identical；非必要 header bytes 不變。
- WIMDO 長度、嵌入 StreamHeader 區以外所有 bytes 不變；該副本與輸出 WISMT header 完全相同。原 Mod 的材質/geo/texture/animation 等非 Shader 資料不替換。identity donor chunk 完整 byte-identical；B 使用 §3.1 唯一允許 count/active rows 白名單。
- 所有拒絕先於 ZIP 發布；原 source、donor、既有輸出不改。保持 #6/#7 的 publication/report/附件 bytes、大小寫、Unicode、相對路徑及單一具名根。不得將靜態成功表示成遊戲效果成功；Analyze 不假裝已驗證 stock。沿用 #9 核准的報告新增欄位，不自行加公開 mapping schema、CLI 旗標或 GUI 行為。既有 unsupported count/name 負例與 reason/RC 契約保留；新拒絕沿用適當既有 Failure code，不新增未核准外部契約。

### 5.3 驗收條件及執行安排

| AC 建議 | 可驗證成果 |
|---|---|
| AC-009-1 Legacy parity | L4 既有合成正例、固定 Base model/stream hashes、同 index 非空 subset、名稱額外 donor token、重複 signature 的原 identity 行為、loose/raw/XBC1 和 CLI/GUI 共用 API 不退化；固定報告/封裝依 #9 採認的最新 base 語義。比較原與新 payload，保留原 tests；不得以自家 parser 自證。 |
| AC-009-2 Fail closed | M02–M05、M07–M13（M06 只保留原 identity；若走新 remap 則拒絕）與適用 S01–S12；不同數量/非 identity 在 A 全部拒絕，即使候選唯一。空名、缺候選、碰撞、歧義、超量、壞表/offset、錯版本/缺參照、未證新 layout 均有獨立預期；兩 pair 一失敗不發布半成品。明示哪些負例原已通過、哪些需最小修正。 |
| AC-009-3 資料完整性 | 按 §5.2 固定期望 bytes/offset/mask、獨立解壓和直接 struct 讀值、正負 delta/alignment/bounds；非 Shader 區、附件、來源、既有輸出不變，WIMDO header 精確同步。 |
| AC-009-B（條件式、目前未啟用） | 若獲核准，M02/M03/M04/M07/M08 等只在具有核准 witness 的指定形態才接受；以獨立預定映射/row bytes 與 selector、arena/const sentinel 驗證；對 M05/M06 新 remap/M09–M13、多解、唯一但缺 witness、非零高半/未知 selector、搜尋超限拒絕。補 #12 合法本機多樣本回執，不上傳資產。 |

A 最小預期檔案：`xc2mod_core/model.py`、`xc2mod_core/formats.py`（僅實際必要修正）、`tests/test_shader_mapping.py`（人工合成、獨立 oracle）。不修改 #9 catalog/profile 工作檔或擴張至 ARC/SAR1、UI、BDAT、音效、其他資源/版本；不新增依賴。保持 Failure/require 與原 public imports/signatures，Python 標準函式庫、GPL-3.0-or-later。

實作前待 #9/#10 結案、Owner 核准具體方案/AC；以當時 main 重新核對 #9 的 public contract、實際 base/head；不在本研究先派工或實作。後續驗證命令：`python -m unittest discover -s tests -p "test_shader_mapping.py" -v`、`python -m unittest discover -s tests -v`、`python xc2mod.py --version`；CI Windows/Linux 依 #4。二進位變更由獨立 REVIEWER 驗證，維持 QA 精簡 A；#12 承接實際模型、Recomp 匯入及 in-game，未測明示。#15 不需等待本研究。完成任務須回寫 #11/PR 和 #1、原生讀回；合併須 Owner 授權。

## 6. 本次驗證、限制及接續

- 已核實：固定 Repo/commit/tree、正式來源、L1–L4/U1–U6 程式、公開 WISMT 專用測試、GPL 來源；13 個小型合成名稱候選圖窮舉結果（只確認圖解、非產品測試）。
- 既有 #8 結案記錄：獨立 full 64/64、main CI 5/5；既有結果不算本次執行。未重新執行 Python full regression 或上游 C++ suite；本次僅文檔，沒有產品、測試、CI 修改。Windows/真實遊戲/完整反射、row 高半及 selectors 語義 NOT_VERIFIED；不得把研究當成新映射或發行驗收。
- 最關鍵未解缺口：缺乏可驗證的跨版本 program 身份/材質使用證據及完整 selector 格式。上游確認了 row graft 的實作方式並報告部分遊戲觀察，但未提供一般新映射安全證明。建議總控採認本研究後由 Owner 選擇 A 縮限或以新證據核准 B；不預設決定、不自行解除 #11 相依、不結案/合併本文件 PR。
