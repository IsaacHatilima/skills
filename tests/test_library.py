"""The skill library (Laravel Rust, Laravel Go, Laravel PHP, Nest, TypeScript, planning, knowledge and quality) stays consistent, and the install checklist handles its keys."""

import importlib.machinery
import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"


def load_installer():
    loader = importlib.machinery.SourceFileLoader("installer", str(ROOT / "install"))
    spec = importlib.util.spec_from_loader("installer", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


GROUPS = ("laravel-rust", "laravel-go", "laravel-php", "nest", "typescript", "planning", "knowledge", "quality")
OFFERED = ("laravel-rust", "laravel-go", "laravel-php", "nest", "typescript", "planning", "knowledge")
INDEXED = ("laravel-rust", "laravel-go", "laravel-php", "nest", "typescript", "quality")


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

    def test_the_installer_offers_the_stack_planning_and_knowledge_skills_and_the_factory(self):
        keys = [key for key, _ in load_installer().choices()]
        expected = [f"{group}-{p.name}" for group in OFFERED for p in skill_dirs([group])]
        self.assertEqual(keys, expected + ["factory"])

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
            if group not in ("quality", "typescript"):
                for section in ("## Project skills", "## Scaffolding", "## Factory setup"):
                    self.assertIn(f"\n{section}\n", text, f"{group}: {section}")

    def test_every_quality_skill_is_required(self):
        text = (SKILLS / "quality" / "index.md").read_text()
        required = re.findall(r"(?m)^\| `quality/([a-z-]+)` \| [^|]+ \| yes \|", text)
        self.assertEqual(sorted(required), sorted(p.name for p in skill_dirs(["quality"])))

    def test_the_factory_s_skill_names_are_offered(self):
        keys = {key for key, _ in load_installer().choices()}
        self.assertLessEqual({"planning-brainstorming", "knowledge-learning"}, keys)


class PickerTest(unittest.TestCase):
    def setUp(self):
        self.step = load_installer().picker_step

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
