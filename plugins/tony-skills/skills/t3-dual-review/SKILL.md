---
name: t3-dual-review
description: 舊版 T3 雙審指令，明確呼叫時將原始需求交給同套件的 dual-review 流程。
disable-model-invocation: true
---

# T3 雙審相容入口

保留使用者指定的 repo、目標分支、審查對象、需求來源、模型與 effort。直接讀取同一套件的 [dual-review](../dual-review/SKILL.md) 並照其流程執行一次。將 `SKILL_DIR` 設為該檔所在的 `dual-review` 目錄。不要遞迴呼叫技能或重新派一輪審查。若找不到相鄰目錄，提示一併安裝同版的 `dual-review` 後停止。
