"""Local delivery: a git-init-only project, no origin remote and no signed-in gh."""

import json
import unittest

from sandbox import BIN, Sandbox


class LocalDeliveryTest(unittest.TestCase):
    def setUp(self):
        self.s = Sandbox(remote=False)
        self.s.setup_factory()

    def tearDown(self):
        self.s.cleanup()

    def approved(self):
        """A local job through review and documentation, with an APPROVE decision."""
        s = self.s
        job_id = s.start_job()
        s.to_review(job_id)
        s.review(job_id)
        s.job("advance", job_id, "document")
        s.document(job_id)
        s.job("advance", job_id, "approve")
        s.write(job_id, "decision.md", "APPROVE\n\n## Why\nGood.\n")
        return job_id

    def test_setup_needs_no_remote_and_no_github(self):
        out = self.s.job("init").stdout
        self.assertIn("delivery  local (no origin remote)", out)
        config = json.loads((self.s.repo / "factory" / "config.json").read_text())
        self.assertEqual((config["base_branch"], config["delivery"]), ("main", "auto"))
        self.assertEqual(self.s.gh_state()["calls"], [])

    def test_job_branches_from_the_local_base_and_says_so_in_its_header(self):
        s = self.s
        job_id = s.start_job()
        job = s.job_json(job_id)
        self.assertEqual(job["delivery"], "local")
        self.assertEqual(job["fork"], s.git("rev-parse", "main"))
        self.assertEqual(s.git("rev-parse", "HEAD", cwd=s.worktree(job_id)), s.git("rev-parse", "main"))
        header = s.job("header", job_id, "builder").stdout
        self.assertIn("Base: main. Delivery: local (no remote", header)
        self.assertNotIn("Tools:", header)

    def test_the_documentation_commit_must_pass_the_checks_before_approval(self):
        s = self.s
        # The project's format check: it fails on badly formatted Markdown.
        s.setup_factory(checks='! grep -rqs "Created:  " Documentation\n')
        job_id = s.start_job()
        s.to_review(job_id)
        s.review(job_id)
        s.job("advance", job_id, "document")
        s.document(job_id)
        wt = s.worktree(job_id)
        page = wt / "Documentation" / "Subtract.md"
        page.write_text(page.read_text().replace("Created: ", "Created:  "))
        s.git("commit", "-am", "docs: document Subtract", cwd=wt)
        res = s.job("advance", job_id, "approve", check=False)
        self.assertIn("the checks fail with the documenter's commit", res.stderr)
        n = s.job_json(job_id)["round"]
        self.assertTrue((s.job_dir(job_id) / f"round-{n}/doc-checks.md").read_text().startswith("GATE: FAIL"))
        self.assertEqual(s.job_json(job_id)["stage"], "document")
        page.write_text(page.read_text().replace("Created:  ", "Created: "))
        s.git("commit", "-am", "docs: fix Subtract documentation", cwd=wt)
        s.job("advance", job_id, "approve")
        self.assertTrue((s.job_dir(job_id) / f"round-{n}/doc-checks.md").read_text().startswith("GATE: PASS"))

    def test_a_documentation_commit_that_keeps_failing_goes_to_a_person(self):
        s = self.s
        s.setup_factory(checks='! test -e Documentation/index.md\n')
        job_id = s.start_job()
        s.to_review(job_id)
        s.review(job_id)
        s.job("advance", job_id, "document")
        s.job("advance", job_id, "needs-human", check=False)
        self.assertEqual(s.job_json(job_id)["stage"], "document", "a passing job needs a failed docs gate first")
        s.document(job_id)
        s.job("advance", job_id, "approve", check=False)
        s.job("advance", job_id, "needs-human")
        self.assertIn("checks fail with the documentation commit", (s.job_dir(job_id) / "decision.md").read_text())

    def test_a_job_worktree_finds_the_checkout_that_made_it(self):
        s = self.s
        job_id = s.start_job()
        header = s.run(str(BIN / "job"), "header", job_id, cwd=s.worktree(job_id)).stdout
        self.assertIn(f"Main checkout: {s.repo.resolve()}.", header)

    def test_a_linked_worktree_runs_its_own_factory(self):
        s = self.s
        other = (s.tmp / "linked").resolve()
        s.git("worktree", "add", "-b", "linked", str(other))
        out = s.run(str(BIN / "job"), "init", "--no-labels", cwd=other, check=False).stdout  # no catalog there
        self.assertIn("wrote     factory/config.json", out)
        self.assertTrue((other / "factory" / "config.json").is_file())

    def test_a_personal_worktree_under_worktrees_is_its_own_checkout(self):
        s = self.s
        s.start_job()
        mine = (s.repo / ".worktrees" / "tester").resolve()
        s.git("worktree", "add", "-b", "tester", str(mine))
        out = s.run(str(BIN / "job"), "init", "--no-labels", cwd=mine, check=False).stdout
        self.assertIn("wrote     factory/config.json", out)
        self.assertTrue((mine / "factory" / "config.json").is_file())

    def test_tool_commands_come_from_config(self):
        s = self.s
        s.setup_factory(tools={"domain-driver": "node ~/Development/domain-driver/dist/index.js", "gen": "bin/gen"})
        job_id = s.start_job()
        self.assertIn("Tools: domain-driver = node ~/Development/domain-driver/dist/index.js; gen = bin/gen.",
                      s.job("header", job_id).stdout)

    def test_a_legacy_domain_driver_command_is_a_tool(self):
        s = self.s
        s.setup_factory(scaffold={"domain_driver": "node dd/dist/index.js"})
        job_id = s.start_job()
        self.assertIn("Tools: domain-driver = node dd/dist/index.js.", s.job("header", job_id).stdout)

    def test_happy_path_merges_into_the_checked_out_base_without_github(self):
        s = self.s
        s.setup_factory(checks='echo "base=$FACTORY_BASE"\n')
        job_id = self.approved()
        job = s.job_json(job_id)
        self.assertEqual((job["pr"], job["doc"]), (None, "Shipped"))
        self.assertEqual((s.job_dir(job_id) / "round-1" / "checks.log").read_text(), "base=main\n")
        before = s.git("rev-parse", "main")
        out = s.job("merge", job_id).stdout
        self.assertIn(f"merged factory/{job_id} into main", out)
        self.assertEqual(s.job_json(job_id)["stage"], "merged")
        self.assertEqual(s.git("rev-list", "--parents", "-n", "1", "main").split()[1], before, "a --no-ff merge")
        self.assertEqual(s.git("log", "-1", "--format=%s", "main"), f"Merge factory/{job_id}: Add a subtract function")
        self.assertEqual((s.repo / "subtract.txt").read_text(), "subtract\n", "the main checkout follows the merge")
        self.assertTrue((s.repo / "Documentation" / "Subtract.md").exists())
        self.assertFalse(s.worktree(job_id).exists())
        self.assertTrue((s.job_dir(job_id) / "round-1" / "merge-checks.md").exists())
        self.assertEqual(s.gh_state()["calls"], [])

    def test_merge_writes_the_merge_commit_when_the_base_isnt_checked_out(self):
        s = self.s
        job_id = self.approved()
        s.git("checkout", "-b", "elsewhere")
        before = s.git("rev-parse", "main")
        s.job("merge", job_id)
        self.assertEqual(s.job_json(job_id)["stage"], "merged")
        parents = s.git("rev-list", "--parents", "-n", "1", "main").split()[1:]
        self.assertEqual(parents[0], before)
        self.assertEqual(s.git("show", "main:subtract.txt"), "subtract")
        self.assertEqual(s.git("branch", "--show-current"), "elsewhere")

    def test_a_dirty_base_checkout_sends_the_merge_to_a_person(self):
        s = self.s
        job_id = self.approved()
        (s.repo / "README.md").write_text("# Edited by hand\n")
        before = s.git("rev-parse", "main")
        out = s.job("merge", job_id).stdout
        self.assertIn("needs-human", out)
        self.assertEqual(s.job_json(job_id)["stage"], "needs-human")
        self.assertEqual(s.git("rev-parse", "main"), before)
        self.assertIn("uncommitted changes", (s.job_dir(job_id) / "decision.md").read_text())
        self.assertEqual((s.repo / "README.md").read_text(), "# Edited by hand\n")

    def test_a_branch_merged_by_hand_finishes_the_job_and_an_unbuilt_one_does_not(self):
        s = self.s
        job_id = s.start_job()
        s.job("queue")
        self.assertEqual(s.job_json(job_id)["stage"], "build", "a fresh branch isn't a merged one")
        s.build(job_id)
        s.git("merge", "--no-ff", "--no-edit", f"factory/{job_id}")
        s.job("queue")
        self.assertEqual(s.job_json(job_id)["stage"], "merged")

    def test_a_stacked_job_uses_its_own_base_and_moving_the_default_rejudges_nothing(self):
        s = self.s
        s.setup_factory(concurrency=2)
        first = s.start_job()
        s.build(first)
        s.git("branch", "notes", f"factory/{first}")
        second = s.start_job(title="Add notes", base="notes")
        self.assertEqual(s.job_json(second)["fork"], s.git("rev-parse", "notes"))
        self.assertIn("Base: notes.", s.job("header", second).stdout)
        # Moving the default must not judge the first job against notes, which contains its tip.
        s.setup_factory(concurrency=2, base_branch="notes")
        s.job("queue")
        self.assertEqual(s.job_json(first)["stage"], "build")
        self.assertIn("Base: main.", s.job("header", first).stdout)
        # The stacked job merges into its own base, not main.
        s.build(second, path="notes.txt")
        s.job("advance", second, "gate")
        s.gate(second)
        s.job("advance", second, "review")
        s.review(second)
        s.job("advance", second, "document")
        s.document(second)
        s.job("advance", second, "approve")
        s.write(second, "decision.md", "APPROVE\n\n## Why\nGood.\n")
        main = s.git("rev-parse", "main")
        self.assertIn(f"merged factory/{second} into notes", s.job("merge", second).stdout)
        self.assertEqual(s.git("show", "notes:notes.txt"), "subtract")
        self.assertEqual(s.git("rev-parse", "main"), main)
        # The first job still finishes only when someone merges it into its own base, main.
        s.job("queue")
        self.assertEqual(s.job_json(first)["stage"], "build")
        s.git("merge", "--no-ff", "--no-edit", f"factory/{first}")
        s.job("queue")
        self.assertEqual(s.job_json(first)["stage"], "merged")

    def test_create_refuses_a_base_that_doesnt_exist(self):
        res = self.s.job("create", "Add notes", "--base", "nowhere", input="Notes.\n", check=False)
        self.assertIn("there is no branch 'nowhere' to build on", res.stderr)

    def test_needs_human_note_says_to_merge_the_branch_locally(self):
        s = self.s
        job_id = s.start_job()
        s.build(job_id, status="BLOCKED")
        s.job("advance", job_id, "document")
        s.document(job_id, status="Not shipped")
        s.job("advance", job_id, "needs-human")
        self.assertIn(f"merge factory/{job_id} into main, or give feedback", s.job("queue").stdout)
        self.assertIn("local", s.job("summary", job_id).stdout)

    def test_signed_out_gh_with_a_remote_falls_back_to_local(self):
        s = Sandbox()
        self.addCleanup(s.cleanup)
        s.env["FAKE_GH_SIGNED_OUT"] = "1"
        s.setup_factory()
        job_id = s.start_job()
        self.assertEqual(s.job_json(job_id)["delivery"], "local")
        s.build(job_id, open_pr=False)
        s.job("advance", job_id, "gate")
        self.assertIsNone(s.job_json(job_id)["pr"])

    def test_github_delivery_is_refused_without_a_remote(self):
        s = self.s
        s.setup_factory(delivery="github")
        job_id = s.create()
        s.intake(job_id)
        s.route(job_id)
        res = s.job("advance", job_id, "spec", check=False)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("delivery is github, but the project has no `origin` remote", res.stderr)
        self.assertEqual(s.job_json(job_id)["stage"], "intake")

    def test_jobs_from_before_local_delivery_stay_github_jobs(self):
        s = Sandbox()
        self.addCleanup(s.cleanup)
        s.setup_factory()
        job_id = s.start_job()
        path = s.job_dir(job_id) / "job.json"
        job = json.loads(path.read_text())
        del job["delivery"]
        path.write_text(json.dumps(job))
        self.assertIn("Base: origin/main. Delivery: github", s.job("header", job_id).stdout)


if __name__ == "__main__":
    unittest.main()
