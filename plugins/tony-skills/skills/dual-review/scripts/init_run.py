"""建立雙審快照，或在相同工作目錄驗證先前的快照。每次只輸出一行 JSON。

python init_run.py --base main
python init_run.py --check <run_dir>
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile


def git(*args):
    r = subprocess.run(["git", "--no-optional-locks", *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.returncode, r.stdout.rstrip(), r.stderr.strip()


def fail(status, **extra):
    print(json.dumps({"status": status, **extra}, ensure_ascii=False))
    sys.exit(2)


def required(*args):
    code, value, error = git(*args)
    if code:
        fail("git_error", command=args[0], reason=error)
    return value


def commit(ref):
    code, sha, _ = git("rev-parse", "--verify", "--quiet", "--end-of-options", ref + "^{commit}")
    return None if code else sha


def choose_base(name):
    # 不 fetch，僅比較本機已有的參照。只在本地分支確實落後時優先用 origin。
    if name.startswith("-") or git("check-ref-format", "--allow-onelevel", name)[0]:
        fail("base_not_found", base=name)
    local = commit(name)
    remote = "origin/" + name
    upstream = None if name.startswith(("origin/", "refs/")) else commit(remote)
    if not local:
        if not upstream:
            fail("base_not_found", base=name)
        return remote, upstream, None
    if upstream and local != upstream:
        counts = required("rev-list", "--left-right", "--count", local + "..." + upstream)
        ahead, behind = map(int, counts.split())
        if behind and not ahead:
            return remote, upstream, f"local_behind: {behind}"
        if ahead and behind:
            return name, local, f"diverged: ahead {ahead}, behind {behind}"
    return name, local, None


def snapshot(name):
    code, top, _ = git("rev-parse", "--show-toplevel")
    if code or not top:
        fail("not_a_repo")
    dirty = required("status", "--porcelain", "--untracked-files=normal")
    if dirty:
        fail("dirty", files=dirty.splitlines()[:20])
    head = commit("HEAD")
    if not head:
        fail("head_not_found")
    branch = required("rev-parse", "--abbrev-ref", "HEAD")
    base, base_sha, note = choose_base(name)
    code, merge_base, _ = git("merge-base", base_sha, head)
    if code or not merge_base:
        fail("no_merge_base", base=base)
    info = dict(repo=top, branch=head[:7] if branch == "HEAD" else branch, head=head,
                requested_base=name, base=base, base_sha=base_sha, merge_base=merge_base)
    if note:
        info["base_note"] = note
    return info


def check(run_dir):
    with open(os.path.join(run_dir, "run.json"), encoding="utf-8") as f:
        saved = json.load(f)
    if not isinstance(saved, dict) or not isinstance(saved.get("requested_base"), str):
        fail("invalid_run")
    if (saved.get("status") != "ok" or not isinstance(saved.get("run_dir"), str)
            or not os.path.samefile(saved["run_dir"], run_dir)):
        fail("invalid_run")
    current = snapshot(saved["requested_base"])
    changed = [key for key in ("repo", "branch", "head", "base", "base_sha", "merge_base")
               if current[key] != saved.get(key)]
    if changed:
        fail("range_changed", fields=changed)
    return saved


def create(name):
    info = snapshot(name)
    start, end = info["merge_base"], info["head"]
    files = required("diff", "--no-ext-diff", "--name-only", "-z", start, end, "--")
    if not files:
        fail("empty", base=info["base"])
    info["files_changed"] = files.count("\0")
    info["commits"] = int(required("rev-list", "--count", start + ".." + end))
    safe = re.sub(r"[^\w\-]+", "_", info["branch"])[:40]
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    parent = os.path.join(tempfile.gettempdir(), "dual-review")
    os.makedirs(parent, exist_ok=True)
    prefix = f"{os.path.basename(info['repo'])[:40]}-{safe}-{stamp}-"
    info["run_dir"] = tempfile.mkdtemp(prefix=prefix, dir=parent)
    info["status"] = "ok"
    with open(os.path.join(info["run_dir"], "run.json"), "x", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    return info


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--base")
    mode.add_argument("--check", metavar="RUN_DIR")
    a = p.parse_args()
    try:
        info = check(a.check) if a.check is not None else create(a.base)
    except (OSError, ValueError) as e:
        fail("invalid_run" if a.check is not None else "init_error", reason=str(e))
    print(json.dumps(info, ensure_ascii=False))


if __name__ == "__main__":
    main()
