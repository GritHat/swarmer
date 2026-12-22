"""Test-only late boot of a child process (5.6, S6.4 K2, K-007 in test_engine532): the owner-store base of a fixture
reaches the child without loading anything before the child's own loader runs, so the K-100 checks keep their bite.

    python3 -I -B tests/_ownerlate.py <fixture base> <record file | -> [-I] [-B] (<script> | -c <code>) [args...]

tests/_ownerboot.py loads the swarm's compat before the script, and the script then reuses it: a planted compat .pyc,
or a script that loaded compat the wrong way, would go unseen. This boot loads nothing: it imports only sys and os,
which the interpreter has loaded before any script runs (no module of STDLIB_NAMES of test_engine532 is among them),
compiles the script from its source and runs it as `__main__` itself (no runpy), and sets a trace function that acts
only when owner_module (crossroads), engine_owner (engine/swarmer.py) or _checks_module (convene) *returns*: the
module was then built by the script's own loader (compat.SourceLoader, crossroads' exec of its owner.py), and only
then is it pointed at <fixture base>: OWNER_BASE, and OWNER_DIR / U2_OWNER_DIR = <fixture base>/<user>/owner.
With a record file (not `-`) it appends, before pointing a crossroads owner module, `default <path>`: the folder
owner_log would stat without the fixture base; and `log <path> found|absent` each time owner_log returns.
No production file reads a path from the environment or argv for the owner store (owner.py; REVISION, T9): this file
lives under tests/, is named on the command line by test_engine532 only, and nothing in engine/ names it."""
import os
import sys

FLAGS = ("-I", "-B", "-E", "-s", "-S", "-u")
RETURNS = ("owner_module", "engine_owner", "_checks_module", "owner_log")


def main():
    base, rec, rest = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3:]
    while rest and rest[0] in FLAGS:
        rest = rest[1:]
    if not rest or (rest[0].startswith("-") and rest[0] != "-c"):   # -V, -m, - : the interpreter as it is
        os.execv(sys.executable, [sys.executable, "-I", "-B"] + rest)
    done = set()

    def note(line):
        if rec != "-":
            with open(rec, "a", encoding="utf-8") as f:
                f.write(line + "\n")

    def point(m):
        if m is None or id(m) in done:
            return
        if hasattr(m, "OWNER_DIR") and hasattr(m, "owner_dir"):           # crossroads' owner.py, the store reader
            note("default " + str(m.OWNER_DIR if m.OWNER_DIR is not None else m.owner_dir()))
            m.OWNER_BASE, m.OWNER_DIR = base, m.owner_dir(None, base)
        elif hasattr(m, "AGENT_VAR") and hasattr(m, "OWNER_BASE"):        # engine/owner.py
            m.OWNER_BASE = base
        elif hasattr(m, "U2_OWNER_DIR"):                                  # engine/ecc_core/checks.py
            import pwd
            m.U2_OWNER_BASE = base
            m.U2_OWNER_DIR = os.path.join(base, pwd.getpwuid(os.getuid()).pw_name, "owner")
        done.add(id(m))

    def on_return(frame, event, arg):
        if event == "return":
            if frame.f_code.co_name == "owner_log":
                note("log %s %s" % (os.path.join(str(frame.f_locals.get("d")), "approved.jsonl"),
                                    "absent" if arg is None else "found"))
            else:
                point(arg)
        return on_return

    def on_call(frame, event, arg):
        return on_return if event == "call" and frame.f_code.co_name in RETURNS else None

    main_mod = type(sys)("__main__")
    main_mod.__builtins__ = __builtins__
    main_mod.__spec__ = None
    if rest[0] == "-c":
        src, name, sys.argv = rest[1], "<string>", ["-c"] + rest[2:]
    else:
        name = os.path.abspath(rest[0])
        with open(name, "rb") as f:
            src = f.read()
        main_mod.__file__, main_mod.__cached__, sys.argv = name, None, [name] + rest[1:]
    code = compile(src, name, "exec", dont_inherit=True)
    keep = sys.modules.get("__main__")
    sys.modules["__main__"] = main_mod
    sys.settrace(on_call)
    try:
        exec(code, main_mod.__dict__)
    finally:
        sys.settrace(None)
        del keep


if __name__ == "__main__":
    main()
