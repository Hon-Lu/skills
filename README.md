# tony-skills

套件版本 `v0.24.0` · [安裝與更新](./INSTALL.md)
<!-- 版本對齊 plugins/tony-skills/.claude-plugin/plugin.json 與 .codex-plugin/plugin.json，發版時三處一併更新 -->

在 T3 Code 裡使用 Claude Code 或 Codex 主持雙審。外掛只提供 [t3-dual-review](./plugins/tony-skills/skills/t3-dual-review/SKILL.md)，需要明確呼叫。啟動對話時不注入協作規則。

## 開始雙審

請指定目標分支與審查對象（自己的分支或別人的 MR）。也可以提供需求來源、MR 連結與兩邊的模型或 effort。

在 T3 輸入 `$` 搜尋 `t3-dual-review`，選取技能後帶上審查條件。Claude Code 與 Codex 共用同一個名稱。

```text
$tony-skills:t3-dual-review 目標分支：dev，審查對象：自己的分支
$tony-skills:t3-dual-review 目標分支：dev，審查對象：別人的 MR，MR 編號：123
```

若對話掛載多個專案，請一併指定待審的 repo 或 worktree。先提交待審變更。本地目標分支落後時自動改用 `origin/<分支>`，不會自行 fetch。

## 審查流程

1. Claude 的 `/code-review high` 與 Codex 的 `codex review` 並行唯讀審查。Claude 主控在待審目錄時直接使用原生 Skill。Codex 主控或跨目錄審查時，T3 派 Claude 到子對話，核對指定目錄與 commit。
2. 只有一方抓到的 P0–P2 交給另一方質詢一輪，保留原條目與等級。
3. 主 agent 對照程式碼與需求來源查證每一條（含 P3），回答白話問題、是否這次造成、會不會發生、後果與修法。
4. 審自己的分支給「修／不修／你判斷」。審別人的 MR 給「阻擋／建議／待查證／不提」。建議依證據與影響決定，等級只用於排序。
5. 在系統暫存目錄的 `dual-review/` 產出 `REVIEW.md`，附建議摘要與總表，按 P0–P3 排列。可以接著討論或直接回「修 1、3」。有需要留言的 MR 另附 `MR-THREADS.md`，確認文案並明確要求發出後才用 `glab` 發布。

## 舊版封存

[Herdr 0.23.1](./archive/herdr-0.23.1/) 保留原有五個技能、Claude SessionStart hook、啟動腳本與規則。封存目錄位於外掛發佈路徑外，舊的 `SKILL.md` 和 `hooks.json` 均加上 `.archived`，避免被自動發現。兩個 marketplace 的套件名稱都維持 `tony-skills`，可直接更新。
