---
name: t3-dual-review
description: 在 T3 Code 並行執行 Claude 與 Codex 原生 code review，交叉質詢單方發現，查證每條後彙整為附處理建議的 REVIEW.md。僅在明確呼叫時使用，需指定目標分支與審查對象（自己的分支或別人的 MR）。
disable-model-invocation: true
---

# T3 雙審

你是主 agent，負責安排審查、等待、轉送質詢、查證條目與寫報告。找問題是審查者的工作，你只查證他們列出的條目。

下文的 `SKILL_DIR` 指這份 SKILL.md 所在目錄。所有路徑都代入實際絕對路徑，含空白時要保留引號。只在 T3 Code 裡執行。

## 0. 前置檢查與解析輸入

先確認輸入，缺少的必填項目一起問，確定後才開審查者。

- **目標分支**（必填），例如「目標分支：dev」。
- **審查對象**（必填），自己的分支或別人的 MR。別人的 MR 記下 MR 編號（連結最後的數字），發討論串時要用。
- **需求來源**（選填），ticket、規格的路徑，或 issue 編號與連結。
- **Claude 模型／effort**、**Codex 模型／effort**（選填），沒提到的參數省略，沿用預設。

`<repo>` 是待審分支所在的工作目錄，分支在 worktree 就用該 worktree。所有腳本都在這裡執行。T3 主對話可能開在另一個目錄，先核對 Git 根目錄和分支，不切換使用者的分支。

Claude 一律用原生 `/code-review high`，`high` 是 review 深度，與 session 的 effort 無關。

- Claude 主控且已在待審工作目錄時，直接用原生 Skill，沿用主控的模型與 effort。若使用者另指定 Claude 設定，先告知這項限制。
- Codex 主控或 Claude 主控不在待審工作目錄時，用 T3 的 `delegate_task` 開 Claude 背景審查者。本對話第一次派工前查一次 `orchestrator_capabilities`，依回傳值選支援派工的 Claude provider 和使用者指定的設定。只在出錯或使用者更換 provider 時重查。

確認有 T3 編排工具、Python 3、Git 與 Codex CLI。若所需工具、provider 或指定模型不可用，說明原因並停止，不自行換模型或以一般對話代替原生審查。

## 1. 建立執行目錄

```bash
python "SKILL_DIR/scripts/init_run.py" --base "<目標分支>"
```

輸出一行 JSON。`status` 不是 `ok` 就把原因告訴使用者並停止：`dirty` 要先 commit，`base_not_found` 找不到目標分支，`empty` 沒有差異。記下 `repo`、`run_dir`、`head`、`merge_base`、`base`（可能已補成 `origin/<分支>`）與其他欄位，填報告時會用到。

有 `base_note` 時告知使用者，並寫進報告的範圍那一行：`local_behind` 表示本地目標分支落後 origin，已自動改用 `origin/<分支>`；`diverged` 表示本地和 origin 互有 commit，仍用本地分支，審查範圍可能不準。腳本不會 fetch，origin 的新舊以本機上次 fetch 的結果為準。

## 2. 開審查者

兩邊只讀，不修改 repo、不 commit、不跑整合測試。整合測試會寫真實資料庫，兩邊同時跑會互相干擾。兩方獨立審同一個 `<base>...HEAD`，不看對方的結果。先啟動 Codex，再啟動 Claude，兩邊都啟動後才等結果。

### Codex 原生審查

```bash
python "SKILL_DIR/scripts/codex_review.py" review --base "<base>" --run-dir "<run_dir>" [--model <m>] [--effort <e>]
```

這條指令執行原生 `codex review`。Claude 主控用 Bash 的 `run_in_background: true`，Codex 主控用 `exec_command` 設短 `yield_time_ms`，保留還在執行的命令 session。記下命令的完成狀態，別重複啟動。結果在 `codex-review.md`，結束碼與續問用的 session ID 在 `codex-review.md.done.json`。

### Claude 原生審查

輸出規則見 [claude-output.md](assets/claude-output.md)，代入本次 `<base>` 和 `<run_dir>`。

#### 主控直接呼叫

用 Skill 工具呼叫 `code-review`，args 填 `high <base>...HEAD`。若原生審查回傳背景 task ID，等完成通知，再用 SendMessage 請同一個 task 依輸出規則寫檔，寫完只回「完成」。若同步回傳完整 findings，依相同規則把原始結果存成 `<run_dir>/claude-review.md`，無 task ID 就照實記錄。

#### 交給 T3 子對話

用 `delegate_task`，`role: "review"`、`isolation: "shared"`、`mode: "async"`，在 `target.providerInstanceId` 指定 Claude。指定模型時填 `target.model`，指定 effort 時依該模型支援的欄位填 `target.options`。記下 `taskId`、`childThreadId` 和 `link`。保留這個子對話供質詢，不另開頂層對話或複製工作區。

子對話不會自動切換到指定的 repo。代入實際值後送出以下任務，包含完整路徑與範圍，不能只送斜線指令。

