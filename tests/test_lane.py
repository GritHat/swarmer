#!/usr/bin/env python3
"""5.4 suite (PLAN_54 C-1): the fast lane (INTERFACES §5): lane_prefilter, `convene.py lane check|record` (never a
verdict, gate or seal; a refusal writes 0 files), the `lane` command of swarmer.py, RESERVED, and the generalist card
without the shared preamble. python3 -I -B tests/test_lane.py. Exit 1 if a check fails."""
import hashlib
import importlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
sys.path.append(str(HERE))
import _pyshim as PY  # noqa: E402   5.5 (I3): `bash swarmer.sh` runs the interpreter under test
sys.dont_write_bytecode = True
sys.path.insert(0, str(SOURCE / "engine"))
import compat as C  # noqa: E402
C.engine_path(SOURCE / "engine")
results = []
USER, PIN = "U-0123456789ab", "24a9b0976ee3f39f96b033bb36248cee8156166e"


def check(row, name, fn):
    try:
        ok, detail = fn()
    except Exception as e:
        ok, detail = False, f"{type(e).__name__}: {e}"
    results.append((row, name, bool(ok)))
    print(("ok   " if ok else "FAIL ") + f"{row} {name}" + ("" if ok or not detail else f"\n     {str(detail)[:600]}"))


def env(base):
    e = PY.env({k: v for k, v in os.environ.items() if not k.startswith(("SWARMER_", "SCIAME_"))})   # 5.5 (I3)
    e.update(GIT_CEILING_DIRECTORIES=str(base), PYTHONDONTWRITEBYTECODE="1")
    return e


def py(base, cwd, *a):
    p = subprocess.run([sys.executable, "-I", "-B", *map(str, a)], capture_output=True, text=True, cwd=cwd,
                       env=env(base), stdin=subprocess.DEVNULL, timeout=240)
    return p.returncode, p.stdout + p.stderr


