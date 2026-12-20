"""從 T3 在待審 repo 執行 Codex 原生 review 或質詢，結果寫檔，結束時寫 <輸出檔>.done.json。

  review：codex review --base <base>，stdout 寫入 <run-dir>/codex-review.md
  ask   ：接回 review 的 session（codex exec resume）回答質詢，保留它審過的脈絡；
          沒有 session id 時退回新開一個唯讀的 codex exec

模型與 effort 沒給就不帶參數，沿用 ~/.codex/config.toml。兩種模式都強制唯讀 sandbox。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys


def overrides(model, effort):
    args = ["-c", 'sandbox_mode="read-only"']
    if model:
        args += ["-c", f'model="{model}"']
    if effort:
        args += ["-c", f'model_reasoning_effort="{effort}"']
    return args


def review_session(log):
    """只採用這次 CLI 在標頭回報的 ID，避免接到同一 repo 內同時啟動的其他對話。"""
    with open(log, encoding="utf-8", errors="replace") as f:
        for _ in range(32):
            line = f.readline().strip()
            if not line or line in ("user", "exec", "codex"):
                break
            match = re.fullmatch(r"session id:\s*([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})", line)
            if match:
                return match.group(1)
    return None


def write_done(out, **info):
    with open(out + ".done.json", "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False)


def review(a, codex):
    out = os.path.join(a.run_dir, "codex-review.md")
    log = os.path.join(a.run_dir, "codex-review.log")
    cmd = [codex, "--no-daemon", "review", "--base", a.base] + overrides(a.model, a.effort)
    # T3 會把指令輸出帶回對話，兩份原始紀錄只留在這次的執行目錄。
    with open(out, "wb") as fo, open(log, "wb") as fe:
        code = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=fo, stderr=fe).returncode
    sid = review_session(log)
    write_done(out, exit_code=code, session_id=sid, output=out, log=log)
    print(f"\n[dual-review] Codex 審查結束（exit {code}），結果：{out}", flush=True)


def ask(a, codex):
    with open(a.prompt_file, encoding="utf-8-sig") as f:
        prompt = f.read()
    if a.session:
        cmd = [codex, "--no-daemon", "exec", "resume", a.session, "-o", a.out] + overrides(a.model, a.effort) + ["-"]
    else:
        cmd = [codex, "--no-daemon", "exec", "-o", a.out] + overrides(a.model, a.effort) + ["-"]
    log = a.out + ".log"
    with open(log, "wb") as fe:
        code = subprocess.run(cmd, input=prompt.encode("utf-8"), stdout=subprocess.DEVNULL, stderr=fe).returncode
    write_done(a.out, exit_code=code, session_id=a.session, output=a.out, log=log, resumed=bool(a.session))
    print(f"\n[dual-review] Codex 質詢結束（exit {code}），結果：{a.out}", flush=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    codex = shutil.which("codex")
    if not codex:
        print("找不到 codex CLI")
        sys.exit(1)

    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("review")
    r.add_argument("--base", required=True)
    r.add_argument("--run-dir", required=True)
    q = sub.add_parser("ask")
    q.add_argument("--prompt-file", required=True)
    q.add_argument("--out", required=True)
    q.add_argument("--session")
    for s in (r, q):
        s.add_argument("--model")
        s.add_argument("--effort")
    a = p.parse_args()
    (review if a.mode == "review" else ask)(a, codex)


if __name__ == "__main__":
    main()