> 只審查「<repo>」內的 <base>...HEAD。先讀該專案適用的 CLAUDE.md、AGENTS.md，核對 git root、HEAD <head> 和 merge-base <merge_base>。用 Claude 原生 Skill 工具呼叫 code-review，args 以 high <base>...HEAD 開頭，附上 repo 絕對路徑、HEAD 和只在該目錄操作的限制（git -C）。允許使用原生審查所需的子代理。唯讀，不改 repo、不 commit、不跑整合測試、不發留言、不讀另一方結果。等原生審查全部完成，確認結果對應指定 diff，依「SKILL_DIR/assets/claude-output.md」寫檔，run_dir 是「<run_dir>」，base 是「<base>」。只回報完成及原生審查 ID（若有）。範圍不符或無法執行原生審查就停止並說明原因。

## 3. 等待與檢查結果

- T3 派工遵循回傳的 `next`。有其他工作就繼續，否則結束本輪等完成通知，收到後用 `task_status` 讀該次 `taskId`。不輪詢、不用腳本監看子對話。授權或提問交給使用者，不代按同意。
- Codex 指令等命令完成通知，或用 `write_stdin` 對仍執行中的命令 session 傳空字串等待。這個 session 只用來等命令，不能拿去續問。只讀結果檔，不把整頁進度帶進對話。
- Claude 的結果檔最後一行必須是 `<!-- REVIEW-END -->`。若已完成卻漏寫，向原審查者補取結果，不重新審查。Codex 必須有本次的 `.done.json` 且 `exit_code` 為 0。
- 一方啟動後失敗或無有效結果，告知原因，用有效的一方出報告並註明，不做質詢。兩邊都失敗時停止，不能當作「無 findings」。核對 repo 的 HEAD 和審查範圍未改變，若已改變就停下，避免混用不同版本。

## 4. 比對兩份結果

`claude-review.md` 和 `codex-review.md` 各讀一次。Codex 的 `done.json` 如果 `exit_code` 不是 0，或輸出裡沒有審查內容，就讀 `codex-review.log` 最後 30 行找原因。這種情況下 Codex 視為失敗，只用 Claude 的結果出報告並註明，不做質詢。

報告要忠於兩位審查者的原始結果。你只負責配對、排序；不重新評級，不刪除條目，也不合併同一位審查者自己列出的條目。

等級一律用 P0–P3：Claude 的照 `claude-review.md`，Codex 的照 `codex-review.md` 每條的 `[P0]`–`[P3]` 標籤。原生 review 的格式會隨版本改變，遇到不是 P0–P3 的說法，就依語意歸到最接近的一級。

每條 finding 記下：發現者、等級、位置、摘要、Claude 的 verdict，以及審查者給的來源（本分支引入／既有問題）與同類位置。Codex 原生 review 不提供這兩項，它單方的條目由質詢回覆補上。

- **兩方都有**：兩位審查者指出的根因相同，就合成一條，行號不同也算。等級取兩方中較高的，發現者寫兩方。
- **只有一方**：保留原樣。P0–P2 送去質詢，P3 不送。

## 5. 交叉質詢：只跑一輪

沒有單方的 P0–P2 就跳過這一步。有的話，每一方只送一次批次清單：

1. 只為有問題要質詢的方向，用 `SKILL_DIR/assets/crossexam-prompt.md` 產生檔案。`{base}` 代入本次實際基準。`{items}` 每條一行：`X1 | P? | file:line | 摘要`。
   - `<run_dir>/crossexam-to-claude.md`：放 Codex 單方抓到的問題。`{output_rule}` 寫：「把回覆寫到 `<run_dir>/crossexam-claude-answer.md`，最後一行寫 `<!-- REVIEW-END -->`。」
   - `<run_dir>/crossexam-to-codex.md`：放 Claude 單方抓到的問題。`{output_rule}` 寫：「直接把回覆當成最後的訊息，不要寫檔。」
2. 有要交給 Codex 的問題才執行以下指令，和第 2 步一樣先讓命令執行，再交給 Claude。

   ```bash
   python "SKILL_DIR/scripts/codex_review.py" ask --prompt-file "<run_dir>/crossexam-to-codex.md" --out "<run_dir>/crossexam-codex-answer.md" --session <codex-review.md.done.json 的 session_id> [--model <m>] [--effort <e>]
   ```

   `session_id` 如果是 null 就不帶 `--session`，腳本會改開一個新的唯讀 session。
3. 有要交給 Claude 的問題才把 `crossexam-to-claude.md` 的絕對路徑與 repo、範圍交給原 Claude 審查者。直接調用時用 SendMessage 接回原生 task。若原生 Skill 同步返回且無可續問的 ID，將 Claude 首輪結果與這批問題交給 Claude 的原生 Agent 做一次唯讀查證，保留其 ID 供續問，不重跑 review。T3 派工時用 `t3_thread_send` 傳給同一個 `childThreadId`，保留上下文，記下新回傳的 `taskId`。
4. 只等待實際送出的那一方或雙方。依第 3 步核對 `crossexam-claude-answer.md` 的完成標記及 `crossexam-codex-answer.md.done.json` 的結束碼與答案檔。質詢失敗或漏答須註明，原條目保留。

質詢到此結束。不把回覆再轉給原本的提出方，也不開第二輪。

