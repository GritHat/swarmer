#!/usr/bin/env python3
"""5.5 non-author suite (L6 of PLAN_55): one bite check per kept §1 row of lanes L1 (E-3, E-4, E-6, E-8), L2 (E-1, E-2,
E-5, E-7), L3a (X-1..X-4) and L3b (X-5..X-11), plus the ids check of INTERFACES §5 (no id literal compared outside
engine/resolver.py). Written from PLAN_55 §1 and the sealed INTERFACES.md, not from the lanes' code.
Every check id starts with B (a 5.5 row: on v5.4.0 the same check fails by assertion) or C (a control: same on both).
python3 -I -B tests/test_open55.py [--engine-tree DIR]   DIR: another source tree (v5.4.0 for the bite); default this one.
One line per check: `<id> PASS|FAIL|ERROR|SKIP <detail>` (INTERFACES §3); last line
`N/M checks passed; FAIL f, ERROR e, SKIP k`. Checks that need tests/fixtures/r55/ (not installed) SKIP without it.
Below Python 3.10 engine/ecc_core/checks.py refuses at import (PINS_ECC req. 1): the X-5..X-11 checks then test that
refusal (FLOOR text, rc 1, 0 files changed) and count it as PASS, never SKIP. Every project is built in a temporary
folder under GIT_CEILING_DIRECTORIES; a refusal must leave every entry as it was. Exit 1 if a check is FAIL or ERROR."""
import ast
import collections
import contextlib
import datetime
import hashlib
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
sys.dont_write_bytecode = True
TREE = Path(sys.argv[2]).resolve() if len(sys.argv) == 3 and sys.argv[1] == "--engine-tree" else SOURCE
FIX = HERE / "fixtures" / "r55"


def _py38():
    """E-2's interpreter outside PATH (PLAN_55 E-2): S5.4 (D4) the first executable python3.8 SWARMER_TEST_PYTHONS lists
    (os.pathsep between entries), else ~/.local/bin/python3.8; SKIP where absent. Built, not written, so the
    publication check finds no machine path."""
    for x in os.environ.get("SWARMER_TEST_PYTHONS", "").split(os.pathsep):
        if x and os.path.basename(x) == "python3.8" and os.access(x, os.X_OK):
            return x
    return os.path.join(os.path.expanduser("~"), ".local", "bin", "python3.8")


PY38 = _py38()
FLOOR = (3, 10)
DECLARED_M = 26   # S5.4 (per-suite M): the checks main() runs, the same on every interpreter and engine tree
results = []   # (id, state)


def check(cid, fn):
    try:
        state, detail = fn()
    except Exception as e:   # an exception is an ERROR, never a bite
        state, detail = "ERROR", f"{type(e).__name__}: {e}"
    results.append((cid, state))
    print(f"{cid} {state} {' '.join(str(detail).split())[:300]}", flush=True)


def verdict(ok, detail=""):
    return ("PASS" if ok else "FAIL"), detail


def snap(root):
    out = {}
    for dirpath, dirs, files in os.walk(str(root)):
        dirs.sort()
        for name in sorted(dirs + files):
            p = Path(dirpath) / name
            st = os.lstat(str(p))
            rel = p.relative_to(root).as_posix()
            if stat.S_ISLNK(st.st_mode):
                out[rel] = ("L", os.readlink(str(p)))
            elif stat.S_ISDIR(st.st_mode):
                out[rel] = ("D", stat.S_IMODE(st.st_mode))
            else:
                out[rel] = ("F", stat.S_IMODE(st.st_mode), hashlib.sha256(p.read_bytes()).hexdigest())
    return out


def changed(a, b):
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def env(base):
    e = {k: v for k, v in os.environ.items() if not k.startswith(("SWARMER_", "SCIAME_"))}
    e.update(PATH="/usr/bin:/bin", GIT_CEILING_DIRECTORIES=str(base), GIT_CONFIG_NOSYSTEM="1",
             GIT_CONFIG_GLOBAL=os.devnull, HOME=str(base), PYTHONDONTWRITEBYTECODE="1")
    return e


