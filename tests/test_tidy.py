"""`im-stack tidy` (report only) and `im-stack own`, against real git repositories."""
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = str(ROOT / "bin" / "im-stack")
GIT_ENV = {
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
}


class TidyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        t = cls.root = Path(cls.td.name)
        # PATH holds only git and uv: no real `orca`, no user tools.
        cls.bin = t / "bin"
        cls.bin.mkdir()
        for tool in ("git", "uv"):
            (cls.bin / tool).symlink_to(shutil.which(tool))
        cls.env = {**os.environ, **GIT_ENV, "PATH": str(cls.bin)}
        for v in ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID"):
            cls.env.pop(v, None)
        g = cls.git
        g(t, "init", "-q", "--bare", "-b", "main", "origin.git")
        g(t, "clone", "-q", "origin.git", "repo")
        repo = cls.repo = t / "repo"
        (repo / ".gitignore").write_text("target/\n*.local\n")
        g(repo, "add", ".")
        g(repo, "commit", "-qm", "init")
        g(repo, "push", "-q", "origin", "main")
        g(repo, "remote", "set-head", "origin", "main")
        wt = cls.wt = t / "wt"
        group = wt / "repo"

        def worktree(name: str, base: str = "origin/main") -> Path:
            path = group / name
            g(repo, "worktree", "add", "-q", "-b", name, str(path), base)
            return path

        # merged: committed, pushed, fast-forwarded into main; one ignored file.
        p = worktree("merged")
        (p / "a.txt").write_text("a")
        g(p, "add", "a.txt")
        g(p, "commit", "-qm", "a")
        g(p, "push", "-q", "origin", "HEAD:main")
        (p / "notes.local").write_text("kept out of git")
        # fresh: created and never committed on.
        worktree("fresh")
        # unpushed: a commit that exists only here.
        p = worktree("unpushed")
        (p / "b.txt").write_text("b")
        g(p, "add", "b.txt")
        g(p, "commit", "-qm", "b")
        # dirty: at the tip of main, but with an untracked file.
        p = worktree("dirty")
        (p / "draft.txt").write_text("unsaved work")
        # gone: pushed to its own remote branch, which was then deleted (squash-merge shape).
        p = worktree("gone")
        (p / "c.txt").write_text("c")
        g(p, "add", "c.txt")
        g(p, "commit", "-qm", "c")
        g(p, "push", "-q", "-u", "origin", "gone")
        g(repo, "push", "-q", "origin", "--delete", "gone")
        g(repo, "fetch", "-q", "--prune")
        # built: pushed, not merged, with build output idle for 20 days.
        p = worktree("built")
        (p / "d.txt").write_text("d")
        g(p, "add", "d.txt")
        g(p, "commit", "-qm", "d")
        g(p, "push", "-q", "-u", "origin", "built")
        (p / "target" / "debug").mkdir(parents=True)
        (p / "target" / "debug" / "out.bin").write_bytes(b"x" * 4096)
        old = time.time() - 20 * 86400
        for dirpath, dirs, files in os.walk(p / "target"):
            for n in dirs + files:
                os.utime(Path(dirpath) / n, (old, old))
            os.utime(dirpath, (old, old))
        # owned / expired: merged-looking worktrees carrying an owner marker.
        cls.owned = worktree("owned")
        cls.expired = worktree("expired")
        (wt / "empty").mkdir()
        (wt / "notes").mkdir()
        (wt / "notes" / "todo.md").write_text("x")
        (wt / ".tool-private").mkdir()

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    @classmethod
    def git(cls, cwd: Path, *args: str) -> str:
        r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                           env={**os.environ, **GIT_ENV})
        if r.returncode:
            raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
        return r.stdout

    def cli(self, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
        return subprocess.run([CLI, *args], capture_output=True, text=True, env=env or self.env)

    def tidy(self, *extra: str, env: dict | None = None, scan_dir: Path | None = None) -> dict[str, dict]:
        r = self.cli("tidy", "--config", str(self.root / "none.toml"), "--scan", str(scan_dir or self.wt),
                     "--repos", str(self.repo), "--min-age-days", "0", "--json", *extra, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = json.loads(r.stdout)["rows"]
        return {Path(row["path"]).name: row for row in rows}

    def own(self, path: Path, *extra: str) -> subprocess.CompletedProcess:
        return self.cli("own", str(path), "--session", "s-1", "--purpose", "test", *extra)

    def setUp(self):
        self.assertEqual(self.own(self.owned).returncode, 0)
        self.assertEqual(self.own(self.expired, "--days", "-1").returncode, 0)

    def test_each_rule(self):
        rows = self.tidy()
        expect = {
            "merged": "remove-worktree", "fresh": "remove-worktree", "unpushed": "backup",
            "dirty": "backup", "gone": "backup", "built": "reclaim", "owned": "keep",
            "expired": "remove-worktree", "empty": "remove", "notes": "review",
        }
        self.assertEqual({k: rows[k]["action"] for k in expect if k in rows}, expect)
        self.assertIn("merged into origin/main", rows["merged"]["reason"])
        self.assertIn("notes.local", rows["merged"]["reason"])
        self.assertIn("no commits since it was created", rows["fresh"]["reason"])
        self.assertIn("owned by s-1", rows["owned"]["reason"])
        self.assertIn("target", rows["built"]["reason"])
        # dot entries belong to tools; a directory of checkouts is a group, not a candidate.
        self.assertNotIn(".tool-private", rows)
        self.assertNotIn("repo", rows)

    def test_never_removes_work_that_exists_nowhere_else(self):
        rows = self.tidy()
        for name in ("unpushed", "dirty", "gone"):
            self.assertEqual(rows[name]["action"], "backup", rows[name])
            self.assertEqual(rows[name]["frees"], 0)

    def test_recent_activity_is_left_alone(self):
        rows = self.tidy("--min-age-days", "1")
        for name in ("empty", "notes", "fresh", "dirty"):
            self.assertEqual(rows[name]["action"], "keep", rows[name])
            self.assertIn("too recent", rows[name]["reason"])

    def test_report_changes_nothing_on_disk(self):
        def snapshot() -> dict[str, tuple]:
            out = {}
            for dirpath, dirs, files in os.walk(self.root):
                for n in dirs + files:
                    st = os.lstat(os.path.join(dirpath, n))
                    out[os.path.join(dirpath, n)] = (st.st_size, st.st_mtime_ns)
            return out

        before = snapshot()
        self.tidy()
        r = self.cli("tidy", "--config", str(self.root / "none.toml"), "--scan", str(self.wt),
                     "--repos", str(self.repo))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("report only, nothing was changed", r.stdout)
        self.assertEqual(snapshot(), before)

    def test_running_orca_worker_keeps_and_missing_one_is_stale(self):
        fake = self.root / "orca-bin"
        fake.mkdir(exist_ok=True)
        live, gone = self.wt / "repo" / "merged", self.wt / "repo" / "vanished"
        (fake / "orca").write_text(
            "#!/bin/sh\n"
            f"echo 'dispatchId=ctx_live state=running liveness=running workspace=x::{live}'\n"
            f"echo 'dispatchId=ctx_old state=stopped liveness=exited workspace=x::{gone}'\n")
        (fake / "orca").chmod(0o755)
        (fake / "sh").symlink_to("/bin/sh")
        rows = self.tidy(env={**self.env, "PATH": f"{fake}:{self.bin}"})
        self.assertEqual(rows["merged"]["action"], "keep")
        self.assertIn("ctx_live", rows["merged"]["reason"])
        self.assertEqual(rows["vanished"]["action"], "stale-record")
        # a record outside the scanned dirs is not this report's business
        rows = self.tidy(env={**self.env, "PATH": f"{fake}:{self.bin}"}, scan_dir=self.wt / "repo")
        self.assertIn("vanished", rows)
        rows = self.tidy(env={**self.env, "PATH": f"{fake}:{self.bin}"}, scan_dir=self.root / "elsewhere")
        self.assertNotIn("vanished", rows)

    def test_config_section_and_nothing_configured(self):
        r = self.cli("tidy", "--config", str(self.root / "none.toml"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("nothing to scan", r.stderr)
        cfg = self.root / "layers.toml"
        cfg.write_text(f'[tidy]\nscan = ["{self.wt}"]\nmin_age_days = 0\nbackup_dir = "{self.root}/bk"\n')
        r = self.cli("tidy", "--config", str(cfg), "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = {Path(x["path"]).name: x for x in json.loads(r.stdout)["rows"]}
        self.assertEqual(rows["empty"]["action"], "remove")
        self.assertIn(f"{self.root}/bk", rows["unpushed"]["reason"])

    def test_own_marks_without_dirtying_the_worktree(self):
        self.assertEqual(self.git(self.owned, "status", "--porcelain"), "")
        marker = Path(self.git(self.owned, "rev-parse", "--absolute-git-dir").strip()) / "im-owner.json"
        data = json.loads(marker.read_text())
        self.assertEqual((data["session"], data["purpose"]), ("s-1", "test"))
        plain = self.wt / "notes"
        self.assertEqual(self.own(plain).returncode, 0)
        self.assertTrue((plain / ".im-owner.json").is_file())
        (plain / ".im-owner.json").unlink()
        r = self.cli("own", str(plain))  # no session id in the environment
        self.assertEqual(r.returncode, 2)
        self.assertIn("--session", r.stderr)
        r = self.cli("own", str(plain), env={**self.env, "CLAUDE_CODE_SESSION_ID": "env-9"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads((plain / ".im-owner.json").read_text())["session"], "env-9")
        (plain / ".im-owner.json").unlink()


if __name__ == "__main__":
    unittest.main()
