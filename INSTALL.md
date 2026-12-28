## 安裝與更新

v0.25.0 起提供 `dual-review` 共用入口與 `t3-dual-review` 相容入口。執行既有 provider 的更新指令後，開新對話確認能選到新技能。舊對話已載入的規則不會隨更新改變。

### 本機驗證

在 T3 Code 或 Orca 的待審工作區，明確指定本機 [dual-review/SKILL.md](./plugins/tony-skills/skills/dual-review/SKILL.md) 的絕對路徑，附上目標分支與審查對象。複製獨立技能時帶上整個 `dual-review` 目錄。若也要舊指令，讓 `t3-dual-review` 與它並列。只更新本機檔案不會改變已安裝的 GitHub 版本。

### 從 GitHub 安裝已發佈版本

本 repository 為 public，Claude Code 與 Codex 都可以直接從 GitHub 安裝，不需要先 clone。

> repository 為 `Hon-Lu/skills`，marketplace 與 plugin 名稱都是 `tony-skills`（取自 `.claude-plugin/marketplace.json` 的 `name`）。
> `marketplace add` 給的是 GitHub repository，其後的 install / update / remove 一律用 `tony-skills`。

### Claude Code 安裝/更新/移除 指令說明

安裝指令（於終端開啟 Claude CLI 後，依序輸入以下指令）：
```
/plugin marketplace add Hon-Lu/skills
```
```
/plugin install tony-skills@tony-skills
```
```
/reload-plugins
```

更新時在終端先更新 marketplace，再更新外掛本身。

```powershell
claude plugin marketplace update tony-skills
claude plugin update tony-skills@tony-skills
```

移除指令：
```
/plugin uninstall tony-skills
```
```
/plugin marketplace remove tony-skills
```

### Codex 安裝/更新/移除 指令說明

安裝指令（開啟終端後直接輸入）：
```powershell
codex plugin marketplace add Hon-Lu/skills
```
```powershell
codex plugin add tony-skills@tony-skills
```

更新指令（先更新 marketplace 快照，再重新 add 一次 plugin）：
```powershell
codex plugin marketplace upgrade tony-skills
```
```powershell
codex plugin add tony-skills@tony-skills
```

移除指令：
```powershell
codex plugin remove tony-skills@tony-skills
```
```powershell
codex plugin marketplace remove tony-skills
```

確認目前安裝狀態：
```powershell
codex plugin list
```

### 從本機路徑安裝改為 GitHub 安裝

之前以 `C:\tools\skills` 本機路徑安裝過的，先照上方的移除指令移除 plugin 與 marketplace，再用 GitHub 的方式重新安裝。
兩種來源的 marketplace 名稱都是 `tony-skills`，不先移除會衝突。

### 前置需求

- Claude Code 能呼叫原生 `code-review`。在 T3 Code 由 Codex 主控或跨目錄時，需啟用可派工的 Claude provider。
- 在 Orca 需要可識別的工作區與對話身分。派工時確認 Orca CLI 的 `agent installed` 列出 Claude，且可使用 `orchestration worker-start` 和 `orchestration send`。兩方需能存取同一份 repo、技能與本輪暫存目錄。
- Python 3（`python`）、Git、已登入的 Codex CLI（`codex`）。
- 要在 GitLab 發討論串才需要已登入的 `glab`。未安裝時仍可產生留言草稿。

[用法與審查流程](./README.md)
