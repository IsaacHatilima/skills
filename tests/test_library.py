"""The skill library stays consistent and the install checklist handles its keys."""

import curses
import importlib.machinery
import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"


def load_installer():
    loader = importlib.machinery.SourceFileLoader("installer", str(ROOT / "install"))
    spec = importlib.util.spec_from_loader("installer", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


STACKS = ("laravel-rust", "laravel-go", "laravel-php", "nest")
INDEXED = (*STACKS, "typescript", "frontend", "quality")
GROUPS = (*INDEXED, "planning", "knowledge")


def skill_dirs(groups=GROUPS):
    return sorted(p.parent for group in groups for p in (SKILLS / group).glob("*/SKILL.md"))


class LibraryTest(unittest.TestCase):
    def test_every_skill_is_in_the_catalog_with_its_canonical_path(self):
        catalog = (SKILLS / "catalog.md").read_text()
        for skill in skill_dirs():
            skill_id = f"{skill.parent.name}/{skill.name}"
            self.assertIn(f"| {skill_id} | `{skill_id}/SKILL.md` |", catalog, skill_id)

    def test_the_quality_skills_are_all_there(self):
        names = {p.name for p in skill_dirs(["quality"])}
        self.assertEqual(names, {"deslop", "review", "security-review", "simplicity", "thermo-nuclear-review"})

    def test_skills_name_other_groups_by_full_id_and_those_ids_exist(self):
        catalog = (SKILLS / "catalog.md").read_text()
        for skill in skill_dirs():
            text = (skill / "SKILL.md").read_text()
            for group, name in re.findall(r"`(laravel-rust|laravel-go|laravel-php|planning|knowledge|quality|laravel|nest|javascript|typescript|frontend)/([a-z-]+)`", text):
                self.assertIn(f"| {group}/{name} |", catalog, f"{skill.parent.name}/{skill.name} names {group}/{name}")

    def test_every_catalog_entry_exists(self):
        catalog = (SKILLS / "catalog.md").read_text()
        for path in re.findall(r"^\| [a-z-]+/[a-z-]+ \| `([^`]+)` \|", catalog, re.M):
            self.assertTrue((SKILLS / path).is_file(), path)

    def test_every_skill_names_its_folder_and_describes_when_to_use_it(self):
        for skill in skill_dirs():
            head = re.match(r"---\n(.*?)\n---\n", (skill / "SKILL.md").read_text(), re.S)
            self.assertTrue(head, skill)
            fields = dict(line.split(": ", 1) for line in head.group(1).splitlines())
            self.assertEqual(fields["name"], skill.name, skill)
            self.assertIn("use when", fields["description"].lower(), skill)

    def test_relative_links_in_skills_resolve(self):
        for skill in skill_dirs():
            text = (skill / "SKILL.md").read_text()
            # A Go call like FromRoute[models.Post](r) inside code isn't a Markdown link.
            prose = re.sub(r"(?ms)^```.*?^```[ \t]*$|`[^`\n]*`", "", text)
            for target in re.findall(r"\]\(([^)#\s]+)\)", prose):
                if not target.startswith("http"):
                    self.assertTrue((skill / target).exists(), f"{skill.name}: {target}")

    def test_the_picker_offers_whole_stacks_with_live_counts(self):
        rows = load_installer().choices()
        self.assertEqual([key for key, _, _ in rows], list(STACKS))
        for key, description, checked in rows:
            self.assertIn(f"{len(skill_dirs([key]))} skills", description)
            self.assertFalse(checked)

    def test_no_active_skill_points_into_the_archive(self):
        for skill in skill_dirs():
            self.assertNotIn("archive/", (skill / "SKILL.md").read_text(), f"{skill.parent.name}/{skill.name}")

    def test_each_indexed_group_has_an_index_listing_every_skill_once(self):
        roles = {"spec-writer", "builder", "reviewer-code", "reviewer-security", "reviewer-ux", "reviewer-ui", "approver"}
        catalog = (SKILLS / "catalog.md").read_text()
        for group in INDEXED:
            text = (SKILLS / group / "index.md").read_text()
            self.assertIn(f"| `{group}/index.md` |", catalog, group)
            self.assertRegex(text, r"(?m)^Applies to: ", group)
            self.assertIn("\n## Skills\n\n| Skill id | Roles | Required | When |\n", text, group)
            rows = re.findall(rf"(?m)^\| `{group}/([a-z-]+)` \| ([^|]+) \| ([^|]*) \| [^|]+ \|$", text)
            self.assertEqual(sorted(name for name, _, _ in rows), sorted(p.name for p in skill_dirs([group])), group)
            for name, assigned, required in rows:
                self.assertLessEqual({r.strip() for r in assigned.split(",")}, roles, f"{group}/{name}")
                self.assertIn(required.strip(), ("", "yes"), f"{group}/{name}")
            if group in STACKS:
                for section in ("## Project skills", "## Scaffolding", "## Factory setup"):
                    self.assertIn(f"\n{section}\n", text, f"{group}: {section}")

    def test_every_quality_skill_is_required(self):
        text = (SKILLS / "quality" / "index.md").read_text()
        required = re.findall(r"(?m)^\| `quality/([a-z-]+)` \| [^|]+ \| yes \|", text)
        self.assertEqual(sorted(required), sorted(p.name for p in skill_dirs(["quality"])))

    def test_stack_selection_adds_frontend_once_only_when_enabled(self):
        installer = load_installer()
        for frontend in (False, True):
            shared = ["planning", "knowledge", "quality"]
            for selection in ([], ["basic"]):
                self.assertCountEqual(installer.resolve(selection, frontend=frontend), shared)
            extras = ["typescript", "frontend"] if frontend else ["typescript"]
            self.assertCountEqual(installer.resolve(["all"], frontend=frontend), [*STACKS, *extras, *shared])
            self.assertCountEqual(installer.resolve(["laravel-go", "nest", "nest"], frontend=frontend),
                                  ["laravel-go", "nest", *extras, *shared])

    def test_frontend_detection_reads_dependency_names_in_the_target_package(self):
        installer = load_installer()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            package = root / "package.json"
            for section, name in (("dependencies", "react"), ("devDependencies", "vite"),
                                  ("devDependencies", "@inertiajs/vite"), ("dependencies", "@inertiajs/vue3"),
                                  ("peerDependencies", "@angular/core"), ("optionalDependencies", "svelte"),
                                  ("devDependencies", "@vitejs/plugin-react")):
                with self.subTest(section=section, name=name):
                    package.write_text(json.dumps({section: {name: "*"}}))
                    self.assertTrue(installer.uses_frontend(root))

    def test_frontend_detection_ignores_absent_or_malformed_manifests(self):
        installer = load_installer()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertFalse(installer.uses_frontend(root))
            for text in ('{"dependencies":{"react":', 'null', '[]', '{"dependencies":["react"]}',
                         '{"dependencies":{"other":"vue"},"devDependencies":null}'):
                with self.subTest(text=text):
                    (root / "package.json").write_text(text)
                    self.assertFalse(installer.uses_frontend(root))


class PickerTest(unittest.TestCase):
    def setUp(self):
        self.installer = load_installer()
        self.step = self.installer.picker_step

    def run_picker(self, keys, size=(24, 80), frontend=True):
        screen = Mock()
        screen.getmaxyx.return_value = size
        screen.get_wch.side_effect = keys
        frames = []
        screen.erase.side_effect = lambda: frames.append({})

        def draw(line, column, text, limit, attr):
            frames[-1][line] = text[:limit]

        screen.addnstr.side_effect = draw
        with patch("curses.wrapper", side_effect=lambda run: run(screen)), patch("curses.curs_set"):
            selected = self.installer.pick(self.installer.choices(), ("codex",), frontend=frontend)
        self.assertTrue(all(max(frame) < size[0] for frame in frames))
        return selected, ["\n".join(frame.values()) for frame in frames]

    def test_selecting_go_in_the_menu_takes_one_toggle(self):
        selected, frames = self.run_picker(["j", " ", "\n"])
        self.assertEqual(selected, ["laravel-go"])
        self.assertIn("[x] Laravel Go", frames[-1])
        self.assertIn("Always included for Codex", frames[-1])
        self.assertNotIn("Claude Code", frames[-1])
        self.assertIn("Stacks include TypeScript and frontend skills.", frames[-1])

    def test_picker_reports_only_typescript_for_api_projects(self):
        _, frames = self.run_picker([" ", "\n"], frontend=False)
        self.assertIn("Stacks include TypeScript.", frames[-1])

    def test_arrows_show_and_hide_the_highlighted_stack_without_toggling_it(self):
        selected, frames = self.run_picker(
            [curses.KEY_DOWN, curses.KEY_RIGHT, curses.KEY_RIGHT, curses.KEY_LEFT, curses.KEY_LEFT, "\n"],
            size=(13, 54),
        )
        self.assertEqual(selected, [])
        self.assertIn("→ show skills", frames[1])
        self.assertIn("← hide skills", frames[2])
        self.assertIn("> [ ] Laravel Go", frames[2])
        self.assertIn("Always included", frames[2])
        self.assertLess(frames[2].index("Laravel Go"), frames[2].index("actions"))
        self.assertLess(frames[2].index("actions"), frames[2].index("Laravel PHP"))
        self.assertEqual(frames[2], frames[3])
        self.assertEqual(frames[1], frames[4])
        self.assertEqual(frames[1], frames[5])

    def test_open_list_tracks_focus_and_space_still_selects_whole_stacks(self):
        selected, frames = self.run_picker([curses.KEY_RIGHT, "j", " ", "j", curses.KEY_LEFT, "\n"])
        self.assertIn("clippy", frames[1])
        self.assertNotIn("clippy", frames[2])
        self.assertIn("tooling", frames[2])
        self.assertIn("[x] Laravel Go", frames[3])
        self.assertIn("api-responses", frames[4])
        self.assertNotIn("tooling", frames[4])
        self.assertNotIn("api-responses", frames[5])
        self.assertEqual(selected, ["laravel-go"])

    def test_short_terminal_can_page_through_a_large_stack_and_return_to_the_first_page(self):
        names = [f"skill-{i:02}" for i in range(34)]
        with patch.object(self.installer, "library", return_value=names):
            selected, frames = self.run_picker(
                [curses.KEY_RIGHT, *([curses.KEY_NPAGE] * 5), curses.KEY_PPAGE, "j", "q"], size=(11, 52),
            )
        self.assertIsNone(selected)
        self.assertIn("PgUp/PgDn 1/5", frames[1])
        self.assertIn("skill-33", frames[5])
        self.assertEqual(frames[5], frames[6])
        self.assertEqual(frames[4], frames[7])
        self.assertIn("skill-00", frames[8])
        for name in names:
            self.assertIn(name, "\n".join(frames[1:6]))

    def test_resizing_an_open_list_keeps_a_visible_page(self):
        names = [f"skill-{i:02}" for i in range(34)]
        _, page, _ = self.installer.skill_page(names, width=52, rows=2, page=4)
        lines, page, pages = self.installer.skill_page(names, width=80, rows=16, page=page)
        self.assertEqual((page, pages), (0, 1))
        self.assertEqual(" ".join(lines).replace("│", "").split(), names)

    def test_only_complete_stacks_start_selected(self):
        installed = {f"laravel-go-{p.name}" for p in skill_dirs(["laravel-go"])}
        installed.update({"laravel-php-models", "quality-review", "typescript-best-practices"})
        rows = load_installer().choices(installed)
        self.assertEqual([key for key, _, checked in rows if checked], ["laravel-go"])
        php = next(description for key, description, _ in rows if key == "laravel-php")
        self.assertIn("1 installed", php)

    def test_quitting_writes_nothing_and_empty_enter_installs_the_shared_tools(self):
        installer = load_installer()
        with tempfile.TemporaryDirectory() as tmp, patch.object(installer, "interactive", return_value=True):
            root = Path(tmp)
            with patch.object(installer, "pick", side_effect=[None, []]) as pick, patch("builtins.print"), \
                    patch.object(installer.shutil, "which", side_effect=lambda name: name == "claude"):
                installer.main(["--project", tmp])
                self.assertEqual(pick.call_args.args[1], ("claude",))
                self.assertEqual(list(root.iterdir()), [])
                installer.main(["--project", tmp])
            home = root / ".ai/skills"
            expected = {f"{p.parent.name}-{p.name}" for p in skill_dirs(["planning", "knowledge", "quality"])}
            self.assertEqual({p.parent.name for p in home.glob("*/SKILL.md")}, expected)
            self.assertTrue((home / "factory/AGENT.md").is_file())
            self.assertTrue((root / "CLAUDE.md").is_file())
            self.assertFalse((root / "AGENTS.md").exists())

    def test_arrows_and_vim_keys_move_and_wrap(self):
        self.assertEqual(self.step("KEY_DOWN", 0, set(), 3)[0], 1)
        self.assertEqual(self.step("j", 2, set(), 3)[0], 0)
        self.assertEqual(self.step("KEY_UP", 0, set(), 3)[0], 2)
        self.assertEqual(self.step("k", 2, set(), 3)[0], 1)

    def test_space_toggles_the_current_row(self):
        _, chosen, outcome = self.step(" ", 1, {0}, 3)
        self.assertEqual((chosen, outcome), ({0, 1}, None))
        self.assertEqual(self.step(" ", 1, {0, 1}, 3)[1], {0})

    def test_a_selects_everything_then_clears_it(self):
        self.assertEqual(self.step("a", 0, {1}, 3)[1], {0, 1, 2})
        self.assertEqual(self.step("a", 0, {0, 1, 2}, 3)[1], set())

    def test_enter_finishes_and_q_or_escape_quits(self):
        for key in ("\n", "\r", "KEY_ENTER"):
            self.assertEqual(self.step(key, 0, {2}, 3), (0, {2}, "done"))
        for key in ("q", "\x1b"):
            self.assertEqual(self.step(key, 0, {2}, 3)[2], "quit")

    def test_other_keys_change_nothing(self):
        self.assertEqual(self.step("x", 1, {0}, 3), (1, {0}, None))


if __name__ == "__main__":
    unittest.main()
