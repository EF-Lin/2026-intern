# 整理 research/，把共用程式併入 midas/

- Status: done（2026-12-26。只剩 `hole-b-check` 的程式，等使用者決定研究要不要繼續）
- Feature: research-to-library
- Updated: 2026-12-26
- Owner: remote-1
- Author: EFLin, Claude (Opus 5.6)

## Goal
- **`midas/` 是可重複使用的 library**；`research/` 是研究內容，只放測試、畫圖和呼叫 `midas/` 的程式。
- `research/` 的每個資料夾回答一個問題，計畫、報告、程式、結果、圖都在裡面。
- 完成的檢查：
  1. 凍結檔案的校驗碼全部不變。
  2. 改寫過的程式，結果和改寫前存檔的相同。
  3. `uv run pytest`、`uv run ruff check .` 通過。
  4. `research/README.md` 的總表由 TOML 自動產生，沒有警告。

## 已決定的事（2026-12-26 和使用者逐題確認）
| 題目 | 決定 |
|---|---|
| 計畫放哪 | 研究的計畫跟著研究資料夾走；`plans/` 只放程式的計畫 |
| 資料夾單位 | 一個研究問題一個資料夾，名稱是 `開始日期-主題`。同一問題做再久都留在原資料夾 |
| library 名稱 | 維持 `midas/` |
| 進 `midas/` 的條件 | (1) 至少兩處會用 (2) 結果核對過 (3) 沒有寫死日期、測站、路徑 (4) 有測試；**並經過使用者同意** |
| 管理方式 | md 開頭放 TOML，用小程式產生總表 |
| 改寫範圍 | 只改仍有用的。有校驗碼的 24 支、獨立審查和盲標的不改（震源機制第一次結果用的 `fm_*`、`wf_*`、`mech.py`、`vel.py` 也在內，原本只算到 4 支） |
| 失敗的程式 | 報告、計畫、論文筆記都沒有引用的才刪；刪前先給使用者看清單，並在 `plan.md` 寫「試過但沒用」 |
| 改寫成功的標準 | 新舊結果相同，只容許極小的計算誤差。不同就先查原因；是舊程式錯，就停下來告訴使用者 |
| 震源機制的工具 | 放 `midas/source/`，和光纖處理分開 |
| 修改紀錄 | `research/` 裡開只留在本機的 git，沒有遠端。只記文字和程式；圖、計算結果、資料、中間檔都不記錄 |
| commit | 每次先告知，使用者同意才做 |
| 備份 | 整理期間不備份；**推進新的研究進度之前要備份** |
| 順序 | 先搬，確認都能執行，再改寫 |

## 新的架構
| 資料夾（`research/` 內） | 回答的問題 | 來源 |
|---|---|---|
| `2026-12-23-signal-screening/` | 這份訊號清單可不可信？白天和晚上抓得一樣好嗎？ | `paper/notes/`；計畫 `noise-filtering` |
| `2026-12-24-hole-b-check/` | 井 B 也看得到這些訊號嗎？ | `remote-2/holeb-step0/`、`paper/notes/scripts/holeb_check/`；計畫 `hole-b-check` |
| `2026-12-25-weak-signals/` | 這些訊號是不是前震或餘震？ | `research-2026-12-25/`；計畫 `detection-first` |
| `2026-12-25-mainshock-mechanism/` | 主震是怎麼錯動的？ | `research-2026-12-25-mechanism/`、`paper/notes/focal-mechanism/`；計畫 `focal-mechanism` |
| `logs/` | 每天一份日誌，例如 `2026-12-25.md`；對話的日誌註明是誰寫的 | `progress.md` 的研究紀錄、`remote-1.md`～`remote-3.md` |
| `midas-info/` | 要問 MiDAS 團隊的問題、道號說明 | `remote-1/midas-questions.md`、`midas-metadata-sheet.txt` |
| `cache/` | 可以重建的中間檔 | `image/cache/` |

每個研究資料夾裡面：
| 名稱 | 內容 |
|---|---|
| `plan.md` | 開頭是問題意識：為什麼要問、目前知道什麼、什麼結果會改變想法。接著是步驟、判準、停手條件、試過但沒用的方法 |
| `report.md` | 結果。數字以這份為準；下一步要做什麼，以 `plan.md` 為準 |
| `criteria.md` | 實驗前寫好的判準。就是原來兩份 `PLAN.md`，只改檔名，避免和 `plan.md` 撞名 |
| `scripts/`、`results/`、`figures/` | 程式、輸出、圖 |
| `checks/<名稱>/` | 小檢查，程式和報告放一起 |
| `reviews/<名稱>/` | 獨立審查 |

