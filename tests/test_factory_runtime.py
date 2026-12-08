"""What a job's agents run with: the header's commands, the job database, the job's
ports and servers, and the Python the scripts run under."""

import os
import random
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

from sandbox import BIN, Sandbox

sys.path.insert(0, str(BIN))
from factorylib import interpreter  # noqa: E402


def free_block(step=10):
    """A ports.base whose job-001 block of `step` ports is free on this machine."""
    for _ in range(50):
        base = random.randrange(20000, 40000, step)
        ports = range(base + step, base + 2 * step)
        if all(_free(p) for p in ports):
            return base
    raise unittest.SkipTest("no free port block")


def _free(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def serve(port, cwd):
    proc = subprocess.Popen([sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"],
                            cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        if not _free(port):
            return proc
        time.sleep(0.05)
    proc.kill()
    raise AssertionError(f"server on {port} didn't start")


def gone(proc, seconds=5):
    try:
        proc.wait(timeout=seconds)
        return True
    except subprocess.TimeoutExpired:
        return False


class HeaderTest(unittest.TestCase):
    def setUp(self):
        self.s = Sandbox(remote=False)
        self.addCleanup(self.s.cleanup)

    def test_browser_command_defaults_and_comes_from_config(self):
        s = self.s
        s.setup_factory()
        job_id = s.start_job()
        self.assertIn("Browser command: agent-browser.", s.job("header", job_id).stdout)
        s.setup_factory(browser={"command": "npx agent-browser"})
        self.assertIn("Browser command: npx agent-browser.", s.job("header", job_id, "ux").stdout)

    def test_job_database_is_named_only_when_configured(self):
        s = self.s
        s.setup_factory()
        job_id = s.start_job()
        self.assertNotIn("Job database", s.job("header", job_id).stdout)
        s.setup_factory(job_database={"name": "factory_job_{id}", "drop": "true"})
        self.assertIn("Job database: factory_job_001_add_a_subtract_function.", s.job("header", job_id).stdout)


class JobDatabaseTest(unittest.TestCase):
    def setUp(self):
        self.s = Sandbox(remote=False)
        self.addCleanup(self.s.cleanup)
        self.log = self.s.tmp / "dropped.log"
        self.s.setup_factory(job_database={"name": "factory_job_{id}", "drop": f"echo {{name}} >> {self.log}"})

    def test_a_merged_job_drops_its_database(self):
        s = self.s
        job_id = s.start_job()
        s.to_review(job_id)
        s.review(job_id)
        s.job("advance", job_id, "document")
        s.document(job_id)
        s.job("advance", job_id, "approve")
        self.assertFalse(self.log.exists(), "a running job keeps its database")
        s.write(job_id, "decision.md", "APPROVE\n\n## Why\nGood.\n")
        s.job("merge", job_id)
        self.assertEqual(self.log.read_text(), "factory_job_001_add_a_subtract_function\n")
        self.assertEqual(s.job_json(job_id)["database"], "dropped")

    def test_a_rejected_job_drops_its_database_and_a_failed_drop_is_recorded(self):
        s = self.s
        s.setup_factory(job_database={"name": "factory_job_{id}", "drop": "echo no server >&2; exit 3"})
        job_id = s.create(start=False)
        s.job("reject", job_id, input="Not now.\n")
        self.assertEqual(s.job_json(job_id)["database"], "drop failed: no server")


class ChecksDatabaseTest(unittest.TestCase):
    """checks.sh tests on the job's database, never the .env one, however it is run."""

    CHECKS = 'echo "db=${FACTORY_JOB_DATABASE:-factory_checks}"\n'

    def setUp(self):
        self.s = Sandbox(remote=False)
        self.addCleanup(self.s.cleanup)

    def gate_output(self, job_id, env=None):
        s = self.s
        s.build(job_id)
        s.job("advance", job_id, "gate")
        s.gate(job_id, env=env)
        return (s.job_dir(job_id) / "round-1" / "checks.md").read_text()

    def test_the_gate_and_the_header_give_checks_the_job_database(self):
        s = self.s
        s.setup_factory(checks=self.CHECKS, job_database={"name": "factory_job_{id}", "drop": "true"})
        job_id = s.start_job()
        self.assertIn("db=factory_job_001_add_a_subtract_function", self.gate_output(job_id))
        header = s.job("header", job_id, "builder").stdout
        command = re.search(r"Checks command: (.+?)\. Port:", header).group(1)
        self.assertIn("FACTORY_JOB_DATABASE=factory_job_001_add_a_subtract_function", command)
        res = subprocess.run(["bash", "-c", command], capture_output=True, text=True)
        self.assertEqual(res.stdout.strip(), "db=factory_job_001_add_a_subtract_function", res.stderr)

    def test_without_a_job_database_checks_never_inherit_one(self):
        s = self.s
        s.setup_factory(checks=self.CHECKS)
        job_id = s.start_job()
        out = self.gate_output(job_id, env={"FACTORY_JOB_DATABASE": "laravel"})
        self.assertIn("db=factory_checks", out)
        self.assertNotIn("FACTORY_JOB_DATABASE", s.job("header", job_id).stdout)


FAKE_PSQL = """#!/usr/bin/env python3
import os, re, sys
args = sys.argv[1:]
if "-Atc" in args:
    query = args[args.index("-Atc") + 1]
    name = re.search(r"datname = '([^']+)'", query).group(1)
    pattern = re.search(r"datname ~ '([^']+)'", query).group(1)
    for db in os.environ["FAKE_DATABASES"].split():
        if db == name or re.search(pattern, db):
            print(db)
else:
    with open(os.environ["FAKE_PSQL_LOG"], "a") as log:
        log.write(args[-1] + "\\n")
"""


class DropRecipeTest(unittest.TestCase):
    """AGENT.md's Postgres drop recipe removes the job database and the copies its tests made."""

    def test_the_documented_drop_removes_numbered_test_copies(self):
        s = Sandbox(remote=False)
        self.addCleanup(s.cleanup)
        agent = (BIN.parent / "AGENT.md").read_text()
        recipe = re.search(r"For Postgres:\n\n\s*```bash\n\s*(.+?)\n\s*```", agent).group(1)
        psql = s.tmp / "bin" / "psql"
        psql.write_text(FAKE_PSQL)
        psql.chmod(0o755)
        log = s.tmp / "psql.log"
        s.setup_factory(job_database={"name": "factory_job_{id}",
                                      "drop": recipe.replace("<server URL>", "postgres://127.0.0.1")})
        job_id = s.create(start=False)
        name = "factory_job_001_add_a_subtract_function"
        databases = [name, f"{name}_1", f"{name}_10", f"{name}_extra", "factory_job_002_other_1", "laravel_1"]
        s.job("reject", job_id, input="Not now.\n",
              env={"FAKE_DATABASES": " ".join(databases), "FAKE_PSQL_LOG": str(log)})
        self.assertEqual(s.job_json(job_id)["database"], "dropped")
        self.assertEqual(log.read_text().splitlines(),
                         [f'DROP DATABASE IF EXISTS "{db}"' for db in (name, f"{name}_1", f"{name}_10")])


class StopServersTest(unittest.TestCase):
    def setUp(self):
        self.s = Sandbox(remote=False)
        self.addCleanup(self.s.cleanup)
        self.base = free_block()
        self.s.setup_factory(ports={"base": self.base, "step": 10})

    def test_leaving_an_agent_stage_stops_servers_left_in_the_worktree_only(self):
        s = self.s
        job_id = s.start_job()
        wt = s.worktree(job_id)
        left = serve(self.base + 11, wt)                 # the UX reviewer's port, in the worktree
        elsewhere = serve(self.base + 12, s.tmp)         # a job port, but not started in the worktree
        self.addCleanup(left.kill)
        self.addCleanup(elsewhere.kill)
        s.build(job_id)
        out = s.job("advance", job_id, "gate").stdout
        self.assertTrue(gone(left), "the leftover server in the worktree is stopped")
        self.assertIn(f"stopped servers left in the worktree: pid {left.pid} on port {self.base + 11}", out)
        self.assertIsNone(elsewhere.poll(), "a process outside the worktree is never touched")
        self.assertEqual(s.job_json(job_id)["stopped_servers"], [f"pid {left.pid} on port {self.base + 11}"])


class InterpreterTest(unittest.TestCase):
    def test_factory_python_overrides_the_search(self):
        with unittest.mock.patch.dict(os.environ, {"FACTORY_PYTHON": "/opt/py/bin/python3.12"}):
            self.assertEqual(interpreter.find(), "/opt/py/bin/python3.12")

    def test_the_newest_python3_n_on_path_wins(self):
        with tempfile.TemporaryDirectory() as tmp, unittest.mock.patch.dict(os.environ, {}, clear=False):
            d = Path(tmp)
            for name in ("python3.11", "python3.13"):
                (d / name).write_text("#!/bin/sh\n")
                (d / name).chmod(0o755)
            os.environ.pop("FACTORY_PYTHON", None)
            os.environ["PATH"] = str(d)
            with unittest.mock.patch.object(interpreter, "EXTRA_DIRS", ()):
                self.assertEqual(interpreter.find(), str(d / "python3.13"))

    def test_an_old_python3_reruns_the_script_with_a_newer_one(self):
        old = "/usr/bin/python3"
        version = subprocess.run([old, "-c", "import sys; print(sys.version_info[:2] < (3, 10))"],
                                 capture_output=True, text=True) if Path(old).exists() else None
        if not version or version.stdout.strip() != "True":
            self.skipTest("no Python older than 3.10 at /usr/bin/python3")
        newer = sys.executable if sys.version_info >= interpreter.MINIMUM else interpreter.find()
        if not newer or not interpreter.new_enough(newer):
            self.skipTest("no Python 3.10 or later to re-run with")
        env = {"PATH": "/usr/bin:/bin", "HOME": os.environ["HOME"], "FACTORY_PYTHON": newer}
        res = subprocess.run([old, str(BIN / "job"), "--help"], capture_output=True, text=True, env=env)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("The only writer of factory/jobs", res.stdout)
        env["FACTORY_PYTHON"] = old
        res = subprocess.run([old, str(BIN / "job"), "--help"], capture_output=True, text=True, env=env)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("the factory needs Python 3.10 or later", res.stderr)


if __name__ == "__main__":
    unittest.main()
