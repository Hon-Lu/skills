# Orca

## 確認工作區與主控

沿用本輪 Orca 提供的 CLI。`ORCA` 表示解析出的執行檔，優先使用 `ORCA_CLI_COMMAND`，否則依本機 `orca-cli` 技能選擇。先讀 `ORCA skills get orchestration`。以下命令以同一台本機為例。參數用單引號，PowerShell 路徑含空白時以 `&` 加引號呼叫程式。每輪只留一個主控。

1. 用 `ORCA repo list --json`、`ORCA worktree ps --json` 核對待審分支所在的既有工作區。Bot 也看 `ORCA bot work list`，區分新一輪盲審和上一輪的續問。`<selector>` 可用 `path:<工作區絕對路徑>` 或 Orca 列出的識別。只有目前對話就在該工作區才可用 `current`。找不到相符的工作區先說明，不拿 Bot Home、別的分支或其他機器的同名目錄代替。
2. 用 `ORCA agent installed --json` 確認可派 Claude。使用者有指定模型才查 `ORCA agent models --agent 'claude' --json` 並加 `--model`。`--effort` 必須配合 `--model`，單給 effort 時先核實要搭配的預設模型，無法核實就問。不要把原生審查深度 `high` 當成 `--effort`。
3. **Bot 規則要求把 repo 操作交給 Worker 時**，由 Bot 在該工作區派一個新的 Claude Worker 主持整輪。規格傳入本技能的真實絕對路徑（若為 Bot 專用連結，先解析目標並確認 Worker 可讀）、使用者完整審查條件、工作區和授權邊界，要求讀取 `SKILL.md`，在目標目錄直接使用 Claude 原生 Skill 並行啟動 Codex 腳本，查證後回報結果與報告位置。沿用原工作項目。Bot 只收件、交付、接續原 dispatch，不再自行初始化或開第二組審查。若有指定 Claude 模型，在此派工時帶入。工作區內收到此任務的 Claude 就是主控，不能再把整輪轉派。
4. **工作區主控**執行共用流程。Claude 主控就在待審目錄時直接用原生 Skill，沿用本次模型與 effort。若與指定設定不符就先說明。Codex 主控或跨目錄的 Claude 主控在第 2 步另派獨立 Claude 審查者，只審不彙整。Bot 委派的整輪主控與只負責審查的 Worker 要在規格中明確區分。

## 派工與收件

將本輪規格寫成 UTF-8 純文字檔。只審查的 Worker 採用 [共用流程第 2 步](../SKILL.md) 的完整 Claude 任務。兩種派工都用既有工作區，不加 `--repo`，不帶入先前實作對話。需要時加模型選項。遠端須先依該版 Orca 指南核對主機，確認所有檔案在同一執行端可讀，不混用兩台機器的暫存路徑。

```text
ORCA orchestration worker-start --environment local --worktree '<selector>' --agent 'claude' --task-title '<本輪任務>' --spec-file '<規格檔絕對路徑>' --json
```

- 保存回執的 Task、Dispatch、實際工作區與 `run_dir` 的對應。每輪用獨立 Dispatch。派工中途失敗或結果不明時，遵循回執的 `next` 和復原指示，勿重複派工。不要將 `ready` 當作審查完成。
- 主控自己啟動的 Codex 命令仍需收件，先等該命令完成並驗 `.done.json`。若其餘工作只等 Worker，依 Orca 指示結束本輪，等 `worker_done` 喚醒，不輪詢或另寫監看程式。核對通知屬於本輪的 task 和 dispatch，再按共用流程驗檔。若已收到通知，不要重派。若平台要求回覆任務，用本輪 Worker 提供的完成方式，勿只回報「已開始」。
- 若 Worker 在其他主機或受寫入權限限制，回傳內容時保留本輪識別與原始結果。主控須能核對同一份 repo、快照與結果，否則註明失敗。

## 續問

把完整問題、上下文位置與輸出規則放在文字檔。單方 P0–P2 的質詢送回本輪負責 Claude 審查的原 dispatch。若整輪由 Worker 主持，內部依共用流程接回原生 task，Bot 只在需要另行追問時沿用主持人的 dispatch。

```text
ORCA orchestration send --to 'dispatch:<id>' --subject '本輪雙審查證' --body-file '<訊息檔絕對路徑>' --json
```

由原主控送出，用預設 handoff，不加 `--on` 或 `--type question`。已結束的 Worker 也可接續。核對回執的 `result.followUpOf` 指向原 dispatch。記下 `result.delivery`、新的 `taskId` 和 `dispatchId`，按回執等完成。若回執為 `started_fresh`，明示未接回舊上下文，僅用原始 Claude 結果和本輪問題補查，不能宣稱原 session 恢復。無法核對時保留原條目並註明未完成質詢。報告記錄派工 ID 與實際完成方式，沿用同一工作項目交付附件，不公開分享。