def tree(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


def diff(path, old, new, extra=""):
    o = "".join(f"-{x}\n" for x in old)
    n = "".join(f"+{x}\n" for x in new)
    return (f"diff --git a/{path} b/{path}\n{extra}--- a/{path}\n+++ b/{path}\n"
            f"@@ -1,{len(old)} +1,{len(new)} @@\n{o}{n}")


CASES = [  # (name, diff, expected verdict)
    ("whitespace-only Markdown prose", diff("docs/en/GUIDE.md", ["Some prose here."], ["Some  prose here. "]), "auto"),
    ("3 prose lines changed", diff("docs/en/GUIDE.md", ["a", "b", "c"], ["x", "y", "z"]), "user"),
    ("41 changed lines", diff("docs/en/GUIDE.md", [f"l{i}" for i in range(21)], [f"m{i}" for i in range(20)]), "convene"),
    ("engine/ path", diff("engine/convene.py", ["x = 1"], ["x = 2"]), "convene"),
    ("db/ path", diff("db/professionals.json", ["{"], ["{ "]), "convene"),
    ("state folder .swarmer", diff(".swarmer/c/GATE_f0.json", ["{}"], ["{ }"]), "convene"),
    ("card folder .claude/agents", diff(".claude/agents/swarmer-arbitro.md", ["a"], ["b"]), "convene"),
    ("card folder .codex/agents", diff(".codex/agents/swarmer-arbitro.toml", ["a"], ["b"]), "convene"),
    ("PREAMBLE.md", diff("docs/en/PREAMBLE.md", ["a"], ["b"]), "convene"),
    ("PREAMBOLO.md", diff("sciame/PREAMBOLO.md", ["a"], ["b"]), "convene"),
    ("CLAUDE.md", diff("CLAUDE.md", ["a"], ["b"]), "convene"),
    (".claude/rules", diff(".claude/rules/x.md", ["a"], ["b"]), "convene"),
    ("rename into engine/", "diff --git a/docs/x.md b/engine/x.py\nsimilarity index 100%\nrename from docs/x.md\n"
                            "rename to engine/x.py\n", "convene"),
    ("dot-dot path into engine", diff("docs/../engine/x.py", ["a"], ["b"]), "convene"),
    ("whitespace in a Limits section is not auto", diff("docs/en/GUIDE.md", ["## Limits", "a b"], ["## Limits", "a  b"]),
     "user"),
]


DECLARED_M = 26   # S5.4: the M this suite declares before it runs; a different count is a FAIL on the last line
SKIPPED = []   # checks not runnable here (an installed copy has no repository files): counted, never a pass


def skip(name, why, n=1):
    """n checks that cannot run here: one SKIP line each, counted in the summary (a skip is never a pass)."""
    cid = "".join(ch if ch.isascii() and (ch.isalnum() or ch in "_.-") else "_" for ch in name)   # §3 id form
    for i in range(n):
        SKIPPED.append(name)
        print(f"{cid}{'' if n == 1 else f'.{i + 1}'} SKIP {name}: {why}", flush=True)


def declared_end(passed, failed, errors=0):
    """The last line «N/M checks passed; FAIL f, ERROR e, SKIP k» with M the declared one, and the exit code."""
    counted = passed + failed + errors + len(SKIPPED)
    if counted != DECLARED_M:
        print(f"M.declared FAIL declared {DECLARED_M}, counted {counted}", flush=True)
        failed += 1
    print(f"{passed}/{DECLARED_M} checks passed; FAIL {failed}, ERROR {errors}, SKIP {len(SKIPPED)}", flush=True)
    return 1 if failed or errors else 0


def main():
    V = importlib.import_module("convene")
    for name, d, want in CASES:
        def f(d=d, want=want):
            v, why = V.lane_prefilter(d)
            return v == want and isinstance(why, list), f"got {v} {why}"
        check("C-1", f"lane_prefilter: {name} -> {want}", f)
    E = importlib.import_module("extensions")
    check("C-1", "extensions.RESERVED holds lane and criteria", lambda: ({"lane", "criteria"} <= set(E.RESERVED), ""))
    with tempfile.TemporaryDirectory() as b:
        base = Path(b)
        root = base / "root"
        root.mkdir()
        rc, out = py(base, root, SOURCE / "engine/swarmer.py", "install", "--from", SOURCE, "--root", root,
                     "--targets", "claude", "--language", "en")
        check("C-1", "install (setup)", lambda: (rc == 0, out[-400:]))
        sw = root / "swarmer"
        dd = base / "d"
        dd.mkdir()
        files = {}
        for i, (name, d, want) in enumerate(CASES):
            files[i] = dd / f"case{i}.diff"
            files[i].write_text(d, encoding="utf-8")
        gate_d = dd / "gate.diff"
        gate_d.write_text(diff("notes/GATE_f2.json", ["a"], ["b"]), encoding="utf-8")
        seals_d = dd / "seals.diff"
        seals_d.write_text(diff("notes/SEALS.jsonl", ["a"], ["b"]), encoding="utf-8")

        def lane_check():
            t0 = tree(root)
            r, o = py(base, root, sw / "convene.py", "lane", "check", files[1])
            return r == 0 and "lane: user" in o and tree(root) == t0, f"rc {r} {o[-300:]}"
        check("C-1", "convene.py lane check: rc 0, prints lane: user, writes nothing", lane_check)
        for label, f in (("a convene verdict", files[3]), ("a GATE_*.json", gate_d), ("SEALS.jsonl", seals_d)):
            def refused(f=f):
                t0 = tree(root)
                r, o = py(base, root, sw / "convene.py", "lane", "record", f, "--user", USER, "--pin", PIN)
                return r == 1 and tree(root) == t0, f"rc {r} {o[-300:]}"
            check("C-1", f"lane record refuses {label}: rc 1, 0 files", refused)
        for label, args in (("a bad --user", ["--user", "U-xyz", "--pin", PIN]),
                            ("a short --pin", ["--user", USER, "--pin", "24a9b09"])):
            def bad(args=args):
                t0 = tree(root)
                r, o = py(base, root, sw / "convene.py", "lane", "record", files[1], *args)
                return r in (1, 2) and tree(root) == t0, f"rc {r} {o[-300:]}"
            check("C-1", f"lane record refuses {label}: 0 files", bad)

        def record():
            # L2b's interface (INTERFACE_DELTA 2): a «user» diff needs the U record at
            # <state>/crossroads/records/<U>.md (KIND user, BY user, the diff's sha256), and --pin must be a commit
            # of the project (git cat-file -e). Both are set up here, before the snapshot.
            g = dict(env(base), GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                     GIT_COMMITTER_EMAIL="t@t", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
            for a in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "pin"]):
                subprocess.run(["git", "-C", str(root), *a], check=True, capture_output=True, env=g)
            pin = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], check=True, capture_output=True,
                                 text=True, env=g).stdout.strip()
            rec = root / ".swarmer" / "crossroads" / "records" / f"{USER}.md"
            rec.parent.mkdir(parents=True, exist_ok=True)
            rec.write_text(f"# {USER}\n\nKIND user\nBY user\n\nThe user's yes to the diff "
                           f"{hashlib.sha256(files[1].read_bytes()).hexdigest()}\n", encoding="utf-8")
            t0 = tree(root)
            r, o = py(base, root, sw / "convene.py", "lane", "record", files[1], "--user", USER, "--pin", pin)
            t1 = tree(root)
            new = sorted(set(t1) - set(t0))
            changed = sorted(k for k in t0 if t1.get(k) != t0[k])
            if r != 0 or len(new + changed) != 1 or not (new + changed)[0].endswith("LANE_LEDGER.jsonl"):
                return False, f"rc {r} new {new} changed {changed} {o[-300:]}"
            line = json.loads((root / (new + changed)[0]).read_text(encoding="utf-8").splitlines()[-1])
            want = {"time", "diff_sha256", "lines", "verdict", "user", "pin", "debt"}
            return (want <= set(line) and line["debt"] == "open" and line["user"] == USER and line["pin"] == pin
                    and line["diff_sha256"] == hashlib.sha256(files[1].read_bytes()).hexdigest()
                    and not any("GATE_" in k or "SEALS" in k or "VERDICT" in k for k in new)), line
        check("C-1", "lane record (user verdict): exactly one ledger line, debt open, no gate/seal/verdict", record)

        def dispatch():
            q = subprocess.run(["bash", str(sw / "swarmer.sh"), "lane", "check", str(files[0])], capture_output=True,
                               text=True, cwd=root, env=env(base), stdin=subprocess.DEVNULL, timeout=240)
            r, o = q.returncode, q.stdout + q.stderr
            return r == 0 and "lane: auto" in o, f"rc {r} {o[-300:]}"
        check("C-1", "swarmer.sh lane forwards to convene lane", dispatch)

        def card():
            g = root / ".claude/agents/swarmer-generalist.md"
            other = root / ".claude/agents/swarmer-arbitro.md"
            if not g.is_file():
                return False, "no .claude/agents/swarmer-generalist.md"
            head = "## The rules in brief"
            return head not in g.read_text(encoding="utf-8") and head in other.read_text(encoding="utf-8"), ""
        check("C-1", "the generalist card is generated, without the shared «rules in brief»", card)
    failed = [r for r in results if not r[2]]
    print(f"\nfailing rows: {', '.join(sorted({r[0] for r in failed})) or 'none'}")
    sys.exit(declared_end(len(results) - len(failed), len(failed)))


if __name__ == "__main__":
    main()