def run(base, *a, cwd=None, timeout=240):
    """(rc, output, seconds); a timeout is rc None, never an exception."""
    t0 = time.monotonic()
    try:
        r = subprocess.run([sys.executable, "-I", "-B", *map(str, a)], capture_output=True, text=True,
                           timeout=timeout, env=env(base), cwd=str(cwd or base), stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return None, f"timeout after {timeout} s", time.monotonic() - t0
    return r.returncode, (r.stdout + r.stderr).strip(), time.monotonic() - t0


def fresh(base, name):
    root = base / name
    root.mkdir(parents=True)
    rc, out, _ = run(base, TREE / "engine/swarmer.py", "install", "--from", TREE, "--root", root, "--folder",
                     "swarmer", "--language", "en", "--targets", "claude")
    if rc != 0:
        raise RuntimeError(f"install rc {rc}: {out[-300:]}")
    return root, root / "swarmer"


def convening(base, name):
    """A convening prepared by the CLI of a fresh installation of TREE, contract filled in: (folder, cli)."""
    root, sw = fresh(base, name)
    cli, dest = sw / "convene.py", root / ".swarmer"
    rc, out, _ = run(base, cli, "prepare", "--name", name, "--strategy", "classic", "--profile", "data",
                     "--question", "q", "--seed", "5", "--dest", dest, cwd=root)
    if rc != 0:
        raise RuntimeError(f"prepare rc {rc}: {out[-300:]}")
    c = next(p for p in sorted(dest.iterdir()) if p.is_dir() and not p.name.startswith("."))
    ct = c / "CONTRACT.md"
    ct.write_text(ct.read_text(encoding="utf-8").replace("<to fill in>", "filled"), encoding="utf-8")
    return c, cli


def gated(base, name):
    c, cli = convening(base, name)
    rc, out, _ = run(base, cli, "gate", c, "f0", "--notes", "ok")
    if rc != 0:
        raise RuntimeError(f"gate f0 rc {rc}: {out[-200:]}")
    return c, cli


_MODS = {}


def load(name, path, extra=()):
    """A module of TREE loaded once in-process (None if the file is absent)."""
    if name not in _MODS:
        if not Path(path).is_file():
            return None
        for p in extra:
            if str(p) not in sys.path:
                sys.path.insert(0, str(p))
        spec = importlib.util.spec_from_file_location(name, str(path))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _MODS[name] = m
    return _MODS[name]


def engine():
    return load("convene_open55", TREE / "engine/convene.py", (TREE / "engine",))


def now_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


# ------------------------------------------------------------------------------------------------------- L1 rows
def t_e3_gate_label(base):
    """E-3, INTERFACES §1: gate_label names an earlier round of a branch only with verify=True."""
    c, _ = convening(base, "e3")
    for d in ("f4/H-004", "f4_2/H-004"):
        (c / d).mkdir(parents=True)
    V = engine()
    gl = getattr(V, "gate_label", None)
    if gl is None:
        return verdict(False, "convene.gate_label absent (E-3)")
    conv = V.Convening.load(c)
    got = {}
    for ph, ver in (("f4_1/H-004", True), ("f4_2/H-004", False), ("f4/H-004", False), ("f4_1/H-004", False),
                    ("f4_3/H-004", True), ("f4_x/H-004", True), ("f1", False)):
        try:
            got[(ph, ver)] = tuple(gl(conv, ph, ver))
        except V.Error as e:
            got[(ph, ver)] = ("Error", str(e))
    ok = (got[("f4_1/H-004", True)] == ("f4/H-004", False) and got[("f4_2/H-004", False)] == ("f4_2/H-004", False)
          and got[("f4/H-004", False)] == ("f4_2/H-004", False) and got[("f1", False)] == ("f1", False)
          and got[("f4_1/H-004", False)][0] == "Error" and "earlier round" in got[("f4_1/H-004", False)][1]
          and got[("f4_3/H-004", True)][0] == "Error"
          and got[("f4_x/H-004", True)][0] == "Error" and "unknown phase" in got[("f4_x/H-004", True)][1])
    return verdict(ok, "; ".join(f"{k[0]}{' -v' if k[1] else ''} -> {v}" for k, v in got.items()))


def t_e3_cli(base):
    """E-3: `gate C f4_1/H-004 --verify` (round 1 while f4_2 exists) is not an unknown phase and writes nothing;
    without --verify the earlier round is refused, 0 files changed."""
    c, cli = gated(base, "e3cli")
    for d in ("f4/H-004", "f4_2/H-004"):
        (c / d).mkdir(parents=True)
    b = snap(c)
    rc1, o1, _ = run(base, cli, "gate", c, "f4_1/H-004", "--notes", "v", "--verify")
    rc2, o2, _ = run(base, cli, "gate", c, "f4_1/H-004", "--notes", "w")
    ch = changed(b, snap(c))
    ok = ("unknown phase" not in o1 and rc1 in (0, 1) and rc2 == 1 and "earlier round" in o2 and not ch)
    return verdict(ok, f"--verify rc {rc1} [{o1[-120:]}]; write rc {rc2} [{o2[-120:]}]; {len(ch)} changed")


def _two_arbiters(c, collide):
    h = c / "f4/H-001"
    for nm, val in (("09-arbitro", "refuted"), ("09-arbiter", "verified")):
        (h / nm).mkdir(parents=True)
        (h / nm / "VERDICT.md").write_text(f"# Verdict (E-4)\n\nCorrectness: {val}\n", encoding="utf-8")
    if collide:   # REVISION A4 case 2: the workspace of the folder that stays already holds the other one. 6.0 (N-3): in a
        # convening with the marker 09-arbiter stays, in one without it (born on 5.x, or an older tree) 09-arbitro
        marked = json.loads((c / "MANIFEST.json").read_text(encoding="utf-8")).get("ids") == 2
        w = h / ("09-arbiter/work/09-arbitro" if marked else "09-arbitro/work/09-arbiter")
        w.mkdir(parents=True)
        (w / "NOTE.md").write_text("earlier move\n", encoding="utf-8")
    return h


def t_e4_collision(base):
    """6.0: the same check on the convening as it is born (marked) and on the same one without the marker (as 5.x writes it):
    a collision is refused in both, by its own message, 0 files changed."""
    c, cli = convening(base, "e4c")
    got = []
    for unmark in (False, True):
        if unmark:
            shutil.rmtree(str(c / "f4"))
            m = json.loads((c / "MANIFEST.json").read_text(encoding="utf-8"))
            m.pop("ids", None)
            m["gate_rules"] = 3
            (c / "MANIFEST.json").write_text(json.dumps(m), encoding="utf-8")
        _two_arbiters(c, True)
        b = snap(c)
        rc, out, _ = run(base, cli, "merge-arbiter", c, "H-001")
        got.append((rc, "09-arbiter" in out and "09-arbitro" in out and ": collision: " in out, changed(b, snap(c))[:3], out[-120:]))
    return verdict(all(g[:3] == (1, True, []) for g in got), f"{got}")


def t_e4_first(base):
    c, cli = convening(base, "e4f")
    h = _two_arbiters(c, False)
    shas = sorted(hashlib.sha256(p.read_bytes()).hexdigest() for p in h.rglob("VERDICT.md"))
    rc, out, _ = run(base, cli, "merge-arbiter", c, "H-001")
    V = engine()
    top = sorted(x.name for x in h.iterdir() if x.is_dir() and x.name.startswith("09-"))
    try:
        av = V.arbiter_verdict(V.Convening.load(c), "H-001").relative_to(c).as_posix()
    except V.Error as e:
        av = f"Error {str(e)[:80]}"
    after = sorted(hashlib.sha256(p.read_bytes()).hexdigest() for p in h.rglob("VERDICT.md"))
    ok = rc == 0 and len(top) == 1 and not av.startswith("Error") and after == shas
    return verdict(ok, f"rc {rc}; top folders {top}; arbiter_verdict {av}; verdict bytes kept {after == shas} | "
                       f"{out[-120:]}")


def t_e4_reserved(base):
    """E-4: merge-arbiter is a reserved command name (an extension cannot take it). S5.4: «owner» is reserved exactly
    when convene's parser has an owner command (J3: L4's owner.py is out of 5.5, U-a14f492573b8), so RESERVED and
    `verify --publication` agree in both states. 5.6 (S6.2, L4 K3; PLAN_56 O-1): the owner command is swarmer.py's,
    so the rule reads swarmer.py's parser (core commands == RESERVED, as verify() requires)."""
    E = load("extensions_open55", TREE / "engine/extensions.py", (TREE / "engine",))
    res = set(getattr(E, "RESERVED", ()))
    W = load("swarmer_open55", TREE / "engine/swarmer.py", (TREE / "engine",))
    empty = {"commands": {}, "options": {}, "values": {c: {} for c in W.A.VALUE_CATEGORIES}}
    sub = next(a for a in W.build_parser(empty, TREE)._actions if a.__class__.__name__ == "_SubParsersAction")
    owner_cmd = "owner" in sub.choices
    return verdict("merge-arbiter" in res and ("owner" in res) == owner_cmd,
                   f"merge-arbiter {'merge-arbiter' in res}, owner reserved {'owner' in res}, owner command {owner_cmd}")


def _countersigned(base, name, line_of):
    c, cli = gated(base, name)
    ct = c / "CONTRACT.md"
    ln = next(i for i, x in enumerate(ct.read_text(encoding="utf-8").split("\n"), 1) if x.strip())
    mk = c / "marks.tsv"
    mk.write_text(f"{ct.name}\t{ln}\topen55 {name}\n", encoding="utf-8")
    if run(base, cli, "seal", c, mk)[0] != 0:
        raise RuntimeError("seal marks refused")
    time.sleep(1.1)
    cs = c / "cs.md"
    cs.write_text("# countersign\n" + line_of(hashlib.sha256(mk.read_bytes()).hexdigest()) + "\n", encoding="utf-8")
    if run(base, cli, "seal", c, cs)[0] != 0:
        raise RuntimeError("seal countersign refused")
    b = snap(c)
    rc, out, _ = run(base, cli, "criteria", c, "--marks", mk)
    return rc, out, changed(b, snap(c))


def t_e6_nbsp_line(base):
    """E-6: the whole Countersigns line is ASCII-only: «U+00A0 Countersigns: <sha>» is refused, 0 files changed."""
    rc, out, ch = _countersigned(base, "e6n", lambda h: " Countersigns: " + h)
    return verdict(rc == 1 and not ch, f"rc {rc}, {len(ch)} changed | {out.splitlines()[-1:] if out else ''}")


def t_e6_ascii(base):
    rc, out, ch = _countersigned(base, "e6a", lambda h: "Countersigns: " + h)
    return verdict(rc == 0 and not ch, f"rc {rc}, {len(ch)} changed")


def t_e8_as_of(base):
    """E-8: `criteria C --as-of T` keeps only the sources first sealed by T; `--check` of that snapshot names the
    source left out."""
    c, cli = gated(base, "e8")
    time.sleep(1.1)
    t = now_iso()
    time.sleep(1.1)
    am = c / "AMENDMENT_1.md"
    am.write_text("# Amendment 1\n\nZzlate binding line of open55.\n", encoding="utf-8")
    if run(base, cli, "seal", c, am)[0] != 0:
        raise RuntimeError("seal amendment refused")
    rc0, full, _ = run(base, cli, "criteria", c)
    b = snap(c)
    rc, out, _ = run(base, cli, "criteria", c, "--as-of", t)
    sp = base / "e8_snapshot.md"
    sp.write_text(out + "\n", encoding="utf-8")
    rc2, o2, _ = run(base, cli, "criteria", c, "--check", sp) if rc == 0 else (None, "", 0)
    ch = changed(b, snap(c))
    ok = (rc0 == 0 and "Zzlate" in full and rc == 0 and "Zzlate" not in out and t in out
          and rc2 == 0 and "AMENDMENT_1.md" in o2 and not ch)
    return verdict(ok, f"control rc {rc0} has amendment {'Zzlate' in full}; --as-of rc {rc} omits {'Zzlate' not in out}"
                       f" [{out[-100:] if rc else ''}]; check rc {rc2} names it {'AMENDMENT_1.md' in o2}; {len(ch)} changed")


# ------------------------------------------------------------------------------------------------------- L2 rows
SUITE_PASS = 'print("p1 PASS ok")\nprint("1/1 checks passed; FAIL 0, ERROR 0, SKIP 0")\n'
SUITE_SKIP = 'print("s1 SKIP fixture absent")\nprint("0/1 checks passed; FAIL 0, ERROR 0, SKIP 1")\n'


def _tests_swarm(base):
    sw = base / "e1sw"
    shutil.copytree(str(TREE), str(sw), ignore=shutil.ignore_patterns("__pycache__", ".git", "tests", "swarmer.sh",
                                                                      "sciame.sh"))
    (sw / "tests").mkdir()
    (sw / "tests/test_r55pass.py").write_text(SUITE_PASS, encoding="utf-8")
    (sw / "tests/test_r55skip.py").write_text(SUITE_SKIP, encoding="utf-8")
    return sw


def t_e1(base):
    """E-1 (INTERFACES §3, D4): a suite that prints only SKIP lines is SKIP, not PASS: `tests` exits 0 and shows
    «SKIP 1» per suite and in the total; `tests --strict` exits 1."""
    sw = _tests_swarm(base)
    rc, out, _ = run(base, sw / "engine/swarmer.py", "--swarm", sw, "tests")
    rcs, outs, _ = run(base, sw / "engine/swarmer.py", "--swarm", sw, "tests", "--strict")
    per = re.search(r"^tests: \S*test_r55skip\.py SKIP 1\b", out, re.M)
    ctl = re.search(r"^tests: \S*test_r55pass\.py PASS\b", out, re.M)
    tot = re.search(r"^tests: 2 suites; PASS 1, FAIL 0, ERROR 0, SKIP 1 \(2 checks, 1 skipped\)", out, re.M)
    ok = rc == 0 and per and ctl and tot and rcs == 1
    return verdict(ok, f"rc {rc}, suite line {bool(per)}, control {bool(ctl)}, total {bool(tot)}; --strict rc {rcs} "
                       f"| {out.splitlines()[-1:] if out else ''}")


def t_e2(base):
    """E-2: test_engine532's interpreter list takes python3.8 from SWARMER_TEST_PYTHONS with PATH=/usr/bin:/bin."""
    if not os.access(PY38, os.X_OK):
        return "SKIP", f"{PY38} absent on this host: not checked"
    other = next((p for p in ("/usr/bin/python3.14", "/usr/bin/python3.10", "/usr/bin/python3")
                  if os.access(p, os.X_OK) and os.path.realpath(p) != os.path.realpath(PY38)), None)
    if other is None:
        return "SKIP", "no interpreter other than python3.8 in /usr/bin: not checked"
    old, exe = dict(os.environ), sys.executable
    try:
        sys.executable = other   # so that 3.8 can only come from SWARMER_TEST_PYTHONS, also when this runs on 3.8
        os.environ["PATH"] = "/usr/bin:/bin"
        os.environ["SWARMER_TEST_PYTHONS"] = PY38
        m = load("t532_open55", TREE / "tests/test_engine532.py")
        if m is None:
            return verdict(False, "tests/test_engine532.py absent")
        with contextlib.redirect_stdout(open(os.devnull, "w")):
            labels = [v for v, _ in m.interpreters()]
    finally:
        sys.executable = exe
        os.environ.clear()
        os.environ.update(old)
    return verdict("3.8" in labels, f"interpreters: {labels}")


def t_e5(base):
    """E-5: the stale UNICODE54 `_COUNTERSIGNS` allowance is gone from test_engine531_diff."""
    m = load("t531d_open55", TREE / "tests/test_engine531_diff.py")
    if m is None:
        return verdict(False, "tests/test_engine531_diff.py absent")
    keys = [k for k in getattr(m, "UNICODE54", {}) if "_COUNTERSIGNS" in k[2]]
    return verdict(not keys, f"UNICODE54 _COUNTERSIGNS keys: {keys}")


def wrapper_suites():
    """The suites that run `bash … swarmer.sh` (S5.4, E-7: 8 measured on M1; a suite that only names swarmer.sh, as
    engine53, engine531 and robustness do, does not run it)."""
    return sorted(p for p in (TREE / "tests").glob("test_*.py")
                  if p.name != "test_open55.py" and "swarmer.sh" in p.read_text(encoding="utf-8")
                  and re.search(r"""["']bash["']""", p.read_text(encoding="utf-8")))


def t_e7(base):
    """E-7 (I3): tests/_pyshim.py env(base) puts the interpreter under test first in PATH as `python3`, and each
    suite that runs `bash swarmer.sh` uses it."""
    m = load("pyshim_open55", TREE / "tests/_pyshim.py")
    if m is None:
        return verdict(False, "tests/_pyshim.py absent (E-7)")
    sb = base / "e7"
    sb.mkdir()
    e = m.env(env(sb))   # S5.4: env(base) takes an environment mapping (INTERFACES §3, the 8 wrapper suites' use)
    first = e["PATH"].split(os.pathsep)[0]
    py = shutil.which("python3", path=e["PATH"])
    r = subprocess.run([py or "python3", "-I", "-B", "-c", "import sys; print('%d.%d' % sys.version_info[:2])"],
                       capture_output=True, text=True, env=e, timeout=60, stdin=subprocess.DEVNULL)
    want = "%d.%d" % sys.version_info[:2]
    users = wrapper_suites()
    missing = [p.name for p in users if "_pyshim" not in p.read_text(encoding="utf-8")]
    ok = py is not None and os.path.dirname(py) == first and r.stdout.strip() == want and len(users) >= 8 and not missing
    return verdict(ok, f"python3 -> {py} ({r.stdout.strip()}, want {want}); {len(users)} wrapper suites, without "
                       f"_pyshim: {missing}")


# ------------------------------------------------------------------------------------------------------ L3a rows
ECC = TREE / "engine/ecc_core"


def t_x1(base):
    """X-1: the assembler is ported into engine/ecc_core/assemble.py (3.8 grammar) and brief() reaches it."""
    a = ECC / "assemble.py"
    if not a.is_file():
        return verdict(False, "engine/ecc_core/assemble.py absent (X-1)")
    ast.parse(a.read_text(encoding="utf-8"), feature_version=(3, 8))
    cv = (TREE / "engine/convene.py").read_text(encoding="utf-8")
    t = TREE / "tests/test_assemble.py"
    return verdict("ecc_core" in cv and t.is_file(), f"convene.py names ecc_core {'ecc_core' in cv}; "
                                                       f"tests/test_assemble.py {t.is_file()}")


def t_x2(base):
    """X-2 (K-004): AT-042-6's six regressions are in tests/test_assemble.py (both ECC states)."""
    t = TREE / "tests/test_assemble.py"
    if not t.is_file():
        return verdict(False, "tests/test_assemble.py absent (X-2)")
    s = t.read_text(encoding="utf-8")
    names = ["R-close", "R-jury", "R-check", "R-ext", "R-block", "R-agensi"]
    miss = [n for n in names if n not in s]
    return verdict("AT-042-6" in s and not miss, f"AT-042-6 {'AT-042-6' in s}; missing {miss}")


def manifest_rows():
    mp = ECC / "MANIFEST.tsv"
    rows = [x.split("\t") for x in mp.read_text(encoding="utf-8").splitlines()[1:] if x.strip()]
    return {r[0]: r for r in rows}


def t_x3_manifest(base):
    """X-3 (K-081): engine/ecc_core/MANIFEST.tsv lists every file of its folder (path, bytes, sha256; «-» for the
    entries the manifest cannot pin), and each pinned row matches."""
    if not (ECC / "MANIFEST.tsv").is_file():
        return verdict(False, "engine/ecc_core/MANIFEST.tsv absent (X-3)")
    rows = manifest_rows()
    files = sorted(p.relative_to(ECC).as_posix() for p in ECC.rglob("*") if p.is_file()
                   and "__pycache__" not in p.parts and p.name != "MANIFEST.tsv")
    bad = [n for n, r in rows.items() if len(r) >= 3 and r[2] != "-" and (not (ECC / n).is_file() or
           hashlib.sha256((ECC / n).read_bytes()).hexdigest() != r[2])]
    unl = [f for f in files if f not in rows]
    return verdict(not bad and not unl and files, f"{len(files)} files, unlisted {unl}, mismatched {bad}")


def t_x3_planted(base):
    """X-3: a planted extra .py in engine/ecc_core/ is refused by the assembler; a __pycache__ left by a run without
    -B is not (the second run is not refused for it)."""
    if not (ECC / "assemble.py").is_file():
        return verdict(False, "engine/ecc_core/assemble.py absent (X-3)")
    cp = base / "x3"
    shutil.copytree(str(TREE / "engine"), str(cp / "engine"), ignore=shutil.ignore_patterns("__pycache__"))
    root = base / "x3root"
    root.mkdir()
    a = cp / "engine/ecc_core/assemble.py"
    e = env(base)
    e.pop("PYTHONDONTWRITEBYTECODE", None)
    r1 = subprocess.run([sys.executable, "-I", str(a), "digest", str(root)], capture_output=True, text=True,
                        env=e, timeout=120, stdin=subprocess.DEVNULL)   # no -B: __pycache__ may appear
    r2 = subprocess.run([sys.executable, "-I", "-B", str(a), "digest", str(root)], capture_output=True, text=True,
                        env=env(base), timeout=120, stdin=subprocess.DEVNULL)
    (cp / "engine/ecc_core/planted.py").write_text("X = 1\n", encoding="utf-8")
    r3 = subprocess.run([sys.executable, "-I", "-B", str(a), "digest", str(root)], capture_output=True, text=True,
                        env=env(base), timeout=120, stdin=subprocess.DEVNULL)
    o2, o3 = r2.stdout + r2.stderr, r3.stdout + r3.stderr
    ok = "unpinned" not in o2 and r2.returncode == r1.returncode and r3.returncode != 0 and \
        ("planted.py" in o3 or "unpinned" in o3)
    return verdict(ok, f"first rc {r1.returncode}, second rc {r2.returncode} [{o2[-80:]}], planted rc "
                       f"{r3.returncode} [{o3[-120:]}]")


def _bomb(base, name, line, limit):
    """K-050 (X-4): a hostile SEALS.jsonl line; every reader answers (rc 0 or 1, no traceback, no signal) within `limit`
    s (PLAN_55 says 1 s; 2 s leaves room for the interpreter's start). `criteria` parses every SEALS.jsonl line, so it
    is the reader that meets the bomb; gate f0 and status are controls. The 2-million-digit row is refused by the
    int-digit limit of Python >= 3.10.7 already on v5.4.0 (rc 1, one line): a control there, a bite only on 3.8."""
    c, cli = gated(base, name)
    with (c / "SEALS.jsonl").open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    got = []
    for argv in (("criteria", c), ("gate", c, "f0", "--notes", "v", "--verify"), ("status", c)):
        rc, out, secs = run(base, cli, *argv, timeout=60)
        got.append((argv[0], rc, round(secs, 2), "Traceback" in out, out.splitlines()[-1:] if out else ""))
    ok = all(rc in (0, 1) and secs < limit and not tb for _, rc, secs, tb, _ in got)
    return verdict(ok, f"limit {limit} s: {got}")


def t_x4_deep(base):
    return _bomb(base, "x4d", "[" * 200000 + "]" * 200000, 2)


def t_x4_digits(base):
    return _bomb(base, "x4n", '{"time": "2026-12-18T00:00:00+01:00", "file": "f", "sha256": ' + "9" * 2000000 + "}", 2)


# ------------------------------------------------------------------------------------------------------ L3b rows
def checks_module():
    """(module, None) on Python >= 3.10, (None, refusal text) below it; (None, None) if checks.py is absent."""
    p = ECC / "checks.py"
    if not p.is_file():
        return None, None
    try:
        return load("checks_open55", p, (ECC, TREE / "engine")), None
    except ImportError as e:
        return None, str(e)


def floor_ok(text):
    return sys.version_info < FLOOR and text and "3.10" in text


def t_x5_iface(base):
    """X-5, INTERFACES §2: checks.run(conv, label, lvl, rows), FloorError(ImportError), GRAMMAR; below 3.10 the
    import refuses with the FLOOR text (PASS)."""
    m, ref = checks_module()
    if m is None:
        if ref is None:
            return verdict(False, "engine/ecc_core/checks.py absent (X-5)")
        return verdict(floor_ok(ref), f"import refused below 3.10: {ref[:120]}")
    import inspect
    params = list(inspect.signature(m.run).parameters)
    fe = getattr(m, "FloorError", None)
    ok = params[:4] == ["conv", "label", "lvl", "rows"] and isinstance(fe, type) and issubclass(fe, ImportError) \
        and hasattr(getattr(m, "GRAMMAR", None), "fullmatch")
    return verdict(ok, f"run{tuple(params)}; FloorError {fe}; GRAMMAR {type(getattr(m, 'GRAMMAR', None)).__name__}")


def _gate_checks(base, name, rows_arg):
    c, cli = convening(base, name)
    b = snap(c)
    rc, out, _ = run(base, cli, "gate", c, "f0", "--notes", "ok", "--checks", rows_arg(c))
    return rc, out, changed(b, snap(c))


def _rows_file(c):
    """S5.4 (H-001 avversario): one well-formed row (id kind scope a1 a2 from since) without a certificate, so that
    only the certificate check can stop it (a malformed file is refused before)."""
    p = c.parent / "rows55.tsv"
    p.write_text("zz-row\tpattern-forbidden\tlane\tsecret-token\t**/*.md\tlesson:lessons/L.md@" + "0" * 64
                 + "\t2026-01-01T00:00:00Z\n", encoding="utf-8")
    return str(p)


def t_x11_p1(base):
    """X-11 proposal 1 (D3): a rows file without a valid certificate is not run: one line «checks: rows not certified».
    Below 3.10: the FLOOR refusal, rc 1, 0 files changed (PASS)."""
    rc, out, ch = _gate_checks(base, "x11a", _rows_file)
    if sys.version_info < FLOOR:
        return verdict(rc == 1 and "3.10" in out and not ch, f"floor: rc {rc}, {len(ch)} changed | {out[-120:]}")
    m, _ = checks_module()
    refused = []
    rows = m.parse(Path(_rows_file(base)).read_bytes(), refused)
    lines = [x for x in out.splitlines() if "checks:" in x or re.match(r"\s+warning: check ", x)]
    return verdict(rc == 0 and len(rows) == 1 and not refused and warning_lines(out) == ["checks: rows not certified"],
                   f"rc {rc}; well-formed {len(rows) == 1 and not refused} {refused}; checks lines {lines[:3]} | {out[-120:]}")


def t_x11_p5(base):
    """X-11 proposal 5: `--checks ""` prints «checks: rows not read». Below 3.10: the FLOOR refusal (PASS)."""
    rc, out, ch = _gate_checks(base, "x11b", lambda c: "")
    if sys.version_info < FLOOR:
        return verdict(rc == 1 and "3.10" in out and not ch, f"floor: rc {rc}, {len(ch)} changed | {out[-120:]}")
    w = warning_lines(out)   # S5.4 (H-001 avversario): the exact line, not a substring of «… (FileNotFoundError)»
    return verdict(rc == 0 and w == ["checks: rows not read"], f"rc {rc}; {w} | {out[-160:]}")


def t_x5_cli(base):
    """X-5: `gate --checks` is an option of the gate (5.4.0: rc 2, unknown option)."""
    rc, out, ch = _gate_checks(base, "x5", _rows_file)
    return verdict(rc != 2 and "unrecognized arguments" not in out, f"rc {rc} | {out[-120:]}")


def grammar_or_floor(fn):
    m, ref = checks_module()
    if m is None:
        if ref is None:
            return verdict(False, "engine/ecc_core/checks.py absent")
        return verdict(floor_ok(ref), f"import refused below 3.10: {ref[:100]}")
    return fn(m.GRAMMAR)


def warning_lines(out):
    """The check lines a gate printed after «warning: »."""
    return [m.group(1) for m in re.finditer(r"^\s*warning: (checks?: .*|check .*)$", out, re.M)]


def t_x6(base):
    """X-6 (K-117): a failed log step prints one line `checks: not logged (<Word>)`, in GRAMMAR, and leaves the log as
    it was. S5.4: driven through the CLI (H-001 avversario): `--checks ""` logs a not-run line; then (a) FIRES.jsonl is
    a folder, (b) SEALS.jsonl is read-only, so the appended line must be cut back. Below 3.10: the FLOOR refusal."""
    m, ref = checks_module()
    if m is None:
        if ref is None:
            return verdict(False, "engine/ecc_core/checks.py absent")
        return verdict(floor_ok(ref), f"import refused below 3.10: {ref[:100]}")
    c, cli = convening(base, "x6")
    rc0, o0, _ = run(base, cli, "gate", c, "f0", "--notes", "ok", "--checks", "")
    fp = c.parent / "checks" / "FIRES.jsonl"
    if rc0 != 0 or not fp.is_file():
        return verdict(False, f"setup: rc {rc0}, log {fp.is_file()} | {o0[-160:]}")
    keep = fp.read_bytes()
    fp.unlink()
    fp.mkdir()
    rca, oa, _ = run(base, cli, "gate", c, "f0", "--notes", "ok", "--checks", "")
    la = [x for x in warning_lines(oa) if x.startswith("checks: not logged")]
    a_ok = rca == 0 and len(la) == 1 and bool(m.GRAMMAR.fullmatch(la[0])) and fp.is_dir() and not any(fp.iterdir())
    fp.rmdir()
    fp.write_bytes(keep)
    seals = c / "SEALS.jsonl"
    mode = stat.S_IMODE(seals.stat().st_mode)
    os.chmod(str(seals), 0o444)
    try:
        rcb, ob, _ = run(base, cli, "gate", c, "f0", "--notes", "ok", "--checks", "")
    finally:
        os.chmod(str(seals), mode)
    lb = [x for x in warning_lines(ob) if x.startswith("checks: not logged")]
    b_ok = len(lb) == 1 and bool(m.GRAMMAR.fullmatch(lb[0])) and fp.read_bytes() == keep
    return verdict(a_ok and b_ok, f"(a) rc {rca} {la} | {oa[-100:] if not a_ok else ''}; (b) rc {rcb} {lb} log kept "
                                  f"{fp.read_bytes() == keep} | {ob[-100:] if not b_ok else ''}")


def t_x7(base):
    """X-7: the 20 fires of tests/fixtures/r55/grammar.tsv each satisfy GRAMMAR.fullmatch; its «no» lines do not."""
    fx = FIX / "grammar.tsv"
    if not fx.is_file():
        return "SKIP", "tests/fixtures/r55/grammar.tsv absent (an installation): not checked"

    def f(g):
        rows = [x.split("\t", 1) for x in fx.read_text(encoding="utf-8").split("\n") if x and not x.startswith("#")]
        rows = [(k, json.loads(v)) for k, v in rows]
        yes = [v for k, v in rows if k == "yes"]
        wrong = [v for k, v in rows if (k == "yes") != bool(g.fullmatch(v))]
        return verdict(len(yes) == 20 and not wrong, f"{len(yes)} fires, {len(rows) - len(yes)} refusals; wrong: "
                                                     f"{wrong[:3]}")
    return grammar_or_floor(f)


def t_x8_10(base):
    """X-8..X-10: K-111, K-112, K-114 are each a declared miss of checks.py: S5.4, read from the module, not from its
    text (a text window was a heuristic): MISS holds the three K#, and miss_line prints for each a «declared miss» line
    that GRAMMAR accepts; no «0 fail-open» claim. Below 3.10: the FLOOR refusal (PASS, as X-5..X-11)."""
    p = ECC / "checks.py"
    if not p.is_file():
        return verdict(False, "engine/ecc_core/checks.py absent")
    m, ref = checks_module()
    if m is None:
        return verdict(floor_ok(ref), f"import refused below 3.10: {(ref or '')[:100]}")
    keys = sorted(getattr(m, "MISS", {}))
    row = {"id": "zz-row", "kind": "import-stdlib", "sha256": "0" * 64}
    lines = {k: m.miss_line(row, "lane/x.py" + m.MISS[k]) for k in keys}
    bad = [k for k, ln in lines.items() if "declared miss: " + k not in ln or not m.GRAMMAR.fullmatch(ln)]
    ok = keys == ["K-111", "K-112", "K-114"] and not bad and "0 fail-open" not in p.read_text(encoding="utf-8")
    return verdict(ok, f"MISS {keys}; not a GRAMMAR declared-miss line: {bad}; e.g. {list(lines.values())[:1]}")


# ---------------------------------------------------------------------------------------------------- ids (§5)
def db_ids(tree):
    ids = set()
    pro = json.loads((tree / "db/professionals.json").read_text(encoding="utf-8"))
    cor = json.loads((tree / "db/cores.json").read_text(encoding="utf-8"))
    for e in pro["entries"] + cor["cores"]:
        for x in [e["id"]] + list(e.get("former") or []):
            ids.update({x, "swarmer-" + x, "sciame-" + x})
    return ids


def id_files(tree):
    out = [p for p in sorted((tree / "engine").rglob("*.py")) if p.name != "resolver.py" and "__pycache__" not in p.parts]
    out += sorted((tree / "extensions/crossroads/engine").glob("*.py"))
    return out


def id_hits(tree):
    """{file: Counter(literal)}: string literals that are db ids, on either side of a comparison (== != in not in)."""
    ids = db_ids(tree)
    out = {}
    for p in id_files(tree):
        cnt = collections.Counter()
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Compare):
                continue
            for side in [node.left] + list(node.comparators):
                elts = side.elts if isinstance(side, (ast.Tuple, ast.List, ast.Set)) else [side]
                for el in elts:
                    v = getattr(el, "value", getattr(el, "s", None))
                    if isinstance(v, str) and v in ids:
                        cnt[v] += 1
        out[p.relative_to(tree).as_posix()] = cnt
    return out


