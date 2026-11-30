"""Lane checks distinguish rebased job work from changes inherited from the base."""

import unittest

from sandbox import Sandbox


class RebaseLaneTest(unittest.TestCase):
    def setUp(self):
        self.s = Sandbox()
        self.s.setup_factory()

    def tearDown(self):
        self.s.cleanup()

    def upstream(self, files):
        s = self.s
        for name, text in files.items():
            path = s.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        s.git("add", *files)
        s.git("commit", "-m", "Changes from another job")
        s.git("push", "origin", "main")

    def rebase(self, job_id):
        s = self.s
        wt = s.worktree(job_id)
        s.git("fetch", "origin", "main", cwd=wt)
        s.git("rebase", "origin/main", cwd=wt)
        s.git("push", "--force-with-lease", "origin", s.job_json(job_id)["branch"], cwd=wt)

    def refused(self, job_id, stage, contains):
        result = self.s.job("advance", job_id, stage, check=False)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(contains, result.stderr)

    def start_document(self):
        s = self.s
        job_id = s.start_job()
        s.to_review(job_id)
        s.review(job_id)
        s.job("advance", job_id, "document")
        return job_id

    def resume_build(self):
        """A feedback round already has code, documentation and knowledge commits."""
        s = self.s
        job_id = s.start_job()
        s.commit(job_id, "subtract.txt", "unfinished\n", push=False)
        s.commit(job_id, "Knowledge/prior.md", "Prior lesson\n", push=False)
        s.build(job_id, status="BLOCKED")
        s.job("advance", job_id, "document")
        s.document(job_id, status="Not shipped")
        s.job("advance", job_id, "needs-human")
        s.job("feedback", job_id, input="Finish subtract.\n")
        return job_id

    def test_first_build_ignores_upstream_even_when_round_base_remains_an_ancestor(self):
        s = self.s
        job_id = s.start_job()
        s.build(job_id)
        self.upstream({"Documentation/Other.md": "Other feature\n",
                       "Knowledge/other.md": "Other lesson\n"})
        self.rebase(job_id)
        s.git("merge-base", "--is-ancestor", s.job_json(job_id)["round_base"], "HEAD",
              cwd=s.worktree(job_id))
        s.job("advance", job_id, "gate")
        self.assertEqual(s.job_json(job_id)["stage"], "gate")

    def test_feedback_build_ignores_upstream_and_replayed_prior_role_commits(self):
        s = self.s
        job_id = self.resume_build()
        old_base = s.job_json(job_id)["round_base"]
        s.build(job_id)
        self.upstream({"Documentation/Other.md": "Other feature\n",
                       "Knowledge/other.md": "Other lesson\n"})
        self.rebase(job_id)
        rebased_head = s.git("rev-parse", "HEAD", cwd=s.worktree(job_id))
        ancestor = s.run("git", "merge-base", "--is-ancestor", old_base, "HEAD",
                         cwd=s.worktree(job_id), check=False)
        self.assertEqual(ancestor.returncode, 1)
        s.job("advance", job_id, "gate")
        self.assertEqual(s.job_json(job_id)["stage"], "gate")
        self.assertEqual(s.job_json(job_id)["round_base"], old_base)
        self.assertEqual(s.git("rev-parse", "HEAD", cwd=s.worktree(job_id)), rebased_head)
        self.assertEqual(s.git("status", "--porcelain", cwd=s.worktree(job_id)), "")

    def test_builder_still_rejects_edits_to_paths_changed_before_the_round(self):
        s = self.s
        job_id = self.resume_build()
        s.build(job_id)
        self.upstream({"unrelated.txt": "Upstream\n"})
        self.rebase(job_id)
        for name, message in (("Documentation/Subtract.md", "the builder changed Documentation/"),
                              ("Knowledge/prior.md", "the builder changed knowledge files")):
            with self.subTest(path=name):
                before = s.git("rev-parse", "HEAD", cwd=s.worktree(job_id))
                s.commit(job_id, name, "Unauthorized edit\n")
                self.refused(job_id, "gate", message)
                s.git("reset", "--hard", before, cwd=s.worktree(job_id))
                s.git("push", "--force-with-lease", "origin", s.job_json(job_id)["branch"],
                      cwd=s.worktree(job_id))

    def test_documenter_ignores_upstream_code_and_knowledge(self):
        s = self.s
        job_id = self.start_document()
        s.document(job_id)
        self.upstream({"src.txt": "add and multiply\n", "Knowledge/other.md": "Other lesson\n"})
        self.rebase(job_id)
        # The remote may advance again before the stage finishes. Only changes
        # already inherited by this branch belong in the comparison baseline.
        self.upstream({"src.txt": "Even newer upstream code\n"})
        s.job("advance", job_id, "approve")
        self.assertEqual((s.job_json(job_id)["stage"], s.job_json(job_id)["doc"]),
                         ("approve", "Shipped"))

    def test_documenter_ignores_upstream_changes_to_a_prior_commits_patch_context(self):
        s = self.s
        self.upstream({"src.txt": "one\ntwo\nthree\nfour\nfive\n"})
        job_id = s.start_job()
        s.commit(job_id, "src.txt", "ONE\ntwo\nthree\nfour\nfive\n")
        s.to_review(job_id)
        s.review(job_id)
        s.job("advance", job_id, "document")
        s.document(job_id)
        self.upstream({"src.txt": "one\ntwo\nTHREE\nfour\nfive\n"})
        self.rebase(job_id)
        s.job("advance", job_id, "approve")
        self.assertEqual(s.job_json(job_id)["stage"], "approve")

    def test_builder_can_resolve_a_code_conflict_while_inheriting_upstream_docs(self):
        s = self.s
        job_id = s.start_job()
        s.to_review(job_id)
        s.review(job_id, verdict="CHANGES")
        s.job("advance", job_id, "build")
        s.commit(job_id, "subtract.txt", "subtract correctly\n")
        self.upstream({"subtract.txt": "Upstream subtraction\n",
                       "Documentation/Other.md": "Other feature\n"})
        wt = s.worktree(job_id)
        result = s.run("git", "rebase", "origin/main", cwd=wt, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CONFLICT", result.stdout)
        (wt / "subtract.txt").write_text("subtract\n")
        s.git("add", "subtract.txt", cwd=wt)
        s.run("git", "rebase", "--continue", cwd=wt, env={"GIT_EDITOR": "true"})
        s.git("push", "--force-with-lease", "origin", s.job_json(job_id)["branch"], cwd=wt)
        s.job("advance", job_id, "gate")
        self.assertEqual(s.job_json(job_id)["stage"], "gate")

    def test_documenter_cannot_move_code_into_documentation_after_rebase(self):
        s = self.s
        job_id = self.start_document()
        s.document(job_id)
        self.upstream({"unrelated.txt": "Upstream\n"})
        self.rebase(job_id)
        wt = s.worktree(job_id)
        s.git("mv", "subtract.txt", "Documentation/Source.md", cwd=wt)
        s.git("commit", "-m", "Move implementation", cwd=wt)
        self.refused(job_id, "approve", "outside Documentation/: subtract.txt")

    def test_documenter_still_rejects_code_conflict_resolutions(self):
        s = self.s
        job_id = self.start_document()
        self.upstream({"subtract.txt": "Upstream subtraction\n"})
        wt = s.worktree(job_id)
        result = s.run("git", "rebase", "origin/main", cwd=wt, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CONFLICT", result.stdout)
        (wt / "subtract.txt").write_text("Resolved subtraction\n")
        s.git("add", "subtract.txt", cwd=wt)
        s.run("git", "rebase", "--continue", cwd=wt, env={"GIT_EDITOR": "true"})
        s.document(job_id)
        self.refused(job_id, "approve", "outside Documentation/: subtract.txt")

    def test_advancing_upstream_without_rebasing_does_not_affect_documentation(self):
        s = self.s
        job_id = self.start_document()
        s.document(job_id)
        self.upstream({"src.txt": "Updated upstream code\n"})
        s.job("advance", job_id, "approve")
        self.assertEqual(s.job_json(job_id)["stage"], "approve")

    def test_documenter_still_rejects_an_edit_to_a_previously_changed_code_file(self):
        s = self.s
        job_id = self.start_document()
        s.document(job_id, extra="subtract.txt")
        self.upstream({"unrelated.txt": "Upstream\n"})
        self.rebase(job_id)
        self.refused(job_id, "approve", "outside Documentation/: subtract.txt")

    def test_upstream_documentation_does_not_count_as_the_documenters_commit(self):
        s = self.s
        job_id = self.start_document()
        self.upstream({"Documentation/Subtract.md": "# Subtract (Shipped)\n",
                       "Documentation/index.md": "# Documentation\n"})
        self.rebase(job_id)
        self.refused(job_id, "approve", "the documenter made no commit")

    def test_documenter_cannot_drop_a_prior_code_commit_during_rebase(self):
        s = self.s
        job_id = self.start_document()
        self.upstream({"unrelated.txt": "Upstream\n"})
        self.rebase(job_id)
        s.git("reset", "--hard", "origin/main", cwd=s.worktree(job_id))
        s.document(job_id)
        self.refused(job_id, "approve", "outside Documentation/: subtract.txt")


if __name__ == "__main__":
    unittest.main()
