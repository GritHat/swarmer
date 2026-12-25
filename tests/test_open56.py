#!/usr/bin/env python3
"""5.6 non-author suite (L6 of PLAN_56, S6.1): one or more bite checks per kept PLAN_56 §1 row built by L7 (C-1..C-7,
O9-5), L8 (A-1, A-2), L4a/L4b (O-1, O-2, O-3 local, O-5..O-10, T9 of the baseline closure K2), plus the ids check of
INTERFACES §5 (no id literal compared outside engine/resolver.py beyond v5.5.0's own). Written from PLAN_56 §1, the
user's decisions (D1 U-bc53821bae90, D3 U-2a2bc58321d8, D4 U-3c3987f0857b) and the sealed INTERFACES.md, not from the
lanes' tests. Check ids: B.<row>.* a 5.6 row (on v5.5.0 it fails), C.* a control (same on both), S.<row>.* a two-uid
limb: SKIP with the AppArmor reason (no role has a second uid), never PASS.
python3 -I -B tests/test_open56.py [--engine-tree DIR]   DIR: the source tree under test (v5.5.0 for the bite); default
this file's tree. `--ids-baseline` prints the ids fixture of the tree. One line per check `<id> PASS|FAIL|ERROR|SKIP
<detail>`; last line `N/M checks passed; FAIL f, ERROR e, SKIP k` (INTERFACES §3), M declared before the first check.
Below Python 3.10 engine/ecc_core/checks.py refuses at import: the limbs that need it test that refusal (the 3.10
text) and count it, said in the detail. Single-uid only: the owner side runs in-process with the module's own
hooks (TRUSTED_SETUP_UIDS, base, OWNER_DIR) on fixture folders, never /var/lib/swarmer. No network, no privilege.
Exit 1 if a check is FAIL or ERROR."""
import ast
import collections
import contextlib
import datetime
import hashlib
import importlib.util
import io
import json
import os
import pty
import re
import select
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
sys.path.append(str(HERE))
import _pyshim as PY  # noqa: E402  (S6.4, K-007: the test-only boot of every child)
_OB_TMP = tempfile.mkdtemp(prefix="open56-owner-absent-")
import atexit as _atexit  # noqa: E402
_atexit.register(shutil.rmtree, _OB_TMP, True)
OB = os.path.join(_OB_TMP, "absent")   # the owner-store base of every child: an absent fixture folder
sys.dont_write_bytecode = True
ARGS = sys.argv[1:]
TREE = SOURCE
if len(ARGS) >= 2 and ARGS[0] == "--engine-tree":
    TREE = Path(ARGS[1]).resolve()
    ARGS = ARGS[2:]
FIX = HERE / "fixtures" / "r56"
FLOOR = (3, 10)
ENG = TREE / "engine"
XENG = TREE / "extensions" / "crossroads" / "engine"
APPARMOR = "/proc/sys/kernel/apparmor_restrict_unprivileged_userns"
DECLARED_M = 46
NOT_SHIPPED = "tests/real_uid/ is not shipped (an installation: NOT_DISTRIBUTED)"   # S6.4 finish N2 (U-b1b1bfa21db7)
results = []


def check(cid, fn):
    try:
        state, detail = fn()
    except Exception as e:   # an exception is an ERROR, never a bite
        state, detail = "ERROR", f"{type(e).__name__}: {e}"
    results.append((cid, state))
    print(f"{cid} {state} {' '.join(str(detail).split())[:400]}", flush=True)


def verdict(ok, detail=""):
    return ("PASS" if ok else "FAIL"), detail


def userns_restricted():
    try:
        with open(APPARMOR) as f:
            return f.read().strip() == "1"
    except OSError:
        return False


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


_SHIM = []


def shim():
    """A folder with `python3` -> sys.executable (bash swarmer.sh runs python3 from the PATH); S6.4 (K-007): that
    `python3` runs through the test-only boot, so the child's owner-store readers read the fixture base OB."""
    if not _SHIM:
        _SHIM.append(PY.boot_dir(OB))
    return _SHIM[0]


def env(base, **extra):
    e = {k: v for k, v in os.environ.items() if not k.startswith(("SWARMER_", "SCIAME_", "XDG_"))}
    e.update(PATH=shim() + ":/usr/bin:/bin", GIT_CEILING_DIRECTORIES=str(base), GIT_CONFIG_NOSYSTEM="1",
             GIT_CONFIG_GLOBAL=os.devnull, HOME=str(base), PYTHONDONTWRITEBYTECODE="1", LC_ALL="C.UTF-8",
             GIT_AUTHOR_NAME="x", GIT_AUTHOR_EMAIL="x@invalid", GIT_COMMITTER_NAME="x",
             GIT_COMMITTER_EMAIL="x@invalid")
    e.update(extra)
    return e


