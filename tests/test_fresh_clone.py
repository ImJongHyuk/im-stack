"""A fresh clone must work on its own: sync into an empty HOME, then run every gate.

The clone is the repository's tracked files (exactly what `git clone` delivers,
including edits not yet committed, so the test judges what is about to be
committed). HOME is empty, and PATH holds only the synced bin directory, uv
and the system directories, so nothing from the developer's own setup can
stand in for a missing file. uv's cache and interpreters are shared with the
outer environment only to avoid re-downloading Python.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GIT_ID = {
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
}


def tracked_copy(dst: Path) -> None:
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"],
                         capture_output=True, check=True).stdout
    for name in filter(None, out.decode().split("\0")):
        src = ROOT / name
        if src.is_file():
            (dst / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst / name, follow_symlinks=False)  # git delivers a link as a link


def uv_value(*args: str) -> str:
    return subprocess.run(["uv", *args], capture_output=True, text=True, check=True).stdout.strip()


class FreshCloneTests(unittest.TestCase):
    def setUp(self):
        uv = shutil.which("uv")
        if not uv:
            self.fail("uv is required (see README § Install)")
        self.td = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.td, ignore_errors=True)
        self.clone = self.td / "im-stack"
        self.home = self.td / "home"
        self.home.mkdir()
        uvbin = self.td / "uvbin"
        uvbin.mkdir()
        (uvbin / "uv").symlink_to(Path(uv).resolve())
        tracked_copy(self.clone)
        self.env = {
            "HOME": str(self.home),
            "PATH": os.pathsep.join([str(self.home / ".local" / "bin"), str(uvbin),
                                     "/usr/local/bin", "/usr/bin", "/bin"]),
            "LANG": "C.UTF-8",
            "UV_CACHE_DIR": uv_value("cache", "dir"),
            "UV_PYTHON_INSTALL_DIR": uv_value("python", "dir"),
            **GIT_ID,
        }

    def run_cmd(self, *cmd, extra=None, cwd=None):
        return subprocess.run([str(c) for c in cmd], cwd=cwd, env={**self.env, **(extra or {})},
                              capture_output=True, text=True)

    def ok(self, *cmd, extra=None, cwd=None):
        r = self.run_cmd(*cmd, extra=extra, cwd=cwd)
        self.assertEqual(r.returncode, 0, f"{cmd}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}")
        return r

    def make_repo(self) -> Path:
        repo = self.td / "repo"
        repo.mkdir()
        self.ok("git", "init", "-q", "-b", "main", cwd=repo)
        (repo / "a.py").write_text("def f():\n    return 1\n", encoding="utf-8")
        self.ok("git", "add", "a.py", cwd=repo)
        self.ok("git", "commit", "-q", "-m", "base", cwd=repo)
        self.ok("git", "checkout", "-q", "-b", "change", cwd=repo)
        (repo / "a.py").write_text("def f():\n    return 2\n", encoding="utf-8")
        self.ok("git", "commit", "-q", "-am", "change", cwd=repo)
        return repo

    def test_sync_then_every_gate_from_path(self):
        self.ok(self.clone / "bin" / "im-stack", "sync")
        for skill in (self.clone / ".agents" / "skills").iterdir():
            for target in (".claude", ".agents"):
                self.assertTrue((self.home / target / "skills" / skill.name).is_symlink(), skill.name)
        for tool in ("im-stack", "review-receipt.py", "decision-log.sh"):
            self.assertTrue((self.home / ".local" / "bin" / tool).is_symlink(), tool)

        # Every gate is called by bare name, the way the skills tell an agent to.
        self.ok("im-stack", "check", "--root", self.clone, "--public-guard", "--self-contained")
        repo = self.make_repo()
        self.ok("im-stack", "resolve", "--cwd", repo)

        receipt = self.td / "receipt.json"
        self.ok("review-receipt.py", "write", "--repo", repo, "--base", "main", "--head", "HEAD",
                "--verdict", "PASS", "--reviewer", "test, none, low",
                "--independence", "single-family", "--out", receipt,
                extra={"CLAUDE_CODE_SESSION_ID": "writer"})
        r = self.ok("review-receipt.py", "check", receipt, "--head", "HEAD", "--base", "main",
                    cwd=repo)
        self.assertIn("ok:", r.stdout)
        self.assertIn("Review: PASS", self.ok("review-receipt.py", "summary", receipt).stdout)

        # A changed patch is refused (exit 1), even with only whitespace changed.
        (repo / "a.py").write_text("def f():\n     return 2\n", encoding="utf-8")
        self.ok("git", "commit", "-q", "--amend", "-am", "change", cwd=repo)
        r = self.run_cmd("review-receipt.py", "check", receipt, "--head", "HEAD", "--base", "main",
                         cwd=repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("REFUSED", r.stdout)

        log = self.td / "decisions.tsv"
        self.ok("decision-log.sh", log, "phase", "decision", "why", "evidence", "result")
        self.assertEqual(len(log.read_text(encoding="utf-8").splitlines()), 2)
        log.write_text(log.read_text(encoding="utf-8").rstrip("\n"), encoding="utf-8")  # as some editors leave it
        self.ok("decision-log.sh", log, "p", "two\nlines", "a\ttab", '=SUM("A1")', "-1")
        rows = [line.split("\t") for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([len(row) for row in rows], [6, 6, 6])
        self.assertEqual(rows[2][1:], ["p", "two lines", "a tab", "'=SUM('A1')", "'-1"])

        # Defaults must not assume anyone's directory layout: after every
        # command ran with its defaults, HOME holds only the standard places.
        self.ok("im-stack", "audit", "--days", "1")
        r = self.ok("im-stack", "resolve", "--cwd", repo, "--json")
        self.assertNotIn("/dev/", r.stdout)
        self.assertEqual(sorted(p.name for p in self.home.iterdir()), [".agents", ".claude", ".local"])


if __name__ == "__main__":
    unittest.main()