def t_ids(base):
    """INTERFACES §5: no db id literal is compared in new code: new files 0 hits, changed files no hit beyond v5.4.0's
    (tests/fixtures/r55/ids_540.tsv, file TAB literal TAB count)."""
    fx = FIX / "ids_540.tsv"
    if not fx.is_file():
        return "SKIP", "tests/fixtures/r55/ids_540.tsv absent (an installation): not checked"
    base540 = collections.defaultdict(collections.Counter)
    for x in fx.read_text(encoding="utf-8").splitlines():
        if x and not x.startswith("#"):
            f, lit, n = x.split("\t")
            base540[f][lit] = int(n)
    over = []
    for f, cnt in id_hits(TREE).items():
        for lit, n in cnt.items():
            if n > base540.get(f, {}).get(lit, 0):
                over.append(f"{f}:{lit} {n}>{base540.get(f, {}).get(lit, 0)}")
    return verdict(not over, f"{sum(sum(c.values()) for c in id_hits(TREE).values())} hits in {len(id_files(TREE))} "
                             f"files; above v5.4.0: {over[:6]}")


def ids_baseline():
    rows = ["# ids_540.tsv: id_hits() of v5.4.0 (a141ed9), file TAB literal TAB count; generated by "
            "test_open55.py --ids-baseline"]
    for f, cnt in sorted(id_hits(TREE).items()):
        for lit, n in sorted(cnt.items()):
            rows.append(f"{f}\t{lit}\t{n}")
    return "\n".join(rows) + "\n"


