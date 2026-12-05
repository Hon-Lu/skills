---
name: code-mode-agents
description: 用 hc（herdr-core）開 Claude 子 agent 前使用：決定要不要讓它以 Code Mode（實驗功能，Claude 寫 JavaScript 一次呼叫多個工具）啟動，以及怎麼開。只要是 `hc run ... claude` 派工就先看這份。需在 Herdr App 的終端機內（HC_TERMINAL_ID 有值）。
---

# 子 agent 要不要開 Code Mode

## 判斷（只看這個 agent 本次的任務）
Code Mode 把多個工具呼叫寫成一段腳本一次跑完：呼叫多時省 context 和 token，但不會比較快；呼叫少的小任務反而較貴。
開（工具呼叫多、不必每步看完結果才決定下一步）：
- 大範圍讀碼、搜尋後要篩選、整理資料的調查。
- 同一種改法套到很多檔案。
- 改程式＋跑測試（跑測試本身不是不開的理由）。

不開：
- 小任務，只改一兩處。
- 測試或建置單次可能超過 10 分鐘（前景腳本 10 分鐘會被停掉）。
- 要開 app、送按鍵、移游標、截圖的實機測試：每一步前都要確認前景／範圍，Code Mode 會把多步包成一段一次跑完。
- 要用 Claude in Chrome、computer use、Remote Control 的任務（Code Mode 下這些都關閉）。
- 長駐的協調者 session（Code Mode 開的 session 之後只能在 Code Mode 下 resume）。

## 怎麼開
只能用 hc 開獨立的 `claude` 行程；內建 Agent 工具的 sub-agent 只有在父 session 本身是 Code Mode 時才能用（工具清單加 `REPL`）。啟動方式照 `herdr-launch-agent`，要開 Code Mode 時在 `claude` 後面加上 `--settings`：

```bash
hc run --bg --keep --json --name <名稱> --cwd "<目錄>" \
  claude --settings '{"env":{"CLAUDE_CODE_EXPERIMENTAL_CODE_MODE":"1"}}' [--model <m>] '<派工內容>'
```

- 用 `--settings` 帶環境變數；`hc run env X=1 ...` 在 Windows 找不到 env。
- 不開就把 `--settings ...` 拿掉，其餘照常。
- `--model` 要寫完整名稱（例如 `claude-sonnet-5-5`），寫別名會被拒絕。
- 啟動後 `hc read <名稱>`：出現「Code Mode (experimental)」確認畫面，代表使用者還沒首次啟用過——不要代選、不要關掉重派，告訴使用者去那個 agent 選「Yes, turn on Code Mode」（背景 agent 在 Herdr App 裡看得到）。
- 之後要 `--resume`／`--continue` 那個 agent，啟動指令要帶同一個 `--settings`。
- 派工單與回報裡寫明這個 agent 有沒有開 Code Mode。
