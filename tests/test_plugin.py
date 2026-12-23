"""Installed as a Claude Code plugin, a session gets the same text and the same tools as after `sync`."""
import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class PluginTests(unittest.TestCase):
    def test_marketplace_and_plugin_carry_one_name(self):
        plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())
        market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
        self.assertEqual([entry["name"] for entry in market["plugins"]], [plugin["name"]])
        for path in plugin["skills"]:
            self.assertTrue((ROOT / path).is_dir(), path)

    def test_every_start_of_a_session_prints_the_always_text(self):
        groups = json.loads((ROOT / "hooks/hooks.json").read_text())["hooks"]["SessionStart"]
        (group,) = groups
        self.assertEqual(set(group["matcher"].split("|")), {"startup", "resume", "clear", "compact"})
        (hook,) = group["hooks"]
        out = subprocess.run(["sh", "-c", hook["command"]], capture_output=True, text=True, check=True,
                             env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(ROOT)}).stdout
        self.assertTrue(out.startswith((ROOT / "always.md").read_text(encoding="utf-8")))
        self.assertIn("pull request", out[-300:])  # where a correction goes
        self.assertLess(len(out), 10_000, "Claude Code cuts a hook's output at 10,000 characters")

    def test_every_gate_is_reachable_by_name(self):
        """A plugin puts only its bin/ on PATH; the skills call the gates by name."""
        for gate in (ROOT / "gates").iterdir():
            if gate.is_file():
                link = ROOT / "bin" / gate.name
                self.assertTrue(link.exists() and link.samefile(gate), gate.name)
                self.assertTrue(os.access(link, os.X_OK), gate.name)


if __name__ == "__main__":
    unittest.main()
