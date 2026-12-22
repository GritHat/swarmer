"""The interpreter under test for `bash swarmer.sh` (swarmer 5.5, I3): imported by every suite that runs swarmer.sh.

swarmer.sh runs `python3` from the PATH. A suite run as `python3.8 tests/test_x.py` would otherwise test the engine,
through swarmer.sh, on whatever `python3` the PATH has. env(base) returns a copy of `base` (os.environ when None) whose
PATH starts with a private folder holding one entry, `python3`, a symbolic link to sys.executable; the folder is made
once per process, in the temporary folder, and removed at exit. Without sys.executable the PATH is left as it is.
5.6 (C-7): env(base) also sets XDG_CACHE_HOME to a folder of its own beside that one (made once, removed at exit), so a
suite run directly, not through `tests`, leaves nothing under ~/.cache/swarmer (the code cache of gate --checks).
5.6 (S6.4, K-007): env(base, owner_base=F) puts instead a `python3` script first in the PATH that runs
sys.executable -I -B tests/_ownerboot.py F, so a child (bash swarmer.sh …) reads the owner store of the fixture base F,
never the host's /var/lib/swarmer; boot(F) is the argv prefix for a child run as [sys.executable, …] directly."""
import atexit
import os
import shutil
import sys
import tempfile

_DIR = []
_CACHE = []
_BOOT = {}
BOOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_ownerboot.py")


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


def cache_dir():
    """The XDG_CACHE_HOME of the suites' children: a temporary folder, made once per process, removed at exit."""
    if not _CACHE:
        d = tempfile.mkdtemp(prefix="pyshim-cache-")
        atexit.register(shutil.rmtree, d, True)
        _CACHE.append(d)
    return _CACHE[0]


def boot(owner_base):
    """The argv prefix of a child whose owner-store readers read the fixture base `owner_base` (K-007)."""
    return [sys.executable, "-I", "-B", BOOT, str(owner_base)]


def boot_dir(owner_base):
    """A folder with `python3`: a script that execs boot(owner_base) with its arguments; made once per base."""
    key = str(owner_base)
    if key not in _BOOT:
        exe = sys.executable and os.path.abspath(sys.executable)
        if not exe:
            _BOOT[key] = None
        else:
            import shlex
            d = tempfile.mkdtemp(prefix="pyshim-boot-")
            atexit.register(shutil.rmtree, d, True)
            p = os.path.join(d, "python3")
            with open(p, "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\nexec %s \"$@\"\n" % " ".join(shlex.quote(x) for x in boot(key)))
            os.chmod(p, 0o755)
            _BOOT[key] = d
    return _BOOT[key]


def env(base=None, owner_base=None):
    """A copy of `base` with the interpreter under test first in the PATH, as `python3`, and XDG_CACHE_HOME in a
    temporary folder; with owner_base, that `python3` runs through the test-only boot (K-007)."""
    e = dict(os.environ if base is None else base)
    d = boot_dir(owner_base) if owner_base is not None else shim_dir()
    if d:
        rest = e.get("PATH", "")
        e["PATH"] = d + (os.pathsep + rest if rest else "")
    e["XDG_CACHE_HOME"] = cache_dir()
    return e