質詢結果原樣標在該條底下。回覆「不成立」或「不確定」的條目照樣留在原本的等級，不刪除、不調整等級。質詢回覆附的來源與同類位置，併入該條的對應欄位。

## 6. 查證每條並給出建議

使用者逐條討論時，每條都會問同樣五件事。這一步先把答案查好，讓使用者只需要討論真正有疑問的條目。沒有任何條目時跳過這一步。

先讀需求來源：使用者有給就用，issue 用 repo 既有的唯讀方式讀取；沒給就依 repo 的 `CLAUDE.md`、`AGENTS.md` 指出的位置，找對應這個分支的 ticket 或規格。找不到就繼續，並在報告標頭註明。

再依審查對象讀一份建議規則：自己的分支讀 `SKILL_DIR/assets/triage-own.md`，別人的 MR 讀 `SKILL_DIR/assets/triage-mr.md`。

每一條都查，包含 P3 與質詢不成立的條目，只讀該條需要的片段：

| 要回答的事 | 怎麼查 |
| --- | --- |
| 白話問題 | 一句話講使用者或資料會遇到什麼，用業務語言，不出現方法名 |
| 這次造成 | 用 `git diff <merge_base> HEAD -- <file>` 與 `git blame` 確認，以查到的為準；和審查者的來源不同時兩者都寫進查證 |
| 會發生嗎 | 順著程式碼走到觸發條件，並對照需求來源 |
| 後果 | 發生後資料、流程或使用者實際受到的影響 |
| 修法 | 改動大小，以及會不會影響其他流程 |

查證全程唯讀，不修改 repo、不跑整合測試。別人的 MR 要列阻擋或建議的條目，能用既有單元測試或 `run_dir` 內的小程式低成本重現時就重現。

完成條件：每一條都有上面五項、一條查證紀錄與一個建議，查不到的項目寫「未查到」。查證時發現的新問題不加進條目，回覆時另外告知使用者。

## 7. 寫報告與收尾

用 `SKILL_DIR/assets/review-template.md` 產生 `<run_dir>/REVIEW.md`。它和 `run_dir` 裡的其他檔案都是暫存產物，用一般 UTF-8 寫入即可，不必另外轉 BOM 或換行格式。

- 標頭填入 `init_run.py` 的欄位與兩邊的 session ID。Claude 直接調用時填原生 task ID（沒有就寫「同步返回，無 ID」），模型填主控的模型。T3 派工時填可續問的 `childThreadId`。沒有指定的模型或 effort 寫「預設」。
- 標頭下方先放一行建議摘要與一張總表，每條一列，編號和下方條目相同。建議欄的文字依審查對象的規則填寫。
- 不分章節，每條用 `1. [P1] 標題` 開頭的編號清單呈現，細節縮排在底下，最前面是建議與查證。依等級排序（P0 → P3）；同一級內依序排兩方都有、質詢成立、質詢不成立或不確定、未質詢的條目。沒有任何條目時寫「無 findings」，省略摘要與總表。
- 審查者原本的欄位照舊呈現，你的判斷只寫在建議與查證兩行。
- **發現者**：只有一方找到就寫那一方；兩方在第一輪都找到才兩個都寫。質詢時才同意的一方不算發現者。Claude 有 verdict 時附在名字後面，例如「Claude（PLAUSIBLE）」。
- **來源**：照抄審查者的判斷；兩方判斷不同時並列，例如「Claude：既有問題／Codex：本分支引入」。沒有任何一方判斷時寫「未判斷」。
- **同類位置**：合併兩方列出的位置；都沒有就省略這一行。
- **質詢**：只有送過質詢的條目才寫這一行。回覆不成立或不確定時，在前面加 ⚠，並附上對方的理由。
- 樣板裡的示範條目要換成實際內容。

Codex 命令完成後會自行退出。保留 Claude 審查者，逐條討論時用第 5 步的同一個續問方式。回覆使用者時提供以下內容。

- `REVIEW.md` 的完整路徑。別人的 MR 有產生 `MR-THREADS.md` 時再加上它的完整路徑，並附上每一則的內容與掛的位置，讓使用者確認文案
- 建議摘要與總表，讓使用者可以直接回「修 1、3」，或問要討論哪一條
- 標了 ⚠ 的條目，這些質詢有分歧
- 查證時發現的新問題（有才寫）
- 經 T3 派工時附上 Claude 審查子對話回傳的 `link`，方便接著討論
- 使用者要求開 worktree 審查時，回報 worktree 路徑，並提醒使用者 review 結束後告訴你刪除。收到後先確認審查與質詢已結束，沒有在該 worktree 執行的程序或要保留的變更，再用 `git worktree remove`

到這裡就停，要修哪些由使用者決定，程式碼等使用者指示才改。使用者做出決定後，把決定與理由寫進該條的 **決策** 一行；建議不修但使用者要修時，照使用者的決定。

別人的 MR：討論中條目的建議有變動時，同步改 `REVIEW.md` 與 `MR-THREADS.md`。使用者確認文案、明確要你發出後，才照 `triage-mr.md` 的「發出討論串」發到 MR。