原本 `night-2026-12-25/` 的檢查分成兩邊：
- `weak-signals/checks/`：`charlie-daily`、`decimate-check`、`hualien-aftershocks`、`omori-check`、`swell-check`、`tq-check`
- `mainshock-mechanism/checks/`：`polarity`、`velocity-model`、`yhnb-ray`，以及較早的 `first-pass-2026-12-23`（原 `focal-mechanism/`）
- 審查：`review-critic1`、`remote-2/review` 放 `weak-signals/reviews/`；`critic_*.py` 放 `mainshock-mechanism/reviews/`

### TOML
```toml
+++
title = "主震的震源機制"
type = "report"            # plan / report / log / check / review
status = "active"          # draft / active / done / abandoned
question = "主震是怎麼錯動的？"
started = 2026-12-25
updated = 2026-12-25
related = ["plan.md"]
# 只有審查要寫：
# review_of = "../../report.md"
# independent = true
# shares = ["family_catalog.csv"]
+++
```
- 審查寫在該資料夾的 `README.md`，整個資料夾適用。
- `research/index.py` 讀 TOML（Python 內建 `tomllib`），產生 `README.md` 的總表，並檢查：欄位有沒有缺、`related` 的檔案在不在、標了獨立的資料夾有沒有用到 `shares` 沒寫的程式。
- 有校驗碼的 md 不能加 TOML，由 `index.py` 另外列出。

## Approach
**階段 0：準備**
- [x] 在 `feature_list.json` 新增 `research-to-library`（`passes: false`）。
- [x] 在 `research/` 開本機 git，寫 `.gitignore`（資料、中間檔、圖、計算結果都不記錄，只記文字和程式）和 `.gitattributes`（`* -text`，避免換行被改而使校驗碼不符）。
- [x] ~~commit 1~~：使用者決定跳過。

**階段 1：搬移**
- [x] 記下所有檔案的校驗碼；照上表搬。
- [x] 修改程式裡找彼此的路徑（凍結的除外；它們只用自己資料夾內的位置，搬了仍能執行）。
- [x] 四份研究計畫從 `plans/` 搬入並改名 `plan.md`；補上問題意識。
- [x] 加 TOML、寫 `index.py`、重寫 `README.md`（凍結檔案裡的舊名稱另列在「不能改的檔案」）。
- [x] 更新 `AGENTS.md`、`init.sh`、`feature_list.json` 的 `plan` 欄、`progress.md`，以及論文庫中提到舊位置的 14 份 md。
- [x] 驗證：除了改過路徑和加了 TOML 的檔案，校驗碼都和搬移前相同；每個資料夾抽跑程式，結果相同。
- [x] **commit 1**（`9b5eded`）。
- [x] 統一文件名稱和標題（使用者 2026-12-26 要求；規則在 `research/README.md`「命名」）。

**階段 2：清理失敗的程式**
- [x] 列出清單和理由，給使用者看。
- [x] 同意後，在 `plan.md` 寫「試過但沒用」，再刪。
- [x] **commit 2**（`573e844`）。

**階段 3：共用功能放進 `midas/`**（每項都先給使用者看，並附測試）
- [x] 讀取一段時間、多個道，成為陣列；缺的地方標示出來：`midas.door.to_array`。和井 A 中間檔比 361,530 個取樣點，全部相同。
- [x] 補掉儀器突波（15:47:20.08 那種，全光纖同一瞬間的跳動）：`midas.analysis.bridge`。和弱訊號（補 5 點）、震源機制（補 3 點）的中間檔比，全部相同。維持函式，不包成 class（使用者同意）。
- [x] 分開往上和往下的波，算各種波速的強度：`midas.analysis.beam`（`depth_delay`、`align`、`semblance`）。和 `separate_updown` 不重複：它分開整個波場，這裡一次只看一個波速。`e7`（三個頻帶）和 `e13` 換成新函式重跑，四份輸出和存檔逐字相同。
- [x] 畫一張深度-時間剖面：`midas.plot.section`（使用者 2026-12-26 同意）。現有的 `midas/plot/` 全部保留；研究圖的版面留在 `research/`。重畫 `e6_stack.png`，和存檔每個像素都相同。
- [x] 排除指定的時段：`midas.utils.clear`、`blank`。和弱訊號 `common.py`、`c0_cache.py` 的寫法比（只用時刻和假資料），全部相同。14 個保留訊號的時刻留在 `research/`。
- [x] `midas/source/mechanism.py`：兩個機制差幾度、輻射型態、兩個斷層面、主軸。和 `mech.py` 比 20,000 個隨機機制，相同；另用 `obspy` 和課本公式核對。
- [x] 三維速度模型的走時（`vel.py`）：不搬（使用者 2026-12-26 同意）。計算只有這一份，沒有重複；它有校驗碼，搬了要維護兩份；目前只有一個研究在用。有第二個研究需要時再拆。