def main():
    if sys.argv[1:] == ["--ids-baseline"]:
        sys.stdout.write(ids_baseline())
        return
    print(f"python {sys.version.split()[0]} {sys.executable}; tree {'this one' if TREE == SOURCE else TREE}")
    print(f"declared M {DECLARED_M}", flush=True)   # S5.4: the suite's M, before any check runs
    with tempfile.TemporaryDirectory(prefix="open55-") as t:
        base = Path(t)
        sub = 0

        def b(name):
            nonlocal sub
            sub += 1
            d = base / f"{sub:02d}"
            d.mkdir()
            return d
        check("B.E-1.skip-state", lambda: t_e1(b("e1")))
        check("B.E-2.py38-list", lambda: t_e2(b("e2")))
        check("B.E-3.gate_label", lambda: t_e3_gate_label(b("e3")))
        check("B.E-3.cli", lambda: t_e3_cli(b("e3c")))
        check("B.E-4.collision", lambda: t_e4_collision(b("e4c")))
        check("B.E-4.first", lambda: t_e4_first(b("e4f")))
        check("B.E-4.reserved", lambda: t_e4_reserved(b("e4r")))
        check("B.E-5.unicode54", lambda: t_e5(b("e5")))
        check("B.E-6.nbsp-line", lambda: t_e6_nbsp_line(b("e6n")))
        check("C.E-6.ascii", lambda: t_e6_ascii(b("e6a")))
        check("B.E-7.pyshim", lambda: t_e7(b("e7")))
        check("B.E-8.as-of", lambda: t_e8_as_of(b("e8")))
        check("B.X-1.assembler", lambda: t_x1(b("x1")))
        check("B.X-2.at6", lambda: t_x2(b("x2")))
        check("B.X-3.manifest", lambda: t_x3_manifest(b("x3m")))
        check("B.X-3.planted", lambda: t_x3_planted(b("x3p")))
        check("B.X-4.deep", lambda: t_x4_deep(b("x4d")))
        check("C.X-4.digits", lambda: t_x4_digits(b("x4n")))
        check("B.X-5.cli", lambda: t_x5_cli(b("x5")))
        check("B.X-5.iface", lambda: t_x5_iface(b("x5i")))
        check("B.X-6.k117", lambda: t_x6(b("x6")))
        check("B.X-7.grammar", lambda: t_x7(b("x7")))
        check("B.X-8-10.declared-miss", lambda: t_x8_10(b("x8")))
        check("B.X-11.p1", lambda: t_x11_p1(b("x11a")))
        check("B.X-11.p5", lambda: t_x11_p5(b("x11b")))
        check("C.IDS.ast", lambda: t_ids(b("ids")))
    if len(results) != DECLARED_M:   # S5.4: the M printed is the M declared; a drop is an ERROR, never a smaller M
        check("C.M.declared", lambda: ("ERROR", f"{len(results)} checks ran, {DECLARED_M} declared"))
    n = {s: sum(1 for r in results if r[1] == s) for s in ("PASS", "FAIL", "ERROR", "SKIP")}
    print(f"\n{n['PASS']}/{max(len(results), DECLARED_M)} checks passed; FAIL {n['FAIL']}, ERROR {n['ERROR']}, SKIP {n['SKIP']}")
    sys.exit(1 if n["FAIL"] or n["ERROR"] else 0)


if __name__ == "__main__":
    main()
