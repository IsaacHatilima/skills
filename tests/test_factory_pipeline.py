"""The factory's job state machine, end to end, against a real git repo and a fake gh."""

import json
import re
import sys
import unittest

from sandbox import BIN, ROOT, Sandbox

sys.path.insert(0, str(BIN))


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.s = Sandbox()
        self.s.setup_factory()

    def tearDown(self):
        self.s.cleanup()

    def refused(self, *args, contains):
        res = self.s.job(*args, check=False)
        self.assertNotEqual(res.returncode, 0, res.stdout)
        self.assertIn(contains, res.stderr)

    def test_happy_path_merges_with_documentation(self):
        s = self.s
        job_id = s.start_job()
        self.assertEqual(job_id, "001-add-a-subtract-function")
        self.assertTrue(s.worktree(job_id).is_dir())
        s.to_review(job_id)
        job = s.job_json(job_id)
        self.assertEqual((job["stage"], job["pr"], job["agents"]), ("review", 100, {"reviewers": ["code"]}))

        s.review(job_id)
        s.job("advance", job_id, "document")
        self.assertEqual(s.job_json(job_id)["outcome"], "reviews passed")
        s.document(job_id)
        s.job("advance", job_id, "approve")
        job = s.job_json(job_id)
        self.assertEqual(job["doc"], "Shipped")
        self.assertEqual(s.git("rev-parse", f"origin/{job['branch']}", cwd=s.worktree(job_id)),
                         s.git("rev-parse", "HEAD", cwd=s.worktree(job_id)), "docs commit pushed")

        s.write(job_id, "decision.md", "APPROVE\n\n## Why\nGood.\n")
        s.job("merge", job_id)
        job = s.job_json(job_id)
        self.assertEqual(job["stage"], "merged")
        self.assertEqual(s.gh_state()["prs"]["100"]["state"], "MERGED")
        self.assertFalse(s.worktree(job_id).exists())
        self.assertTrue((s.job_dir(job_id) / "round-1" / "merge-checks.md").exists())

    def test_header_names_the_job_folder_skills_and_port(self):
        job_id = self.s.start_job()
        header = self.s.job("header", job_id, "builder").stdout.strip()
        self.assertTrue(header.startswith(f"Job: {job_id}. Job folder: {self.s.job_dir(job_id)}/."))
        self.assertIn(f"Skill catalog: {self.s.repo}/.ai/skills/catalog.md.", header)
        self.assertIn("references/skills.md.", header)
        self.assertRegex(header, rf"Port: 7110\. Browser session: [a-z0-9-]+-[0-9a-f]{{6}}-{job_id}-builder\.$")
        ui = self.s.job("header", job_id, "ui").stdout.strip()
        self.assertRegex(ui, rf"Port: 7112\. Browser session: [a-z0-9-]+-{job_id}-ui\.$")
        self.assertNotIn("Browser session", self.s.job("header", job_id).stdout)
        for role, port in (("security", 7113), ("code", 7114)):
            header = self.s.job("header", job_id, role).stdout.strip()
            self.assertTrue(header.endswith(f"Port: {port}."), header)
        self.refused("header", job_id, "approver", contains="no port")

    def test_equal_job_ids_in_two_projects_get_different_browser_sessions(self):
        other = Sandbox()
        self.addCleanup(other.cleanup)
        other.setup_factory()
        job_id = self.s.start_job()
        self.assertEqual(other.start_job(), job_id)
        session = re.compile(r"Browser session: (\S+)\.$")
        mine = session.search(self.s.job("header", job_id, "builder").stdout.strip()).group(1)
        theirs = session.search(other.job("header", job_id, "builder").stdout.strip()).group(1)
        self.assertNotEqual(mine, theirs)
        self.assertTrue(mine.endswith(f"-{job_id}-builder") and theirs.endswith(f"-{job_id}-builder"))

    def test_create_refuses_without_a_skill_catalog(self):
        (self.s.repo / ".ai" / "skills" / "catalog.md").unlink()
        res = self.s.job("create", "Subtract", input="Add subtract.\n", check=False)
        self.assertIn("skill catalog", res.stderr)

    def test_spec_with_unreadable_skill_is_refused(self):
        s = self.s
        job_id = s.create()
        s.intake(job_id)
        s.route(job_id)
        s.job("advance", job_id, "spec")
        s.spec(job_id, skill_path="/nowhere/SKILL.md")
        self.refused("advance", job_id, "build", contains="can't be read: quality/review (/nowhere/SKILL.md)")

    def test_spec_without_a_quality_skill_is_refused(self):
        s = self.s
        job_id = s.create()
        s.intake(job_id)
        s.route(job_id)
        s.job("advance", job_id, "spec")
        s.spec(job_id, omit=("quality/deslop", "quality/security-review"))
        self.refused("advance", job_id, "build", contains=(
            "must assign every skill quality/index.md marks Required: missing quality/deslop for reviewer-code, "
            "quality/security-review for reviewer-security"))
        s.spec(job_id)
        s.job("advance", job_id, "build")

    def test_without_a_quality_index_no_skill_is_required(self):
        s = self.s
        (s.repo / ".ai" / "skills" / "quality" / "index.md").unlink()
        job_id = s.create()
        s.intake(job_id)
        s.route(job_id)
        s.job("advance", job_id, "spec")
        s.spec(job_id, omit=tuple(skill for skill in s.quality_paths if skill != "quality/review"))
        s.job("advance", job_id, "build")

    def test_selection_rules_point_at_the_group_indexes(self):
        factory = BIN.parent
        selection = (factory / "references" / "skills.md").read_text()
        indexes = sorted(p.relative_to(ROOT / "skills").as_posix() for p in (ROOT / "skills").glob("*/index.md"))
        self.assertIn("nest/index.md", indexes)
        for index in indexes:
            self.assertIn(f"`{index}`", selection, "every group index the library ships has a pointer")
        group_indexes = selection.split("## Group indexes\n", 1)[1].split("\n## ", 1)[0]
        self.assertNotIn("| `", group_indexes)
        self.assertNotIn("quality/", (factory / "builder.md").read_text())

    def test_blocked_spec_goes_to_a_person(self):
        s = self.s
        job_id = s.create()
        s.intake(job_id)
        s.route(job_id)
        s.job("advance", job_id, "spec")
        s.spec(job_id, status="BLOCKED")
        self.refused("advance", job_id, "build", contains="BLOCKED, not READY")
        s.job("advance", job_id, "needs-human")
        self.assertIn("nest/actions", (s.job_dir(job_id) / "decision.md").read_text())
        self.assertFalse(any(call[0] in {"issue", "label"} for call in s.gh_state()["calls"]))

    def test_feedback_on_a_blocked_spec_goes_back_to_the_spec_writer(self):
        s = self.s
        job_id = s.create()
        s.intake(job_id)
        s.route(job_id)
        s.job("advance", job_id, "spec")
        s.spec(job_id, status="BLOCKED")
        s.job("advance", job_id, "needs-human")
        self.refused("advance", job_id, "build", contains="use `job feedback`")
        out = s.job("feedback", job_id, input="I installed nest/actions.\n").stdout
        self.assertIn("feedback-1.md, back to the spec-writer", out)
        job = s.job_json(job_id)
        self.assertEqual((job["stage"], job["round"]), ("spec", 0))
        self.assertFalse(any(call[0] in {"issue", "label"} for call in s.gh_state()["calls"]))
        s.spec(job_id)
        s.job("advance", job_id, "build")
        self.assertEqual(s.job_json(job_id)["round"], 1)

    def test_builder_may_not_touch_documentation(self):
        s = self.s
        job_id = s.start_job()
        s.build(job_id, path="Documentation/Subtract.md")
        self.refused("advance", job_id, "gate", contains="the builder changed Documentation/")

    def test_unpushed_build_is_refused(self):
        s = self.s
        job_id = s.start_job()
        s.commit(job_id, "subtract.txt", "subtract\n", push=False)
        s.write(job_id, "build.md", "STATUS: READY\n")
        self.refused("advance", job_id, "gate", contains="isn't pushed")

    def test_reviewer_that_changes_the_branch_is_refused(self):
        s = self.s
        job_id = s.start_job()
        s.to_review(job_id)
        s.review(job_id)
        s.commit(job_id, "extra.txt", "x\n", push=False)
        self.refused("advance", job_id, "document", contains="a reviewer changed the branch")

    def test_documenter_must_stay_in_documentation(self):
        s = self.s
        job_id = s.start_job()
        s.to_review(job_id)
        s.review(job_id)
        s.job("advance", job_id, "document")
        self.refused("advance", job_id, "approve", contains="the documenter made no commit")
        s.document(job_id, extra="stray.txt")
        self.refused("advance", job_id, "approve", contains="outside Documentation/: stray.txt")

    def test_changes_on_the_last_round_are_documented_not_shipped(self):
        s = self.s
        path = s.repo / "factory" / "config.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "max_rounds": 1}))
        job_id = s.start_job()
        s.to_review(job_id)
        s.review(job_id, verdict="CHANGES")
        self.refused("advance", job_id, "build", contains="round 1 of 1: go to document")
        s.job("advance", job_id, "document")
        job = s.job_json(job_id)
        self.assertEqual(job["outcome"], "not shipped, build rounds ran out")
        s.document(job_id, status="Shipped")
        self.refused("advance", job_id, "approve", contains="go to needs-human")
        self.refused("advance", job_id, "needs-human", contains="says Shipped, but the job wasn't shipped")
        s.git("reset", "--hard", "HEAD~1", cwd=s.worktree(job_id))
        s.document(job_id, status="Not shipped")
        s.job("advance", job_id, "needs-human")
        job = s.job_json(job_id)
        self.assertEqual((job["stage"], job["doc"]), ("needs-human", "Not shipped"))
        self.assertIn("Build rounds ran out", (s.job_dir(job_id) / "decision.md").read_text())
        pr = s.gh_state()["prs"]["100"]
        self.assertFalse(pr["isDraft"])
        self.assertIn("Documentation on the branch: Not shipped.", pr["comments"][-1]["body"])

    def test_changes_before_the_last_round_go_back_to_the_builder(self):
        s = self.s
        job_id = s.start_job()
        s.to_review(job_id)
        s.review(job_id, verdict="CHANGES")
        self.refused("advance", job_id, "document", contains="go to build")
        s.job("advance", job_id, "build")
        self.assertEqual(s.job_json(job_id)["round"], 2)

    def test_blocked_builder_is_documented_then_escalated(self):
        s = self.s
        job_id = s.start_job()
        s.build(job_id, status="BLOCKED")
        self.refused("advance", job_id, "gate", contains="not STATUS: READY")
        s.job("advance", job_id, "document")
        self.assertEqual(s.job_json(job_id)["outcome"], "not shipped, the builder is blocked")
        s.document(job_id, status="Not shipped")
        s.job("advance", job_id, "needs-human")
        self.assertIn("The spec contradicts itself.", (s.job_dir(job_id) / "decision.md").read_text())
        self.assertFalse(any(call[0] in {"issue", "label"} for call in s.gh_state()["calls"]))

    def test_a_spec_conflict_goes_to_a_person_without_another_build_round(self):
        s = self.s
        job_id = s.start_job()
        s.to_review(job_id)
        finding = ("1. [code-r1-1] [spec conflict: API contract, `confirmed` on password] "
                   "src/handlers/register.rs:12 the mismatch error belongs on the confirmation field.")
        s.write(job_id, "round-1/review-code.md", f"VERDICT: CHANGES\n\n## Findings\n{finding}\n")
        self.refused("advance", job_id, "build", contains="a finding conflicts with the spec")
        s.job("advance", job_id, "document")
        job = s.job_json(job_id)
        self.assertEqual((job["round"], job["outcome"]), (1, "not shipped, a review finding conflicts with the spec"))
        s.document(job_id, status="Not shipped")
        s.job("advance", job_id, "needs-human")
        self.assertIn(finding, (s.job_dir(job_id) / "decision.md").read_text())
        out = s.job("feedback", job_id, input="Keep `confirmed` on password; the error stays there.\n").stdout
        self.assertIn("feedback-1.md, round 2", out)

    def test_a_blocked_build_carries_its_spec_conflicts_to_the_person(self):
        s = self.s
        job_id = s.start_job()
        s.write(job_id, "build.md", "STATUS: BLOCKED\n\n# Build: Subtract\n\n## Blocked\nA finding contradicts the spec.\n\n"
                "## Spec conflicts\nux-r1-1 wants the error on the confirmation; the contract puts it on password.\n")
        s.job("advance", job_id, "document")
        s.document(job_id, status="Not shipped")
        s.job("advance", job_id, "needs-human")
        self.assertIn("the contract puts it on password", (s.job_dir(job_id) / "decision.md").read_text())

    def test_feedback_starts_a_new_round(self):
        s = self.s
        job_id = s.start_job()
        s.build(job_id, status="BLOCKED")
        s.job("advance", job_id, "document")
        s.document(job_id, status="Not shipped")
        s.job("advance", job_id, "needs-human")
        out = s.job("feedback", job_id, input="Use a plain function.\n").stdout
        self.assertIn("feedback-1.md, round 2", out)
        job = s.job_json(job_id)
        self.assertEqual((job["stage"], job["round_limit"]), ("build", 4))

    def test_approver_that_changes_the_branch_is_refused(self):
        s = self.s
        job_id = s.start_job()
        s.to_review(job_id)
        s.review(job_id)
        s.job("advance", job_id, "document")
        s.document(job_id)
        s.job("advance", job_id, "approve")
        s.commit(job_id, "late.txt", "x\n", push=False)
        s.write(job_id, "decision.md", "APPROVE\n")
        self.refused("merge", job_id, contains="the approver changed the branch")

    def test_local_queue_respects_slots_and_preserves_waiting_jobs(self):
        s = self.s
        path = s.repo / "factory" / "config.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "concurrency": 1}))
        first = s.create(start=False)
        second = s.create("Add multiply", "Add multiplication.\n", start=False)
        rows = [line.split("\t") for line in s.job("queue").stdout.splitlines()]
        self.assertEqual([row[0] for row in rows], ["resume", "hold"])
        self.assertIn(first, rows[0])
        self.assertIn(second, rows[1])
        s.job("advance", first, "intake")
        self.refused("advance", second, "intake", contains="concurrency 1 reached")
        self.assertEqual(s.job_json(second)["stage"], "queued")
        s.intake(first, decision="NEEDS-INFO")
        s.job("advance", first, "needs-info")
        s.job("advance", second, "intake")
        self.assertEqual(s.job_json(second)["stage"], "intake")
        rows = [line.split("\t") for line in s.job("queue").stdout.splitlines()]
        self.assertTrue(any(row[0] == "wait" and first in row for row in rows))
        self.assertTrue(any(row[0] == "resume" and second in row for row in rows))
        self.assertFalse(any(call[0] in {"issue", "label"} for call in s.gh_state()["calls"]))


if __name__ == "__main__":
    unittest.main()
