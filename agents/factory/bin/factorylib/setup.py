"""`job init`: the deterministic half of `/factory setup`.

It writes the project's factory files from the skill's templates, never
overwriting config.json or checks.sh and ignores the runtime paths in git.
Filling checks.sh and tailoring AGENTS.md is the
orchestrator's half.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

from .project import TEMPLATES, checks_script, config, expand, factory_dir, has_origin, repo, run

GITIGNORE_LINES = ("/factory/jobs/", "/.worktrees/")
# factory/ holds tool-written files (config.json, a dashboard.html that init rewrites), so the
# project's formatter leaves them alone. Only for formatters that read .prettierignore.
PRETTIER_IGNORE_LINES = ("/factory/",)
PRETTIER_IGNORE_TOOLS = ('"prettier"', '"oxfmt"', '"vite-plus"')
PROJECT_CATALOG = ".ai/skills/catalog.md"
# Where the installer puts the skills in a project that uses Laravel Boost, which owns .ai/skills.
BOOST_CATALOG = ".skills/catalog.md"
USER_CATALOG = "~/.ai/skills/catalog.md"


def setup_status():
    """Check readiness without creating files or running project code."""
    if not (factory_dir() / "config.json").is_file():
        return "needs-setup"
    config()  # Report malformed JSON instead of treating it as a new project.
    checks = checks_script()
    if not checks.is_file():
        return "needs-setup"
    script = checks.read_text().strip()
    if not script or "factory/checks.sh has no checks yet" in script:
        return "needs-setup"
    return "ready"


def default_branch():
    res = run(["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"], check=False)
    if res.returncode == 0 and res.stdout.strip():
        return res.stdout.strip().removeprefix("origin/")
    for name in ("main", "master"):
        if run(["git", "rev-parse", "--verify", "--quiet", name], check=False).returncode == 0:
            return name
    current = run(["git", "symbolic-ref", "--short", "HEAD"], check=False).stdout.strip()
    return current or "main"


def catalog_path():
    """The project's installed skill catalog, else the user's, else the project default."""
    for catalog in (BOOST_CATALOG, PROJECT_CATALOG):
        if (repo() / catalog).is_file():
            return catalog
    if Path(os.path.expanduser(USER_CATALOG)).is_file():
        return USER_CATALOG
    return PROJECT_CATALOG


def write_config(dest):
    config = json.loads((TEMPLATES / "config.json").read_text())
    config["base_branch"] = default_branch()
    config["skills"]["catalog"] = catalog_path()
    dest.write_text(json.dumps(config, indent=2) + "\n")
    return config


def write_files(report):
    out = factory_dir()
    out.mkdir(exist_ok=True)
    config = None
    for name in ("config.json", "checks.sh"):
        dest = out / name
        if dest.exists():
            report.append(f"kept      factory/{name} (already there)")
            continue
        if name == "config.json":
            config = write_config(dest)
        else:
            shutil.copyfile(TEMPLATES / name, dest)
            dest.chmod(0o755)
        report.append(f"wrote     factory/{name}")
    shutil.copyfile(TEMPLATES / "dashboard.html", out / "dashboard.html")
    report.append("wrote     factory/dashboard.html")
    return config or json.loads((out / "config.json").read_text())


def ignore_runtime_paths(report):
    path = repo() / ".gitignore"
    text = path.read_text() if path.exists() else ""
    missing = [line for line in GITIGNORE_LINES if line not in text.splitlines()]
    if missing:
        prefix = "" if not text or text.endswith("\n") else "\n"
        path.write_text(text + prefix + "\n".join(missing) + "\n")
    report.append(f"{'updated' if missing else 'kept':<9} .gitignore ({', '.join(GITIGNORE_LINES)})")


def delivery_line(config):
    """What config.json `delivery` will mean for the next job. Checking gh is left to the job."""
    setting = config.get("delivery", "auto")
    local = (f"jobs branch from {config['base_branch']}, and an approved job merges into it locally, "
             "with no push or PR")
    if setting == "local" or (setting == "auto" and not has_origin()):
        return f"delivery  local ({'set in config.json' if setting == 'local' else 'no origin remote'}): {local}"
    if setting == "github":
        return "delivery  github: jobs push their branch, open a PR and merge it with gh"
    return "delivery  auto: github while gh is signed in, otherwise local"


def uses_prettier_ignore():
    if (repo() / ".prettierignore").exists():
        return True
    package = repo() / "package.json"
    return package.is_file() and any(tool in package.read_text() for tool in PRETTIER_IGNORE_TOOLS)


def ignore_in_formatter(report):
    if not uses_prettier_ignore():
        return
    path = repo() / ".prettierignore"
    text = path.read_text() if path.exists() else ""
    missing = [line for line in PRETTIER_IGNORE_LINES if line not in text.splitlines()]
    if missing:
        prefix = "" if not text or text.endswith("\n") else "\n"
        path.write_text(text + prefix + "\n".join(missing) + "\n")
    report.append(f"{'updated' if missing else 'kept':<9} .prettierignore ({', '.join(PRETTIER_IGNORE_LINES)})")


# The installer's files in a project, beside the catalog's folder.
INSTALLED_FILES = (".claude/skills/factory/SKILL.md", ".agents/skills/factory/SKILL.md", ".claude/agents/builder.md")


def ignored_installs(catalog):
    """Installed skill and factory paths in the project that git ignores, so no job worktree has them."""
    root = repo()
    paths = [p for p in [catalog, *(root / rel for rel in INSTALLED_FILES)] if p.exists()]
    rels = [p.relative_to(root).as_posix() for p in paths if p.is_relative_to(root)]
    if not rels:
        return []
    res = subprocess.run(["git", "check-ignore", "--stdin"], cwd=root, input="\n".join(rels),
                         capture_output=True, text=True)
    return res.stdout.split()


def update_catalog(config, report):
    """Follow a reinstall: a default catalog path moves to the one the project now has.

    A path the user set by hand is never changed; init reports it if it's missing.
    """
    current = config["skills"].get("catalog")
    found = catalog_path()
    if current not in (BOOST_CATALOG, PROJECT_CATALOG, USER_CATALOG) or current == found \
            or not expand(found).is_file():
        return
    config["skills"]["catalog"] = found
    path = factory_dir() / "config.json"
    saved = json.loads(path.read_text())
    saved.setdefault("skills", {})["catalog"] = found
    path.write_text(json.dumps(saved, indent=2) + "\n")
    report.append(f"updated   factory/config.json skills.catalog: {found} (was {current})")


def init():
    """Set the project up. Returns (report lines, whether everything succeeded)."""
    report = []
    config = write_files(report)
    config.setdefault("skills", {})
    update_catalog(config, report)
    ignore_runtime_paths(report)
    ignore_in_formatter(report)
    report.append(delivery_line(config))
    catalog = Path(os.path.expanduser(config["skills"]["catalog"]))
    catalog = catalog if catalog.is_absolute() else repo() / catalog
    if not catalog.is_file():
        report.append(f"MISSING   skill catalog {catalog}: install the shared skills, or set skills.catalog")
        return report, False
    ignored = ignored_installs(catalog)
    for path in ignored:
        report.append(f"IGNORED   {path}: git ignores it, so job worktrees won't have it; "
                      "commit it, or stop ignoring it")
    return report, not ignored
