# tony-skills

套件版本 `v0.25.0` · [安裝與更新](./INSTALL.md)
<!-- 版本對齊 plugins/tony-skills/.claude-plugin/plugin.json 與 .codex-plugin/plugin.json，發版時三處一併更新 -->

[dual-review](./plugins/tony-skills/skills/dual-review/SKILL.md) 讓 T3 Code 和 Orca 共用 Claude 與 Codex 的雙審流程。只在明確呼叫時執行。原有的 [t3-dual-review](./plugins/tony-skills/skills/t3-dual-review/SKILL.md) 會轉到同一份流程，不需改寫既有指令。

## 開始雙審

在目前對話選取 `dual-review`，帶上目標分支與審查對象。從 `tony-skills` 外掛選取時，名稱可能包含外掛前綴。

```text
$dual-review 目標分支：main，審查對象：自己的分支
$tony-skills:dual-review 目標分支：dev，審查對象：別人的 MR，MR 編號：123
```

對話掛載多個專案或從 Bot Home 發起時，指定待審的 repo 或 worktree。可附需求來源、MR 連結、兩邊的模型與 effort。審查範圍是已提交的差異，工作區有未提交內容時會先停止。本地目標分支落後時自動改用 `origin/<分支>`，不會自行 fetch。

- [T3 Code](./plugins/tony-skills/skills/dual-review/references/t3.md) 用 Claude 原生 Skill 或 T3 子對話。舊的 `$tony-skills:t3-dual-review` 仍可使用。
- [Orca](./plugins/tony-skills/skills/dual-review/references/orca.md) 在指定工作區直接用 Claude 原生 Skill 或派出 Claude Worker。Bot 若需要委派整輪，工作區的 Worker 負責雙審，後續問題接回該輪對話。

## 審查流程

1. Claude 的 `/code-review high` 與 Codex 的 `codex review` 並行唯讀審查。每輪有獨立暫存目錄。出報告前重新確認 repo、分支、基準和 HEAD，版本不同時停止。
2. 只有一方抓到的 P0–P2 交給另一方質詢一輪，保留原條目與等級。
3. 主 agent 對照程式碼與需求來源查證每一條（含 P3），回答白話問題、是否這次造成、會不會發生、後果與修法。
4. 審自己的分支給「修／不修／你判斷」。審別人的 MR 給「阻擋／建議／待查證／不提」。建議依證據與影響決定，等級只用於排序。
5. 在系統暫存目錄的 `dual-review/` 產出 `REVIEW.md`，附建議摘要與總表，按 P0–P3 排列。可以接著討論或直接回「修 1、3」。有需要留言的 MR 另附 `MR-THREADS.md`，確認文案並明確要求發出後才用 `glab` 發布。

## 舊版封存

[Herdr 0.23.1](./archive/herdr-0.23.1/) 保留原有五個技能、Claude SessionStart hook、啟動腳本與規則。封存目錄位於外掛發佈路徑外，舊的 `SKILL.md` 和 `hooks.json` 均加上 `.archived`，避免被自動發現。兩個 marketplace 的套件名稱都維持 `tony-skills`，可直接更新。
