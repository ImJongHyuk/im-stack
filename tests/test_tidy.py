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
        worktree = cls.worktree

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
    def worktree(cls, name: str) -> Path:
        path = cls.wt / "repo" / name
        cls.git(cls.repo, "worktree", "add", "-q", "-b", name, str(path), "origin/main")
        return path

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

    def test_settings_that_hide_changes_from_git_status_do_not_hide_them_here(self):
        self.git(self.repo, "config", "status.showUntrackedFiles", "no")
        self.addCleanup(self.git, self.repo, "config", "--unset", "status.showUntrackedFiles")
        self.assertEqual(self.tidy()["dirty"]["action"], "backup")

    def test_work_inside_a_submodule_counts(self):
        g, lib = self.git, self.root / "lib"
        if not lib.exists():
            g(self.root, "init", "-q", "-b", "main", "lib")
            (lib / "lib.txt").write_text("1")
            g(lib, "add", ".")
            g(lib, "commit", "-qm", "lib")
        p = self.worktree("with-lib")
        self.addCleanup(g, self.repo, "worktree", "remove", "--force", str(p))
        g(p, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(lib), "lib")
        g(p, "config", "-f", ".gitmodules", "submodule.lib.ignore", "all")
        g(p, "add", ".")
        g(p, "commit", "-qm", "use lib")
        g(p, "push", "-q", "-u", "origin", "with-lib")
        self.assertEqual(self.tidy()["with-lib"]["action"], "keep")
        # clean and merged, but a submodule's folder is not a linked worktree
        self.assertEqual(self.tidy(scan_dir=p)["lib"]["action"], "keep")
        # changed, and hidden from a plain `git status` by `ignore = all`
        (p / "lib" / "lib.txt").write_text("2")
        self.assertEqual(self.tidy()["with-lib"]["action"], "backup")
        # committed, and the new pin pushed: the commit itself still exists only here
        g(p / "lib", "commit", "-qam", "only here")
        g(p, "add", "-f", "lib")
        g(p, "commit", "-qm", "new pin")
        g(p, "push", "-q")
        row = self.tidy()["with-lib"]
        self.assertEqual(row["action"], "backup", row)
        self.assertIn("1 unpushed", row["reason"])
        # a shallow clone has no remote branch at its commit, which came from the remote all the same
        shutil.rmtree(p / "lib")
        shutil.rmtree(Path(g(p, "rev-parse", "--absolute-git-dir").strip()) / "modules" / "lib")
        g(p, "reset", "-q", "--hard", "HEAD~1")
        g(lib, "commit", "-q", "--allow-empty", "-m", "the branch moves on")
        g(p, "-c", "protocol.file.allow=always", "-c", f"submodule.lib.url=file://{lib}",
          "submodule", "update", "-q", "--init", "--depth", "1", "lib")
        g(p, "push", "-q", "--force")
        self.assertEqual(g(p / "lib", "rev-list", "--count", "HEAD", "--not", "--remotes").strip(), "1")
        self.assertEqual(self.tidy()["with-lib"]["action"], "keep")
        # merged: the submodule is no checkout of its own that would have to be looked at first
        g(self.repo, "remote", "set-head", "origin", "with-lib")
        self.addCleanup(g, self.repo, "remote", "set-head", "origin", "main")
        self.assertEqual(self.tidy()["with-lib"]["action"], "remove-worktree")
        # git cannot read the tree: that is not "clean"
        (p / "lib" / ".git").write_text("gitdir: /nowhere\n")
        self.assertEqual(self.tidy()["with-lib"]["action"], "review")

    def test_a_checkout_inside_does_not_go_with_the_one_around_it(self):
        outer = self.worktree("outer")
        self.addCleanup(self.git, self.repo, "worktree", "remove", "--force", str(outer))
        (outer / "tools.local").mkdir()  # git ignores it, so `git status` says nothing about what is in it
        self.assertEqual(self.tidy()["outer"]["action"], "remove-worktree")
        inner = outer / "tools.local" / "inner"
        self.git(self.repo, "worktree", "add", "-q", "-b", "inner", str(inner), "origin/main")
        self.addCleanup(self.git, self.repo, "worktree", "remove", "--force", str(inner))
        row = self.tidy()["outer"]
        self.assertEqual(row["action"], "review", row)
        self.assertIn("tools.local/inner", row["reason"])
        # build output is not rebuildable if somebody works in it
        built = self.wt / "repo" / "built"
        self.git(built, "init", "-q", "target/debug/dep")
        old = time.time() - 20 * 86400
        self.addCleanup(os.utime, built / "target" / "debug", (old, old))
        self.addCleanup(shutil.rmtree, built / "target" / "debug" / "dep")
        self.assertNotEqual(self.tidy("--artifact-days", "0")["built"]["action"], "reclaim")

    def test_edits_that_git_was_told_to_ignore_are_work(self):
        p = self.wt / "repo" / "fresh"
        for flag in ("skip-worktree", "assume-unchanged"):
            self.git(p, "update-index", f"--{flag}", ".gitignore")
            (p / ".gitignore").write_text("target/\n*.local\nmine\n")
            self.assertEqual(self.git(p, "status", "--porcelain"), "")
            self.assertEqual(self.tidy()["fresh"]["action"], "backup", flag)
            self.git(p, "update-index", f"--no-{flag}", ".gitignore")
            self.git(p, "checkout", "-q", ".gitignore")
        self.assertEqual(self.tidy()["fresh"]["action"], "remove-worktree")

    @unittest.skipIf(os.geteuid() == 0, "root may read everything")
    def test_what_nobody_may_read_is_not_clean(self):
        p = self.wt / "repo" / "fresh"
        data = p / "data" / "db"
        data.mkdir(parents=True)
        (data / "row").write_text("x")
        self.addCleanup(shutil.rmtree, p / "data")
        self.addCleanup(data.chmod, 0o755)
        for mode, actions in ((0o600, ("review", "backup")), (0o000, ("review",))):  # with 600 git sees names
            data.chmod(mode)
            row = self.tidy()["fresh"]
            self.assertIn(row["action"], actions, row)
            self.assertIn("data/db", row["reason"])
        # what can be counted still is
        self.git(p, "commit", "-q", "--allow-empty", "-m", "only here")
        row = self.tidy()["fresh"]
        self.git(p, "reset", "-q", "--soft", "HEAD~1")
        self.assertEqual(row["action"], "backup", row)
        self.assertIn("1 unpushed commit(s)", row["reason"])
        self.assertIn("data/db", row["reason"])
        # a folder nobody may enter does not stop the report
        notes = self.wt / "notes"
        self.addCleanup(notes.chmod, 0o755)
        notes.chmod(0o000)
        self.assertEqual(self.tidy()["notes"]["action"], "review")
        # nor does a worktree in such a folder, and it is not "gone"
        away = self.root / "away"
        away.mkdir()
        self.git(self.repo, "worktree", "add", "-q", "-b", "far", str(away / "far"), "origin/main")
        self.addCleanup(self.git, self.repo, "worktree", "remove", "--force", str(away / "far"))
        self.addCleanup(away.chmod, 0o755)
        away.chmod(0o000)
        row = self.tidy()["far"]
        self.assertEqual(row["action"], "review", row)
        self.assertIn("ermission denied", row["reason"])

    def test_a_worktree_that_is_not_where_git_thinks(self):
        p = self.worktree("moved")
        elsewhere = self.root / "elsewhere-now"
        p.rename(elsewhere)
        self.addCleanup(self.git, self.repo, "worktree", "remove", "--force", str(elsewhere))
        self.addCleanup(self.git, elsewhere, "worktree", "repair")
        row = self.tidy()["moved"]
        self.assertEqual(row["action"], "stale-record")
        self.assertIn("git worktree repair", row["reason"])
        # and a checkout whose repository is gone, under a name that is not UTF-8
        lost = self.wt / "repo" / "lost"
        lost.mkdir()
        self.addCleanup(shutil.rmtree, lost)
        (lost / ".git").write_bytes(b"gitdir: /gone/caf\xe9\n")
        self.assertEqual(self.tidy()["lost"]["action"], "review")
        self.assertEqual(self.own(lost).returncode, 0)
        self.assertEqual(self.tidy()["lost"]["action"], "keep")

    def test_a_repository_without_a_commit(self):
        p = self.wt / "unborn"
        self.git(self.wt, "init", "-q", "unborn")
        self.addCleanup(shutil.rmtree, p)
        self.assertEqual(self.tidy()["unborn"]["action"], "keep")
        (p / "first.txt").write_text("x")
        row = self.tidy()["unborn"]
        self.assertEqual(row["action"], "backup", row)
        self.assertIn("0 unpushed commit(s), 1 uncommitted path(s) on ma", row["reason"])  # main or master
        (p / ".git" / "HEAD").write_text("nonsense\n")
        row = self.tidy()["unborn"]
        self.assertEqual(row["action"], "review", row)
        self.assertIn("fatal: ", row["reason"])

    def test_the_reason_is_what_git_said_not_its_advice(self):
        row = self.tidy(env={**self.env, "GIT_TEST_ASSUME_DIFFERENT_OWNER": "1"})["fresh"]
        self.assertEqual(row["action"], "review", row)
        self.assertIn("fatal: ", row["reason"])

    def test_a_file_written_deep_inside_is_recent_activity(self):
        old = time.time() - 20 * 86400
        deep = self.wt / "notes" / "runs" / "exp" / "out.log"
        deep.parent.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.wt / "notes" / "runs")
        deep.write_text("running")
        for d in (deep.parent, deep.parent.parent, self.wt / "notes" / "todo.md", self.wt / "notes"):
            os.utime(d, (old, old))
        self.assertEqual(self.tidy("--min-age-days", "1")["notes"]["action"], "keep")
        os.utime(deep, (old, old))
        self.assertEqual(self.tidy("--min-age-days", "1")["notes"]["action"], "review")

    def test_build_output_is_only_what_git_ignores(self):
        p = self.worktree("ships-dist")
        self.addCleanup(self.git, self.repo, "worktree", "remove", "--force", str(p))
        (p / "dist").mkdir()
        (p / "dist" / "app.js").write_text("shipped")
        self.git(p, "add", ".")
        self.git(p, "commit", "-qm", "dist is part of the product")
        self.git(p, "push", "-q", "-u", "origin", "ships-dist")
        row = self.tidy("--artifact-days", "0")["ships-dist"]
        self.assertEqual((row["action"], row["frees"]), ("keep", 0), row)

    def test_a_marked_folder_covers_what_is_in_it(self):
        group = self.wt / "repo"
        self.addCleanup((group / ".im-owner.json").unlink)
        self.assertEqual(self.own(group).returncode, 0)
        rows = self.tidy()
        self.assertEqual({rows[n]["action"] for n in ("merged", "fresh", "expired")}, {"keep"}, rows)
        # so does the marker of a checkout, which is not in the folder itself
        around, inside = self.worktree("around"), self.wt / "repo" / "around" / "wt.local"
        self.addCleanup(self.git, self.repo, "worktree", "remove", "--force", str(around))
        self.git(self.repo, "worktree", "add", "-q", "-b", "inside", str(inside), "origin/main")
        self.addCleanup(self.git, self.repo, "worktree", "remove", "--force", str(inside))
        (group / ".im-owner.json").write_text("{}")
        self.assertEqual(self.tidy()["wt.local"]["action"], "remove-worktree")
        self.assertEqual(self.own(around).returncode, 0)
        self.assertEqual(self.tidy()["wt.local"]["action"], "keep")

    def test_a_marker_in_time_is_not_replaced_by_another_session(self):
        r = self.cli("own", str(self.owned), "--session", "s-2", "--days", "0")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("s-1", r.stderr)
        self.assertEqual(self.tidy()["owned"]["action"], "keep")
        self.assertEqual(self.own(self.owned).returncode, 0)  # its own session may renew it
        self.assertEqual(self.cli("own", str(self.expired), "--session", "s-2", "--days", "-1").returncode, 0)

    def test_a_locked_worktree_is_kept(self):
        p = self.wt / "repo" / "fresh"
        self.git(self.repo, "worktree", "lock", "--reason", "on a disk that is away", str(p))
        self.addCleanup(self.git, self.repo, "worktree", "unlock", str(p))
        row = self.tidy()["fresh"]
        self.assertEqual(row["action"], "keep")
        self.assertIn("on a disk that is away", row["reason"])

    def test_an_orca_that_cannot_answer_is_mentioned(self):
        fake = self.root / "broken-orca"
        fake.mkdir()
        (fake / "orca").write_text("#!/bin/sh\nexit 1\n")
        (fake / "orca").chmod(0o755)
        (fake / "sh").symlink_to("/bin/sh")
        args = ("tidy", "--config", str(self.root / "none.toml"), "--scan", str(self.wt))
        env = {**self.env, "PATH": f"{fake}:{self.bin}"}
        self.assertIn("orca worker-list failed", self.cli(*args, env=env).stdout)
        self.assertIn("orca worker-list failed", json.loads(self.cli(*args, "--json", env=env).stdout)["note"])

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
        # a worker holds the folder around it, and what is in its own
        orca = (fake / "orca").read_text()
        for place, held in ((self.wt / "notes" / "sub", "notes"), (self.wt / "repo", "fresh")):
            (fake / "orca").write_text(orca.replace(f"::{live}'", f"::{place}'"))
            self.assertEqual(self.tidy(env={**self.env, "PATH": f"{fake}:{self.bin}"})[held]["action"], "keep", held)
        (fake / "orca").write_text(orca)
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
