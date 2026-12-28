"""Offline regression tests for isolated dual-review runs. No remote, model or real MR."""
import json
import shutil
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = (Path(__file__).resolve().parents[1] / "plugins" / "tony-skills"
           / "skills" / "dual-review" / "scripts")


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "雙審 sample"
        self.repo.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(TEMP=tmp.name, TMP=tmp.name, TMPDIR=tmp.name,
                        GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
                        GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid")
        self.git("init", "-q", "-b", "main")
        self.file = self.repo / "name with spaces.txt"
        self.base = self.revision("first")
        self.git("update-ref", "refs/heads/main", self.base)
        self.git("symbolic-ref", "HEAD", "refs/heads/feature/check")
        self.head = self.revision("second", self.base)
        self.git("update-ref", "HEAD", self.head)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, env=self.env).decode().strip()

    def revision(self, text, parent=None):
        self.file.write_bytes(text.encode())
        self.git("add", "--", self.file.name)
        parents = ["-p", parent] if parent else []
        return self.git("commit-tree", self.git("write-tree"), *parents, "-m", "test: " + text)

    def invoke(self, *args, expected="ok"):
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "init_run.py"), *args],
                                cwd=self.repo, env=self.env, capture_output=True)
        self.assertEqual(result.returncode, 0 if expected == "ok" else 2, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["status"], expected, output)
        return output

    def test_parallel_directories_and_recheck(self):
        first, second = [self.invoke("--base", "main") for _ in range(2)]
        self.assertNotEqual(first["run_dir"], second["run_dir"])
        self.assertEqual(self.invoke("--check", first["run_dir"]), first)
        self.assertEqual((first["head"], first["base_sha"], first["merge_base"]),
                         (self.head, self.base, self.base))
        self.assertEqual((first["commits"], first["files_changed"]), (1, 1))
        self.assertFalse(self.git("status", "--porcelain"))

    def test_target_changed(self):
        run = self.invoke("--base", "main")
        self.git("update-ref", "refs/heads/main", self.head)
        changes = self.invoke("--check", run["run_dir"], expected="range_changed")
        self.assertIn("base_sha", changes["fields"])

    def test_head_changed(self):
        run = self.invoke("--base", "main")
        self.git("update-ref", "HEAD", self.revision("third", self.head))
        changes = self.invoke("--check", run["run_dir"], expected="range_changed")
        self.assertIn("head", changes["fields"])

    def test_other_branch_same_head(self):
        run = self.invoke("--base", "main")
        self.git("branch", "same", self.head)
        self.git("symbolic-ref", "HEAD", "refs/heads/same")
        changes = self.invoke("--check", run["run_dir"], expected="range_changed")
        self.assertEqual(changes["fields"], ["branch"])

    def test_other_worktree_same_refs(self):
        run = self.invoke("--base", "main")
        other = self.root / "another"
        self.repo.rename(other)
        self.repo = other
        changes = self.invoke("--check", run["run_dir"], expected="range_changed")
        self.assertEqual(changes["fields"], ["repo"])

    def test_mixed_run_markers(self):
        one = Path(self.invoke("--base", "main")["run_dir"])
        two = Path(self.invoke("--base", "main")["run_dir"])
        shutil.copyfile(one / "run.json", two / "run.json")
        self.invoke("--check", str(two), expected="invalid_run")

    def test_dirty_at_start_and_after_review(self):
        self.git("config", "status.showUntrackedFiles", "no")
        run = self.invoke("--base", "main")
        (self.repo / "untracked").write_bytes(b"unstaged")
        self.invoke("--base", "main", expected="dirty")
        self.invoke("--check", run["run_dir"], expected="dirty")

    def test_missing_or_empty(self):
        self.invoke("--base", "no-such-branch", expected="base_not_found")
        self.invoke("--base", "HEAD", expected="empty")
        self.invoke("--check", str(self.root), expected="invalid_run")

    def test_origin_is_ahead_or_only_remote(self):
        self.git("update-ref", "refs/remotes/origin/main", self.head)
        self.git("update-ref", "refs/remotes/origin/release", self.base)
        self.git("update-ref", "HEAD", self.revision("third", self.head))
        result = self.invoke("--base", "main")
        self.assertEqual(result["base"], "origin/main")
        self.assertEqual(result["base_sha"], self.head)
        self.assertIn("local_behind", result["base_note"])
        self.assertEqual(self.invoke("--base", "release")["base"], "origin/release")

    def test_diverged_or_unrelated_history(self):
        self.git("update-ref", "refs/heads/other", self.revision("separate"))
        self.git("update-ref", "refs/remotes/origin/main", self.git("rev-parse", "other"))
        self.git("restore", "--source", "HEAD", "--staged", "--worktree", "--", self.file.name)
        result = self.invoke("--base", "main")
        self.assertIn("diverged", result["base_note"])
        self.assertEqual(result["base"], "main")
        self.invoke("--base", "other", expected="no_merge_base")


if __name__ == "__main__":
    unittest.main()
