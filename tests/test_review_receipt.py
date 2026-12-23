"""The promises in gates/review-receipt.py's docstring, one test each."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RR = str(ROOT / "gates" / "review-receipt.py")
ENV = {
    **{k: v for k, v in os.environ.items() if k not in ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID")},
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
}


class ReviewReceiptTests(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.addCleanup(subprocess.run, ["rm", "-rf", str(self.td)])
        self.repo = self.td / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.put("a.py", "def f():\n    return 1\n")
        self.put("b.txt", "b\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "base")
        self.git("checkout", "-q", "-b", "pr")
        self.put("a.py", "def f():\n    return 2\n")
        self.git("commit", "-q", "-am", "change")
        self.receipt = self.td / "r.json"

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.repo, env=ENV, check=True,
                              capture_output=True, text=True).stdout.strip()

    def put(self, name, text):
        (self.repo / name).write_text(text, encoding="utf-8")

    def rr(self, *args, session="writer", cwd=None):
        env = {**ENV, "CLAUDE_CODE_SESSION_ID": session} if session else ENV
        return subprocess.run([RR, *map(str, args)], cwd=cwd or self.repo, env=env,
                              capture_output=True, text=True)

    def write(self, *extra, base="main", verdict="PASS"):
        r = self.rr("write", "--repo", self.repo, "--base", base, "--head", "HEAD", "--verdict", verdict,
                    "--reviewer", "test, none, low", "--independence", "single-family",
                    "--out", self.receipt, *extra)
        self.assertEqual(r.returncode, 0, r.stderr)

    def check(self, *extra, session="checker", cwd=None):
        return self.rr("check", self.receipt, "--head", "HEAD", "--base", "main", *extra,
                       session=session, cwd=cwd)

    def test_rebase_over_other_files_keeps_the_verdict(self):
        self.write()
        self.git("checkout", "-q", "main")
        self.put("b.txt", "b2\n")
        self.git("commit", "-q", "-am", "unrelated")
        self.git("checkout", "-q", "pr")
        self.git("rebase", "-q", "main")
        r = self.check()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("same change now at", r.stdout)

    def test_rebase_over_a_change_to_a_reviewed_file_is_refused(self):
        self.write()
        self.git("checkout", "-q", "main")
        self.put("a.py", "# header\ndef f():\n    return 1\n")
        self.git("commit", "-q", "-am", "touch a.py")
        self.git("checkout", "-q", "pr")
        self.git("rebase", "-q", "main")
        r = self.check()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("a.py", r.stdout)

    def test_the_authors_own_review_is_refused(self):
        self.write()
        self.assertEqual(self.check("--as-merger", session="writer").returncode, 1)
        self.assertEqual(self.check("--author", "writer").returncode, 1)
        self.assertEqual(self.check("--author", "someone-else").returncode, 0)

    def test_a_tool_without_a_session_id_can_review_but_not_pass_silently(self):
        write = ["write", "--repo", self.repo, "--base", "main", "--head", "HEAD", "--verdict", "PASS",
                 "--reviewer", "x", "--independence", "other-runtime", "--out", self.receipt]
        r = self.rr(*write, session=None)
        self.assertEqual((r.returncode, self.receipt.exists()), (2, False))
        self.assertIn("--session", r.stderr)
        r = self.rr(*write, "--session", "reviewer-1", session="writer")  # would be recorded as the writer's
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("CLAUDE_CODE_SESSION_ID=writer", r.stderr)
        self.assertEqual(self.rr(*write, "--session", "reviewer-1", session=None).returncode, 0)
        self.assertEqual(self.check("--as-merger").returncode, 0)
        self.assertEqual(self.check("--author", "reviewer-1").returncode, 1)
        r = self.check("--as-merger", session=None)  # who merges is unknown, so nothing is compared
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("--author", r.stderr)

    def test_only_a_pass_passes(self):
        for verdict, code in (("PASS", 0), ("PASS+NOTES", 0), ("FAIL", 1)):
            self.write(verdict=verdict)
            self.assertEqual(self.check().returncode, code, verdict)

    def test_a_review_of_the_last_commit_does_not_cover_the_rest(self):
        self.put("b.txt", "second commit\n")
        self.git("commit", "-q", "-am", "second")
        self.write(base="HEAD~1")
        r = self.check()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("a.py", r.stdout)
        self.assertEqual(self.rr("check", self.receipt, "--head", "HEAD").returncode, 2)  # the base must be named

    def test_a_report_changed_after_the_verdict_is_refused(self):
        report = self.td / "report.md"
        report.write_text("one finding\n", encoding="utf-8")
        self.write("--report", report)
        self.assertEqual(self.check().returncode, 0)
        report.write_text("no findings\n", encoding="utf-8")
        r = self.check()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("changed after the verdict", r.stdout)

    def test_a_mode_alone_is_a_change(self):
        self.write()
        self.git("update-index", "--chmod=+x", "a.py")
        self.git("commit", "-q", "-m", "executable")
        self.assertEqual(self.check().returncode, 1)

    @unittest.skipIf(sys.platform == "darwin", "this file system refuses such names")
    def test_a_file_name_that_is_not_utf8(self):
        (self.repo / os.fsdecode(b"caf\xe9.txt")).write_text("x", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "latin-1 name")
        self.write()
        self.assertEqual(self.check().returncode, 0)
        (self.repo / os.fsdecode(b"caf\xe9.txt")).write_text("y", encoding="utf-8")
        self.git("commit", "-q", "-am", "changed")
        r = self.check()
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("caf", r.stdout)

    def test_an_empty_change_cannot_be_reviewed(self):
        r = self.rr("write", "--repo", self.repo, "--base", "HEAD", "--head", "HEAD",
                    "--verdict", "PASS", "--reviewer", "x", "--independence", "single-family",
                    "--out", self.receipt)
        self.assertEqual(r.returncode, 2)
        self.assertIn("changes nothing", r.stderr)

    def test_head_is_resolved_in_the_linked_worktree(self):
        self.write()
        wt = self.td / "wt"
        self.git("checkout", "-q", "main")  # the control checkout's HEAD now has no change
        self.git("worktree", "add", "-q", str(wt), "pr")
        r = self.check("--repo", wt)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_receipt_is_portable(self):
        self.write()
        data = json.loads(self.receipt.read_text(encoding="utf-8"))
        self.assertNotIn(str(self.td), json.dumps({k: v for k, v in data.items() if k != "report"}))


if __name__ == "__main__":
    unittest.main()
