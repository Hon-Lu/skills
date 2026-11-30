---
name: herdr-launch-agent
description: 經 Herdr App 開 Claude 或 Codex agent 的共通做法：啟動指令與參數、派工內容的寫法、開完後檢查畫面，以及使用者要求時顯示到呼叫端的 tab。只要是 `hc run ... claude` 或 `hc run ... codex` 就先看這份。需在 Herdr App 的終端機內（HC_TERMINAL_ID 有值）。
---

# 經 Herdr 開 agent

開 Claude 或 Codex agent 的共通做法。要對方執行某個 skill 或 slash 指令時，指令的寫法見 `herdr-run-skill`；開 Claude 時要不要用 Code Mode 見 `code-mode-agents`。這裡只寫 `hc --skill` 沒有的部分，行為不符時以手冊為準。以下 `SKILL_DIR` 指這份 SKILL.md 所在目錄。

## 啟動

先用 `hc ls` 找既有的 agent，能沿用就不新開。新開一律留在背景，第一個任務直接帶在啟動參數，不必等就緒：

```bash
hc run --bg --keep --json --name <名稱> --cwd "<目錄>" claude '<派工內容>'
hc run --bg --keep --json --name <名稱> --cwd "<目錄>" codex --no-daemon -c check_for_update_on_startup=false -c features.hooks=false '<派工內容>'
```

- Codex 的 `-c features.hooks=false` 讓它不執行 hook，也不跳 hook 信任畫面；不要改用 `--dangerously-bypass-hook-trust`，那會執行未經信任的 hook。
- 派工內容只放一行。Windows 上的 `codex` 是 npm 產生的 `.CMD`，參數不能含換行，路徑裡的反斜線也可能被吃掉。任務長或含多個路徑時寫成檔案，參數只寫「讀取並執行 <檔案路徑>」，路徑一律用 `/`。
- 派工內容寫明範圍，並要求對方在完成、停下等使用者確認或卡住時，用 `hc send <你的 HC_TERMINAL_ID>` 回報。

## 開完後

`hc wait <名稱> --timeout 30`。`status` 是 `null`，或對方看起來沒有開始工作時，用 `hc read --lines 0 <名稱>` 看一次畫面：

- 停在資料夾信任、hook、更新、Code Mode 確認之類的選單或授權畫面時，把畫面內容轉告使用者，由使用者自己到該終端機回應。不代按，不用 `hc send --force` 繞過，也不關掉重派。
- 對方工作中時不要用 `hc send` 補充內容，訊息可能只停在輸入框沒有送出。要補充先 `hc wait <名稱>`，等它停下再送。

## 顯示

預設留在背景，不放進 pane。使用者要求顯示時，才用 `python "SKILL_DIR/scripts/keep_beside.py" --target <名稱>` 放進呼叫端所在的 tab，不開新 tab。直接用 `herdr-app do terminal.keep` 或 `terminal.open` 會開到使用者正在看的 tab，不一定是呼叫端的。
