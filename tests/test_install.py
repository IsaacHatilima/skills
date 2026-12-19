"""./install: one copy of every chosen skill in .ai/skills, the factory, and instruction blocks.

The tests run a copy of the installer against a fixture library, so they don't depend on which
skills the library ships at the moment."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 and older
    tomllib = None
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROLES = sorted(p.stem for p in (ROOT / "agents" / "factory").glob("*.md")
               if p.name not in {"AGENT.md", "SKILL.md", "README.md"})
BLOCK = re.compile(r"<!-- skills:start -->.*?<!-- skills:end -->", re.S)
FIXTURE = {
    "models": ("Use when defining or changing Laravel Rust models.", {"examples/user.rs": "pub struct User;\n"}),
    "handlers": ("Use when writing a Laravel Rust HTTP handler.", {}),
}
QUALITY = {"review": ("Use when reviewing a diff.", {"references/checks.md": "# Checks\n"})}
PLANNING = {"brainstorming": ("Use when brainstorming an idea.", {"LICENSE": "MIT License\n"})}
KNOWLEDGE = {"learning": ("Use when retrieving or recording lessons.", {})}
GO = {
    "handlers": ("Use when writing a Laravel Go handler.", {}),
    "models": ("Use when defining a Laravel Go model.", {}),
    "validation": ("Use when validating Laravel Go input.", {}),
}
PHP = {
    "models": ("Use when changing an Eloquent model.", {}),
    "controllers": ("Use when writing a Laravel controller.", {}),
}
NEST = {"dtos": ("Use when writing a NestJS DTO.", {})}
SHARED = {"planning-brainstorming", "knowledge-learning", "quality-review"}
TYPESCRIPT = {"best-practices": ("Use when writing TypeScript.", {"LICENSE": "MIT License\n"})}
FRONTEND = {"table-design": ("Use when designing a data table.", {})}
WITH_STACK = {"typescript-best-practices"}


def source_fields(role):
    text = (ROOT / "agents" / "factory" / f"{role}.md").read_text()
    head = re.match(r"---\n(.*?)\n---\n", text, re.S).group(1)
    return dict(line.split(": ", 1) for line in head.splitlines())


def claude_frontmatter(path):
    head = re.match(r"---\n(.*?)\n---\n", path.read_text(), re.S).group(1)
    return {line.split(":", 1)[0]: line.split(":", 1)[1].strip() for line in head.splitlines()
            if not line.startswith(" ") and ":" in line}


def make_source(dest):
    """A copy of the installer, the factory and the catalog, with the fixture skills."""
    shutil.copy2(ROOT / "install", dest / "install")
    shutil.copytree(ROOT / "agents", dest / "agents", ignore=shutil.ignore_patterns("__pycache__"))
    (dest / "skills").mkdir()
    shutil.copy2(ROOT / "skills" / "catalog.md", dest / "skills" / "catalog.md")
    archived = dest / "skills" / "archive" / "laravel" / "actions"
    archived.mkdir(parents=True)
    (archived / "SKILL.md").write_text("---\nname: actions\ndescription: Use when archived.\n---\n")
    groups = [("laravel-rust", FIXTURE), ("laravel-go", GO), ("laravel-php", PHP), ("nest", NEST),
              ("typescript", TYPESCRIPT), ("frontend", FRONTEND), ("planning", PLANNING),
              ("knowledge", KNOWLEDGE), ("quality", QUALITY)]
    for group in ("laravel-rust", "laravel-go", "nest", "frontend", "quality"):
        (dest / "skills" / group).mkdir(parents=True)
        (dest / "skills" / group / "index.md").write_text(f"# {group} index\n")
    for group, name, (description, extra) in [(g, n, v) for g, skills in groups for n, v in skills.items()]:
        skill = dest / "skills" / group / name
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {description}\n---\n\n# {name}\n")
        for rel, text in extra.items():
            (skill / rel).parent.mkdir(parents=True, exist_ok=True)
            (skill / rel).write_text(text)
    return dest / "install"


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="skills-install-")).resolve()
        (self.tmp / "source").mkdir()
        self.installer = make_source(self.tmp / "source")
        self.project = self.tmp / "app"
        self.project.mkdir()
        self.skills = self.project / ".ai" / "skills"
        # Control which assistants exist independently of the developer's machine.
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        (self.bin / "python3").symlink_to(sys.executable)
        (self.bin / "git").symlink_to(shutil.which("git"))
        for host in ("claude", "codex"):
            command = self.bin / host
            command.write_text("#!/bin/sh\nexit 1\n")
            command.chmod(0o755)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def install(self, *args, check=True, home=None):
        env = {**os.environ, "HOME": str(home or self.tmp / "home"), "PATH": str(self.bin)}
        res = subprocess.run([str(self.installer), *args], capture_output=True, text=True, env=env,
                             stdin=subprocess.DEVNULL)
        if check:
            self.assertEqual(res.returncode, 0, res.stderr)
        return res

    def installed(self):
        return {p.parent.name for p in self.skills.glob("*/SKILL.md")}

    # ---- choosing

    def test_basic_installs_only_shared_skills_and_factory(self):
        (self.project / "package.json").write_text('{"dependencies": {"react": "^19"}}')
        out = self.install("basic", "--project", str(self.project)).stdout
        self.assertIn("Included: Brainstorming, learning, Factory and 1 quality skill.", out)
        self.assertNotIn("setup", out.lower())
        self.assertFalse((self.project / "factory").exists())
        self.assertEqual(self.installed(), SHARED)
        self.assertTrue((self.skills / "catalog.md").is_file())
        self.assertTrue((self.skills / "factory/AGENT.md").is_file())
        self.assertTrue((self.skills / "quality/index.md").is_file())
        self.assertTrue((self.project / ".agents/skills/factory/SKILL.md").is_file())
        self.assertTrue((self.project / ".claude/skills/factory/SKILL.md").is_file())
        self.assertFalse((self.skills / "typescript").exists())
        self.assertFalse((self.skills / "frontend").exists())
        for name in SHARED:
            self.assertEqual(claude_frontmatter(self.skills / name / "SKILL.md")["name"], name)
        self.assertEqual((self.skills / "planning-brainstorming/LICENSE").read_text(), "MIT License\n")
        text = (self.project / "AGENTS.md").read_text()
        self.assertIn("| `knowledge-learning` | retrieving or recording lessons. |", text)

    def test_each_stack_includes_all_its_skills_and_shared_tools(self):
        for group, skills in (("laravel-rust", FIXTURE), ("laravel-go", GO), ("laravel-php", PHP), ("nest", NEST)):
            project = self.tmp / group
            project.mkdir()
            self.install(group, "--project", str(project))
            home = project / ".ai/skills"
            expected = {f"{group}-{name}" for name in skills} | SHARED | WITH_STACK
            self.assertEqual({p.parent.name for p in home.glob("*/SKILL.md")}, expected, group)
            self.assertTrue((home / "factory/AGENT.md").is_file(), group)
            for name in expected:
                self.assertEqual(claude_frontmatter(home / name / "SKILL.md")["name"], name, group)
        rust = self.tmp / "laravel-rust/.ai/skills/laravel-rust-models"
        self.assertEqual((rust / "examples/user.rs").read_text(), "pub struct User;\n")

    def test_multiple_stacks_install_their_union_once(self):
        (self.project / "package.json").write_text('{"dependencies": {"@inertiajs/react": "^3"}}')
        self.install("laravel-php", "nest", "nest", "--project", str(self.project))
        self.assertEqual(self.installed(), SHARED | WITH_STACK | {
            "laravel-php-models", "laravel-php-controllers", "nest-dtos", "frontend-table-design",
        })
        text = (self.project / "AGENTS.md").read_text()
        for name in self.installed():
            self.assertEqual(text.count(f"| `{name}` |"), 1, name)
        self.assertEqual((self.skills / "typescript-best-practices/LICENSE").read_text(), "MIT License\n")

    def test_api_and_tooling_dependencies_leave_out_frontend_skills(self):
        package = {
            "name": "react",
            "scripts": {"build": "next build"},
            "dependencies": {"@nestjs/core": "^11", "express": "^5", "axios": "^1"},
            "devDependencies": {"typescript": "^5", "vitest": "^4", "@types/react": "^19"},
        }
        (self.project / "package.json").write_text(json.dumps(package))
        out = self.install("all", "--project", self.project).stdout
        self.assertIn("typescript-best-practices", self.installed())
        self.assertNotIn("frontend-table-design", self.installed())
        self.assertFalse((self.skills / "frontend").exists())
        self.assertNotIn("with TypeScript and frontend skills", out)
        for host in ("AGENTS.md", "CLAUDE.md"):
            self.assertNotIn("frontend-table-design", (self.project / host).read_text())

    def test_reinstall_rechecks_frontend_dependencies_and_preserves_existing_files(self):
        package = self.project / "package.json"
        self.install("nest", "--project", self.project)
        self.assertNotIn("frontend-table-design", self.installed())
        package.write_text('{"devDependencies": {"vue": "^3"}}')
        out = self.install("nest", "--project", self.project).stdout
        self.assertIn("with TypeScript and frontend skills", out)
        page = self.skills / "frontend-table-design/SKILL.md"
        self.assertEqual(claude_frontmatter(page)["name"], "frontend-table-design")
        for host in ("AGENTS.md", "CLAUDE.md"):
            self.assertIn("| `frontend-table-design` |", (self.project / host).read_text())
        self.assertIn("0 of", self.install("nest", "--project", self.project).stdout)

        page.write_text("Local edits\n")
        package.write_text('{"dependencies": {"@nestjs/core": "^11"}}')
        self.install("nest", "--project", self.project)
        self.assertEqual(page.read_text(), "Local edits\n")
        for host in ("AGENTS.md", "CLAUDE.md"):
            self.assertNotIn("frontend-table-design", (self.project / host).read_text())

    def test_new_skills_join_their_stack_automatically(self):
        group = self.tmp / "source/skills/laravel-go"
        for index in range(len(GO), 34):
            name = f"extra-{index}"
            (group / name).mkdir()
            (group / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Use when needed.\n---\n")
        self.assertRegex(self.install("--list").stdout, r"laravel-go\s+Laravel Go\s+34 skills")
        self.install("laravel-go", "--project", str(self.project))
        self.assertEqual(len([s for s in self.installed() if s.startswith("laravel-go-")]), 34)

    def test_laravel_go_skills_coexist_with_the_starters_own_skills(self):
        starter = self.project / ".agents/skills/validation-and-input/SKILL.md"
        starter.parent.mkdir(parents=True)
        starter.write_text("# Starter validation\n")
        (self.project / "AGENTS.md").write_text("# Laravel for Go\n")
        (self.project / "CLAUDE.md").write_text("@AGENTS.md\n")

        self.install("laravel-go", "--project", str(self.project))

        self.assertEqual((self.skills / "laravel-go/index.md").read_text(), "# laravel-go index\n")
        self.assertEqual(claude_frontmatter(self.skills / "laravel-go-validation/SKILL.md")["name"],
                         "laravel-go-validation")
        self.assertEqual(starter.read_text(), "# Starter validation\n")
        self.assertTrue((self.project / ".agents/skills/planning-brainstorming/SKILL.md").is_file())
        instructions = (self.project / "AGENTS.md").read_text()
        self.assertTrue(instructions.startswith("# Laravel for Go\n"))
        self.assertIn("| `laravel-go-validation` | validating Laravel Go input. |", instructions)
        self.assertEqual((self.project / "CLAUDE.md").read_text(), "@AGENTS.md\n")

    def test_each_installed_group_s_index_ships_beside_its_skills(self):
        (self.project / "package.json").write_text('{"dependencies": {"react-dom": "^19"}}')
        self.install("laravel-rust", "--project", str(self.project))
        self.assertEqual((self.skills / "laravel-rust/index.md").read_text(), "# laravel-rust index\n")
        self.assertEqual((self.skills / "frontend/index.md").read_text(), "# frontend index\n")
        self.assertEqual((self.skills / "quality/index.md").read_text(), "# quality index\n")
        self.assertNotIn("| `laravel-rust` |", (self.project / "AGENTS.md").read_text())

    def test_groups_without_an_index_or_not_installed_ship_none(self):
        self.install("laravel-php", "--project", str(self.project))
        for group in ("planning", "laravel-php", "laravel-rust", "typescript", "frontend"):
            self.assertFalse((self.skills / group).exists())
        self.assertTrue((self.skills / "quality/index.md").is_file())

    def test_individual_skills_and_unknown_names_are_refused_before_any_writes(self):
        for name in ("models", "laravel-go-handlers", "dtos", "planning-brainstorming", "knowledge-learning",
                     "quality-review", "typescript", "typescript-best-practices", "factory", "unknown"):
            res = self.install("nest", name, "--project", str(self.project), check=False)
            self.assertEqual(res.returncode, 1)
            self.assertIn(f"unknown stack {name!r}", res.stderr)
            self.assertEqual(list(self.project.iterdir()), [])

    def test_basic_cannot_be_combined_with_a_stack(self):
        res = self.install("basic", "laravel-rust", "--project", str(self.project), check=False)
        self.assertEqual(res.returncode, 1)
        self.assertIn("basic alone", res.stderr)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_all_installs_every_offered_skill_and_the_factory_but_nothing_archived(self):
        (self.project / "package.json").write_text('{"dependencies": {"react": "^19"}}')
        self.install("all", "--project", str(self.project))
        self.assertEqual(self.installed(), SHARED | WITH_STACK | {
            "laravel-rust-models", "laravel-rust-handlers", "laravel-php-models", "laravel-php-controllers",
            "laravel-go-handlers", "laravel-go-models", "laravel-go-validation", "nest-dtos", "frontend-table-design",
        })
        self.assertTrue((self.skills / "factory/AGENT.md").is_file())
        self.assertFalse((self.skills / "laravel-actions").exists())
        self.assertFalse((self.skills / "archive-laravel").exists())

    def test_without_names_or_a_terminal_it_asks_for_a_stack_or_basic(self):
        res = self.install("--project", str(self.project), check=False)
        self.assertEqual(res.returncode, 1)
        self.assertIn("basic", res.stderr)
        self.assertIn("run in a terminal to pick from a menu", res.stderr)
        self.assertFalse(self.skills.exists())

    def test_list_shows_stacks_and_shared_tools_without_writing_anything(self):
        (self.bin / "claude").unlink()
        (self.bin / "codex").unlink()
        out = self.install("--list", "--project", str(self.project)).stdout
        self.assertRegex(out, r"(?m)^  laravel-rust\s+Laravel Rust\s+2 skills$")
        self.assertRegex(out, r"(?m)^  nest\s+NestJS\s+1 skill$")
        self.assertIn("basic", out)
        self.assertIn("Brainstorming, learning, Factory and 1 quality skill", out)
        self.assertIn("No frontend dependencies detected", out)
        self.assertNotIn("laravel-rust-handlers", out)
        self.assertNotIn("archive", out)
        self.assertEqual(list(self.project.iterdir()), [])
        package = self.project / "package.json"
        package.write_text('{"devDependencies": {"vite": "^6"}}')
        out = self.install("--list", "--project", self.project).stdout
        self.assertIn("Frontend dependencies detected", out)
        self.assertEqual(list(self.project.iterdir()), [package])

    def test_basic_preserves_a_previous_stack(self):
        self.install("laravel-go", "--project", str(self.project))
        previous = self.installed()
        self.install("basic", "--project", str(self.project))
        self.assertEqual(self.installed(), previous)
        self.assertIn("| `laravel-go-models` |", (self.project / "AGENTS.md").read_text())
        self.assertEqual((self.skills / "quality-review/references/checks.md").read_text(), "# Checks\n")

    # ---- the factory

    def test_the_factory_is_complete_and_runnable(self):
        self.install("basic", "--project", str(self.project), "--host", "claude")
        factory = self.skills / "factory"
        for rel in ("AGENT.md", "LICENSE", "references/skills.md", "bin/factorylib/transitions.py",
                    "templates/config.json", "templates/dashboard.html"):
            self.assertTrue((factory / rel).is_file(), rel)
        for rel in ("bin/job", "bin/gate", "bin/route", "templates/checks.sh"):
            self.assertTrue(os.access(factory / rel, os.X_OK), rel)
        self.assertFalse(list(factory.rglob("__pycache__")))
        res = subprocess.run([str(factory / "bin/job"), "--help"], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("job header <job>", res.stdout)

    def test_both_assistants_can_invoke_brainstorming_from_the_shared_library(self):
        self.install("basic", "--project", self.project)
        for directory in (".claude", ".agents"):
            pointer = self.project / directory / "skills/planning-brainstorming/SKILL.md"
            fields = claude_frontmatter(pointer)
            self.assertEqual(fields["name"], "planning-brainstorming")
            self.assertIn(PLANNING["brainstorming"][0], fields["description"])
            self.assertNotIn("disable-model-invocation", fields)
            self.assertIn("Read `.ai/skills/planning-brainstorming/SKILL.md`", pointer.read_text())
            self.assertNotIn("factory", pointer.read_text().lower())
        self.assertIn("0 of", self.install("basic", "--project", self.project).stdout)

    def test_command_pointers_name_the_one_factory(self):
        self.install("basic", "--project", str(self.project))
        for pointer in (self.project / ".claude/skills/factory/SKILL.md", self.project / ".agents/skills/factory/SKILL.md"):
            text = pointer.read_text()
            self.assertIn("name: factory\n", text)
            self.assertIn("disable-model-invocation: true", text)
            self.assertIn("Read `.ai/skills/factory/AGENT.md`", text)
        self.assertIn("allow_implicit_invocation: false",
                      (self.project / ".agents/skills/factory/agents/openai.yaml").read_text())

    @unittest.skipIf(tomllib is None, "reading the Codex TOML needs Python 3.11's tomllib")
    def test_agents_keep_their_models_effort_and_tools(self):
        self.install("basic", "--project", str(self.project))
        for role in ROLES:
            src = source_fields(role)
            claude = claude_frontmatter(self.project / ".claude/agents" / f"{role}.md")
            self.assertEqual((claude["name"], claude["model"], claude["tools"], claude["effort"]),
                             (role, src["claude-model"], src["claude-tools"], src["claude-effort"]), role)
            codex = tomllib.loads((self.project / ".codex/agents" / f"{role}.toml").read_text())
            self.assertEqual((codex["name"], codex["model"], codex["model_reasoning_effort"]),
                             (role, src["codex-model"], src["codex-reasoning-effort"]), role)
            self.assertIn("## ", codex["developer_instructions"])

    def test_builder_hook_runs_the_gate_from_ai_skills(self):
        self.install("basic", "--project", str(self.project))
        builder = (self.project / ".claude/agents/builder.md").read_text()
        self.assertIn("""command: '"$CLAUDE_PROJECT_DIR"/.ai/skills/factory/bin/gate --hook'""", builder)
        self.assertNotIn("hooks:", (self.project / ".claude/agents/reviewer-code.md").read_text())

    # ---- instruction files

    def test_code_installs_share_one_line_limit_with_both_hosts(self):
        for choice in ("laravel-rust", "laravel-go", "laravel-php", "nest", "basic", "all"):
            project = self.tmp / choice
            project.mkdir()
            self.install(choice, "--project", str(project))
            for name in ("AGENTS.md", "CLAUDE.md"):
                text = (project / name).read_text()
                self.assertEqual(text.count("120 characters"), 1, (choice, name))
                for exception in ("UI", "email templates", "PDF generation"):
                    self.assertIn(exception, text, (choice, name))
                self.assertNotIn("## Resolve skill files", text)

    def test_instruction_files_point_at_the_skills_and_keep_their_text(self):
        (self.project / "CLAUDE.md").write_text("# App for Claude\n")
        (self.project / "AGENTS.md").write_text("# App\n\nRun cargo test.\n")
        self.install("all", "--project", str(self.project))
        for name in ("AGENTS.md", "CLAUDE.md"):
            text = (self.project / name).read_text()
            self.assertEqual(len(BLOCK.findall(text)), 1, name)
            self.assertIn("Agent skills live in `.ai/skills/`", text)
            self.assertIn("| `laravel-rust-models` | defining or changing Laravel Rust models. |", text)
            self.assertIn("`.ai/skills/factory/AGENT.md`", text)
            self.assertNotIn("| `factory` |", text)
        self.assertTrue((self.project / "AGENTS.md").read_text().startswith("# App\n\nRun cargo test.\n\n<!-- skills:start -->"))

    def test_the_block_s_id_example_comes_from_the_installed_skills(self):
        cases = (
            (["laravel-php"],
             "maps a skill id such as `laravel-php/models` to its folder, `laravel-php-models` "
             "(and `quality/review` to `quality-review`);"),
            (["nest"],
             "maps a skill id such as `nest/dtos` to its folder, `nest-dtos` "
             "(and `quality/review` to `quality-review`);"),
            (["all"],
             "maps a skill id such as `laravel-rust/models` to its folder, `laravel-rust-models` "
             "(and `quality/review` to `quality-review`);"),
            (["basic"],
             "maps a skill id such as `planning/brainstorming` to its folder, `planning-brainstorming` "
             "(and `quality/review` to `quality-review`);"),
        )
        for selection, expected in cases:
            project = self.tmp / ("app-" + "-".join(selection))
            project.mkdir()
            self.install(*selection, "--project", str(project))
            text = (project / "AGENTS.md").read_text()
            self.assertIn(expected, text, selection)
            if "all" not in selection:
                self.assertNotIn("laravel-rust", text, selection)

    def test_the_block_heading_does_not_repeat_the_project_s_own_skills_heading(self):
        (self.project / "AGENTS.md").write_text("# App\n\n## Skills\n\nThe official skills.\n")
        self.install("all", "--project", str(self.project))
        text = (self.project / "AGENTS.md").read_text()
        self.assertEqual(text.count("\n## Skills\n"), 1, "only the project's own heading")
        self.assertIn("<!-- skills:start -->\n## Installed skills\n", text)

    def test_a_formatter_that_reads_prettierignore_is_kept_off_installed_files(self):
        (self.project / "package.json").write_text('{"devDependencies": {"vite-plus": "^1.0.0"}}\n')
        (self.project / ".prettierignore").write_text("dist/\n")
        self.install("all", "--project", str(self.project))
        text = (self.project / ".prettierignore").read_text()
        self.assertTrue(text.startswith("dist/\n\n# skills:start\n"), text)
        for line in ("/.ai/skills/", "/.agents/skills/factory/", "/.claude/skills/factory/",
                     "/.agents/skills/planning-brainstorming/", "/.claude/skills/planning-brainstorming/",
                     "/.claude/agents/builder.md", "/.claude/agents/spec-writer.md"):
            self.assertIn(f"\n{line}\n", text)
        self.assertNotIn(".codex", text)
        self.assertNotIn("AGENTS.md", text)
        self.install("laravel-rust", "--project", str(self.project))
        self.assertEqual((self.project / ".prettierignore").read_text(), text, "a partial reinstall keeps every entry")

    def test_reinstalling_rewrites_the_prettierignore_block_without_duplicates(self):
        (self.project / "package.json").write_text('{"devDependencies": {"vite-plus": "^1.0.0"}}\n')
        self.install("all", "--project", str(self.project))
        text = (self.project / ".prettierignore").read_text()
        for _ in range(2):
            self.install("all", "--project", str(self.project))
            self.assertEqual((self.project / ".prettierignore").read_text(), text)
        lines = [line for line in text.splitlines() if line.startswith("/")]
        self.assertEqual(len(lines), len(set(lines)), text)
        self.assertEqual(text.count("/.claude/agents/builder.md"), 1)

    def test_no_prettierignore_without_a_formatter_that_reads_it(self):
        (self.project / "package.json").write_text('{"devDependencies": {"eslint": "^9.0.0"}}\n')
        self.install("all", "--project", str(self.project))
        self.assertFalse((self.project / ".prettierignore").exists())

    def test_reinstalling_keeps_earlier_skills_in_the_block(self):
        self.install("laravel-rust", "--project", str(self.project))
        self.assertIn("0 of", self.install("laravel-rust", "--project", str(self.project)).stdout)
        self.install("laravel-go", "--project", str(self.project))
        text = (self.project / "AGENTS.md").read_text()
        self.assertEqual(len(BLOCK.findall(text)), 1)
        self.assertIn("| `laravel-rust-models` |", text)
        self.assertIn("| `laravel-go-handlers` |", text)

    def test_a_claude_md_that_imports_agents_md_gets_no_second_block(self):
        (self.project / "CLAUDE.md").write_text("@AGENTS.md\n")
        self.install("all", "--project", str(self.project), "--host", "claude")
        self.assertEqual((self.project / "CLAUDE.md").read_text(), "@AGENTS.md\n")
        self.assertEqual(len(BLOCK.findall((self.project / "AGENTS.md").read_text())), 1)

    def test_an_agents_md_without_a_claude_md_gets_one_that_imports_it(self):
        (self.project / "AGENTS.md").write_text("# App\n")
        self.install("all", "--project", str(self.project))
        self.assertEqual((self.project / "CLAUDE.md").read_text(), "@AGENTS.md\n")
        self.assertEqual(len(BLOCK.findall((self.project / "AGENTS.md").read_text())), 1)

    def test_without_an_agents_md_claude_md_gets_the_block(self):
        self.install("all", "--project", str(self.project), "--host", "claude")
        self.assertEqual(len(BLOCK.findall((self.project / "CLAUDE.md").read_text())), 1)
        self.assertFalse((self.project / "AGENTS.md").exists())

    # ---- Laravel Boost and git

    def boost_project(self):
        (self.project / "composer.json").write_text('{"require-dev": {"laravel/boost": "^1.0"}}\n')

    def test_a_boost_project_keeps_the_skills_out_of_boost_s_folder(self):
        self.boost_project()
        out = self.install("all", "--project", str(self.project)).stdout
        self.assertFalse((self.project / ".ai").exists())
        home = self.project / ".skills"
        for rel in ("laravel-rust-models/SKILL.md", "quality-review/SKILL.md", "catalog.md", "quality/index.md",
                    "factory/AGENT.md"):
            self.assertTrue((home / rel).is_file(), rel)
        self.assertIn("Agent skills live in `.skills/`", (self.project / "AGENTS.md").read_text())
        self.assertIn("Read `.skills/factory/AGENT.md`", (self.project / ".claude/skills/factory/SKILL.md").read_text())
        for directory in (".claude", ".agents"):
            pointer = self.project / directory / "skills/planning-brainstorming/SKILL.md"
            self.assertIn("Read `.skills/planning-brainstorming/SKILL.md`", pointer.read_text())
        self.assertIn('"$CLAUDE_PROJECT_DIR"/.skills/factory/bin/gate --hook',
                      (self.project / ".claude/agents/builder.md").read_text())
        self.assertNotIn("Note:", out)

    def test_a_boost_project_whose_claude_md_imports_agents_md_is_told_about_boost_s_copy(self):
        self.boost_project()
        (self.project / "AGENTS.md").write_text("# App\n")
        out = self.install("laravel-rust", "--project", str(self.project)).stdout
        self.assertIn("Claude reads them twice", out)
        (self.project / "config").mkdir()
        (self.project / "config" / "boost.php").write_text(
            "<?php return ['agents' => ['claude_code' => ['guidelines_path' => 'AGENTS.md']]];\n")
        out = self.install("laravel-rust", "--project", str(self.project)).stdout
        self.assertNotIn("Claude reads them twice", out)

    def test_a_boost_project_with_an_earlier_install_is_told_to_remove_it(self):
        self.install("laravel-rust", "--project", str(self.project))
        self.boost_project()
        blocked = self.install("laravel-rust", "--project", str(self.project), check=False)
        self.assertEqual(blocked.returncode, 1)
        self.assertIn(".agents/skills/factory/SKILL.md", blocked.stderr)
        self.assertFalse((self.project / ".skills").exists())
        out = self.install("laravel-rust", "--project", str(self.project), "--force").stdout
        self.assertTrue((self.project / ".skills/laravel-rust-models/SKILL.md").is_file())
        self.assertTrue((self.project / ".ai/skills/laravel-rust-models/SKILL.md").is_file(), "never deleted")
        self.assertIn("An earlier install in .ai/skills/ is still there", out)

    def test_a_user_install_ignores_a_composer_json_at_home(self):
        home = self.tmp / "home"
        home.mkdir()
        (home / "composer.json").write_text('{"require": {"laravel/boost": "^1.0"}}\n')
        self.install("laravel-rust", home=home)
        self.assertTrue((home / ".ai/skills/laravel-rust-models/SKILL.md").is_file())

    def test_git_ignored_installs_are_reported(self):
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)
        (self.project / ".gitignore").write_text(".ai/\n.claude/\n")
        out = self.install("all", "--project", str(self.project)).stdout
        self.assertIn("Git ignores these installed paths", out)
        self.assertIn("\n  .ai/skills/\n", out)
        self.assertIn("\n  .claude/agents/builder.md", out)
        self.assertNotIn("  .codex/", out)

    def test_nothing_ignored_means_no_note(self):
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)
        self.assertNotIn("Note:", self.install("all", "--project", str(self.project)).stdout)

    def test_only_codex_available_installs_its_files_and_preserves_claude_instructions(self):
        (self.bin / "claude").unlink()
        self.boost_project()
        (self.project / "CLAUDE.md").write_text("@AGENTS.md\n")
        out = self.install("laravel-go", "--project", self.project).stdout
        self.assertNotIn("setup", out.lower())
        self.assertTrue((self.project / ".agents/skills/planning-brainstorming/SKILL.md").is_file())
        self.assertNotIn("Claude", out)
        self.assertIn("`$factory` in Codex", (self.project / "AGENTS.md").read_text())
        self.assertNotIn("Claude Code", (self.project / "AGENTS.md").read_text())
        self.assertTrue((self.project / ".agents/skills/factory/SKILL.md").is_file())
        self.assertTrue((self.project / ".codex/agents/builder.toml").is_file())
        self.assertFalse((self.project / ".claude").exists())
        self.assertEqual((self.project / "CLAUDE.md").read_text(), "@AGENTS.md\n")

    def test_only_claude_available_installs_its_files_for_a_project_and_an_account(self):
        (self.bin / "codex").unlink()
        home = self.tmp / "home"
        home.mkdir()
        for root, args, instructions in ((self.project, ("--project", self.project), "CLAUDE.md"),
                                         (home, (), ".claude/CLAUDE.md")):
            with self.subTest(root=root):
                out = self.install("basic", *args).stdout
                self.assertNotIn("setup", out.lower())
                self.assertTrue((root / ".claude/skills/planning-brainstorming/SKILL.md").is_file())
                self.assertNotIn("Codex", out)
                self.assertIn("`/factory` in Claude Code", (root / instructions).read_text())
                self.assertNotIn("`$factory`", (root / instructions).read_text())
                self.assertTrue((root / ".ai/skills/planning-brainstorming/SKILL.md").is_file())
                self.assertTrue((root / ".claude/skills/factory/SKILL.md").is_file())
                self.assertTrue((root / ".claude/agents/builder.md").is_file())
                for path in (".codex", ".agents", "AGENTS.md"):
                    self.assertFalse((root / path).exists(), path)

    def test_no_executable_hosts_stops_before_writing_and_allows_explicit_override(self):
        (self.bin / "claude").unlink()
        (self.bin / "codex").chmod(0o644)
        (self.project / ".codex").mkdir()
        (self.project / "CLAUDE.md").write_text("# Team notes\n")
        result = self.install("basic", "--project", self.project, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("PATH", result.stderr)
        for name in ("claude", "codex", "both"):
            self.assertIn(f"--host {name}", result.stderr)
        self.assertEqual(sorted(p.name for p in self.project.rglob("*")), [".codex", "CLAUDE.md"])
        self.assertEqual((self.project / "CLAUDE.md").read_text(), "# Team notes\n")
        out = self.install("basic", "--project", self.project, "--host", "both").stdout
        self.assertNotIn("setup", out.lower())
        self.assertTrue((self.project / ".claude/agents/builder.md").is_file())
        self.assertTrue((self.project / ".codex/agents/builder.toml").is_file())

    def test_one_host_writes_only_its_instruction_file(self):
        (self.bin / "codex").unlink()
        self.install("all", "--project", str(self.project), "--host", "codex")
        self.assertTrue((self.project / "AGENTS.md").is_file())
        self.assertFalse((self.project / "CLAUDE.md").exists())
        self.assertFalse((self.project / ".claude").exists())
        self.assertTrue((self.project / ".codex/agents/builder.toml").is_file())

    def test_user_install_uses_home_paths(self):
        home = self.tmp / "home"
        home.mkdir()
        (home / "package.json").write_text('{"dependencies": {"@nestjs/core": "^11"}}')
        self.install("all", home=home)
        self.assertTrue((home / ".ai/skills/laravel-rust-models/SKILL.md").is_file())
        self.assertTrue((home / ".ai/skills/frontend-table-design/SKILL.md").is_file())
        self.assertTrue((home / ".ai/skills/frontend/index.md").is_file())
        for directory in (".claude", ".agents"):
            pointer = home / directory / "skills/planning-brainstorming/SKILL.md"
            self.assertIn("Read `~/.ai/skills/planning-brainstorming/SKILL.md`", pointer.read_text())
        self.assertIn("Read `~/.ai/skills/factory/AGENT.md`", (home / ".claude/skills/factory/SKILL.md").read_text())
        self.assertIn('"$HOME"/.ai/skills/factory/bin/gate --hook', (home / ".claude/agents/builder.md").read_text())
        for path in (home / ".claude/CLAUDE.md", home / ".codex/AGENTS.md"):
            self.assertIn("Agent skills live in `~/.ai/skills/`", path.read_text(), path)

    def test_conflicts_need_force_but_instruction_files_merge(self):
        self.install("all", "--project", str(self.project))
        agent = self.project / ".claude/agents/builder.md"
        agent.write_text("mine\n")
        (self.project / "AGENTS.md").write_text("# Changed by hand\n")
        res = self.install("all", "--project", str(self.project), check=False)
        self.assertEqual(res.returncode, 1)
        self.assertIn(str(agent), res.stderr)
        self.assertNotIn("AGENTS.md", res.stderr)
        self.assertEqual(agent.read_text(), "mine\n")
        self.install("all", "--project", str(self.project), "--force")
        self.assertIn("name: builder", agent.read_text())
        self.assertTrue((self.project / "AGENTS.md").read_text().startswith("# Changed by hand\n"))


if __name__ == "__main__":
    unittest.main()
