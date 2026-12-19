"""Check the real npm package against the Python installer without contacting GitHub or npm."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("npm") and shutil.which("npx"), "requires npm and npx")
class NpxTest(unittest.TestCase):
    def test_packed_installer_matches_a_checkout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            commands = root / "bin"
            commands.mkdir()
            for name in ("claude", "codex"):
                (commands / name).symlink_to(shutil.which("node"))
            env = {**os.environ, "HOME": str(root), "npm_config_offline": "true",
                   "PATH": os.pathsep.join([str(commands), os.environ["PATH"]]),
                   "npm_config_cache": str(root / "cache")}

            def run(cwd, *args):
                result = subprocess.run(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout

            package, = json.loads(run(root, "npm", "pack", "--json", str(ROOT)))
            for entry in package["files"]:
                self.assertFalse(entry["path"].startswith("skills/archive/"), entry)
                self.assertNotIn("__pycache__", entry["path"])

            direct, packed = root / "checkout install", root / "npx install"
            direct.mkdir()
            packed.mkdir()
            for project in (direct, packed):
                (project / "package.json").write_text('{"devDependencies": {"@inertiajs/vite": "^1"}}')
            npx = ["npx", "--yes", (root / package["filename"]).as_uri()]
            self.assertEqual(run(packed, *npx, "--list"), run(direct, ROOT / "install", "--list"))
            run(direct, ROOT / "install", "--project", ".", "all")
            output = run(packed, *npx, "--project", ".", "all")
            self.assertTrue((packed / ".ai/skills/frontend-table-design/SKILL.md").is_file())
            self.assertNotIn("factory setup", output.lower())
            self.assertNotIn("Before using Factory", output)
            for directory in (".claude", ".agents"):
                pointer = packed / directory / "skills/planning-brainstorming/SKILL.md"
                self.assertIn("name: planning-brainstorming\n", pointer.read_text())
                self.assertIn("`.ai/skills/planning-brainstorming/SKILL.md`", pointer.read_text())

            def files(project):
                return {path.relative_to(project) for path in project.rglob("*") if path.is_file()}

            self.assertTrue((packed / "AGENTS.md").is_file())
            self.assertTrue((packed / "CLAUDE.md").is_file())
            self.assertEqual(files(packed), files(direct))
            for path in files(direct):
                self.assertEqual((packed / path).read_bytes(), (direct / path).read_bytes(), path)
                self.assertEqual(os.access(packed / path, os.X_OK), os.access(direct / path, os.X_OK), path)
