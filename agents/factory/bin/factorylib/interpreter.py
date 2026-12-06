"""Run the factory's scripts under Python 3.10 or later, whatever `python3` the shell finds.

The scripts start with `#!/usr/bin/env python3`, which on some systems is 3.9.
This module still imports there, finds a newer interpreter (FACTORY_PYTHON,
then python3.N on PATH, Homebrew's and /usr/local/bin) and re-runs the script
with it, so `/factory` works from a default shell.
"""

import os
import shutil
import subprocess
import sys

MINIMUM = (3, 10)
CANDIDATES = [f"python3.{minor}" for minor in range(30, MINIMUM[1] - 1, -1)]
EXTRA_DIRS = ("/opt/homebrew/bin", "/usr/local/bin")


def find():
    override = os.environ.get("FACTORY_PYTHON")
    if override:
        return override
    search = os.pathsep.join([os.environ.get("PATH", ""), *EXTRA_DIRS])
    for name in CANDIDATES:
        path = shutil.which(name, path=search)
        if path:
            return path
    return None


def new_enough(python):
    """Whether `python` runs and is 3.10 or later. Checked once, so a bad FACTORY_PYTHON can't loop."""
    check = f"import sys; sys.exit(sys.version_info[:2] < {MINIMUM})"
    try:
        return subprocess.run([python, "-c", check], capture_output=True).returncode == 0
    except OSError:
        return False


def ensure():
    if sys.version_info >= MINIMUM:
        return
    python = find()
    if not python or not new_enough(python):
        sys.exit(f"{os.path.basename(sys.argv[0])}: the factory needs Python 3.10 or later, and this is "
                 f"{sys.version.split()[0]}. Install one (for example `brew install python`) "
                 "or set FACTORY_PYTHON to its path.")
    # Scripts this one starts, such as `route` running `job`, go straight to the same interpreter.
    os.environ["FACTORY_PYTHON"] = python
    os.execv(python, [python, os.path.abspath(sys.argv[0]), *sys.argv[1:]])