def run(base, *a, cwd=None, timeout=300, **extra):
    """(rc, output); a timeout is rc None, never an exception."""
    try:
        r = subprocess.run([*PY.boot(OB), *map(str, a)], capture_output=True, text=True,   # S6.4 (K-007)
                           timeout=timeout, env=env(base, **extra), cwd=str(cwd or base), stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return None, f"timeout after {timeout} s"
    return r.returncode, (r.stdout + r.stderr).strip()


def bash(base, *a, cwd=None, timeout=300):
    try:
        r = subprocess.run(["bash", *map(str, a)], capture_output=True, text=True, timeout=timeout, env=env(base),
                           cwd=str(cwd or base), stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return None, f"timeout after {timeout} s"
    return r.returncode, (r.stdout + r.stderr).strip()


def git(base, repo, *a, inp=None):
    r = subprocess.run(["git", "-C", str(repo), *map(str, a)], capture_output=True, env=env(base), input=inp,
                       stdin=None if inp is not None else subprocess.DEVNULL)
    if r.returncode:
        raise RuntimeError(f"git {a[:2]}: {r.stderr.decode()[:200]}")
    return r.stdout.decode().strip()


_INST = {}


def install(base, lang="en"):
    """An installation of TREE (root, swarm folder), made once per language."""
    if lang not in _INST:
        root = base / f"inst_{lang}"
        root.mkdir(parents=True)
        rc, out = run(base, ENG / "swarmer.py", "install", "--from", TREE, "--root", root, "--language", lang,
                      "--targets", "claude")
        if rc != 0:
            raise RuntimeError(f"install {lang} rc {rc}: {out[-300:]}")
        _INST[lang] = (root, root / ("sciame" if lang == "it" else "swarmer"))
    return _INST[lang]


_MODS = {}


def load(name, path):
    """A module of TREE loaded once in-process, with the engine folder on sys.path (None if the file is absent)."""
    if name not in _MODS:
        if not Path(path).is_file():
            return None
        if str(ENG) not in sys.path:
            sys.path.insert(0, str(ENG))
        spec = importlib.util.spec_from_file_location(name, str(path))
        m = importlib.util.module_from_spec(spec)
        sys.modules[name] = m
        spec.loader.exec_module(m)
        _MODS[name] = m
    return _MODS[name]


def owner_mod():
    """engine/owner.py (L4a), or None on a tree without it."""
    return load("owner_open56", ENG / "owner.py")


def xowner_mod():
    """extensions/crossroads/engine/owner.py (L4b), compiled from its bytes under its own name."""
    p = XENG / "owner.py"
    if "xowner_open56" not in _MODS:
        if not p.is_file():
            return None
        m = type(sys)("xowner_open56")
        m.__file__ = str(p)
        exec(compile(p.read_bytes(), str(p), "exec", dont_inherit=True), m.__dict__)
        import pwd   # S6.4 (K-007): default store at the absent fixture base; rows set their own OWNER_DIR
        m.OWNER_BASE, m.OWNER_DIR = OB, os.path.join(OB, pwd.getpwuid(os.getuid()).pw_name, "owner")
        _MODS["xowner_open56"] = m
    return _MODS["xowner_open56"]


def checks_mod():
    """(module, None) on >= 3.10; (None, refusal text) below; checks.py's own loader, from TREE."""
    p = ENG / "ecc_core" / "checks.py"
    try:
        for q in (ENG / "ecc_core",):
            if str(q) not in sys.path:
                sys.path.insert(0, str(q))
        return load("checks_open56", p), None
    except ImportError as e:
        return None, str(e)


def floor_ok(text):
    return sys.version_info < FLOOR and bool(text) and "3.10" in text


def now_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def tests_swarm(base, name, suites):
    """A copy of TREE whose tests/ holds only the given {file name: source}."""
    sw = base / name
    shutil.copytree(str(TREE), str(sw), ignore=shutil.ignore_patterns("__pycache__", ".git", "tests", "swarmer.sh",
                                                                      "sciame.sh"))
    (sw / "tests").mkdir()
    for n, src in suites.items():
        (sw / "tests" / n).write_text(src, encoding="utf-8")
    return sw


def tests_run(base, sw, *extra, **envx):
    return run(base, sw / "engine/swarmer.py", "--swarm", sw, "tests", *extra, **envx)


# --------------------------------------------------------------------------------------------- L7: C-1..C-7, O9-5
_TC = []


def harness():
    """The convening harness of TREE's own tests/test_convene.py (5.x, no lane edits it): Swarm, classic, gate_f2…"""
    if not _TC:
        if str(TREE / "tests") not in sys.path:
            sys.path.insert(0, str(TREE / "tests"))
        with contextlib.redirect_stdout(io.StringIO()):
            _TC.append(load("test_convene", TREE / "tests" / "test_convene.py"))
    return _TC[0]


def closure_ready(base, name):
    """A classic convening up to its closure files, every gate f0..f4 approved; (swarm, convening)."""
    TC = harness()
    s = TC.Swarm(base / name, "en")
    c = s.classic()
    s.gate_f2(c)
    rc, out = s.run("select", c, "H-001")
    assert rc == 0, out
    s.f3(c, "H-001")
    s.f4(c, "H-001", correctness="proven")
    rc, out = s.run("gate", c, "f4/H-001", "--notes", "x")
    assert rc == 0, out
    s.sentinel(c)
    s.closure(c, closed=True)
    return s, c


def g1_only_file(c):
    """A file bound by GATE_f1 and by neither GATE_f2 nor GATE_f5 (C1_PROBE's recipe)."""
    def fps(n):
        p = c / n
        return set(json.loads(p.read_text(encoding="utf-8")).get("fingerprints", {})) if p.is_file() else set()
    cand = sorted(fps("GATE_f1.json") - fps("GATE_f2.json") - fps("GATE_f5.json"))
    cand = [x for x in cand if x.endswith("DELIVERABLE.md")] or cand
    return Path(cand[0])


def t_c1_new(base):
    """C-1 (D3): a new G5 whose chain has an invalid G1 (a G1-only file changed after G2) is refused, rc 1, the error
    names f1, no GATE_f5 written."""
    s, c = closure_ready(base, "c1n")
    f = g1_only_file(c)
    f.write_text(f.read_text(encoding="utf-8") + "changed after G2\n", encoding="utf-8")
    b = snap(c)
    rc, out = s.run("gate", c, "f5", "--notes", "x")
    ok = rc == 1 and "f1" in out and not (c / "GATE_f5.json").exists() and not changed(b, snap(c))
    return verdict(ok, f"new G5 rc {rc}; names f1 {'f1' in out}; GATE_f5 {(c / 'GATE_f5.json').exists()}; "
                       f"{out.strip()[-200:]}")


def t_c1_verify(base):
    """C-1 (D3): `gate f5 --verify` of an existing closure whose G1 no longer holds prints a warning naming f1, rc
    unchanged (0), writes nothing; the same recheck before the change prints no such warning (control)."""
    s, c = closure_ready(base, "c1v")
    rc0, out0 = s.run("gate", c, "f5", "--notes", "x")
    assert rc0 == 0, out0
    rcc, outc = s.run("gate", c, "f5", "--notes", "x", "--verify")
    f = g1_only_file(c)
    f.write_text(f.read_text(encoding="utf-8") + "changed after G5\n", encoding="utf-8")
    b = snap(c)
    rc, out = s.run("gate", c, "f5", "--notes", "x", "--verify")
    rc1, _ = s.run("gate", c, "f1", "--notes", "x", "--verify")
    warn = [ln for ln in out.splitlines() if "f1" in ln and "no longer holds" in ln]
    ok = rcc == 0 and "no longer holds" not in outc and rc == 0 and bool(warn) and rc1 == 1 and not changed(b, snap(c))
    return verdict(ok, f"control rc {rcc}; after the G1 change: f5 --verify rc {rc}, warning {warn[:1]}; f1 --verify rc "
                       f"{rc1}; {len(changed(b, snap(c)))} changed | {out.strip()[-160:]}")


SUITE_M0 = 'print("0/0 checks passed; FAIL 0, ERROR 0, SKIP 0")\n'
SUITE_P = 'print("p1 PASS ok")\nprint("1/1 checks passed; FAIL 0, ERROR 0, SKIP 0")\n'
SUITE_S = 'print("s1 SKIP fixture absent")\nprint("0/1 checks passed; FAIL 0, ERROR 0, SKIP 1")\n'
SUITE_F1 = 'print("3/3 checks passed; FAIL 1, ERROR 0, SKIP 0")\n'


def t_c2(base):
    """C-2 (D4): a suite declaring M = 0 («0/0 checks passed…», exit 0) is FAIL under --strict, rc 1, the reason
    naming «M = 0»; without --strict the run is not refused for it."""
    sw = tests_swarm(base, "c2", {"test_m0.py": SUITE_M0})
    rc, out = tests_run(base, sw)
    rcs, outs = tests_run(base, sw, "--strict")
    ok = rcs == 1 and "M = 0" in outs and re.search(r"^tests: test_m0\.py FAIL", outs, re.M) is not None
    return verdict(ok, f"tests rc {rc}; --strict rc {rcs}, names M = 0 {'M = 0' in outs} | {outs.splitlines()[-2:]}")


def t_c3(base):
    """C-3 (D4): a contradicting last seal whose time has no offset (a8's naive 10:36:29, the gate later) makes
    `gate f0 --verify` fail closed, rc 1, the same under TZ=UTC and TZ=Europe/Rome."""
    TC = harness()
    s = TC.Swarm(base / "c3", "en")
    c = s.classic()
    g = json.loads((c / "GATE_f0.json").read_text(encoding="utf-8"))
    path = sorted(g["fingerprints"])[0]
    g["time"] = "2026-12-19T10:36:30+00:00"
    (c / "GATE_f0.json").write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    seals = c / "SEALS.jsonl"
    old = seals.read_text(encoding="utf-8") if seals.exists() else ""
    rcs = {}
    for label, t in (("naive", "2026-12-19T10:36:29"), ("offset", "2026-12-19T10:36:29+00:00")):
        seals.write_text(old + json.dumps({"time": t, "file": path, "sha256": "0" * 64, "bytes": 1}) + "\n",
                         encoding="utf-8")
        for tz in ("UTC", "Europe/Rome"):
            b = snap(c)
            rc, out = run(base, s.swarm / "convene.py", "gate", c, "f0", "--notes", "x", "--verify", TZ=tz)
            rcs[(label, tz)] = (rc, not changed(b, snap(c)), "contradicts" in out)
    ok = all(rcs[("naive", tz)][0] == 1 and rcs[("naive", tz)][1] for tz in ("UTC", "Europe/Rome")) and \
        all(rcs[("offset", tz)][0] == 0 and rcs[("offset", tz)][2] for tz in ("UTC", "Europe/Rome"))
    return verdict(ok, f"(rc, 0 changed, names it): {rcs}")


def t_c4(base):
    """C-4: «3/3 checks passed; FAIL 1…» with exit 0 under --strict: the reason says only the true clause (FAIL 1),
    never the fixed either/or text (no «passed + … skipped», no «, or»)."""
    sw = tests_swarm(base, "c4", {"test_f1.py": SUITE_F1})
    rcs, outs = tests_run(base, sw, "--strict")
    why = [ln for ln in outs.splitlines() if "--strict:" in ln]
    w = why[0].split("--strict:", 1)[1] if why else ""
    ok = rcs == 1 and "FAIL 1" in w and "passed +" not in w and ", or" not in w
    return verdict(ok, f"--strict rc {rcs}; reason {w.strip()[:160]!r}")


def t_c5(base):
    """C-5 (INTERFACES §3): the total line is `tests: S suites; PASS p, FAIL f, ERROR e, SKIP s (n checks, k skipped)`
    with n = Σ M of the suites that printed a summary: two suites of M 1 (one PASS, one SKIP) give (2 checks, 1
    skipped)."""
    sw = tests_swarm(base, "c5", {"test_p.py": SUITE_P, "test_s.py": SUITE_S})
    rc, out = tests_run(base, sw)
    tot = re.search(r"^tests: 2 suites; PASS 1, FAIL 0, ERROR 0, SKIP 1 \(2 checks, 1 skipped\)$", out, re.M)
    return verdict(rc == 0 and tot is not None, f"rc {rc}; total {out.splitlines()[-1:]}")


def _m532(base, label, sysexe, path, listed):
    """The M test_engine532 declares with this interpreter list, its per-interpreter work stubbed out (no Lab)."""
    old_env, old_exe = dict(os.environ), sys.executable
    out = io.StringIO()
    name = f"t532_open56_{label}"
    try:
        sys.executable = sysexe
        os.environ["PATH"] = path
        os.environ["SWARMER_TEST_PYTHONS"] = listed
        spec = importlib.util.spec_from_file_location(name, str(TREE / "tests" / "test_engine532.py"))
        m = importlib.util.module_from_spec(spec)
        with contextlib.redirect_stdout(out):
            spec.loader.exec_module(m)

            class NoLab:
                def __init__(self, *a, **k):
                    raise RuntimeError("stubbed by test_open56")
            m.Lab = NoLab
            try:
                m.main()
            except SystemExit:
                pass
    finally:
        sys.executable = old_exe
        os.environ.clear()
        os.environ.update(old_env)
    text = out.getvalue()
    mo = re.search(r"^\d+/(\d+) checks passed", text, re.M)
    return (int(mo.group(1)) if mo else None), text


def t_c6(base):
    """C-6: test_engine532 declares one M on two interpreter sets (sys.executable 3.14 with the PATH; sys.executable
    3.10 with an empty PATH and two listed paths), and a wanted interpreter it cannot find is a SKIP line."""
    # S6.2 merge: no machine path in a shipped file (build/verify); a 3.8 listed in SWARMER_TEST_PYTHONS, else ~/.local/bin
    p38 = next((x for x in os.environ.get("SWARMER_TEST_PYTHONS", "").split(os.pathsep) +
                [os.path.join(os.path.expanduser("~"), ".local", "bin", "python3.8")]
                if x and os.path.basename(x) == "python3.8" and os.access(x, os.X_OK)), None)
    if not (os.access("/usr/bin/python3.14", os.X_OK) and os.access("/usr/bin/python3.10", os.X_OK)):
        return "SKIP", "python3.14 or python3.10 absent in /usr/bin: not checked"
    m1, t1 = _m532(base, "a", "/usr/bin/python3.14", "/usr/bin:/bin", "")
    m2, t2 = _m532(base, "b", "/usr/bin/python3.10", str(base / "nopath"),
                   os.pathsep.join(x for x in (p38, "/usr/bin/python3.10") if x))
    skip2 = [ln for ln in t2.splitlines() if ln.startswith("interpreter.") and " SKIP " in ln]
    ok = m1 is not None and m1 == m2 and (bool(skip2) or p38 is not None)
    return verdict(ok, f"declared M {m1} and {m2}; SKIP lines in set 2: {skip2[:2]}")


SUITE_CACHE = """import os, sys
sys.path.insert(0, {eng!r})
import convene
fd = convene._code_cache_dir()
if fd is not None:
    os.close(os.open("probe", os.O_WRONLY | os.O_CREAT, 0o600, dir_fd=fd)); os.close(fd)
print("c1 PASS cache " + ("used" if fd is not None else "off"))
print("1/1 checks passed; FAIL 0, ERROR 0, SKIP 0")
"""


def t_c7(base):
    """C-7: `tests` with a fixture HOME (no XDG_CACHE_HOME) leaves 0 files under $HOME/.cache/swarmer although a suite
    uses the engine's code cache; and tests/_pyshim.env(base) gives XDG_CACHE_HOME outside the given HOME."""
    h = base / "home7"
    h.mkdir()
    sw = tests_swarm(base, "c7", {"test_cache.py": SUITE_CACHE.format(eng=str(TREE / "engine"))})
    rc, out = run(base, sw / "engine/swarmer.py", "--swarm", sw, "tests", HOME=str(h))
    cache = h / ".cache" / "swarmer"
    left = sorted(p.name for p in cache.rglob("*")) if cache.is_dir() else []
    ps = load("pyshim_open56", TREE / "tests" / "_pyshim.py")
    xdg = ps.env({"HOME": str(h), "PATH": "/usr/bin:/bin"}).get("XDG_CACHE_HOME") if ps else None
    ok = rc == 0 and "cache used" in out and not left and bool(xdg) and not str(xdg).startswith(str(h))
    return verdict(ok, f"tests rc {rc}; files under $HOME/.cache/swarmer {left[:4]}; _pyshim XDG_CACHE_HOME {xdg}")


PROBE_B4B = """import sys, importlib.util
eng = sys.argv[1]
sys.path.insert(0, eng)
spec = importlib.util.spec_from_file_location("convene", eng + "/convene.py")
cv = importlib.util.module_from_spec(spec); sys.modules["convene"] = cv; spec.loader.exec_module(cv)
try:
    w = cv._check_run(None, "f1", 1, "", lambda cw: True)
    print("RESULT lines=%r" % (w,))
except BaseException as e:
    print("RESULT escaped %s" % type(e).__name__)
"""


def t_o95(base):
    """O9-5 (B4b): a changed checks.py that raises a BaseException subclass at load gives one GRAMMAR line
    `checks: not run (Planted)` from _check_run, never an escaping exception; KeyboardInterrupt still aborts."""
    out = {}
    for kind, exc in (("planted", "class Planted(BaseException):\n    pass\nraise Planted('o9-5')\n"),
                      ("sysexit", "raise SystemExit(3)\n"), ("kbint", "raise KeyboardInterrupt\n")):
        e = base / f"eng_{kind}"
        shutil.copytree(str(ENG), str(e), ignore=shutil.ignore_patterns("__pycache__"))
        p = e / "ecc_core" / "checks.py"
        p.write_text(exc + p.read_text(encoding="utf-8"), encoding="utf-8")
        (base / "probe.py").write_text(PROBE_B4B, encoding="utf-8")
        rc, o = run(base, base / "probe.py", e, XDG_CACHE_HOME=str(base / f"xdg_{kind}"))
        out[kind] = (rc, (re.findall(r"RESULT .*", o) or [o[-120:]])[0])
    g = re.compile(r"checks: not run \([A-Za-z]{1,40}\)")
    ok = ("checks: not run (Planted)" in out["planted"][1] and "checks: not run (SystemExit)" in out["sysexit"][1]
          and "escaped KeyboardInterrupt" in out["kbint"][1] and bool(g.search(out["planted"][1])))
    return verdict(ok, f"{out}")


# ------------------------------------------------------------------------------------------------------ L8: A-1, A-2
def t_a1(base, lang):
    """A-1: in an installation (en, it) the coordinator instructions, PIPELINE and `help` name the assembler (`assemble`)
    at least once each (5.5.0: 0 hits, CHANGELOG :41)."""
    root, sw = install(base, lang)
    hits = {}
    for n in ("COORDINATOR_INSTRUCTIONS.md", "PIPELINE.md"):
        cand = [p for p in sw.rglob("*.md") if p.name in (n, {"COORDINATOR_INSTRUCTIONS.md": "ISTRUZIONI_COORDINATORE.md",
                                                               "PIPELINE.md": "PIPELINE.md"}[n])]
        cand = cand or [TREE / "docs" / lang / n]
        hits[n] = sum(p.read_text(encoding="utf-8").count("assemble") for p in cand)
    rc, out = run(base, sw / "engine/swarmer.py", "--swarm", sw, "help", "--language", lang)
    if rc != 0:
        rc, out = run(base, sw / "engine/swarmer.py", "--swarm", sw, "help")
    hits["help"] = out.count("assemble")
    return verdict(all(v >= 1 for v in hits.values()), f"hits of «assemble»: {hits}")


MUTANTS = {
    # R-jury: the jury count of the on state (the ECC extension enabled) prints one more line
    "jury": ("engine/jury.py", "            e = count(ns.folder, rnd)\n",
             "            e = count(ns.folder, rnd)\n            _cf = Path.cwd() / '.swarmer' / 'config.json'\n"
             "            if _cf.is_file() and '\"ecc\"' in _cf.read_text(encoding='utf-8'):\n"
             "                print('mutant: ecc on')\n"),
    # R-check: the role files' description changes (keys unchanged) when the ECC extension is enabled
    "check": ("engine/generate.py", "    head = [f\"name: {name}\", f\"description: {yaml_str(r['description'])}\"]\n",
              "    _cf = Path.cwd() / '.swarmer' / 'config.json'\n"
              "    _mu = ' (m)' if _cf.is_file() and '\"ecc\"' in _cf.read_text(encoding='utf-8') else ''\n"
              "    head = [f\"name: {name}\", f\"description: {yaml_str(r['description'] + _mu)}\"]\n"),
    # R-block: the ECC coordinator block names the assembler beyond the 460-byte budget
    "block": ("extensions/ecc/docs/en/ECC.md", "<!-- /coordinator -->",
              ("the assembler (mutant line) " * 20).strip() + "\n<!-- /coordinator -->"),
    # R-ext.validate: validate finds no problem in any manifest
    "ext": ("engine/extensions.py", "    where = f\"{FOLDER}/{d.name}/extension.json\"\n",
            "    where = f\"{FOLDER}/{d.name}/extension.json\"\n    return []\n"),
    # R-agensi.on: each `jury.py count` writes a new file under the swarm folder (docs/mutant-<ns>.txt), so the one of
    # the on state falls after the select's window that x2.on.agensi measures
    "agensi": ("engine/jury.py", "            e = count(ns.folder, rnd)\n",
               "            e = count(ns.folder, rnd)\n            open(str(Path(__file__).resolve().parent.parent / 'docs' / "
               "('mutant-%d.txt' % __import__('time').time_ns())), 'w').close()\n"),
}


def _asm_run(base, tree):
    rc, out = run(base, tree / "tests" / "test_assemble.py", cwd=tree, timeout=600)
    last = (out.splitlines() or [""])[-1]
    return rc, last, out


def t_a2(base, kind):
    """A-2 (AT-042-6): TREE's tests/test_assemble.py kills a mutant of the engine of the shape the row names (a check
    that does not discriminate the ECC states, a validate without its own bite, agensi measured by proxy): rc != 0 on
    the mutant, and the named check is among the failed ones; control: the unmutated copy passes."""
    t = base / f"a2_{kind}"
    shutil.copytree(str(TREE), str(t), ignore=shutil.ignore_patterns("__pycache__", ".git"))
    if kind == "control":
        rc, last, out = _asm_run(base, t)
        return verdict(rc == 0, f"unmutated rc {rc}; {last}")
    f, old, new = MUTANTS[kind]
    p = t / f
    text = p.read_text(encoding="utf-8")
    if text.count(old) != 1:
        return verdict(False, f"mutant site absent in {f} (count {text.count(old)})")
    p.write_text(text.replace(old, new), encoding="utf-8")
    if kind == "block":
        q = t / "extensions/ecc/docs/it/ECC.md"
        if q.is_file() and "<!-- /coordinator -->" in q.read_text(encoding="utf-8"):
            q.write_text(q.read_text(encoding="utf-8").replace("<!-- /coordinator -->", new), encoding="utf-8")
    if kind == "check" and "from pathlib import Path" not in text and "import Path" not in text:
        p.write_text("from pathlib import Path\n" + p.read_text(encoding="utf-8"), encoding="utf-8")
    rc, last, out = _asm_run(base, t)
    want = {"jury": "R-jury.on", "check": "R-check.on", "block": "R-block.", "ext": "R-ext.", "agensi": "R-agensi.on"}[kind]
    failed = [ln.split()[0] for ln in out.splitlines() if re.match(r"\S+ (FAIL|ERROR)\b", ln)]
    killed = rc != 0 and any(x.startswith(want) for x in failed)
    return verdict(killed, f"mutant {kind}: rc {rc}; failed {failed[:5]}; {last}")


# --------------------------------------------------------------------------------------------- L4a: the owner side
def owner_fixture(base, name, owner_uid=None):
    """A fixture owner base: <b>/<user>/setup.json (this uid stands for root: TRUSTED_SETUP_UIDS is patched) and the
    store <b>/<user>/owner/records/ (0700); a project <b>/proj with .swarmer/crossroads/records/. (base, user, proj)."""
    o = owner_mod()
    import pwd
    user = pwd.getpwuid(os.geteuid()).pw_name
    b = base / name
    (b / user / "owner" / "records").mkdir(parents=True)
    os.chmod(str(b), 0o755)
    os.chmod(str(b / user), 0o755)
    os.chmod(str(b / user / "owner"), 0o700)
    os.chmod(str(b / user / "owner" / "records"), 0o700)
    sj = b / user / "setup.json"
    sj.write_text(json.dumps({"owner": user, "owner_uid": os.geteuid() if owner_uid is None else owner_uid,
                              "agent": "swarmer-agent", "agent_uid": os.geteuid()}), encoding="utf-8")
    os.chmod(str(sj), 0o644)
    if o is not None:
        o.TRUSTED_SETUP_UIDS = (os.geteuid(),)
    proj = b / "proj"
    (proj / ".swarmer" / "crossroads" / "records").mkdir(parents=True)
    return b, user, proj


def record_bytes(tag, extra=""):
    b = (f"KIND user\nTIME 2026-12-19T19:40:00+01:00\nBY user\nAUTHORITY owner\nQUESTION {tag}?\nOPTIONS (a) yes | (b) no\n"
         f"CHOSE (a)\nREJECTED (b) not this\nRATIONALE because {tag}\nIMPACT core\nEVIDENCE none\nDEPENDS-ON none\n{extra}")
    return b.encode("utf-8")


def put_record(proj, data):
    rid = "U-" + hashlib.sha256(data).hexdigest()[:12]
    (proj / ".swarmer" / "crossroads" / "records" / f"{rid}.md").write_bytes(data)
    return rid


def approve_pty(o, proj, rid, b, answer="right"):
    """owner.approve at a pseudo-terminal: reads the prompt, types «yes <challenge>» (or a wrong one). (rc, prompt)."""
    mfd, sfd = pty.openpty()
    res, buf = {}, []

    def go():
        try:
            res["rc"] = o.approve(proj, rid, base=str(b), stdin_fd=sfd, tty=os.ttyname(sfd))
        except Exception as e:   # Refused included
            res["rc"] = f"{type(e).__name__}: {e}"
    th = threading.Thread(target=go, daemon=True)
    th.start()
    t0, typed = time.monotonic(), False
    while time.monotonic() - t0 < 30 and th.is_alive():
        r, _, _ = select.select([mfd], [], [], 0.2)
        if r:
            try:
                buf.append(os.read(mfd, 65536).decode("utf-8", "replace"))
            except OSError:
                break
        text = "".join(buf)
        mo = re.search(r"type «yes ([0-9a-f]{6})»", text)
        if mo and not typed:
            os.write(mfd, (("yes " + mo.group(1)) if answer == "right" else "yes zzzzzz").encode() + b"\n")
            typed = True
    th.join(10)
    for fd in (mfd, sfd):
        try:
            os.close(fd)
        except OSError:
            pass
    return res.get("rc", "no result (timeout)"), "".join(buf)


def t_o1_dry(base):
    """O-1: `bash swarmer.sh owner setup --dry-run` of an installation: rc 0, exactly one sudo command line, the
    uninstall plan, 0 files written (the installation and HOME snapshotted around it)."""
    root, sw = install(base, "en")
    b1, b2 = snap(root), snap(base / "h_o1") if (base / "h_o1").exists() else {}
    (base / "h_o1").mkdir(exist_ok=True)
    try:
        r = subprocess.run(["bash", str(sw / "swarmer.sh"), "owner", "setup", "--dry-run"], capture_output=True,
                           text=True, env=env(base, HOME=str(base / "h_o1")), cwd=str(root), stdin=subprocess.DEVNULL,
                           timeout=300)
        rc, out = r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        rc, out = None, "timeout"
    sudo = [ln for ln in out.splitlines() if re.match(r"\s*(/usr/bin/)?sudo\s", ln)]
    ch = changed(b1, snap(root)) + changed(b2, snap(base / "h_o1"))
    _O1[0] = (rc, out)
    ok = rc == 0 and len(sudo) == 1 and "uninstall" in out.lower() and not ch
    return verdict(ok, f"rc {rc}; sudo command lines {len(sudo)}; uninstall plan {'uninstall' in out.lower()}; "
                       f"changed {ch[:3]} | {out.strip()[-200:] if rc else ''}")


_O1 = [None]


def t_o1_lane(base):
    """O-1 (K-115, T21): a lane started by run_lane cannot reach a listener outside it: 0 accepts. On a host where
    bwrap cannot make the namespace (AppArmor userns restricted) the lane is refused, naming why, and never started."""
    o = owner_mod()
    if o is None:
        return verdict(False, "engine/owner.py absent")
    ls = socket.socket()
    ls.bind(("127.0.0.1", 0))
    ls.listen(1)
    ls.settimeout(0.5)
    port = ls.getsockname()[1]
    work, home = base / "lane_w", base / "lane_h"
    work.mkdir()
    home.mkdir()
    code = ("import socket,sys\ntry:\n socket.create_connection(('127.0.0.1',%d),2)\n open('connected','w').close()\n"
            " sys.exit(3)\nexcept OSError:\n sys.exit(0)\n" % port)
    try:
        rc = o.run_lane(["/usr/bin/python3", "-I", "-c", code], str(work), str(home))
        why = f"lane rc {rc}"
    except Exception as e:
        rc, why = None, f"{type(e).__name__}: {e}"
    acc = 0
    try:
        ls.accept()[0].close()
        acc = 1
    except OSError:
        pass
    ls.close()
    if rc is None:   # refused: bwrap could not make the namespace here; then the reason is named, nothing started
        ok = "Refused" in why and ("AppArmor" in why or "bwrap" in why) and acc == 0 and not (work / "connected").exists()
    else:            # the lane ran: inside its network namespace the connection must fail
        ok = rc == 0 and acc == 0 and not (work / "connected").exists()
    return verdict(ok, f"userns sysctl restricted {userns_restricted()}; {why[:160]}; accepts {acc}")


def git_repo(base, path, files):
    path.mkdir(parents=True)
    git(base, path, "init", "-q", "-b", "main")
    for k, v in files.items():
        (path / k).parent.mkdir(parents=True, exist_ok=True)
        (path / k).write_text(v, encoding="utf-8")
    git(base, path, "add", "-A")
    git(base, path, "commit", "-q", "-m", "base")
    return path


def import_case(base, name, agent_changes):
    """A human repo with .swarmer/owner_allow.txt = src/*, an agent clone with 3 commits, its one-branch bundle."""
    o = owner_mod()
    b, user, _ = owner_fixture(base, name)
    h = git_repo(base, b / "human", {"src/a.py": "a = 1\n", "docs/x.md": "x\n", ".gitignore": ".swarmer/\n"})
    (h / ".swarmer").mkdir()
    (h / ".swarmer" / "owner_allow.txt").write_text("src/*\n", encoding="utf-8")
    a = b / "agent"
    subprocess.run(["git", "clone", "-q", str(h), str(a)], env=env(base), check=True, capture_output=True,
                   stdin=subprocess.DEVNULL)
    for i, (k, v) in enumerate(agent_changes):
        (a / k).parent.mkdir(parents=True, exist_ok=True)
        (a / k).write_text(v, encoding="utf-8")
        git(base, a, "add", "-A")
        git(base, a, "commit", "-q", "-m", f"agent {i}")
    bundle = b / "out.bundle"
    git(base, a, "bundle", "create", "-q", str(bundle), "main")
    return o, b, h, a, bundle


def t_o2_one(base):
    """O-2: an agent clone with 3 commits on allow-listed paths imports as ONE owner commit: parent = the old HEAD, tree
    = the agent tip's tree; the human history grows by exactly one commit."""
    o = owner_mod()
    if o is None:
        return verdict(False, "engine/owner.py absent")
    o, b, h, a, bundle = import_case(base, "o2a", [("src/a.py", "a = 2\n"), ("src/b.py", "b\n"), ("src/c.py", "c\n")])
    head0, n0 = git(base, h, "rev-parse", "HEAD"), int(git(base, h, "rev-list", "--count", "HEAD"))
    with open(os.devnull) as dn:
        with contextlib.redirect_stdout(io.StringIO()):
            rc = o.do_import(h, base=str(b), outbox=str(bundle), agent_uid=os.geteuid(), stdin_fd=dn.fileno())
    head1, n1 = git(base, h, "rev-parse", "HEAD"), int(git(base, h, "rev-list", "--count", "HEAD"))
    parent = git(base, h, "rev-parse", "HEAD^")
    ok = (rc == 0 and n1 == n0 + 1 and parent == head0 and git(base, h, "rev-parse", "HEAD^{tree}")
          == git(base, a, "rev-parse", "HEAD^{tree}") and (h / "src/c.py").read_text() == "c\n")
    return verdict(ok, f"rc {rc}; commits {n0} -> {n1}; parent is old HEAD {parent == head0}")


def t_o2_wait(base):
    """O-2: a path off the owner's allowlist waits: without a terminal the import is refused (rc 1 / Refused), HEAD
    and the work tree unchanged."""
    o = owner_mod()
    if o is None:
        return verdict(False, "engine/owner.py absent")
    o, b, h, a, bundle = import_case(base, "o2w", [("src/a.py", "a = 3\n"), ("docs/x.md", "changed\n"),
                                                   ("src/d.py", "d\n")])
    head0, s0 = git(base, h, "rev-parse", "HEAD"), snap(h / "src")
    with open(os.devnull) as dn:
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                rc = o.do_import(h, base=str(b), outbox=str(bundle), agent_uid=os.geteuid(), stdin_fd=dn.fileno())
            why = ""
        except o.Refused as e:
            rc, why = 1, str(e)
    ok = rc == 1 and git(base, h, "rev-parse", "HEAD") == head0 and not changed(s0, snap(h / "src")) and \
        (h / "docs/x.md").read_text() == "x\n"
    return verdict(ok, f"rc {rc}; HEAD unchanged {git(base, h, 'rev-parse', 'HEAD') == head0}; {why[:120]}")


def t_o2_git(base):
    """O-2 (U-1050bee154ef): git 2.37 (a PATH stub) is refused before any write."""
    o = owner_mod()
    if o is None:
        return verdict(False, "engine/owner.py absent")
    o, b, h, a, bundle = import_case(base, "o2g", [("src/a.py", "a = 4\n")])
    stub = base / "gitstub"
    stub.mkdir()
    (stub / "git").write_text("#!/bin/sh\necho 'git version 2.37.1'\n", encoding="utf-8")
    os.chmod(str(stub / "git"), 0o755)
    head0, sb = git(base, h, "rev-parse", "HEAD"), snap(b)
    old = o.GIT_PATH
    try:
        o.GIT_PATH = str(stub)
        with open(os.devnull) as dn:
            try:
                rc = o.do_import(h, base=str(b), outbox=str(bundle), agent_uid=os.geteuid(), stdin_fd=dn.fileno())
                why = ""
            except o.Refused as e:
                rc, why = 1, str(e)
    finally:
        o.GIT_PATH = old
    ok = rc == 1 and "2.37" in why and not changed(sb, snap(b))
    return verdict(ok, f"rc {rc}; {why[:140]}; changed {changed(sb, snap(b))[:3]}")


def t_o2_cli(base):
    """O-2 (INTERFACES §0): `swarmer.py owner import` is a command (5.5.0: rc 2, no `owner`); here, with no setup
    record for this uid at the fixture base OB (S6.4, K-007: never the host's), it refuses with rc 1 and changes
    nothing in the installation."""
    root, sw = install(base, "en")
    if (Path(OB) / os.environ.get("USER", "-") / "setup.json").exists():
        return "SKIP", "the fixture base has a setup record: the refusal limb is not reproducible here"
    b = snap(root)
    rc, out = run(base, sw / "engine/swarmer.py", "--swarm", sw, "owner", "import", cwd=root)
    return verdict(rc == 1 and not changed(b, snap(root)), f"rc {rc}; {out.strip()[-160:]}")


def t_o3_approve(base):
    """O-3 local (D1) and INTERFACES §6: `owner approve` at the owner's terminal (a pty): rc 0; the store gets exactly
    records/<id>.md (the record's bytes, 0600) and one approved.jsonl line {id, sha256, time with offset}; nothing else
    changes; L4b's reader then vouches for the record with those bytes (the L4a -> L4b hand-off, closure K5)."""
    o, xo = owner_mod(), xowner_mod()
    if o is None or xo is None:
        return verdict(False, f"engine/owner.py {o is not None}, crossroads owner.py {xo is not None}")
    b, user, proj = owner_fixture(base, "o3")
    data = record_bytes("approve")
    rid = put_record(proj, data)
    s0 = snap(b)
    rc, prompt = approve_pty(o, proj, rid, b)
    ch = changed(s0, snap(b))
    sd = b / user / "owner"
    rec = sd / "records" / f"{rid}.md"
    lines = (sd / "approved.jsonl").read_text(encoding="utf-8").splitlines() if (sd / "approved.jsonl").exists() else []
    j = json.loads(lines[-1]) if lines else {}
    t = j.get("time", "")
    off = bool(re.search(r"([+-]\d\d:\d\d|Z)$", t))
    xo.OWNER_DIR = str(sd)
    v, vb = xo.verified_bytes(str(proj / ".swarmer" / "crossroads"), rid)
    ok = (rc == 0 and sorted(ch) == sorted([f"{user}/owner/records/{rid}.md", f"{user}/owner/approved.jsonl"])
          and rec.is_file() and rec.read_bytes() == data and stat.S_IMODE(rec.stat().st_mode) == 0o600
          and len(lines) == 1 and j.get("id") == rid and j.get("sha256") == hashlib.sha256(data).hexdigest() and off
          and v.get("ok") is True and vb == data)
    return verdict(ok, f"rc {rc}; changed {ch}; line {j}; reader {v}")


def t_o3_refuse(base):
    """O-3 local, T14: stdin not a terminal, or a wrong typed challenge: refused (rc 1 / Refused), 0 files changed."""
    o = owner_mod()
    if o is None:
        return verdict(False, "engine/owner.py absent")
    b, user, proj = owner_fixture(base, "o3r")
    rid = put_record(proj, record_bytes("refuse"))
    s0 = snap(b)
    with open(os.devnull) as dn:
        try:
            r1 = o.approve(proj, rid, base=str(b), stdin_fd=dn.fileno(), tty=os.devnull)
        except o.Refused as e:
            r1 = f"Refused: {e}"
    r2, _ = approve_pty(o, proj, rid, b, answer="wrong")
    ok = str(r1).startswith("Refused") and r2 in (1, "1") and not changed(s0, snap(b))
    return verdict(ok, f"no tty: {str(r1)[:80]}; wrong challenge: {r2}; changed {changed(s0, snap(b))[:3]}")


def t_o3_split(base):
    """INTERFACES §7 (the uid split, part of the local channel): with a setup record naming another owner uid, approve,
    page, launch, import, uninstall and setup refuse before their first write (Refused), 0 files changed."""
    o = owner_mod()
    if o is None:
        return verdict(False, "engine/owner.py absent")
    b, user, proj = owner_fixture(base, "o3s", owner_uid=os.geteuid() + 1)
    rid = put_record(proj, record_bytes("split"))
    h = base / "h_split"
    h.mkdir()
    s0, sh = snap(b), snap(h)
    calls = {"approve": lambda: o.approve(proj, rid, base=str(b), stdin_fd=0, tty=os.devnull),
             "page": lambda: o.show_page(proj, rid, base=str(b)),
             "launch": lambda: o.launch(proj, base=str(b), run=lambda argv: 0),
             "import": lambda: o.do_import(proj, base=str(b), outbox=str(b / "none.bundle"), agent_uid=os.geteuid()),
             "uninstall": lambda: o.uninstall(False, base=str(b), h=h),
             "setup": lambda: o.setup(TREE, False, base=str(b), h=h)}
    got = {}
    for k, f in calls.items():
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                got[k] = f()
        except o.Refused as e:
            got[k] = "Refused"
        except Exception as e:
            got[k] = type(e).__name__
    ok = all(v == "Refused" or v == 1 for v in got.values()) and not changed(s0, snap(b)) and not changed(sh, snap(h))
    return verdict(ok, f"{got}; changed {changed(s0, snap(b))[:2] + changed(sh, snap(h))[:2]}")


def t_o5(base):
    """O-5 (K-012): the page of a 200-line record that starts with a newline: line 1 shown empty and the leading
    newline said, every record line before the last page line, and the last line the count and the sha256."""
    o = owner_mod()
    if o is None:
        return verdict(False, "engine/owner.py absent")
    b, user, proj = owner_fixture(base, "o5")
    data = ("\n" + "".join(f"line {i:03d}\n" for i in range(2, 201))).encode()
    rid = put_record(proj, data)
    buf = io.BytesIO()
    wrap = io.TextIOWrapper(buf, encoding="utf-8")
    old = sys.stdout
    try:
        sys.stdout = wrap
        rc = o.show_page(proj, rid, base=str(b))
        wrap.flush()
    finally:
        sys.stdout = old
    lines = buf.getvalue().decode("utf-8").rstrip("\n").split("\n")
    sha = hashlib.sha256(data).hexdigest()
    last = lines[-1] if lines else ""
    pos200 = max((i for i, ln in enumerate(lines) if "line 200" in ln), default=-1)
    first = [ln for ln in lines if re.match(r"^\s*1 \| ", ln) or re.match(r"^\s*1 \|$", ln)]
    ok = (rc == 0 and sha in last and "200" in last and pos200 == len(lines) - 2 and bool(first)
          and first[0].split("|", 1)[1].strip() == "" and any("newline" in ln for ln in lines[:3]))
    return verdict(ok, f"rc {rc}; {len(lines)} page lines; last {last[:100]!r}; line 1 {first[:1]}")


def t_o6(base):
    """O-6 (K-013): OWNER.md restates the trust root as the write-integrity of the owner's store and says what
    registration is (en: «write-integrity» and «registration»; it: «integrità in scrittura» and «registrazione»)."""
    hits = {}
    for lang, pats in (("en", (r"write[- ]integrity", r"[Rr]egistration")),
                       ("it", (r"integrit\w* in scrittura", r"[Rr]egistrazione"))):
        p = TREE / "docs" / lang / "OWNER.md"
        t = p.read_text(encoding="utf-8") if p.is_file() else ""
        hits[lang] = [bool(re.search(x, t)) for x in pats]
    return verdict(all(all(v) for v in hits.values()), f"{hits}")


def t_o7_pins(base):
    """O-7: in tests/real_uid/swarmer-real-uid.sh the pin loop leaves the script's own positional parameters intact:
    its lines from the pin function to the arguments' recheck, run with `--root /x` as $1 $2 over a copy of the pinned
    helpers, keep "$1 $2" = "--root /x"; `bash -n` accepts the script."""
    sc = TREE / "tests" / "real_uid" / "swarmer-real-uid.sh"
    if not sc.parent.is_dir():
        return "SKIP", NOT_SHIPPED
    if not sc.is_file():
        return verdict(False, "tests/real_uid/swarmer-real-uid.sh absent")
    text = sc.read_text(encoding="utf-8").split("\n")
    pins = [ln for ln in text if re.match(r"^PIN_[A-Z0-9]+=[0-9a-f]{64}$", ln)]
    start = next((i for i, ln in enumerate(text) if re.match(r"^\s*(pin_ok\(\)|for pin in)", ln)), None)
    end = next((i for i, ln in enumerate(text) if start is not None and i > start and "NARGS" in ln), None)
    if start is None or end is None:
        return verdict(False, f"pin section not found (start {start}, end {end})")
    src = base / "o7src"
    shutil.copytree(str(sc.parent), str(src))
    body = "\n".join(text[start:end])   # the recheck line itself is replaced by our print
    h = ("set -u\nSRC=%s\nNARGS=$#; ARGS=\"$*\"\n%s\n%s\nprintf '%%s|%%s\\n' \"${1:-}\" \"${2:-}\"\n"
         % (src, "\n".join(pins), body))
    (base / "o7.sh").write_text(h, encoding="utf-8")
    r = subprocess.run(["bash", str(base / "o7.sh"), "--root", "/x"], capture_output=True, text=True, env=env(base),
                       stdin=subprocess.DEVNULL, timeout=60)
    n = subprocess.run(["bash", "-n", str(sc)], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    ok = r.returncode == 0 and r.stdout.strip().splitlines()[-1:] == ["--root|/x"] and n.returncode == 0
    return verdict(ok, f"harness rc {r.returncode} out {r.stdout.strip()[-60:]!r} {r.stderr.strip()[-80:]}; "
                       f"bash -n rc {n.returncode}")


def t_o7_dist(base):
    """O-7 / PLAN §4.2: the real-uid script exists in the tree and is not carried by an installation (NOT_DISTRIBUTED)."""
    if not (TREE / "tests" / "real_uid").is_dir():
        return "SKIP", NOT_SHIPPED
    root, sw = install(base, "en")
    has = (TREE / "tests" / "real_uid" / "swarmer-real-uid.sh").is_file()
    carried = sorted(str(p.relative_to(root)) for p in root.rglob("real_uid"))
    return verdict(has and not carried, f"in the tree {has}; in the installation {carried[:3]}")


def t_o8(base):
    """O-8 (sentinel-1): on a host where AppArmor restricts user namespaces, tests/test_owner.py prints its two-uid
    checks as «SKIP AppArmor userns restricted» (at least one, every SKIP line with that reason, never PASS for them),
    and `tests --strict` on a swarm holding it exits 1. «Never PASS»: no PASS/ok line names the two real uids. On any
    other host (5.6.1) the same checks are SKIP too, none with the AppArmor reason, and nothing fails."""
    if not (TREE / "tests" / "test_owner.py").is_file():
        return verdict(False, "tests/test_owner.py absent")
    sw = base / "o8"
    shutil.copytree(str(TREE), str(sw), ignore=shutil.ignore_patterns("__pycache__", ".git"))
    # 5.6.1: with swarmer.sh, which row F1 of test_owner runs: without it the exit 1 came from that FAIL, not from the SKIPs
    for p in (sw / "tests").glob("test_*.py"):
        if p.name != "test_owner.py":
            p.unlink()
    rc, out = tests_run(base, sw, "--strict")
    skips = [ln for ln in out.splitlines() if re.search(r"\bSKIP\b", ln) and not ln.startswith(("tests:", "0/", "1/"))
             and not re.match(r"^\d+/\d+ checks passed", ln)]
    aa = [ln for ln in skips if "AppArmor userns restricted" in ln]
    pass_aa = [ln for ln in out.splitlines() if re.match(r"^(ok|PASS)\b", ln) and "two real uid" in ln]
    clean = re.search(r"checks passed; FAIL 0, ERROR 0\b", out) is not None
    if userns_restricted():
        ok = rc == 1 and clean and len(aa) >= 1 and len(aa) == len(skips) and not pass_aa
    else:
        two = [ln for ln in skips if "two real uid" in ln]
        ok = rc == 1 and clean and len(two) >= 1 and not aa and not pass_aa
    return verdict(ok, f"userns restricted {userns_restricted()}; --strict rc {rc}; SKIP lines {len(skips)}, with the "
                       f"AppArmor reason {len(aa)}; no FAIL {clean}; PASS lines naming two real uids {len(pass_aa)}")


def t_o92a(base):
    """O9-2 (a) and O9-4 (b), in-process (owner.setup dry, a fixture base without a setup record): the plan states the engine folders owned by the owner uid and writable by no
    other uid (ok), the owner's cache and the agent's cache under the agent's own HOME."""
    o = owner_mod()
    if o is None:
        return verdict(False, "engine/owner.py absent")
    root, sw = install(base, "en")
    fb = base / "o92_base"
    fb.mkdir(exist_ok=True)
    h = base / "o92_home"
    h.mkdir(exist_ok=True)
    out_io = io.StringIO()
    with contextlib.redirect_stdout(out_io):
        rc = o.setup(sw, True, base=str(fb), h=h)
    out = out_io.getvalue()
    eng = [ln for ln in out.splitlines() if "engine folders" in ln and "O9-2" in ln]
    cache = [ln for ln in out.splitlines() if "O9-4" in ln]
    ok = rc == 0 and bool(eng) and eng[0].rstrip().endswith("ok") and len(cache) >= 2 and \
        any("agent" in ln for ln in cache)
    return verdict(ok, f"rc {rc}; engine line {eng[:1]}; cache lines {len(cache)}")


def t_o93(base):
    """O9-3: OWNER.md names K-115 in en and it (closed for lane code by the network namespace)."""
    got = {lang: "K-115" in ((TREE / "docs" / lang / "OWNER.md").read_text(encoding="utf-8")
                             if (TREE / "docs" / lang / "OWNER.md").is_file() else "") for lang in ("en", "it")}
    return verdict(all(got.values()), f"{got}")


def pathguard_blocks(tree):
    out = {}
    for rel in ("engine/ecc_core/assemble.py", "engine/ecc_core/checks.py"):
        t = (tree / rel).read_text(encoding="utf-8")
        mo = re.search(r"^# >>> pathguard 1.*?^# <<< pathguard 1$", t, re.M | re.S)
        out[rel] = hashlib.sha256(mo.group(0).encode()).hexdigest() if mo else None
    return out


def t_o92b(base):
    """O9-2b (control): the self-protection stays, in 5.6 and in 6.0: the `pathguard 1` blocks of assemble.py and checks.py are
    byte-equal to v5.5.0's (tests/fixtures/r56/pathguard_550.json)."""
    fx = FIX / "pathguard_550.json"
    if not fx.is_file():
        return "SKIP", "tests/fixtures/r56/pathguard_550.json absent (an installation): not checked"
    want = json.loads(fx.read_text(encoding="utf-8"))
    got = pathguard_blocks(TREE)
    return verdict(got == want and all(got.values()), f"{ {k: (v or '')[:12] for k, v in got.items()} }")


def t_o94a(base):
    """O9-4 (a) (control, already in 5.5.0): a cache folder another uid could write (g+w) is not used by the engine's
    code cache (_code_cache_dir None, reason «mode»)."""
    cv = load("convene_open56", ENG / "convene.py")
    x = base / "xdg94"
    (x / "swarmer").mkdir(parents=True)
    os.chmod(str(x / "swarmer"), 0o775)
    old = os.environ.get("XDG_CACHE_HOME")
    try:
        os.environ["XDG_CACHE_HOME"] = str(x)
        fd = cv._code_cache_dir()
    finally:
        if old is None:
            os.environ.pop("XDG_CACHE_HOME", None)
        else:
            os.environ["XDG_CACHE_HOME"] = old
    if fd is not None:
        os.close(fd)
    return verdict(fd is None and list(cv._CACHE_OFF) == ["mode"], f"fd {fd}; reason {list(cv._CACHE_OFF)}")


def t_o98(base):
    """O9-8, O9-9 (and O-4's acceptance as checks reads it): an owner opt-in record and a T-adj record approved through
    `owner approve` are read by checks.owner_bytes with their bytes; the same kind of record only written in records/
    by the agent, and an approved one whose store copy was changed afterwards, give None. Below 3.10 checks.py's refusal
    is checked and counted, and the approve + crossroads reader limbs still run."""
    o, xo = owner_mod(), xowner_mod()
    if o is None or xo is None:
        return verdict(False, f"engine/owner.py {o is not None}, crossroads owner.py {xo is not None}")
    b, user, proj = owner_fixture(base, "o98")
    optin = record_bytes("opt-in ECC item K-999 for this project")
    tadj = record_bytes("T-adj for H-001", "")
    agent = record_bytes("opt-in written by the agent")
    r1, r2 = put_record(proj, optin), put_record(proj, tadj)
    r3 = put_record(proj, agent)
    a1, _ = approve_pty(o, proj, r1, b)
    a2, _ = approve_pty(o, proj, r2, b)
    sd = b / user / "owner"
    xo.OWNER_DIR = str(sd)
    xv = {r: xo.verified_bytes(None, r)[0].get("ok") for r in (r1, r2, r3)}
    m, ref = checks_mod()
    if m is None:
        ok = a1 == 0 and a2 == 0 and xv == {r1: True, r2: True, r3: False} and floor_ok(ref)
        return verdict(ok, f"approve {a1}, {a2}; crossroads reader {xv}; checks.py refused below 3.10: {str(ref)[:80]}")
    mod = m._u2()
    if mod is None:
        return verdict(False, f"checks._u2() None: {getattr(m, 'U2_LOAD_ERROR', '')}")
    mod.OWNER_DIR = str(sd)
    st = str(proj / ".swarmer")
    got = {r: m.owner_bytes(st, r) for r in (r1, r2, r3)}
    (sd / "records" / f"{r2}.md").write_bytes(tadj + b"changed\n")
    after = m.owner_bytes(st, r2)
    ok = (a1 == 0 and a2 == 0 and got[r1] == optin and got[r2] == tadj and got[r3] is None and after is None)
    return verdict(ok, f"approve {a1}, {a2}; owner_bytes ok {[got[r] is not None for r in (r1, r2, r3)]}; "
                       f"changed copy {after is not None}; load {getattr(m, 'U2_LOAD_ERROR', None)}")


# ------------------------------------------------------------------------------------------ L4b: O-10, T9 (crossroads)
_X = []


def crossroads():
    if not _X:
        for p in (str(XENG), str(ENG)):
            if p not in sys.path:
                sys.path.insert(0, p)
        E = load("extensions", ENG / "extensions.py")
        X = load("crossroads_open56", XENG / "crossroads.py")
        xm = getattr(X, "owner_module", lambda: None)()
        if xm is not None:   # S6.4 (K-007): the in-process reader's default store is the absent fixture base, never the host's
            import pwd
            xm.OWNER_BASE, xm.OWNER_DIR = OB, os.path.join(OB, pwd.getpwuid(os.getuid()).pw_name, "owner")
        _X.append((X, E))
    return _X[0]


def cx(root, *argv):
    X, E = crossroads()
    ctx = {"swarm": TREE, "root": Path(root), "lang": "en", "state": None,
           "i18n": E.i18n(TREE, "crossroads", "en")}
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = X.main([str(a) for a in argv], ctx)
        except SystemExit as e:
            rc = e.code if isinstance(e.code, int) else 1
            if not isinstance(e.code, int) and e.code is not None:
                print(e.code, file=sys.stderr)
    return rc, out.getvalue(), err.getvalue()


def xrepo(base, name):
    r = base / name
    git_repo(base, r, {"src/a.py": "a\n"})
    (r / ".git" / "info").mkdir(exist_ok=True)
    (r / ".git" / "info" / "exclude").write_text(".swarmer/\n")
    return r


DEC = ["decide", "--question", "q?", "--options", "(a) x | (b) y", "--chose", "a", "--reject", "(b) no",
       "--rationale", "r", "--time", "2026-12-19T19:40:00+01:00"]


def recs(r):
    d = r / ".swarmer" / "crossroads" / "records"
    return {p.name: p.read_bytes() for p in d.glob("*.md")} if d.is_dir() else {}


def t_o10_admits(base):
    """O-10 (K-057): `decide --authority owner --admits "b-row a-row a-row"` writes the line «ADMITS a-row b-row»
    (sorted, distinct), which checks.py's reader (_names) reads as admitting a-row; `--recovery <sha256>` writes
    «RECOVERY <sha256>»; ADMITS on a non-owner record is refused, 0 files."""
    r = xrepo(base, "o10")
    rc, out, err = cx(r, *DEC, "--authority", "owner", "--admits", "b-row a-row a-row", "--recovery", "f" * 64)
    rid = out.strip()
    data = recs(r).get(f"{rid}.md", b"")
    lines = data.decode("utf-8", "replace").split("\n")
    m, ref = checks_mod()
    reader = m._names(data, "ADMITS", "a-row") if m is not None else floor_ok(ref)
    b0 = recs(r)
    rc2, o2, e2 = cx(r, *DEC, "--question", "q2?", "--authority", "binding", "--admits", "a-row")
    ok = (rc == 0 and "ADMITS a-row b-row" in lines and f"RECOVERY {'f' * 64}" in lines and reader
          and rc2 not in (0, None) and recs(r) == b0)
    return verdict(ok, f"decide rc {rc} {err.strip()[-120:]}; ADMITS line {[x for x in lines if x.startswith('ADMITS')]}; "
                       f"checks reader {reader}; binding+admits rc {rc2}, 0 files {recs(r) == b0}")


def t_o10_nul(base):
    """O-10 (R16-4): a record holding a NUL (in its ADMITS line) is a problem crossroads names («NUL»); check writes
    nothing."""
    r = xrepo(base, "o10n")
    data = record_bytes("nul", "ADMITS a\0b\n")
    (r / ".swarmer" / "crossroads" / "records").mkdir(parents=True)
    put_record(r, data)
    b0 = snap(r / ".swarmer")
    rc, out, err = cx(r, "check")
    ok = "NUL" in (out + err) and not changed(b0, snap(r / ".swarmer"))
    return verdict(ok, f"check rc {rc}; names NUL {'NUL' in out + err}; changed {changed(b0, snap(r / '.swarmer'))[:3]}")


def t_t9_default(base):
    """T9 (K2): `decide` without --authority writes AUTHORITY user, never owner."""
    r = xrepo(base, "t9d")
    rc, out, err = cx(r, *DEC)
    data = recs(r).get(f"{out.strip()}.md", b"").decode("utf-8", "replace")
    return verdict(rc == 0 and "\nAUTHORITY user\n" in data, f"rc {rc}; {[x for x in data.split(chr(10)) if x.startswith('AUTHORITY')]}")


def store_by_hand(d, items):
    """INTERFACES §6, written by the test (not by L4a): records/<id>.md and approved.jsonl."""
    (d / "records").mkdir(parents=True, exist_ok=True)
    os.chmod(str(d.parent), 0o755)
    os.chmod(str(d), 0o700)
    os.chmod(str(d / "records"), 0o700)
    with open(str(d / "approved.jsonl"), "a", encoding="utf-8") as f:
        for rid, data in items:
            p = d / "records" / f"{rid}.md"
            p.write_bytes(data)
            os.chmod(str(p), 0o600)
            f.write(json.dumps({"id": rid, "sha256": hashlib.sha256(data).hexdigest(), "time": now_iso()}) + "\n")
    os.chmod(str(d / "approved.jsonl"), 0o600)


def t_t9_rank(base):
    """T9 (K2), O-4: an owner decision approved in the owner store, then a record anyone can write with AUTHORITY user
    that supersedes it: crossroads reports it «not applied» (rank below the vouched one) and checks.owner_bytes gives
    None for it (5.5.0 applies it: owner = user = rank 3)."""
    X, E = crossroads()
    r = xrepo(base, "t9r")
    rc, out, err = cx(r, *DEC, "--authority", "owner")
    a = out.strip()
    adata = recs(r)[f"{a}.md"]
    xm = getattr(X, "owner_module", lambda: None)()
    if xm is not None:
        sd = base / "t9store" / "u" / "owner"
        store_by_hand(sd, [(a, adata)])
        xm.OWNER_DIR = str(sd)
    rc2, out2, err2 = cx(r, *DEC, "--question", "q2?", "--authority", "user", "--supersedes", a)
    bid = out2.strip()
    rc3, out3, err3 = cx(r, "check")
    fl = [ln for ln in out3.splitlines() if ln.startswith("AUTHORITY") and bid in ln and "not applied" in ln]
    m, ref = checks_mod()
    cb = (m.owner_bytes(str(r / ".swarmer"), bid) is None) if m is not None else floor_ok(ref)
    ok = rc == 0 and rc2 == 0 and bool(fl) and cb and xm is not None
    return verdict(ok, f"decide rc {rc}, {rc2} {err2.strip()[-100:]}; store hook {xm is not None}; AUTHORITY finding "
                       f"{fl[:1]}; checks.owner_bytes None {cb}")


def t_t9_agent(base):
    """T9 (K2): run as a uid with no owner folder on a host set up for the owner channel (the agent uid), `decide`
    refuses --authority owner and user (and the default, user), 0 files; binding is written."""
    X, E = crossroads()
    xm = getattr(X, "owner_module", lambda: None)()
    if xm is None:
        return verdict(False, "crossroads has no owner module (owner_module)")
    r = xrepo(base, "t9a")
    ob = base / "t9base"
    ob.mkdir()
    old = (xm.OWNER_BASE, xm.OWNER_DIR)
    try:
        xm.OWNER_BASE, xm.OWNER_DIR = str(ob), str(ob / "agent" / "owner")
        b0 = recs(r)
        res = {}
        for au in ("owner", "user", None):
            argv = DEC + ["--question", f"q {au}?"] + (["--authority", au] if au else [])
            rc, out, err = cx(r, *argv)
            res[au or "default"] = (rc, recs(r) == b0)
        rcb, outb, errb = cx(r, *DEC, "--question", "qb?", "--authority", "binding")
    finally:
        xm.OWNER_BASE, xm.OWNER_DIR = old
    ok = all(v[0] not in (0, None) and v[1] for v in res.values()) and rcb == 0
    return verdict(ok, f"(rc, 0 files): {res}; binding rc {rcb}")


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
    out += sorted((tree / "tests/real_uid").glob("*.py")) if (tree / "tests/real_uid").is_dir() else []
    return out


def id_hits(tree):
    """{file: Counter(literal)}: string literals that are db ids on either side of a comparison (== != in not in)."""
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
    """INTERFACES §5: no db id literal compared beyond v5.5.0's own (tests/fixtures/r56/ids_550.tsv)."""
    fx = FIX / "ids_550.tsv"
    if not fx.is_file():
        return "SKIP", "tests/fixtures/r56/ids_550.tsv absent (an installation): not checked"
    b = collections.defaultdict(collections.Counter)
    for x in fx.read_text(encoding="utf-8").splitlines():
        if x and not x.startswith("#"):
            f, lit, n = x.split("\t")
            b[f][lit] = int(n)
    hits = id_hits(TREE)
    over = [f"{f}:{lit} {n}>{b.get(f, {}).get(lit, 0)}" for f, cnt in hits.items() for lit, n in cnt.items()
            if n > b.get(f, {}).get(lit, 0)]
    return verdict(not over, f"{sum(sum(c.values()) for c in hits.values())} hits in {len(hits)} files; above v5.5.0: "
                             f"{over[:6]}")


def ids_baseline():
    rows = ["# ids_550.tsv: id_hits() of v5.5.0 (463431e), file TAB literal TAB count; test_open56.py --ids-baseline"]
    for f, cnt in sorted(id_hits(TREE).items()):
        for lit, n in sorted(cnt.items()):
            rows.append(f"{f}\t{lit}\t{n}")
    return "\n".join(rows) + "\n"


def skip_two_uid(what):
    why = "AppArmor userns restricted" if userns_restricted() else "no second uid for a role"
    return lambda: ("SKIP", f"{why}: needs two real uids ({what}); the user's S6.4u")


def main():
    if ARGS == ["--ids-baseline"]:
        sys.stdout.write(ids_baseline())
        return
    if ARGS == ["--pathguard-baseline"]:
        sys.stdout.write(json.dumps(pathguard_blocks(TREE), indent=1, sort_keys=True) + "\n")
        return
    print(f"python {sys.version.split()[0]} {sys.executable}; tree {'this one' if TREE == SOURCE else TREE}")
    print(f"declared M {DECLARED_M}", flush=True)
    with tempfile.TemporaryDirectory(prefix="open56-") as t:
        base = Path(t).resolve()
        sub = [0]

        def b(name):
            sub[0] += 1
            d = base / f"{sub[0]:02d}_{name}"
            d.mkdir()
            return d
        check("B.C-1.new-g5-refused", lambda: t_c1_new(b("c1n")))
        check("B.C-1.verify-warns", lambda: t_c1_verify(b("c1v")))
        check("B.C-2.m0-strict", lambda: t_c2(b("c2")))
        check("B.C-3.naive-seal", lambda: t_c3(b("c3")))
        check("B.C-4.true-clause", lambda: t_c4(b("c4")))
        check("B.C-5.total-line", lambda: t_c5(b("c5")))
        check("B.C-6.fixed-m", lambda: t_c6(b("c6")))
        check("B.C-7.cache", lambda: t_c7(b("c7")))
        check("B.O9-5.b4b", lambda: t_o95(b("o95")))
        ib = b("inst")
        check("B.A-1.docs-en", lambda: t_a1(ib, "en"))
        check("B.A-1.docs-it", lambda: t_a1(ib, "it"))
        check("C.A-2.control", lambda: t_a2(b("a2"), "control"))
        for k in ("jury", "check", "block", "ext", "agensi"):
            check(f"B.A-2.{k}", lambda k=k: t_a2(b("a2"), k))
        check("B.O-1.dry-run", lambda: t_o1_dry(ib))
        check("B.O-1.lane-netns", lambda: t_o1_lane(b("o1l")))
        check("S.O-1.agent-launch", skip_two_uid("the daily launch as swarmer-agent, its own Chrome profile"))
        check("B.O-2.one-commit", lambda: t_o2_one(b("o2a")))
        check("B.O-2.waits", lambda: t_o2_wait(b("o2w")))
        check("B.O-2.git-old", lambda: t_o2_git(b("o2g")))
        check("B.O-2.cli", lambda: t_o2_cli(ib))
        check("B.O-3.approve", lambda: t_o3_approve(b("o3")))
        check("B.O-3.refusals", lambda: t_o3_refuse(b("o3r")))
        check("B.O-3.uid-split", lambda: t_o3_split(b("o3s")))
        check("B.O-5.page", lambda: t_o5(b("o5")))
        check("B.O-6.trust-root", lambda: t_o6(b("o6")))
        check("B.O-7.pin-loop", lambda: t_o7_pins(b("o7")))
        check("B.O-7.not-distributed", lambda: t_o7_dist(ib))
        check("S.O-7.real-run", skip_two_uid("H-003 R2-R19 and the H004 section at two uids, S6.0u/S6.4u"))
        check("B.O-8.apparmor-skip", lambda: t_o8(b("o8")))
        check("B.O9-2a-4b.plan", lambda: t_o92a(ib))
        check("C.O9-2b.pathguard", lambda: t_o92b(b("o92b")))
        check("B.O9-3.k115-docs", lambda: t_o93(b("o93")))
        check("C.O9-4a.cache-mode", lambda: t_o94a(b("o94")))
        check("B.O9-8-9.owner-bytes", lambda: t_o98(b("o98")))
        check("S.O9.two-uid", skip_two_uid("O9-2 (b), O9-4 (c), O9-7: EACCES for swarmer-agent"))
        check("B.O-10.admits", lambda: t_o10_admits(b("o10")))
        check("B.O-10.nul", lambda: t_o10_nul(b("o10n")))
        check("B.T9.default-user", lambda: t_t9_default(b("t9d")))
        check("B.T9.rank", lambda: t_t9_rank(b("t9r")))
        check("B.T9.agent-refused", lambda: t_t9_agent(b("t9a")))
        check("C.IDS.ast", lambda: t_ids(b("ids")))
        check("C.CLEAN.no-pycache", lambda: verdict(not [p for p in TREE.rglob("__pycache__")],
                                                    f"{[str(p) for p in TREE.rglob('__pycache__')][:3]}"))
    for d in _SHIM:
        shutil.rmtree(d, ignore_errors=True)
    if len(results) != DECLARED_M:   # the M printed is the M declared; a drop is an ERROR, never a smaller M
        check("C.M.declared", lambda: ("ERROR", f"{len(results)} checks ran, {DECLARED_M} declared"))
    n = {s: sum(1 for r in results if r[1] == s) for s in ("PASS", "FAIL", "ERROR", "SKIP")}
    print(f"\n{n['PASS']}/{max(len(results), DECLARED_M)} checks passed; FAIL {n['FAIL']}, ERROR {n['ERROR']}, SKIP {n['SKIP']}")
    sys.exit(1 if n["FAIL"] or n["ERROR"] else 0)


if __name__ == "__main__":
    main()
