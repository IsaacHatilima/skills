"""./install: one copy of every chosen skill in .ai/skills, the factory, and instruction blocks.

The tests run a copy of the installer against a fixture library, so they don't depend on which
skills the library ships at the moment."""

import os
import re
import shutil
import subprocess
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
TYPESCRIPT = {"best-practices": ("Use when writing TypeScript.", {"LICENSE": "MIT License\n"})}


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
              ("typescript", TYPESCRIPT), ("planning", PLANNING), ("knowledge", KNOWLEDGE), ("quality", QUALITY)]
    for group in ("laravel-rust", "laravel-go", "nest", "quality"):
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

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def install(self, *args, check=True, home=None):
        env = {**os.environ, "HOME": str(home or self.tmp / "home")}
        res = subprocess.run([str(self.installer), *args], capture_output=True, text=True, env=env,
                             stdin=subprocess.DEVNULL)
        if check:
            self.assertEqual(res.returncode, 0, res.stderr)
        return res

    def installed(self):
        return {p.parent.name for p in self.skills.glob("*/SKILL.md")}

    # ---- choosing

    def test_named_skills_install_alone_with_the_stack_prefix(self):
        self.install("laravel-rust-models", "--project", str(self.project))
        self.assertEqual(self.installed(), {"laravel-rust-models", "quality-review"})
        skill = self.skills / "laravel-rust-models"
        self.assertEqual(claude_frontmatter(skill / "SKILL.md")["name"], "laravel-rust-models")
        self.assertEqual((skill / "examples/user.rs").read_text(), "pub struct User;\n")
        self.assertTrue((self.skills / "catalog.md").is_file())
        for rel in (".ai/skills/factory", ".claude", ".codex", ".agents"):
            self.assertFalse((self.project / rel).exists(), rel)

    def test_prefixed_names_and_factory_can_be_combined(self):
        self.install("laravel-rust-handlers", "factory", "--project", str(self.project))
        self.assertEqual(self.installed(), {"laravel-rust-handlers", "quality-review"})
        self.assertTrue((self.skills / "factory/AGENT.md").is_file())

    def test_skills_outside_the_stack_install_under_their_group_prefix(self):
        self.install("planning-brainstorming", "learning", "--project", str(self.project))
        self.assertEqual(self.installed(), {"planning-brainstorming", "knowledge-learning"})
        for name in ("planning-brainstorming", "knowledge-learning"):
            self.assertEqual(claude_frontmatter(self.skills / name / "SKILL.md")["name"], name)
        self.assertEqual((self.skills / "planning-brainstorming/LICENSE").read_text(), "MIT License\n")
        self.assertIn("| `knowledge-learning` | retrieving or recording lessons. |", (self.project / "AGENTS.md").read_text())

    def test_laravel_go_skills_coexist_with_the_starters_own_skills(self):
        starter = self.project / ".agents/skills/validation-and-input/SKILL.md"
        starter.parent.mkdir(parents=True)
        starter.write_text("# Starter validation\n")
        (self.project / "AGENTS.md").write_text("# Laravel for Go\n")
        (self.project / "CLAUDE.md").write_text("@AGENTS.md\n")

        self.install("laravel-go-handlers", "laravel-go-validation", "--project", str(self.project))

        self.assertEqual(self.installed(), {"laravel-go-handlers", "laravel-go-validation", "quality-review"})
        self.assertEqual((self.skills / "laravel-go/index.md").read_text(), "# laravel-go index\n")
        self.assertEqual(claude_frontmatter(self.skills / "laravel-go-validation/SKILL.md")["name"],
                         "laravel-go-validation")
        self.assertEqual(starter.read_text(), "# Starter validation\n")
        instructions = (self.project / "AGENTS.md").read_text()
        self.assertTrue(instructions.startswith("# Laravel for Go\n"))
        self.assertIn("| `laravel-go-validation` | validating Laravel Go input. |", instructions)
        self.assertEqual((self.project / "CLAUDE.md").read_text(), "@AGENTS.md\n")

    def test_laravel_php_skills_install_with_their_prefix_and_bring_the_quality_skills(self):
        out = self.install("laravel-php-models", "controllers", "--project", str(self.project)).stdout
        self.assertEqual(self.installed(), {"laravel-php-models", "laravel-php-controllers", "quality-review"})
        self.assertEqual(claude_frontmatter(self.skills / "laravel-php-models/SKILL.md")["name"], "laravel-php-models")
        self.assertIn("Skills: laravel-php-controllers, laravel-php-models.", out)
        self.assertIn("Quality skills: quality-review.", out)

    def test_nest_and_typescript_skills_install_with_their_prefix_and_bring_the_quality_skills(self):
        for selection, expected in ((["dtos"], {"nest-dtos"}), (["typescript-best-practices"], {"typescript-best-practices"}),
                                    (["nest-dtos", "best-practices"], {"nest-dtos", "typescript-best-practices"})):
            project = self.tmp / ("app-" + "-".join(selection))
            project.mkdir()
            out = self.install(*selection, "--project", str(project)).stdout
            skills = project / ".ai/skills"
            self.assertEqual({p.parent.name for p in skills.glob("*/SKILL.md")}, expected | {"quality-review"}, selection)
            for name in expected:
                self.assertEqual(claude_frontmatter(skills / name / "SKILL.md")["name"], name, selection)
            self.assertIn("Quality skills: quality-review.", out, selection)
            self.assertEqual((skills / "nest/index.md").is_file(), "nest-dtos" in expected, selection)
            self.assertFalse((skills / "typescript").exists(), selection)
        self.assertEqual((self.tmp / "app-typescript-best-practices/.ai/skills/typescript-best-practices/LICENSE").read_text(),
                         "MIT License\n")

    def test_each_installed_group_s_index_ships_beside_its_skills(self):
        self.install("laravel-rust-models", "--project", str(self.project))
        self.assertEqual((self.skills / "laravel-rust/index.md").read_text(), "# laravel-rust index\n")
        self.assertEqual((self.skills / "quality/index.md").read_text(), "# quality index\n")
        self.assertEqual(self.installed(), {"laravel-rust-models", "quality-review"})
        self.assertNotIn("| `laravel-rust` |", (self.project / "AGENTS.md").read_text())

    def test_groups_without_an_index_or_not_installed_ship_none(self):
        self.install("planning-brainstorming", "laravel-php-models", "--project", str(self.project))
        self.assertFalse((self.skills / "planning").exists())
        self.assertFalse((self.skills / "laravel-php").exists())
        self.assertFalse((self.skills / "laravel-rust").exists())
        self.assertTrue((self.skills / "quality/index.md").is_file())

    def test_a_bare_name_shared_by_groups_needs_its_group(self):
        for name, options in (("models", "laravel-rust-models or laravel-go-models or laravel-php-models"),
                              ("handlers", "laravel-rust-handlers or laravel-go-handlers")):
            res = self.install(name, "--project", str(self.project), check=False)
            self.assertEqual(res.returncode, 1)
            self.assertIn(f"skill '{name}' is in more than one group; name it with its group: {options}", res.stderr)
            self.assertFalse(self.skills.exists())

    def test_all_installs_every_offered_skill_and_the_factory_but_nothing_archived(self):
        self.install("all", "--project", str(self.project))
        self.assertEqual(self.installed(), {"laravel-rust-models", "laravel-rust-handlers", "laravel-php-models",
                                            "laravel-go-handlers", "laravel-go-models", "laravel-go-validation",
                                            "laravel-php-controllers", "nest-dtos", "typescript-best-practices",
                                            "planning-brainstorming", "knowledge-learning", "quality-review"})
        self.assertTrue((self.skills / "factory/AGENT.md").is_file())
        self.assertFalse((self.skills / "laravel-actions").exists())
        self.assertFalse((self.skills / "archive-laravel").exists())

    def test_unknown_names_are_refused_with_what_exists(self):
        res = self.install("actions", "--project", str(self.project), check=False)
        self.assertEqual(res.returncode, 1)
        self.assertIn("unknown skill 'actions'; skills: knowledge-learning, laravel-go-handlers, laravel-go-models, "
                      "laravel-go-validation, laravel-php-controllers, laravel-php-models, "
                      "laravel-rust-handlers, laravel-rust-models, nest-dtos, planning-brainstorming, typescript-best-practices; "
                      "also: factory, all", res.stderr)
        self.assertFalse(self.skills.exists())

    def test_without_names_or_a_terminal_it_asks_for_names(self):
        res = self.install("--project", str(self.project), check=False)
        self.assertEqual(res.returncode, 1)
        self.assertIn("run in a terminal to pick from a menu", res.stderr)

    def test_list_shows_the_skills_and_the_factory(self):
        out = self.install("--list").stdout
        self.assertRegex(out, r"(?m)^  laravel-rust-handlers\s+Use when writing a Laravel Rust HTTP handler\.$")
        self.assertRegex(out, r"(?m)^  laravel-rust-models\s+Use when defining")
        self.assertRegex(out, r"(?m)^  planning-brainstorming\s+Use when brainstorming")
        self.assertRegex(out, r"(?m)^  knowledge-learning\s+Use when retrieving")
        self.assertRegex(out, r"(?m)^Skills and workflows \(skills/laravel-rust/, skills/laravel-go/, skills/laravel-php/, "
                              r"skills/nest/, skills/typescript/, skills/planning/, skills/knowledge/, agents/\):$")
        self.assertRegex(out, r"(?m)^  factory\s+Workflow: ")
        self.assertNotIn("actions", out)
        self.assertRegex(out, r"(?m)^Installed with any Laravel Rust, Laravel Go, Laravel PHP, Nest or TypeScript skill "
                              r"or the factory \(skills/quality/\): quality-review$")
        self.assertNotRegex(out, r"(?m)^  quality-review")

    def test_quality_skills_install_with_a_stack_skill_or_the_factory(self):
        for selection in (["laravel-rust-models"], ["controllers"], ["factory"], ["all"],
                          ["planning-brainstorming", "laravel-rust-models"]):
            project = self.tmp / ("app-" + "-".join(selection))
            project.mkdir()
            out = self.install(*selection, "--project", str(project)).stdout
            skill = project / ".ai/skills/quality-review"
            self.assertEqual(claude_frontmatter(skill / "SKILL.md")["name"], "quality-review", selection)
            self.assertEqual((skill / "references/checks.md").read_text(), "# Checks\n", selection)
            self.assertIn("| `quality-review` | reviewing a diff. |", (project / "AGENTS.md").read_text(), selection)
            self.assertIn("Quality skills: quality-review.", out, selection)

    def test_planning_or_knowledge_skills_alone_install_no_quality_skills(self):
        for selection in (["planning-brainstorming"], ["planning-brainstorming", "knowledge-learning"]):
            project = self.tmp / ("app-" + "-".join(selection))
            project.mkdir()
            out = self.install(*selection, "--project", str(project)).stdout
            installed = {p.parent.name for p in (project / ".ai/skills").glob("*/SKILL.md")}
            self.assertFalse({name for name in installed if name.startswith("quality-")}, selection)
            self.assertNotIn("| `quality-", (project / "AGENTS.md").read_text(), selection)
            self.assertNotIn("120 characters", (project / "AGENTS.md").read_text(), selection)
            self.assertNotIn("Quality skills:", out, selection)

    def test_a_planning_install_keeps_quality_skills_already_there(self):
        self.install("laravel-rust-models", "--project", str(self.project))
        self.install("planning-brainstorming", "--project", str(self.project))
        self.assertEqual(self.installed(), {"laravel-rust-models", "planning-brainstorming", "quality-review"})
        self.assertIn("| `quality-review` |", (self.project / "AGENTS.md").read_text())

    def test_nothing_selected_installs_no_quality_skills_either(self):
        res = self.install("--project", str(self.project), check=False)
        self.assertEqual(res.returncode, 1)
        self.assertFalse(self.skills.exists())

    # ---- the factory

    def test_the_factory_is_complete_and_runnable(self):
        self.install("factory", "--project", str(self.project), "--host", "claude")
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

    def test_command_pointers_name_the_one_factory(self):
        self.install("factory", "--project", str(self.project))
        for pointer in (self.project / ".claude/skills/factory/SKILL.md", self.project / ".agents/skills/factory/SKILL.md"):
            text = pointer.read_text()
            self.assertIn("name: factory\n", text)
            self.assertIn("disable-model-invocation: true", text)
            self.assertIn("Read `.ai/skills/factory/AGENT.md`", text)
        self.assertIn("allow_implicit_invocation: false",
                      (self.project / ".agents/skills/factory/agents/openai.yaml").read_text())

    @unittest.skipIf(tomllib is None, "reading the Codex TOML needs Python 3.11's tomllib")
    def test_agents_keep_their_models_effort_and_tools(self):
        self.install("factory", "--project", str(self.project))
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
        self.install("factory", "--project", str(self.project))
        builder = (self.project / ".claude/agents/builder.md").read_text()
        self.assertIn("""command: '"$CLAUDE_PROJECT_DIR"/.ai/skills/factory/bin/gate --hook'""", builder)
        self.assertNotIn("hooks:", (self.project / ".claude/agents/reviewer-code.md").read_text())

    # ---- instruction files

    def test_code_installs_share_one_line_limit_with_both_hosts(self):
        for choice in ("laravel-rust-models", "laravel-go-handlers", "laravel-php-models",
                       "nest-dtos", "typescript-best-practices", "factory", "all"):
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
            (["laravel-php-models", "laravel-php-controllers"],
             "maps a skill id such as `laravel-php/models` to its folder, `laravel-php-models` "
             "(and `quality/review` to `quality-review`);"),
            (["laravel-php-controllers"],
             "maps a skill id such as `laravel-php/controllers` to its folder, `laravel-php-controllers` "
             "(and `quality/review` to `quality-review`);"),
            (["all"],
             "maps a skill id such as `laravel-rust/models` to its folder, `laravel-rust-models` "
             "(and `quality/review` to `quality-review`);"),
            (["planning-brainstorming"],
             "maps a skill id such as `planning/brainstorming` to its folder, `planning-brainstorming`;"),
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
                     "/.claude/agents/builder.md", "/.claude/agents/spec-writer.md"):
            self.assertIn(f"\n{line}\n", text)
        self.assertNotIn(".codex", text)
        self.assertNotIn("AGENTS.md", text)
        self.install("laravel-rust-models", "--project", str(self.project))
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
        self.install("laravel-rust-models", "--project", str(self.project))
        self.assertIn("0 of", self.install("laravel-rust-models", "--project", str(self.project)).stdout)
        self.install("laravel-rust-handlers", "--project", str(self.project))
        text = (self.project / "AGENTS.md").read_text()
        self.assertEqual(len(BLOCK.findall(text)), 1)
        self.assertIn("| `laravel-rust-models` |", text)
        self.assertIn("| `laravel-rust-handlers` |", text)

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
        self.assertIn('"$CLAUDE_PROJECT_DIR"/.skills/factory/bin/gate --hook',
                      (self.project / ".claude/agents/builder.md").read_text())
        self.assertNotIn("Note:", out)

    def test_a_boost_project_whose_claude_md_imports_agents_md_is_told_about_boost_s_copy(self):
        self.boost_project()
        (self.project / "AGENTS.md").write_text("# App\n")
        out = self.install("laravel-rust-models", "--project", str(self.project)).stdout
        self.assertIn("Claude reads them twice", out)
        (self.project / "config").mkdir()
        (self.project / "config" / "boost.php").write_text(
            "<?php return ['agents' => ['claude_code' => ['guidelines_path' => 'AGENTS.md']]];\n")
        out = self.install("laravel-rust-models", "--project", str(self.project)).stdout
        self.assertNotIn("Claude reads them twice", out)

    def test_a_boost_project_with_an_earlier_install_is_told_to_remove_it(self):
        self.install("laravel-rust-models", "--project", str(self.project))
        self.boost_project()
        out = self.install("laravel-rust-models", "--project", str(self.project)).stdout
        self.assertTrue((self.project / ".skills/laravel-rust-models/SKILL.md").is_file())
        self.assertTrue((self.project / ".ai/skills/laravel-rust-models/SKILL.md").is_file(), "never deleted")
        self.assertIn("An earlier install in .ai/skills/ is still there", out)

    def test_a_user_install_ignores_a_composer_json_at_home(self):
        home = self.tmp / "home"
        home.mkdir()
        (home / "composer.json").write_text('{"require": {"laravel/boost": "^1.0"}}\n')
        self.install("laravel-rust-models", home=home)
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

    def test_one_host_writes_only_its_instruction_file(self):
        self.install("all", "--project", str(self.project), "--host", "codex")
        self.assertTrue((self.project / "AGENTS.md").is_file())
        self.assertFalse((self.project / "CLAUDE.md").exists())
        self.assertFalse((self.project / ".claude").exists())
        self.assertTrue((self.project / ".codex/agents/builder.toml").is_file())

    def test_user_install_uses_home_paths(self):
        home = self.tmp / "home"
        home.mkdir()
        self.install("all", home=home)
        self.assertTrue((home / ".ai/skills/laravel-rust-models/SKILL.md").is_file())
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
