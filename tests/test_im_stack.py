import datetime as dt
import hashlib
import json
import os
import sqlite3
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = str(ROOT / "bin" / "im-stack")


def run_cli(*args: str, home: str | None = None) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("XDG_")} | {"HOME": home} if home else None
    return subprocess.run([CLI, *args], capture_output=True, text=True, env=env)


class ImStackTests(unittest.TestCase):
    def test_kernel_check_passes_public_guard(self):
        r = run_cli("check", "--root", str(ROOT), "--public-guard", "--self-contained")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_public_guard_catches_leaks_by_mutation(self):
        with tempfile.TemporaryDirectory() as td:
            root, layer = Path(td) / "root", Path(td) / "layer"
            for folder in (root / "tests", root / "bin", layer / "adapters", Path(td) / ".config" / "im-stack"):
                folder.mkdir(parents=True)
            (layer / "private-terms.txt").write_text("Acme Corp\n\n", encoding="utf-8")
            (Path(td) / ".config" / "im-stack" / "layers.toml").write_text(
                f'[[layer]]\nname = "team"\npath = "{layer}"\n', encoding="utf-8")
            note = root / "tests" / "note.txt"  # tests are as public as everything else

            def guard(text: str) -> subprocess.CompletedProcess:
                note.write_text(text, encoding="utf-8")
                return run_cli("check", "--root", str(root), "--public-guard", home=td)

            r = guard("version 10.0.1 of a clean file\n")
            self.assertEqual((r.returncode, r.stderr), (0, ""))
            for leak in ("made for acme corp", "host 192.168" + ".1.1", "host 10.1" + ".2.3", "host 172.20" + ".0.9"):
                r = guard(f"fine\n{leak}\n")
                self.assertEqual(r.returncode, 1, leak)
                self.assertIn("tests/note.txt:2: public-guard", r.stderr)
            guard("clean again\n")
            (root / "tests" / "Acme Corp.md").write_text("", encoding="utf-8")
            r = run_cli("check", "--root", str(root), "--public-guard", home=td)
            self.assertEqual(r.returncode, 1)
            # Without a list the guard says what it could not look for.
            (layer / "private-terms.txt").unlink()
            r = run_cli("check", "--root", str(root), "--public-guard", home=td)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("no layer has a private-terms.txt", r.stderr)

    def test_check_refuses_a_folder_with_nothing_to_check(self):
        with tempfile.TemporaryDirectory() as td:
            for root in (td, f"{td}/not-there"):
                r = run_cli("check", "--root", root)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("nothing was checked", r.stderr)

    def test_bad_adapters_are_named_by_check_and_resolve(self):
        cases = {
            '[adapter]\nname = "x"\n[match]\nremote_regex = "org/(repo"\n': "remote_regex is not a regular expression",
            '[adapter]\nname = "x"\n[match]\nremote = "org/repo"\n': "can never match",
            '[match]\nremote_regex = "org/repo"\n': "[adapter] is missing",
            '[adapter]\nverify = "make test"\n[match]\nremote_regex = "org/repo"\n': "verify must be a list",
            '[adapter\n': "invalid TOML",
        }
        with tempfile.TemporaryDirectory() as td:
            adapter = Path(td) / "layer" / "adapters" / "x.toml"
            adapter.parent.mkdir(parents=True)
            cfg = Path(td) / "layers.toml"
            cfg.write_text(f'[[layer]]\nname = "l"\npath = "{td}/layer"\n', encoding="utf-8")
            for text, reason in cases.items():
                adapter.write_text(text, encoding="utf-8")
                for r in (run_cli("check", "--root", f"{td}/layer"), run_cli("resolve", "--cwd", td, "--config", str(cfg))):
                    self.assertEqual(r.returncode, 1, r.stdout)
                    self.assertIn(reason, r.stderr)
                    self.assertIn("x.toml", r.stderr)
                    self.assertNotIn("Traceback", r.stderr)

    def test_resolve_says_what_is_not_set_and_what_else_matched(self):
        with tempfile.TemporaryDirectory() as td:
            subprocess.run(["git", "-C", td, "init", "-q"], check=True)
            subprocess.run(["git", "-C", td, "remote", "add", "origin", "https://example.com/you/app-web.git"], check=True)
            (Path(td) / "adapters").mkdir()
            for name, pattern in (("app", "/app"), ("app-web", "/app-web")):
                (Path(td) / "adapters" / f"{name}.toml").write_text(
                    f'[adapter]\nname = "{name}"\n[match]\nremote_regex = "you{pattern}"\n', encoding="utf-8")
            cfg = Path(td) / "layers.toml"
            cfg.write_text(f'[[layer]]\npath = "{td}"\n', encoding="utf-8")
            r = run_cli("resolve", "--cwd", td, "--config", str(cfg))
            self.assertIn("2 adapters match", r.stdout)
            self.assertIn("app-web.toml", r.stdout)
            self.assertIn("branch      : (not set)", r.stdout)  # never a made-up "main" or push policy
            self.assertIn("push_policy : (not set)", r.stdout)

    def test_check_and_sync_name_what_is_wrong_with_a_skill(self):
        good = "---\nname: demo\ndescription: d\n---\n"
        cases = {
            "missing SKILL.md": None,
            "missing frontmatter 'name'": "---\ndescription: d\n---\n",
            "'other' != directory 'demo'": good.replace("demo", "other"),
            "missing frontmatter 'description'": "---\nname: demo\n---\n",
            "exceeds 500-line": good + "x\n" * 500,
            "broken relative link 'gone.md'": good + "[x](gone.md) [y](https://example.com)\n",
        }
        with tempfile.TemporaryDirectory() as td:
            skill = Path(td) / "layer" / ".agents" / "skills" / "demo" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            cfg = Path(td) / "layers.toml"
            cfg.write_text(f'[[layer]]\npath = "{td}/layer"\n', encoding="utf-8")
            for reason, text in cases.items():
                if text:
                    skill.write_text(text, encoding="utf-8")
                r = run_cli("check", "--root", f"{td}/layer")
                self.assertEqual(r.returncode, 1, reason)
                self.assertIn(reason, r.stderr)
                if text:  # sync names it and links it all the same: one slip must not cost the other skills
                    r = run_cli("sync", "--config", str(cfg), home=td)
                    self.assertEqual(r.returncode, 0, reason)
                    self.assertIn(reason, r.stderr)
                    self.assertTrue((Path(td) / ".claude" / "skills" / "demo").is_symlink())
            (skill.parent / "release notes.md").touch()
            skill.write_text(good + "```js\nhandlers[name](event, ctx)\n```\n1. Then\n   ```js\n   on[x](event, ctx)\n   ```\n"
                             "`table[row](cell, x)` [a](<release notes.md>) [b](release%20notes.md#top) [c](#top)\n",
                             encoding="utf-8")
            r = run_cli("check", "--root", f"{td}/layer")
            self.assertEqual((r.returncode, r.stderr), (0, ""))

    def test_resolve_never_prints_a_sign_in_from_the_origin_address(self):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "none.toml").touch()
            subprocess.run(["git", "-C", td, "init", "-q"], check=True)
            subprocess.run(["git", "-C", td, "remote", "add", "origin", "https://me:s3cret@example.com/org/repo.git"], check=True)
            for flags in ([], ["--json"]):
                r = run_cli("resolve", "--cwd", td, "--config", f"{td}/none.toml", *flags)
                self.assertNotIn("s3cret", r.stdout + r.stderr)
                self.assertIn("https://example.com/org/repo.git", r.stdout)

    def test_check_flags_unknown_tier_by_mutation(self):
        with tempfile.TemporaryDirectory() as td:
            skill = Path(td) / ".agents" / "skills" / "demo" / "SKILL.md"
            skill.parent.mkdir(parents=True)

            def write(tier_block: str) -> subprocess.CompletedProcess:
                skill.write_text(
                    f"---\nname: demo\ndescription: demo\n{tier_block}---\n# Demo\n",
                    encoding="utf-8",
                )
                return run_cli("check", "--root", td)

            self.assertEqual(write("").returncode, 0)  # missing tier is allowed
            self.assertEqual(write("metadata:\n  tier: critical-rare\n").returncode, 0)
            r = write("metadata:\n  tier: critcal-rare\n")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("metadata.tier 'critcal-rare'", r.stderr)

    def test_sync_warns_on_unknown_tier_but_still_links(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            layer = p / "layer1"
            (layer / ".agents" / "skills" / "s1").mkdir(parents=True)
            (layer / ".agents" / "skills" / "s1" / "SKILL.md").write_text(
                "---\nname: s1\ndescription: one\nmetadata:\n  tier: bogus\n---\n# S1\n",
                encoding="utf-8",
            )
            target = p / "target-skills"
            cfg = p / "layers.toml"
            cfg.write_text(
                f'[sync]\ntargets = ["{target}"]\n\n[[layer]]\nname = "l1"\npath = "{layer}"\n',
                encoding="utf-8",
            )
            r = run_cli("sync", "--config", str(cfg), home=td)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("WARN", r.stderr)
            self.assertIn("tier=bogus", r.stdout)
            self.assertTrue((target / "s1").is_symlink())

    def test_resolve_names_invalid_adapter_toml(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            layer = p / "layer"
            (layer / "adapters").mkdir(parents=True)
            bad = layer / "adapters" / "broken.toml"
            bad.write_text('[adapter]\nname = "x"\nverify = ["unterminated\n', encoding="utf-8")
            cfg = p / "layers.toml"
            cfg.write_text(f'[[layer]]\nname = "l"\npath = "{layer}"\n', encoding="utf-8")
            r = run_cli("resolve", "--cwd", td, "--config", str(cfg))
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("invalid TOML", r.stderr)
            self.assertIn("broken.toml", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_check_flags_dangling_references_by_mutation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            skill = root / ".agents" / "skills" / "demo"
            skill.mkdir(parents=True)
            (root / "README.md").write_text("# Readme\n\n## Install\n", encoding="utf-8")
            body = ("---\nname: demo\ndescription: demo\n---\n"
                    "Run `scripts/gate.sh`, then `helper.py`. See `README.md § {sec}`,\n"
                    "the `{pb}` playbook and `/{cmd}`.\n")
            (skill / "SKILL.md").write_text(body.format(sec="Usage", pb="ghost", cmd="nope"), encoding="utf-8")
            # Opt-in: a domain pack's skills may name files in the repos they serve.
            self.assertEqual(run_cli("check", "--root", td, home=td).returncode, 0)
            r = run_cli("check", "--root", td, "--self-contained", home=td)
            self.assertNotEqual(r.returncode, 0)
            for needle in ("`scripts/gate.sh`", "`helper.py`", "README.md § Usage", "`ghost` playbook", "`/nope`"):
                self.assertIn(needle, r.stderr)
            (root / "scripts").mkdir()
            (root / "scripts" / "gate.sh").write_text("#!/bin/sh\n", encoding="utf-8")
            (root / "gates").mkdir()
            helper = root / "gates" / "helper.py"
            helper.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
            helper.chmod(0o755)
            (skill / "playbooks").mkdir()
            (skill / "playbooks" / "ghost.md").write_text("# ghost\n", encoding="utf-8")
            (skill / "SKILL.md").write_text(body.format(sec="Install", pb="ghost", cmd="demo"), encoding="utf-8")
            r = run_cli("check", "--root", td, "--self-contained", home=td)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_check_requires_notice_for_adapted_files_by_mutation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            skill = root / ".agents" / "skills" / "demo"
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text(
                "---\nname: demo\ndescription: demo\n---\n<!-- Adapted from x (MIT) -->\n", encoding="utf-8")
            r = run_cli("check", "--root", td, "--self-contained", home=td)
            self.assertIn("not listed in THIRD_PARTY_NOTICES.md", r.stderr)
            (root / "THIRD_PARTY_NOTICES.md").write_text(
                "- `.agents/skills/demo/SKILL.md`\n", encoding="utf-8")
            self.assertEqual(run_cli("check", "--root", td, "--self-contained", home=td).returncode, 0)

    def test_check_flags_gate_without_shebang_by_mutation(self):
        with tempfile.TemporaryDirectory() as td:
            tool = Path(td) / "gates" / "tool.py"
            tool.parent.mkdir()
            tool.write_text("print('hi')\n", encoding="utf-8")
            tool.chmod(0o644)
            r = run_cli("check", "--root", td, "--self-contained", home=td)
            self.assertIn("no shebang", r.stderr)
            self.assertIn("not executable", r.stderr)
            tool.write_text("#!/usr/bin/env python3\nprint('hi')\n", encoding="utf-8")
            tool.chmod(0o755)
            self.assertEqual(run_cli("check", "--root", td, "--self-contained", home=td).returncode, 0)

    def test_resolve_assumes_no_personal_layout(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            repo = p / "repo"
            repo.mkdir()
            subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
            (p / "layer" / "adapters").mkdir(parents=True)
            (p / "layer" / "adapters" / "a.toml").write_text(
                '[adapter]\nname = "a"\n\n[match]\npath_regex = "/repo$"\n', encoding="utf-8")
            cfg = p / "layers.toml"
            cfg.write_text(f'[[layer]]\nname = "l"\npath = "{p / "layer"}"\n', encoding="utf-8")
            r = run_cli("resolve", "--cwd", str(repo), "--config", str(cfg))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("adapter     : a", r.stdout)
            self.assertNotIn("~/dev", r.stdout)

    def test_readme_config_examples_work(self):
        import re
        blocks = re.findall(r"```toml\n(.*?)```", (ROOT / "README.md").read_text(encoding="utf-8"), re.S)
        layers_toml = next(b for b in blocks if "[[layer]]" in b)
        adapter_toml = next(b for b in blocks if "[adapter]" in b)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            repo = p / "my-service"
            repo.mkdir()
            subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
            layer = p / "team"
            (layer / "adapters").mkdir(parents=True)
            (layer / "adapters" / "my-service.toml").write_text(adapter_toml, encoding="utf-8")
            # The documented layers file, pointed at this temp layer.
            cfg = p / "layers.toml"
            layers_toml = layers_toml.replace("~/src/im-stack", str(ROOT)).replace("~/src/team-skills", str(layer))
            cfg.write_text(layers_toml, encoding="utf-8")
            r = run_cli("resolve", "--cwd", str(repo), "--config", str(cfg))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("adapter     : my-service (layer: team)", r.stdout)
            self.assertIn("verify      : make lint, make test", r.stdout)
            # The documented [tidy] section, pointed at temp dirs: one empty scratch dir.
            (p / "wt").mkdir()
            (p / "scratch" / "old").mkdir(parents=True)
            cfg.write_text(layers_toml.replace("~/worktrees", str(p / "wt")).replace("~/scratch", str(p / "scratch"))
                           .replace("~/src/*", str(p / "none-*")).replace("min_age_days = 1", "min_age_days = 0"),
                           encoding="utf-8")
            r = run_cli("tidy", "--config", str(cfg), "--json")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual([(Path(x["path"]).name, x["action"]) for x in json.loads(r.stdout)["rows"]],
                             [("old", "remove")])

    def test_sync_prunes_stale_and_preserves_unmanaged(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            layer = p / "layer1"
            (layer / ".agents" / "skills" / "s1").mkdir(parents=True)
            (layer / ".agents" / "skills" / "s1" / "SKILL.md").write_text(
                "---\nname: s1\ndescription: skill one\n---\n# S1\n", encoding="utf-8"
            )
            target = p / "target-skills"
            unmanaged = target / "manual-skill"
            unmanaged.mkdir(parents=True)
            (unmanaged / "SKILL.md").write_text("manual", encoding="utf-8")

            cfg = p / "layers.toml"
            cfg.write_text(
                f'[sync]\ntargets = ["{target}"]\n\n[[layer]]\nname = "l1"\npath = "{layer}"\n',
                encoding="utf-8",
            )
            r = run_cli("sync", "--config", str(cfg), home=td)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue((target / "s1").is_symlink())
            self.assertTrue(unmanaged.is_dir())

            (layer / ".agents" / "skills" / "s1" / "SKILL.md").unlink()
            r2 = run_cli("sync", "--config", str(cfg), home=td)
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertFalse((target / "s1").exists())
            self.assertTrue(unmanaged.is_dir())

    def test_sync_gives_every_tool_the_same_always_text(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            for name in ("one", "two"):
                (home / name / "adapters").mkdir(parents=True)
                (home / name / "always.md").write_text(f"rule from {name}\n", encoding="utf-8")
            own = home / ".codex" / "AGENTS.md"  # written by the person, not by im-stack
            own.parent.mkdir()
            own.write_text("mine\n", encoding="utf-8")
            cfg = home / "layers.toml"
            cfg.write_text(
                f'[[layer]]\nname = "one"\npath = "{home}/one"\n\n[[layer]]\nname = "two"\npath = "{home}/two"\n',
                encoding="utf-8",
            )
            args = ("sync", "--config", str(cfg))
            claude = home / ".claude" / "rules" / "im-stack.md"
            opencode = home / ".config" / "opencode" / "AGENTS.md"
            opencode.parent.mkdir(parents=True)  # a tool gets the text if this machine has it

            self.assertEqual(run_cli(*args, "--dry-run", home=td).returncode, 0)
            self.assertFalse(claude.parent.exists())

            for _ in range(2):  # a second run changes nothing
                r = run_cli(*args, home=td)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn(str(own), r.stderr)
                self.assertEqual(own.read_text(encoding="utf-8"), "mine\n")
                text = claude.read_text(encoding="utf-8")
                self.assertLess(text.index("rule from one"), text.index("rule from two"))
                self.assertIn(f"`{home}/two/always.md`", text)
                self.assertEqual(opencode.read_text(encoding="utf-8"), text)

            for name in ("one", "two"):
                (home / name / "always.md").unlink()
            self.assertEqual(run_cli(*args, home=td).returncode, 0)
            self.assertFalse(claude.is_symlink() or opencode.is_symlink() or (home / ".local" / "state" / "im-stack" / "always.md").exists())
            self.assertEqual(own.read_text(encoding="utf-8"), "mine\n")

    def test_resolve_precedence(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            repo = p / "my-repo"
            repo.mkdir()
            subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(repo), "remote", "add", "origin", "https://example.com/org/my-repo.git"], check=True)

            l1 = p / "l1"
            (l1 / "adapters").mkdir(parents=True)
            (l1 / "adapters" / "base.toml").write_text(
                '[adapter]\nname = "base"\ndefault_branch = "main"\nverify = ["echo base"]\n\n[match]\nremote_regex = "org/my-repo"\n',
                encoding="utf-8",
            )
            l2 = p / "l2"
            (l2 / "adapters").mkdir(parents=True)
            (l2 / "adapters" / "override.toml").write_text(
                '[adapter]\nname = "override"\ndefault_branch = "v4"\nverify = ["echo v4"]\n\n[match]\nremote_regex = "org/my-repo"\n',
                encoding="utf-8",
            )
            cfg = p / "layers.toml"
            cfg.write_text(
                f'[[layer]]\nname = "l1"\npath = "{l1}"\n\n[[layer]]\nname = "l2"\npath = "{l2}"\n',
                encoding="utf-8",
            )
            r = run_cli("resolve", "--cwd", str(repo), "--config", str(cfg), "--json")
            self.assertEqual(r.returncode, 0, r.stderr)
            data = json.loads(r.stdout)
            self.assertEqual(data["adapter"]["name"], "override")
            self.assertEqual(data["adapter"]["default_branch"], "v4")

    def audit(self, td: str, *args: str) -> tuple[str, dict[str, list[str]]]:
        """Run `audit` on the logs under td: what it says, and each table row by its skill."""
        r = run_cli("audit", "--config", f"{td}/layers.toml", "--claude-dir", f"{td}/claude",
                    "--opencode-db", f"{td}/opencode.db", "--out", f"{td}/out", *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in r.stdout.splitlines() if line[:1] == "|"]
        return r.stdout, {row[0]: row[1:] for row in rows[2:]}

    def audit_layer(self, td: str, linked_days_ago: dict[str, int]) -> None:
        """A layer with one skill for each name, linked that many days ago."""
        for name, days in linked_days_ago.items():
            skill, link = Path(td, "layer/.agents/skills", name), Path(td, "skills", name)
            skill.mkdir(parents=True)
            tier = "critical-rare" if name.startswith("rare") else "domain"
            (skill / "SKILL.md").write_text(f"---\nname: {name}\ndescription: d\nmetadata:\n  tier: {tier}\n---\n")
            link.parent.mkdir(exist_ok=True)
            link.symlink_to(skill)
            os.utime(link, (time.time() - days * 86400,) * 2, follow_symlinks=False)
        Path(td, "layers.toml").write_text(f'[sync]\ntargets = ["{td}/skills"]\n[[layer]]\nname = "l"\npath = "{td}/layer"\n')

    def log(self, path: Path, *entries: tuple[float, str, object]) -> None:
        """A Claude Code log: (days ago, who, content), with ids that only the same words share."""
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = ['{"type":"summary","summary":"no time on this one"}']
        for days, who, content in entries:
            when = dt.datetime.fromtimestamp(time.time() - days * 86400, dt.timezone.utc).isoformat()
            entry = {"type": who, "message": {"role": who, "content": content}, "timestamp": when}
            entry["uuid"] = hashlib.sha256(f"{days}{content}".encode()).hexdigest()
            lines.append(json.dumps(entry, separators=(",", ":")))
        path.write_text("\n".join([*lines, '{"type":"assistant","half written']), encoding="utf-8")

    def test_audit_counts_every_use_once_and_nothing_else(self):
        def opens(name: str, key: str) -> list[dict]:
            return [{"type": "text", "text": "ok"}, {"type": "tool_use", "id": key, "name": "Skill", "input": {"skill": name}}]

        def result(key: str, text: str, error: bool = False) -> list[dict]:
            return [{"type": "tool_result", "tool_use_id": key, "content": text, "is_error": error}]

        with tempfile.TemporaryDirectory() as td:
            self.audit_layer(td, {"daily": 90, "rare-op": 90})
            first = [
                (80, "user", "an old question"),
                (79, "assistant", opens("daily", "too-old")),
                (9, "assistant", opens("daily", "one")),
                (9, "user", result("one", "Launching skill")),
                (8, "assistant", opens("daily", "refused")),
                (8, "user", result("refused", "Skill daily cannot be used", error=True)),
                # Text about skills is not a use, wherever it stands.
                (7, "user", result("read", '{"name":"Skill","input":{"skill":"daily"}} <command-name>/daily</command-name>')),
                (7, "user", "what does <command-name>/daily</command-name> do with \"Skill\"?"),
                (7, "assistant", [{"type": "text", "text": "<command-name>/daily</command-name>"},
                                  {"type": "tool_use", "id": "grep", "name": "Grep", "input": {"pattern": "Skill", "skill": "daily"}}]),
                (6, "user", "<command-message>rare-op</command-message>\n<command-name>/rare-op</command-name>\n<command-args>401 rate limit</command-args>"),
                (5, "user", [{"type": "text", "text": "<command-name>/l:rare-op</command-name>\n  <command-message>rare-op</command-message>"}]),
                (5, "user", "<command-name>/model</command-name>\n<command-message>model</command-message>"),
            ]
            self.log(Path(td, "claude/p/s1.jsonl"), *first)
            self.log(Path(td, "claude/p/s1/remote-control/s1.jsonl"), *first, (4, "assistant", opens("l:daily", "two")))
            self.log(Path(td, "claude/p/s1/subagents/agent-a.jsonl"), (3, "assistant", opens("daily", "three")),
                     (3, "assistant", opens("elsewhere", "four")))
            db = sqlite3.connect(f"{td}/opencode.db")
            db.execute("CREATE TABLE part (id TEXT, time_created INTEGER, data TEXT)")
            for key, status in ("a", "completed"), ("b", "error"):
                db.execute("INSERT INTO part VALUES (?, ?, ?)", (key, int(time.time() - 86400) * 1000, json.dumps(
                    {"type": "tool", "tool": "skill", "state": {"status": status, "input": {"name": "daily"}}}, separators=(",", ":"))))
            db.commit()
            db.close()

            said, rows = self.audit(td, "--days", "60")
            self.assertEqual(rows["daily"][:2], ["4", "0"], said)
            self.assertEqual(rows["rare-op"][:2], ["0", "2"], said)
            self.assertIn("Not from a layer: elsewhere 1.\n", said)
            self.assertNotIn("Claude Code's logs go back", said)
            self.assertIn("OpenCode's logs go back 1 of the 60 days", said)
            written = "".join(f.read_text(encoding="utf-8") for f in Path(td, "out").iterdir())
            self.assertIn('"skill": "daily", "how": "agent"', written)
            self.assertNotIn(td, written)

    def test_audit_says_since_when_a_skill_could_be_counted(self):
        def day(days_ago: float) -> str:
            return dt.datetime.fromtimestamp(time.time() - days_ago * 86400).strftime("%Y-%m-%d")

        with tempfile.TemporaryDirectory() as td:
            self.audit_layer(td, {"old": 90, "new": 2})
            said, rows = self.audit(td)
            self.assertIn("There are no logs to count from.", said)
            self.log(Path(td, "claude/p/s.jsonl"), (6, "user", "hello"))
            said, rows = self.audit(td, "--days", "60")
            self.assertIn(f"# Skills opened from {day(6)} to {day(0)}\n", said)
            self.assertIn("Claude Code's logs go back 6 of the 60 days", said)
            self.assertEqual([rows["old"][2], rows["new"][2]], [day(6), day(2)], said)
            said, rows = self.audit(td, "--days", "4")
            self.assertNotIn("go back", said)
            self.assertEqual([rows["old"][2], rows["new"][2]], [day(4), day(2)], said)
            # What cannot be read is said, not counted as no use.
            Path(td, "opencode.db").write_text("not a database, though long enough to be looked at as one" * 9)
            self.assertIn("OpenCode's logs could not be read (DatabaseError", self.audit(td)[0])
            self.log(Path(td, "claude/p/odd.jsonl"), (1, "assistant", ["Skill"]))
            self.assertIn("Claude Code's logs could not be read (AttributeError", self.audit(td)[0])


if __name__ == "__main__":
    unittest.main()
