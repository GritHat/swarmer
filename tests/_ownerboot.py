"""Test-only boot of a child process (5.6, S6.4, K-007): the owner-store base of a fixture reaches every child.

    python3 -I -B tests/_ownerboot.py <fixture base> [-I] [-B] (<script> | -c <code>) [args...]

Before it runs the script (runpy, as `__main__`), it points the three owner-store readers of the swarm the script
belongs to at <fixture base>, the attributes the suites already set in-process:
  - engine/owner.py, loaded under swarmer.py's OWNER_MODULE name (engine_owner() then reuses it): OWNER_BASE;
  - extensions/crossroads/engine/owner.py, through the extension loader's own cache (extensions.entry): OWNER_BASE
    and OWNER_DIR = <fixture base>/<this user>/owner;
  - engine/ecc_core/checks.py is not loaded here: its hook U2_OWNER_DIR is set by the suites in-process.
So a child of a suite never opens, lists or stats the host's /var/lib/swarmer. No production file reads a path from
the environment (owner.py, line 14; REVISION: an environment hook would let an agent aim the reader at a store it owns,
a T9 hole): this file lives under tests/, is passed on the command line by the suites, and nothing in engine/ names it.
_pyshim.env(base, owner_base=F) puts a `python3` first in the PATH that runs this boot, for `bash swarmer.sh`."""
import os
import pwd
import runpy
import sys

OWNER_MODULE = "swarmer_engine_owner"   # engine/swarmer.py's OWNER_MODULE (S6.2, F1)
FLAGS = ("-I", "-B", "-E", "-s", "-S", "-u")


def swarm_of(target, argv):
    """The swarm the child runs: --swarm X when given, else the folder above the script's engine/ folder."""
    for i, a in enumerate(argv[:-1]):
        if a == "--swarm":
            return os.path.abspath(argv[i + 1])
    d = os.path.dirname(os.path.abspath(target)) if target else ""
    if os.path.basename(d) == "engine":
        return os.path.dirname(d)
    return None


def point(swarm, base):
    """Load the swarm's compat (as its engine would: the engine reuses a loaded compat) and wrap its SourceLoader, which
    loads every engine and extension module (K-100), so each module it loads is pointed at `base` right after it runs."""
    eng = os.path.join(swarm, "engine")
    if not os.path.isfile(os.path.join(eng, "compat.py")):
        return
    if not hasattr(sys.modules.get("compat"), "engine_path"):
        import types
        c = types.ModuleType("compat")
        c.__file__ = os.path.join(eng, "compat.py")
        with open(c.__file__, "rb") as f:
            exec(compile(f.read(), c.__file__, "exec", dont_inherit=True), c.__dict__)
        sys.modules["compat"] = c
    L = getattr(sys.modules["compat"], "SourceLoader", None)
    if L is None or getattr(L.exec_module, "_ownerboot", False):
        return
    user = pwd.getpwuid(os.getuid()).pw_name
    store = os.path.join(base, user, "owner")

    def store_of(x):   # a crossroads owner module (the store reader)
        if x is not None:
            x.OWNER_BASE, x.OWNER_DIR = base, store
        return x

    def fix(m):
        if getattr(m, "__name__", "") == OWNER_MODULE or (hasattr(m, "AGENT_VAR") and hasattr(m, "OWNER_BASE")):
            m.OWNER_BASE = base                                   # engine/owner.py
        if hasattr(m, "U2_OWNER_DIR"):
            m.U2_OWNER_BASE, m.U2_OWNER_DIR = base, store         # engine/ecc_core/checks.py
        for name, after in (("owner_module", store_of), ("_checks_module", fix)):
            f = getattr(m, name, None)                            # crossroads.owner_module, convene._checks_module
            if callable(f) and not getattr(f, "_ownerboot", False):
                def wrapped(_f=f, _after=after):
                    return _after(_f())
                wrapped._ownerboot = True
                setattr(m, name, wrapped)
        return m

    real = L.exec_module

    def exec_module(self, module):
        real(self, module)
        fix(module)
    exec_module._ownerboot = True
    L.exec_module = exec_module


def main():
    base, rest = os.path.abspath(sys.argv[1]), sys.argv[2:]
    while rest and rest[0] in FLAGS:
        rest = rest[1:]
    if rest and rest[0] == "-c":
        code, sys.argv = rest[1], ["-c"] + rest[2:]
        swarm = swarm_of(None, sys.argv)
        if swarm:
            point(swarm, base)
        g = {"__name__": "__main__", "__builtins__": __builtins__}
        exec(compile(code, "<string>", "exec", dont_inherit=True), g)
        return
    if not rest or rest[0].startswith("-"):   # -V, -m, - (stdin): no script of a swarm, the interpreter as it is
        os.execv(sys.executable, [sys.executable, "-I", "-B"] + rest)
    target = os.path.abspath(rest[0])
    sys.argv = [target] + rest[1:]
    swarm = swarm_of(target, sys.argv)
    if swarm:
        point(swarm, base)
    runpy.run_path(target, run_name="__main__")


if __name__ == "__main__":
    main()
