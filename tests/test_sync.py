"""`im-stack sync`: installs what the layers say, and never touches what the person made."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KERNEL_SKILLS = {p.name for p in (ROOT / ".agents" / "skills").iterdir()}


class SyncTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.home = Path(td.name).resolve()
        self.skills = self.home / ".claude" / "skills"
        self.bin = self.home / ".local" / "bin"
        self.state = self.home / ".local" / "state" / "im-stack"
        self.config = self.home / ".config" / "im-stack" / "layers.toml"
        self.config.parent.mkdir(parents=True)

    def layer(self, name: str, *skills: str) -> Path:
        path = self.home / name
        for skill in skills:
            (path / ".agents" / "skills" / skill).mkdir(parents=True)
            (path / ".agents" / "skills" / skill / "SKILL.md").write_text(
                f"---\nname: {skill}\ndescription: d\n---\n", encoding="utf-8")
        (path / "always.md").write_text(f"text of {name}\n", encoding="utf-8")
        return path

    def configure(self, *layers: str, sync: str = "") -> None:
        self.config.write_text(f"[sync]\n{sync}\n" + "".join(f"[[layer]]\n{layer}\n" for layer in layers), encoding="utf-8")

    def sync(self, *args: str, code: int = 0) -> subprocess.CompletedProcess:
        env = {k: v for k, v in os.environ.items() if not k.startswith("XDG_")} | {"HOME": str(self.home)}
        r = subprocess.run([str(ROOT / "bin" / "im-stack"), "sync", *args], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        return r

    def installed(self) -> set[str]:
        return {p.name for p in self.skills.iterdir()} if self.skills.is_dir() else set()

    def test_what_the_person_made_is_kept_and_named(self):
        own = self.home / "own"
        own.mkdir()
        for folder in (self.skills, self.bin, self.home / ".codex"):
            folder.mkdir(parents=True)
        (self.skills / "verify").symlink_to(own)
        (self.bin / "decision-log.sh").symlink_to(own)
        (self.bin / "im-stack").write_text("mine\n", encoding="utf-8")
        (self.home / ".codex" / "AGENTS.md").write_text("mine\n", encoding="utf-8")
        for _ in range(2):  # the second run must not take them over either
            r = self.sync()
            for kept in (self.skills / "verify", self.bin / "decision-log.sh"):
                self.assertEqual(os.readlink(kept), str(own))
                self.assertIn(f"WARN: kept {kept}", r.stderr)
            for kept in (self.bin / "im-stack", self.home / ".codex" / "AGENTS.md"):
                self.assertEqual(kept.read_text(encoding="utf-8"), "mine\n")
                self.assertIn(f"WARN: kept {kept}", r.stderr)
        (self.skills / "verify").unlink()
        self.sync()
        self.assertEqual((self.skills / "verify").resolve(), ROOT / ".agents" / "skills" / "verify")
        # A link of ours that the person pointed elsewhere is theirs from then on.
        (self.skills / "im-on").unlink()
        (self.skills / "im-on").symlink_to(own)
        self.configure(f'path = "{self.layer("only", "one")}"')
        self.sync()
        self.assertEqual(self.installed(), {"one", "im-on"})

    def test_a_config_that_points_at_nothing_changes_nothing(self):
        layer = self.layer("team", "one")
        self.configure(f'name = "team"\npath = "{layer}"')
        self.sync()
        joined = (self.state / "always.md").read_text(encoding="utf-8")
        layer.rename(self.home / "moved")
        self.assertIn(f"layer team: {layer} has none of", self.sync(code=1).stderr)
        layer.mkdir()  # an empty folder is what a disk that is not mounted looks like
        self.assertIn(f"layer team: {layer} has none of", self.sync(code=1).stderr)
        self.configure('name = "team"')
        self.assertIn("layer team: it has no path", self.sync(code=1).stderr)
        self.config.write_text(f'[layer]\npath = "{layer}"\n', encoding="utf-8")
        self.assertIn("[[layer]]", self.sync(code=1).stderr)
        self.assertEqual(self.installed(), {"one"})
        self.assertEqual((self.state / "always.md").read_text(encoding="utf-8"), joined)

    def test_a_config_without_layers_still_installs_the_kernel(self):
        self.config.write_text('[tidy]\nscan = ["~/x"]\n', encoding="utf-8")
        self.sync()
        self.assertEqual(self.installed(), KERNEL_SKILLS)

    def test_a_folder_dropped_from_targets_is_cleaned(self):
        layer = self.layer("team", "one")
        self.configure(f'path = "{layer}"', sync='targets = ["~/a", "~/b"]')
        self.sync()
        self.configure(f'path = "{layer}"', sync='targets = ["~/a"]')
        self.sync()
        self.assertEqual([len(list((self.home / d).iterdir())) for d in ("a", "b")], [1, 0])

    def test_a_target_that_is_a_link_to_another_one(self):
        layer = self.layer("team", "one")
        self.skills.mkdir(parents=True)
        (self.home / "other").symlink_to(self.skills)
        for kept, dropped in (("~/other", "~/.claude/skills"), ("~/.claude/skills", "~/other")):
            for order in ((kept, dropped), (dropped, kept)):
                self.configure(f'path = "{layer}"', sync=f"targets = {json.dumps(order)}")
                self.sync()
                self.configure(f'path = "{layer}"', sync=f"targets = {json.dumps([kept])}")
                self.sync()
                self.assertEqual(self.installed(), {"one"}, order)

    def test_a_link_the_person_made_to_the_same_place_stays_theirs(self):
        layer, own = self.layer("team", "one"), self.home / "dotfiles"
        self.skills.mkdir(parents=True)
        own.symlink_to(layer / ".agents" / "skills" / "one")
        (self.skills / "one").symlink_to(own)
        self.configure(f'path = "{layer}"')
        self.assertEqual(self.sync().stderr, "")
        self.configure(f'path = "{layer}"\nskills = []')
        self.sync()
        self.assertEqual(os.readlink(self.skills / "one"), str(own))

    def test_skill_lists_mean_what_they_say(self):
        layer = self.layer("team", "one", "two")
        for line, expected in (("", {"one", "two"}), ("skills = []", set()), ('skills = ["one"]', {"one"}),
                               ('exclude_skills = ["one"]', {"two"})):
            self.configure(f'path = "{layer}"\n{line}')
            self.assertEqual((self.sync().stderr, self.installed()), ("", expected), line)
        self.configure(f'name = "team"\npath = "{layer}"\nskills = ["one", "tow"]')
        self.assertIn("names the skill 'tow', which layer team does not have", self.sync().stderr)

    def test_dry_run_announces_exactly_what_the_run_does(self):
        self.layer("team", "one", "two")
        steps = ['', 'skills = ["one"]']  # first install, then one skill fewer
        for extra in steps:
            self.configure(f'path = "{self.home / "team"}"\n{extra}')
            before = sorted(str(p) for p in self.home.rglob("*") if ".cache" not in p.parts)
            announced = [l.removeprefix("[dry-run] ") for l in self.sync("--dry-run").stdout.splitlines() if l.startswith("[dry-run]")]
            self.assertEqual(before, sorted(str(p) for p in self.home.rglob("*") if ".cache" not in p.parts))
            done = [l for l in self.sync().stdout.splitlines() if l.startswith(("ln ", "rm "))]
            self.assertEqual(announced, done)
            self.assertTrue(done)
        self.assertEqual([l for l in self.sync().stdout.splitlines() if l.startswith(("ln ", "rm "))], [])

    def test_remove_takes_out_what_sync_made_and_nothing_else(self):
        self.skills.mkdir(parents=True)
        (self.skills / "mine").mkdir()
        layer = self.layer("team", "one")
        self.configure(f'path = "{layer}"')
        self.sync()
        layer.rename(self.home / "moved")  # a config that no longer works must not keep it installed
        self.sync("--remove", "--dry-run")
        self.assertEqual(self.installed(), {"mine", "one"})
        self.sync("--remove")
        self.assertEqual(self.installed(), {"mine"})
        self.assertEqual([p for p in self.home.rglob("*") if p.is_symlink() and ".cache" not in p.parts], [])
        self.assertEqual(list(self.state.iterdir()), [])
        self.assertIn("does not say what im-stack linked", self.sync("--remove", code=1).stderr)

    def test_an_empty_target_list_installs_no_skills(self):
        self.configure(f'path = "{self.layer("team", "one")}"', sync="targets = []")
        self.sync()
        self.assertEqual(self.installed(), set())

    def test_text_written_into_the_joined_file_is_not_lost(self):
        (self.home / ".codex").mkdir()
        layer = self.layer("team", "one")
        self.configure(f'path = "{layer}"')
        self.sync()
        joined = (self.home / ".codex" / "AGENTS.md").resolve()
        joined.write_text(joined.read_text() + "- my own rule\n")
        self.assertIn("text that is in no layer", self.sync("--dry-run").stderr)
        self.assertIn("my own rule", joined.read_text())
        self.assertEqual(len(list(self.state.iterdir())), 2)
        r = self.sync()
        self.assertNotIn("my own rule", joined.read_text())
        kept = [f for f in self.state.iterdir() if "my own rule" in f.read_text()]
        self.assertEqual(len(kept), 1)
        self.assertIn(str(kept[0]), r.stderr)
        (layer / "always.md").write_text("a new team rule\n")
        self.assertEqual(self.sync().stderr, "")  # a changed source is not an edit
        with joined.open("ab") as f:
            f.write(b"caf\xe9\n")  # nothing says that a tool writes UTF-8
        self.sync("--remove")
        self.assertEqual(len([f for f in self.state.iterdir() if b"caf\xe9" in f.read_bytes()]), 1)

    def test_the_first_sync_after_an_update_loses_nothing(self):
        """Before 2026-12-23 the state held only {folder: [skill names]}."""
        layer, own = self.layer("team", "one", "two", "three"), self.home / "own"
        own.mkdir()
        (self.home / ".codex").mkdir()
        self.configure(f'path = "{layer}"')
        self.sync()
        state = self.state / "managed-links.json"
        old = json.dumps({str(d): ["one", "two", "three"] for d in (self.skills, self.home / ".agents" / "skills")})
        state.write_text(old, encoding="utf-8")
        with (self.home / ".codex" / "AGENTS.md").open("a", encoding="utf-8") as f:
            f.write("- my own rule\n")
        (self.skills / "three").unlink()
        (self.skills / "three").symlink_to(own)
        (self.bin / "im-stack").unlink()
        (self.bin / "im-stack").symlink_to("/moved/since/bin/im-stack")
        self.assertIn("Run `im-stack sync` once", self.sync("--remove", code=1).stderr)
        self.assertEqual((self.installed(), state.read_text(encoding="utf-8")), ({"one", "two", "three"}, old))
        self.configure(f'path = "{layer}"\nskills = ["one"]', sync='always_targets = ["~/.claude/rules/im-stack.md"]')
        self.sync()
        self.assertFalse((self.home / ".codex" / "AGENTS.md").is_symlink())
        self.assertEqual(self.installed(), {"one", "three"})  # two was im-stack's; three leads to the person's own folder
        self.assertEqual((self.bin / "im-stack").resolve(), ROOT / "bin" / "im-stack")
        self.assertEqual(len([f for f in self.state.iterdir() if "my own rule" in f.read_text(encoding="utf-8")]), 1)
        self.sync("--remove")
        self.assertEqual({p for p in self.home.rglob("*") if p.is_symlink() and ".cache" not in p.parts},
                         {self.skills / "three"})

    @unittest.skipIf(os.geteuid() == 0, "root may write everywhere")
    def test_one_folder_that_cannot_be_written_does_not_cost_the_others(self):
        layer, closed = self.layer("team", "one", "two"), self.home / "closed"
        self.configure(f'path = "{layer}"', sync='targets = ["~/closed", "~/.claude/skills"]')
        closed.mkdir()
        closed.chmod(0o555)
        self.addCleanup(closed.chmod, 0o755)
        for _ in range(2):
            self.assertIn(f"ERROR: {closed / 'one'}", self.sync(code=1).stderr)
            self.assertEqual(self.installed(), {"one", "two"})
            self.assertEqual({p.name for p in self.state.iterdir()}, {"always.md", "managed-links.json"})
        closed.chmod(0o755)
        self.sync()
        closed.chmod(0o555)
        self.sync("--remove", code=1)  # what could not be taken out is still im-stack's afterwards
        closed.chmod(0o755)
        self.sync("--remove")
        self.assertEqual(list(closed.iterdir()), [])

    def test_a_config_link_that_leads_nowhere_changes_nothing(self):
        self.configure(f'path = "{self.layer("team", "one")}"')
        self.sync()
        self.config.unlink()
        self.config.symlink_to(self.home / "moved" / "layers.toml")
        self.assertIn("there is no such file", self.sync(code=1).stderr)
        self.assertEqual(self.installed(), {"one"})

    def test_a_config_that_was_named_but_is_not_there_changes_nothing(self):
        self.configure(f'path = "{self.layer("team", "one")}"')
        self.sync()
        r = self.sync("--config", str(self.home / "layer.toml"), code=1)
        self.assertIn("layer.toml", r.stderr)
        self.assertEqual(self.installed(), {"one"})

    def test_text_where_a_list_belongs_changes_nothing(self):
        layer = self.layer("team", "one")
        for body, sync in ((f'path = "{layer}"', 'targets = "~/.claude/skills"'),
                           (f'path = "{layer}"', 'always_targets = "~/x.md"'),
                           (f'path = "{layer}"\nskills = "one"', ""),
                           (f'path = "{layer}"\nexclude_skills = "one"', "")):
            self.configure(body, sync=sync)
            r = self.sync(code=1)
            self.assertIn("must be a list", r.stderr)
            self.assertFalse(self.state.exists())

    def test_the_commands_come_from_the_layer_not_from_the_copy_that_runs(self):
        kernel = self.home / "kernel"
        (kernel / "bin").mkdir(parents=True)
        (kernel / "bin" / "im-stack").write_text("#!/bin/sh\n", encoding="utf-8")
        (kernel / "bin" / "im-stack").chmod(0o755)
        (kernel / "bin" / "__pycache__").mkdir()  # left by an editor or a run; not a command
        (kernel / "bin" / ".DS_Store").touch()
        self.configure(f'path = "{kernel}"')
        self.sync()
        self.assertEqual([p.name for p in self.bin.iterdir()], ["im-stack"])
        self.assertEqual((self.bin / "im-stack").resolve(), kernel / "bin" / "im-stack")

    def test_a_broken_state_file_changes_nothing(self):
        self.sync()
        state = self.state / "managed-links.json"
        for broken in ("{broken", "[]", '{"links": 1}', '{"links": {}}'):
            state.write_text(broken, encoding="utf-8")
            for args in ((), ("--remove",)):
                self.assertIn(f"cannot read {state}", self.sync(*args, code=1).stderr)
            self.assertEqual((self.installed(), state.read_text(encoding="utf-8")), (KERNEL_SKILLS, broken))
        state.unlink()  # what the message says to do
        self.assertEqual(self.sync().stderr, "")  # the joined text is what it was, so there is nothing to keep
        self.assertIn(str(self.skills / "verify"), json.loads(state.read_text(encoding="utf-8"))["links"])


if __name__ == "__main__":
    unittest.main()
