"""The interpreter under test for `bash swarmer.sh` (swarmer 5.5, I3): imported by every suite that runs swarmer.sh.

swarmer.sh runs `python3` from the PATH. A suite run as `python3.8 tests/test_x.py` would otherwise test the engine,
through swarmer.sh, on whatever `python3` the PATH has. env(base) returns a copy of `base` (os.environ when None) whose
PATH starts with a private folder holding one entry, `python3`, a symbolic link to sys.executable; the folder is made
once per process, in the temporary folder, and removed at exit. Without sys.executable the PATH is left as it is."""
import atexit
import os
import shutil
import sys
import tempfile

_DIR = []


def shim_dir():
    """The folder with `python3` → sys.executable, or None when the interpreter does not say its path."""
    if not _DIR:
        exe = sys.executable and os.path.abspath(sys.executable)
        if not exe:
            _DIR.append(None)
        else:
            d = tempfile.mkdtemp(prefix="pyshim-")
            atexit.register(shutil.rmtree, d, True)
            os.symlink(exe, os.path.join(d, "python3"))
            _DIR.append(d)
    return _DIR[0]


def env(base=None):
    """A copy of `base` with the interpreter under test first in the PATH, as `python3`."""
    e = dict(os.environ if base is None else base)
    d = shim_dir()
    if d:
        rest = e.get("PATH", "")
        e["PATH"] = d + (os.pathsep + rest if rest else "")
    return e