**階段 4：改寫研究程式**（commit 3–5 合成一個：`1797d89`）
- [x] `weak-signals`：19 支改成呼叫 `midas/`，結果和存檔相同。不改的：凍結的 `common.py`、`e33_fixed`、`e34`、`second_night`，引用它們的 `e33b`、`e36`，盲測的 `e29`、`e31`，以及為了速度特別寫的 `e1_beams`、`e14_beams`。`c0_cache.py` 重做時有 6 個點（共 14.8 億個）差 1 個計數，是修補值剛好在 .5 的四捨五入；現有暫存檔不重做。
- [x] `mainshock-mechanism`：`das_common`、`das_cache`、`das_fig1`、`fold_check` 改成呼叫 `midas/`，引用它們的光纖程式跟著用到，結果和存檔相同。`mech.py`、`vel.py` 等 20 支有校驗碼，不改；長週期程式用的是另一種濾波，不改。
- [x] `signal-screening`：主震量測的共用檔 `mainshock_sp/lib1.py` 改成呼叫 `midas/`，`s1`–`s6` 的結果和存檔相同。盲測程式和刻意獨立寫的檢查不改。
- [ ] `hole-b-check` 等使用者決定要不要繼續，再處理。

每支程式的做法：確認舊程式能重現存檔的結果 → 改寫 → 比對 → 相同才取代。跑得久的程式平行執行，CPU 用量不超過 3/4。

## 不能做的事
- 不改凍結檔案的內容。不重跑 `make_blind_r2.py select`、`e29_eye_test.py`、`e31_gallery.py`。
- 不看、不畫、不算 14 個保留訊號。除主震外，不讀井 B 的波形。
- 主資料夾 `2026-intern` 只讀。不 push。

## Tried
- 2026-12-26：`research/` 搬到主資料夾，論文庫放進 `research/papers/`（使用者決定）。研究直接在 `master` 上做，只有改程式才開分支。上面寫的「主資料夾只讀」改成只有 `data/`、`asset/` 只讀。
- 2026-12-26：階段 2 完成。失敗的方法寫進 `research/2026-12-25-weak-signals/plan.md`「試過但沒用」。其餘的失敗程式有報告引用，保留當證據。
- 2026-12-26：文件名稱和標題統一；`research/README.md` 最前面加總覽，整份改用標題階層；兩份計畫的步驟狀態已更新。
- 2026-12-26：階段 1 搬移完成。1,219 個檔案搬移前後校驗碼相同；87 個有校驗碼的檔案都正確；從各資料夾抽跑 16 支程式，15 支能執行，其中 11 支有存檔可比，結果都相同。沒跑成的 `t5_control.py` 缺中間檔 `cache/review/a16.npy`，搬移前就沒有，用 `build.py` 可重建。
- 2026-12-26：`index.py` 查出兩份獨立審查有用到被審查那邊的檔案，已寫進它們的 `shares`。震源機制的審查用了 `vel.py`、`greens.py`、`mech.py`、`fm_invert.py`。
- 2026-12-25：報告和日誌集中到 `research/`，內部相對位置不變；1,269 個檔案搬移前後相同。

## Open questions
0. 研究上等使用者決定的三題（盲標、井 B 設定、14:27:25）等全部整理完再談；整理期間不推進研究（使用者 2026-12-26）。
1. 震源機制的 `fm_*`、`wf_*`、`mech.py`、`vel.py` 有校驗碼。階段 3 要把其中的功能放進 `midas/source/` 時，是複製一份整理過的，原檔不動。
2. 舊程式若無法重現存檔的結果（例如原始中間檔已刪），就不改寫，原樣保留並註明。
3. 改完程式後，這個分支上傳 GitHub 要用新的單一 commit，不要推原本的歷史（裡面有舊的 `paper/notes/`）。
