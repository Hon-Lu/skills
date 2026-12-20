"""把 MR-THREADS.md 的每一則開成 GitLab MR 的討論串，掛在 diff 的程式碼行上；只輸出一行 JSON。

用法：
  python post_mr_threads.py --mr <MR 編號> --file <run_dir>/MR-THREADS.md --head <審查時的 HEAD> [--dry-run]
在 MR 所屬 repo 或其 worktree 裡執行，經 glab api 以使用者的 glab 身分發出。

MR-THREADS.md 以 `<!-- thread: <檔案路徑>:<行號> -->` 開始每一則，到下一個標記前是留言內容。
路徑與行號指 MR diff 新版本這一側的行；寫 `<!-- thread: general -->` 則開不掛程式碼的討論串。

status：ok 全部開好；dry_run 只解析與檢查 HEAD；
        head_changed MR 在審查後有新 commit，沒有發任何留言；
        error 某一則失敗，已開好的列在 posted，其餘不再發。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

MARKER = re.compile(r"^<!-- thread: (.+?) -->[ \t]*$", re.M)


def out(status, **extra):
    print(json.dumps({"status": status, **extra}, ensure_ascii=False))
    sys.exit(0 if status in ("ok", "dry_run") else 2)


def glab(*args):
    r = subprocess.run(["glab", "api", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        return None, (r.stderr or r.stdout).strip()
    try:
        return json.loads(r.stdout), None
    except ValueError:
        return None, r.stdout.strip()[:500]


def parse_threads(text):
    marks = list(MARKER.finditer(text))
    threads = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        body = text[m.end():end].strip()
        anchor = m.group(1).strip()
        if anchor == "general":
            threads.append({"anchor": anchor, "path": None, "line": None, "body": body})
            continue
        path, _, line = anchor.rpartition(":")
        if not path or not line.isdigit():
            out("error", reason="bad_anchor", anchor=anchor)
        threads.append({"anchor": anchor, "path": path, "line": int(line), "body": body})
    if not threads:
        out("error", reason="no_threads")
    for t in threads:
        if not t["body"]:
            out("error", reason="empty_body", anchor=t["anchor"])
    return threads


def post(mr, refs, thread):
    payload = {"body": thread["body"]}
    if thread["path"]:
        # position 一定要整包 JSON 送出：glab api -f "position[...]" 不會組成巢狀欄位，
        # GitLab 會把它當成一般留言收下而不報錯
        payload["position"] = {
            "position_type": "text",
            "base_sha": refs["base_sha"],
            "start_sha": refs["start_sha"],
            "head_sha": refs["head_sha"],
            "old_path": thread["path"],
            "new_path": thread["path"],
            "new_line": thread["line"],
        }
    fd, tmp = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
        return glab("-X", "POST", f"projects/:id/merge_requests/{mr}/discussions",
                    "-H", "Content-Type: application/json", "--input", tmp)
    finally:
        os.remove(tmp)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--mr", required=True)
    p.add_argument("--file", required=True)
    p.add_argument("--head", required=True)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()

    with open(a.file, encoding="utf-8-sig") as f:
        threads = parse_threads(f.read())

    mr, err = glab(f"projects/:id/merge_requests/{a.mr}")
    if err:
        out("error", reason="mr_not_found", detail=err)
    refs = mr["diff_refs"]
    head = a.head.lower()
    if not refs["head_sha"].lower().startswith(head):
        out("head_changed", reviewed_head=a.head, mr_head=refs["head_sha"], source_branch=mr["source_branch"])

    project, _ = glab("projects/:id")
    must_resolve = bool(project and project.get("only_allow_merge_if_all_discussions_are_resolved"))
    anchors = [t["anchor"] for t in threads]
    if a.dry_run:
        out("dry_run", mr_head=refs["head_sha"], threads=anchors, merge_requires_resolved=must_resolve)

    posted = []
    for t in threads:
        res, err = post(a.mr, refs, t)
        if err:
            out("error", reason="post_failed", anchor=t["anchor"], detail=err, posted=posted)
        note = res["notes"][0]
        item = {"anchor": t["anchor"], "discussion_id": res["id"], "note_id": note["id"]}
        if t["path"] and note.get("type") != "DiffNote":
            out("error", reason="not_on_code_line", posted=posted + [item])
        posted.append(item)

    out("ok", mr_head=refs["head_sha"], posted=posted, merge_requires_resolved=must_resolve)


if __name__ == "__main__":
    main()
