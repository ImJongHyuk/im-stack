import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = str(ROOT / "bin" / "im-stack")


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([CLI, *args], capture_output=True, text=True)


class ImStackTests(unittest.TestCase):
    def test_kernel_check_passes_public_guard(self):
        r = run_cli("check", "--root", str(ROOT), "--public-guard")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_public_guard_catches_leak_by_mutation(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p / ".agents" / "skills" / "demo").mkdir(parents=True)
            (p / ".agents" / "skills" / "demo" / "SKILL.md").write_text(
                "---\nname: demo\ndescription: clean demo\n---\n# Demo\n",
                encoding="utf-8",
            )
            self.assertEqual(run_cli("check", "--root", td, "--public-guard").returncode, 0)
            (p / ".agents" / "skills" / "demo" / "SKILL.md").write_text(
                "---\nname: demo\ndescription: leak 192.168.1.1\n---\n# Demo\n",
                encoding="utf-8",
            )
            r = run_cli("check", "--root", td, "--public-guard")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("public-guard", r.stderr)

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
            r = run_cli("sync", "--config", str(cfg), "--state", str(p / "s.json"), "--no-bin")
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
            state = p / "state.json"
            r = run_cli("sync", "--config", str(cfg), "--state", str(state), "--no-bin")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue((target / "s1").is_symlink())
            self.assertTrue(unmanaged.is_dir())

            (layer / ".agents" / "skills" / "s1" / "SKILL.md").unlink()
            r2 = run_cli("sync", "--config", str(cfg), "--state", str(state), "--no-bin")
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertFalse((target / "s1").exists())
            self.assertTrue(unmanaged.is_dir())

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

    def test_audit_exempts_critical_rare_and_filters_noise(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            layer = p / "layer"
            for name, tier in [("rare-op", "critical-rare"), ("normal-op", "domain")]:
                d = layer / ".agents" / "skills" / name
                d.mkdir(parents=True)
                (d / "SKILL.md").write_text(
                    f"---\nname: {name}\ndescription: test\nmetadata:\n  tier: {tier}\n---\n# {name}\n",
                    encoding="utf-8",
                )
            cfg = p / "layers.toml"
            cfg.write_text(f'[[layer]]\nname = "l"\npath = "{layer}"\n', encoding="utf-8")

            cdir = p / "claude" / "proj1"
            cdir.mkdir(parents=True)
            (cdir / "s1.jsonl").write_text(
                '{"type":"assistant","tool":"Skill","skill":"normal-op","err":"rate limit exceeded"}\n'
                '{"type":"assistant","is_error":true,"text":"401 Bad credentials"}\n',
                encoding="utf-8",
            )
            out_dir = p / "out"
            r = run_cli(
                "audit", "--config", str(cfg),
                "--claude-dir", str(p / "claude"),
                "--opencode-db", str(p / "no-oc.db"),
                "--out", str(out_dir),
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn("rare-op [l]", r.stdout)
            self.assertIn("normal-op [l]", r.stdout)
            jfiles = list(out_dir.glob("telemetry-*.jsonl"))
            self.assertEqual(len(jfiles), 1)
            self.assertNotIn(str(cdir), jfiles[0].read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
