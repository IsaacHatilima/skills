"""The project the factory runs in: its main checkout, its config and its job folders.

The scripts live in the installed factory, `.ai/skills/factory/bin/` in a project
or in the user's home. The project they act on is
the git repository of the current directory. From inside a job's worktree that
is still the main checkout, found through git's common directory.
"""

import functools
import json
import os
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2]
TEMPLATES = SKILL_DIR / "templates"
SELECTION = SKILL_DIR / "references" / "skills.md"


class Refused(Exception):
    """The factory won't do this. The message says why."""


def die(prog, msg):
    print(f"{prog}: {msg}", file=sys.stderr)
    sys.exit(1)


def require(cond, msg):
    if not cond:
        raise Refused(msg)


@functools.cache
def repo():
    """The main checkout: the checkout you run in, or, inside a job's worktree, the one that made it.

    The checkout may itself be a linked worktree or a submodule, so this never assumes
    the main checkout sits beside the git directory. FACTORY_REPO overrides it, for tests.
    """
    override = os.environ.get("FACTORY_REPO")
    if override:
        return Path(override).resolve()
    res = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if res.returncode != 0:
        raise Refused("run this inside the project's git repository")
    top = Path(res.stdout.strip()).resolve()
    return job_owner(top) or top


def job_owner(checkout):
    """The checkout whose factory job uses this one as its worktree, if any.

    Being under another checkout's .worktrees/ isn't enough: a person's own linked
    worktree can sit there too. Only a job whose job.json names this path counts.
    """
    parent = checkout.parent.parent
    record = parent / "factory" / "jobs" / checkout.name / "job.json"
    if checkout.parent.name != ".worktrees" or not record.is_file():
        return None
    try:
        worktree = json.loads(record.read_text()).get("worktree")
    except ValueError:
        return None
    return parent if worktree and Path(worktree).resolve() == checkout else None


def run(cmd, cwd=None, check=True, env=None):
    res = subprocess.run(cmd, cwd=cwd or repo(), capture_output=True, text=True, env=env)
    if check and res.returncode != 0:
        raise Refused(f"`{' '.join(cmd)}` failed: {(res.stderr or res.stdout).strip()}")
    return res


def factory_dir():
    return repo() / "factory"


def jobs_dir():
    return factory_dir() / "jobs"


def checks_script():
    return factory_dir() / "checks.sh"


@functools.cache
def config():
    path = factory_dir() / "config.json"
    require(path.exists(), f"{path} doesn't exist: run `/factory setup` (`$factory setup` in Codex) first")
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as e:
        raise Refused(f"{path} isn't valid JSON: {e}") from e


def base_branch(job=None):
    """The branch a job builds on and merges into: its own, recorded at `job create`.

    config.json `base_branch` is the default for new jobs, and the fallback for jobs made
    before jobs recorded their base, so changing it never re-judges a job already running.
    """
    return (job or {}).get("base") or config()["base_branch"]


def expand(path):
    """A configured path: absolute, under ~, or relative to the main checkout."""
    p = Path(os.path.expanduser(str(path)))
    return p if p.is_absolute() else repo() / p


def skill_paths():
    """The skill catalog, the factory's selection rules, and the library roots, as absolute paths."""
    skills = config().get("skills", {})
    catalog = expand(skills.get("catalog", ".ai/skills/catalog.md"))
    require(catalog.is_file(), f"the skill catalog {catalog} doesn't exist: install the shared skills "
                               "or set skills.catalog in factory/config.json")
    require(SELECTION.is_file(), f"the factory's skill selection {SELECTION} is missing: reinstall the factory")
    roots = [catalog.parent] + [expand(r) for r in skills.get("roots", [])]
    unique = list(dict.fromkeys(str(r) for r in roots if r.is_dir()))
    return {"catalog": str(catalog), "selection": str(SELECTION), "roots": unique}


# ---- Delivery: GitHub pull requests, or a local merge ------------------------

DELIVERIES = ("auto", "github", "local")


def has_origin():
    return run(["git", "remote", "get-url", "origin"], check=False).returncode == 0


def gh_signed_in():
    try:
        return subprocess.run(["gh", "auth", "status"], capture_output=True, text=True).returncode == 0
    except FileNotFoundError:
        return False


def resolve_delivery():
    """`github` or `local` for a new job, from config.json `delivery` (auto, github or local).

    auto picks github when the project has an `origin` remote and `gh` is signed in,
    and local otherwise. A job chooses once, when intake accepts it and its worktree
    is made, and keeps that choice.
    """
    setting = config().get("delivery", "auto")
    require(setting in DELIVERIES, f"config.json delivery must be one of {', '.join(DELIVERIES)}, not {setting!r}")
    if setting == "local":
        return "local"
    github = has_origin() and gh_signed_in()
    require(github or setting == "auto",
            "config.json delivery is github, but the project has no `origin` remote or `gh` isn't signed in")
    return "github" if github else "local"


def delivery(job):
    """github, local, or None before the worktree exists. Jobs from before local delivery are github."""
    return job.get("delivery", "github")


def base_ref(job):
    """What the job branches from and is compared with: origin/<base> on GitHub, <base> locally."""
    return f"origin/{base_branch(job)}" if delivery(job) == "github" else base_branch(job)


def tools():
    """{name: command} for the tools the skill indexes name, from config.json `tools`.

    Configs from before `tools` keep their `scaffold.domain_driver` command.
    """
    cfg = config()
    found = dict(cfg.get("tools") or {})
    legacy = (cfg.get("scaffold") or {}).get("domain_driver")
    if legacy and legacy != "domain-driver":
        found.setdefault("domain-driver", legacy)
    return found


def browser_command():
    """The command that runs agent-browser, from config.json `browser.command`."""
    return config().get("browser", {}).get("command") or "agent-browser"


def checks_env(job):
    """What checks.sh gets on top of the environment: the base ref and, when jobs have one, the job database."""
    env = {"FACTORY_BASE": base_ref(job)}
    database = job_database(job)
    if database:
        env["FACTORY_JOB_DATABASE"] = database
    return env


def checks_command(job):
    """The exact command that runs checks.sh in the job's worktree as the gate does."""
    assignments = " ".join(f"{k}={v}" for k, v in checks_env(job).items())
    return f"cd {job['worktree']} && {assignments} bash {checks_script()}"


def job_database(job):
    """The job's own database name when config.json `job_database` is set, else None.

    `job_database.name` is a pattern with `{id}`, the job id with underscores, so it
    is a plain identifier: letters, digits and underscores.
    """
    spec = config().get("job_database")
    if not spec:
        return None
    return spec.get("name", "factory_job_{id}").replace("{id}", job["id"].replace("-", "_"))
