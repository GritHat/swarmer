#!/usr/bin/env python3
"""6.0 non-author suite (lane L6): one or more checks per row of 6.0, written from INTERFACES.md, ITEM_SPECS.md,
THREAT_MODEL.md and the user's records, not from the lanes' tests. python3 -I -B tests/test_open60.py
[--engine-tree DIR] [--only TEXT]. DIR: another source tree (5.6.1, or a mutant, for the bite); TEXT: the groups whose name has it.
One line per check: `<row>.<name> PASS|FAIL|ERROR|SKIP <detail>`; last line `N/M checks passed; FAIL f, ERROR e, SKIP k`.
The old versions are real: 5.0 is tests/fixtures/swarmer-5.0.sh; 5.4.0 and 5.6.1 are read from tests/fixtures/r60/ or from
the tags of the repository, and their checks are SKIP where neither is there. Every child reads the owner store of an
absent fixture folder, never the host's. Exit 1 if a check is FAIL or ERROR."""
import atexit
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
sys.dont_write_bytecode = True
sys.path.append(str(HERE))
import _pyshim as PY  # noqa: E402


def option(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv[1:] else default


TREE = Path(option("--engine-tree", SOURCE)).resolve()
ONLY = option("--only", "")
DECLARED = 188
FLOOR = sys.version_info >= (3, 10)            # checks.py needs it
BASE = Path(tempfile.mkdtemp(prefix="open60-")).resolve()
atexit.register(shutil.rmtree, str(BASE), True)
OB = BASE / "absent-owner"
ENG = TREE / "engine" / "swarmer.py"
results = []


class Skip(Exception):
    pass


def show(cid, state, detail=""):
    results.append((cid, state))
    print(f"{cid} {state} {' '.join(str(detail).split())[:420]}", flush=True)


def check(cid, ok, detail=""):
    show(cid, "PASS" if ok else "FAIL", "" if ok else detail)


def group(name, n, fn):
    """Runs fn(folder), which gives `n` checks: those it does not reach are SKIP (Skip) or ERROR (anything else)."""
    if ONLY and ONLY not in name:
        return
    before = len(results)
    d = BASE / name
    d.mkdir()
    state, why = "ERROR", "fewer checks than declared"
    try:
        fn(d)
    except Skip as e:
        state, why = "SKIP", str(e)
    except Exception as e:  # noqa: BLE001
        state, why = "ERROR", f"{type(e).__name__}: {e}"
    for k in range(len(results) - before, n):
        show(f"{name}.{k + 1}-of-{n}", state, why)
    if len(results) - before > n:
        show(f"{name}.count", "ERROR", f"more than {n} checks")
    shutil.rmtree(d, ignore_errors=True)


# --- running things ---

def env():
    e = PY.env({k: v for k, v in os.environ.items() if not k.startswith(("SWARMER_", "SCIAME_"))}, owner_base=OB)
    e.update(GIT_CEILING_DIRECTORIES=str(BASE), GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
             PYTHONDONTWRITEBYTECODE="1", GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@x", GIT_COMMITTER_NAME="t",
             GIT_COMMITTER_EMAIL="t@x")
    return e


def sh(argv, cwd=None):
    r = subprocess.run([str(x) for x in argv], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                       cwd=str(cwd or BASE), env=env())
    return r.returncode, r.stdout.decode("utf-8", "replace")


def py(*a, cwd=None):
    return sh([*PY.boot(OB), *a], cwd)


def must(got):
    if got[0] != 0:
        raise RuntimeError(f"a step of the fixture gave rc {got[0]}: {got[1][-400:]}")
    return got[1]


def up(r, *a):
    return py(ENG, "update", "--from", TREE, "--root", r, *a)


def back(r, *a):
    return py(ENG, "restore", "--from", TREE, "--root", r, *a)


def snap(root, times=False):
    """{path: (kind, mode, sha256 or target[, inode, time of writing])} of everything under root but .git."""
    out = {}
    for top, dirs, files in os.walk(str(root)):
        dirs[:] = sorted(d for d in dirs if d not in ("__pycache__", ".git"))
        for n in dirs + files:
            p = os.path.join(top, n)
            st = os.lstat(p)
            if stat.S_ISLNK(st.st_mode):
                v = ("link", 0, os.readlink(p))
            elif stat.S_ISDIR(st.st_mode):
                v = ("dir", stat.S_IMODE(st.st_mode), "")
            else:
                with open(p, "rb") as f:
                    v = ("file", stat.S_IMODE(st.st_mode), hashlib.sha256(f.read()).hexdigest())
                v += (st.st_ino, st.st_mtime_ns) if times else ()
            out[os.path.relpath(p, str(root))] = v
    return out


def diff(a, b):
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def put(p, text, mode=None):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    if mode is not None:
        p.chmod(mode)
    return p


def refuses(cid, r, run, *says):
    """run() gives rc 1, says every text, no traceback, and changes nothing under r, not even a time."""
    a = snap(r, True)
    rc, out = run()
    ch = diff(a, snap(r, True))
    miss = [s for s in says if s not in out]
    check(cid, rc == 1 and not miss and not ch and "Traceback" not in out, f"rc {rc}; not said {miss}; changed {ch[:4]} | {out[-300:]}")
    return out


# --- the old versions ---

def bundle(v):
    p = HERE / "fixtures" / ("swarmer-5.0.sh" if v == "5.0" else f"r60/swarmer-{v}.sh")
    if p.is_file():
        return p
    q = BASE / f"swarmer-{v}.sh"
    if not q.is_file():
        g = subprocess.run(["git", "-C", str(SOURCE), "show", f"v{v}:swarmer.sh"], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, env=dict(env(), GIT_CEILING_DIRECTORIES=str(SOURCE.parent)))
        if g.returncode != 0 or v == "5.0":
            raise Skip(f"the {v} bundle is neither in tests/fixtures nor in a tag of the repository")
        q.write_bytes(g.stdout)
    return q


_MADE = {}


def old(v, lang, dest, targets="claude"):
    """A fresh installation of the real version `v`, copied to dest."""
    key = (v, lang, targets)
    if key not in _MADE:
        b, r = bundle(v), BASE / f"old-{v}-{lang}-{targets.count(',')}"
        r.mkdir()
        must(sh(["bash", b, "-C", r, "install", "--language", lang] + ([] if v == "5.0" else ["--targets", targets])))
        _MADE[key] = r
    shutil.copytree(str(_MADE[key]), str(dest), symlinks=True)
    return Path(dest)


def fresh(dest, lang="en", *a):
    dest.mkdir(parents=True)
    must(py(ENG, "install", "--from", TREE, "--root", dest, "--language", lang, "--targets", "claude", *a))
    return dest


def renames():
    """{5.x id: 6.0 id} of the roles, from the database of the tree under test alone."""
    d = json.loads((TREE / "db" / "professionals.json").read_text(encoding="utf-8"))
    return {f: v["id"] for v in d["entries"] for f in v.get("former", [])}


NOW = renames()
OWN = "---\nname: x\ndescription: of the project\n---\nTEXT-OF-THE-PROJECT\n"
CARD = "# Cards\n\n### 1. Of the project — `{}`\n\n- **In short:** a card of the project.\n\nCARD-OF-THE-PROJECT.\n"


def local_file(r, folder):
    return next((r / folder / x / y for x, y in (("local", "AGENTS.md"), ("locale", "AGENTI.md"))
                 if (r / folder / x).is_dir()), r / folder / "local" / "AGENTS.md")


# --- M6, M9, J4, M2, J7: there and back ---

def round_trip(v, lang, targets):
    def fn(d):
        r = d / "progetto così, à é"
        old(v, lang, r, targets)
        folder = "swarmer" if (r / "swarmer").is_dir() else "sciame"
        put(r / ".claude/agents/my own.md", OWN, 0o600)
        (r / ".claude/agents/empty one").mkdir()
        (r / folder / "db" / "empty").mkdir(mode=0o700)
        put(local_file(r, folder), CARD.format(("sciame" if lang == "it" else "swarmer") + "-house-rule"), 0o640)
        put(r / "CLAUDE.md", "# Il mio progetto\n\nperché sì\n", 0o664)
        must(sh(["bash", r / folder / "swarmer.sh", "regenerate"], r))
        for a in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x"]):
            must(sh(["git", *a], r))
        t0, t0t = snap(r), snap(r, True)
        mine = [".claude/agents/my own.md", ".claude/agents/empty one", "CLAUDE.md", f"{folder}/db/empty",
                local_file(r, folder).relative_to(r).as_posix()]
        rc, out = up(r, "--dry-run")
        ch = diff(t0t, snap(r, True))
        check(f"M9.dry-run.{v}.{lang}", rc == 0 and not ch and "Traceback" not in out, f"rc {rc} changed {ch[:4]} {out[-200:]}")
        rc, out = up(r)
        t1 = snap(r)
        live = [k for k in t1 if ".before-6.0/" not in k]
        names = {re.sub(r"^(swarmer|sciame)-", "", Path(k).stem) for k in live if "/agents/" in k and k[0] == "."}
        moved = [k for k in mine if t1.get(k) != t0[k]]
        check(f"M9.update.{v}.{lang}", rc == 0 and not names & set(NOW) and set(NOW.values()) <= names and not moved,
              f"rc {rc} 5.x names {sorted(names & set(NOW))[:3]} missing {sorted(set(NOW.values()) - names)[:3]} moved {moved} {out[-200:]}")
        a = snap(r, True)
        rc, out = up(r)
        ch = diff(a, snap(r, True))
        check(f"M9.again.{v}.{lang}", rc == 0 and not ch, f"rc {rc} changed {ch[:5]} {out[-200:]}")
        rc, out = back(r, "--dry-run")
        ch = diff(a, snap(r, True))
        check(f"M6.dry-run.{v}.{lang}", rc == 0 and not ch, f"rc {rc} changed {ch[:4]} {out[-200:]}")
        rc, out = back(r)
        ch = diff(t0, snap(r))
        dirty = sh(["git", "status", "--porcelain"], r)[1].strip()
        check(f"J4.restore.{v}.{lang}", rc == 0 and not ch and not dirty, f"rc {rc} differs from T0 {ch[:5]} git {dirty[:80]} {out[-200:]}")
        refuses(f"M6.twice.{v}.{lang}", r, lambda: back(r), "MIGRATION_6.0.json")
        rc, out = up(r)
        t2, drop = snap(r), f"{folder}/MIGRATION_6.0.json"   # it has its time
        t1.pop(drop, None), t2.pop(drop, None)
        check(f"M9.after-restore.{v}.{lang}", rc == 0 and t1 == t2, f"rc {rc} {diff(t1, t2)[:5]} {out[-200:]}")
    return fn


def m2_j7(d):
    r = fresh(d / "p")
    f = json.loads((r / "swarmer/FACTORY.json").read_text(encoding="utf-8"))
    check("M2.requires", f.get("requires") == ">=6.0", f"requires {f.get('requires')!r}")
    bad = [k for k in snap(r) if "before-6.0" in k or "MIGRATION_6.0" in k]
    check("M9.fresh", not bad and set(NOW.values()) and not any((r / f".claude/agents/swarmer-{x}.md").exists() for x in NOW), bad)
    for v in ("5.4.0", "5.6.1"):
        refuses(f"J7.update.{v}", r, lambda: sh(["bash", bundle(v), "-C", r, "update"]), "6.0")
    refuses("J7.install.5.6.1", r, lambda: sh(["bash", bundle("5.6.1"), "-C", r, "install"]), "6.0")


def changed_between(d):
    """INTERFACES §5: with «done», restore refuses if any path of `after` differs."""
    base = old("5.6.1", "en", d / "base")
    put(base / "swarmer/local/AGENTS.md", CARD.format("swarmer-house-rule"))
    must(sh(["bash", base / "swarmer/swarmer.sh", "regenerate"], base))
    t0 = snap(base)
    must(up(base))

    def case(n):
        shutil.copytree(str(base), str(d / n), symlinks=True)
        return d / n
    r = case("card")
    put(r / "swarmer/local/AGENTS.md", CARD.format("swarmer-house-rule") + "\nmore\n")
    refuses("M6.changed.card", r, lambda: back(r), "swarmer/local/AGENTS.md")
    r = case("agent")
    with open(str(r / ".claude/agents/swarmer-arbiter.md"), "a", encoding="utf-8") as f:
        f.write("mine\n")
    refuses("M6.changed.agent", r, lambda: back(r), ".claude/agents/swarmer-arbiter.md")
    r = case("gone")
    (r / ".claude/agents/swarmer-tester.md").unlink()
    refuses("M6.changed.deleted", r, lambda: back(r), ".claude/agents/swarmer-tester.md")
    r = case("added")
    put(r / ".claude/agents/late.md", OWN)
    (r / ".claude/agents/late folder").mkdir()
    rc, out = back(r)
    ch = diff(t0, snap(r))
    check("M6.changed.new-file", rc == 0 and ch == [".claude/agents/late folder", ".claude/agents/late.md"]
          and ".claude/agents/late.md" in out, f"rc {rc} {ch[:5]} {out[-200:]}")
    r = case("point")
    p = next(x for x in (r / "swarmer.before-6.0").rglob("convene.py"))
    p.write_bytes(p.read_bytes() + b"\n")
    refuses("M6.damaged-point", r, lambda: back(r), "convene.py")
    r = case("work")
    must(py(r / "swarmer/convene.py", "prepare", "--name", "late", "--strategy", "single", "--profile", "code",
            "--question", "q", cwd=r))
    st = snap(r / ".swarmer")
    rc, out = back(r)
    ch = [k for k in diff(st, snap(r / ".swarmer")) if k != "config.json"]
    check("M6.born60", rc == 0 and not ch and "-late" in out and "6.0" in out, f"rc {rc} {ch[:4]} {out[-250:]}")


def odd_states(d):
    r = old("5.6.1", "en", d / "readonly")
    t0 = snap(r)
    a = r / ".claude/agents"
    mode = stat.S_IMODE(a.stat().st_mode)
    a.chmod(0o555)
    try:
        rc, out = up(r)
        between = [k for k in diff(t0, snap(r)) if k != ".claude/agents"]
        rc2, out2 = back(r) if between else (0, "")
        a.chmod(mode)
        ch = diff(t0, snap(r))
        check("D5.read-only-folder", rc == 1 and not between and not ch and ".claude/agents/" in out and "Traceback" not in out, out[-300:])
        check("M6.read-only-folder", "Traceback" not in out + out2 and (rc == 0 or not ch), f"update rc {rc} left {len(between)} changed paths; "
              f"restore rc {rc2}; still different {ch[:4]} | {out[-160:]} | {out2[-160:]}")
    finally:
        a.chmod(mode)
    r = old("5.6.1", "en", d / "link")
    canary = put(d / "outside.md", "CANARY-OUTSIDE\n")
    (r / "CLAUDE.md").symlink_to(canary)
    refuses("M9.link", r, lambda: up(r), "CLAUDE.md")
    r = old("5.6.1", "en", d / "planted")
    put(r / "swarmer.before-6.0/swarmer/engine/convene.py", "raise SystemExit('PLANT')\n")
    refuses("M9.planted-point", r, lambda: up(r), "swarmer.before-6.0")
    r = old("5.6.1", "en", d / "locked")
    import fcntl
    fd = os.open(str(r), os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        refuses("M9.locked", r, lambda: up(r))
    finally:
        os.close(fd)


# --- K1, R-1, R-2, J5: the project's files under a name of a role ---

def own_names(d):
    r = old("5.6.1", "en", d / "former")
    put(r / ".claude/agents/swarmer-arbitro.md", OWN)
    must(sh(["bash", r / "swarmer/swarmer.sh", "regenerate"], r))
    put(r / ".claude/agents/sciame-logico.md", OWN)
    refuses("K1.agent", r, lambda: up(r), "swarmer-arbitro.md", "swarmer-arbiter", "sciame-logico.md", "sciame-logician")
    (r / ".claude/agents/sciame-logico.md").unlink()
    (r / ".claude/agents/swarmer-arbitro.md").rename(r / ".claude/agents/swarmer-arbiter.md")
    rc, out = up(r)
    must((rc, out))
    must(py(r / "swarmer/engine/swarmer.py", "--swarm", r / "swarmer", "regenerate", cwd=r))
    kept = (r / ".claude/agents/swarmer-arbiter.md").read_text(encoding="utf-8")
    check("R-1.agent-kept", kept == OWN and not (r / ".claude/agents/swarmer-arbitro.md").exists(), kept[:80])
    r = old("5.6.1", "en", d / "new")
    put(r / ".claude/agents/swarmer-planner.md", OWN)
    refuses("K1.new-id", r, lambda: up(r), "swarmer-planner.md", "pianificatore")
    r = old("5.6.1", "en", d / "card")
    f = put(r / "swarmer/local/AGENTS.md", CARD.format("swarmer-arbitro"))
    must(sh(["bash", r / "swarmer/swarmer.sh", "regenerate"], r))
    refuses("K1.card", r, lambda: up(r), "swarmer-arbitro", "swarmer-arbiter")
    f.write_text(CARD.format("swarmer-arbiter"), encoding="utf-8")
    rc, out = up(r)
    got = r / ".claude/agents/swarmer-arbiter.md"
    got = got.read_text(encoding="utf-8") if got.is_file() else ""
    check("R-1.card-kept", rc == 0 and "CARD-OF-THE-PROJECT" in got and not (r / ".claude/agents/swarmer-arbitro.md").exists(), f"rc {rc} {out[-200:]}")
    r = fresh(d / "r2")
    f = put(r / "swarmer/local/AGENTS.md", CARD.format("swarmer-arbitro"))
    refuses("R-2.card", r, lambda: py(r / "swarmer/engine/swarmer.py", "--swarm", r / "swarmer", "regenerate", cwd=r),
            "swarmer-arbitro", "swarmer-arbiter")
    f.unlink()
    e = put(d / "entry.json", json.dumps({"id": "arbitro", "type": "professional", "core": "decision", "texts": {
        "en": {"name": "Mine", "short": "a trial entry.", "keywords": ["trial"], "body": "**Mission.** Try.\n"}}}))
    refuses("R-2.approve", r, lambda: py(r / "swarmer/engine/swarmer.py", "--swarm", r / "swarmer", "approve", e, cwd=r), "arbiter")
    r = old("5.6.1", "en", d / "j5")
    ids = sorted(NOW)[:12] + [f"own-{k}" for k in range(15)]
    for x in ids:
        put(r / f".claude/agents/{x}.md", OWN)
    was = {k: v for k, v in snap(r).items() if Path(k).stem in ids}
    rc, out = up(r)
    check("J5.no-prefix", rc == 0 and {k: v for k, v in snap(r).items() if k in was} == was and len(was) == 27, f"rc {rc} {len(was)} {out[-200:]}")


FULL = """import runpy, sys
sys.path.insert(0, sys.argv[1])
import migrate as M
real, left = M.put, [int(sys.argv[2])]


def put(base, rel, *a, **k):
    left[0] -= 0 if ".before-6.0" in str(base) else 1
    if left[0] == 0:
        raise OSError(28, "No space left on device")
    return real(base, rel, *a, **k)


M.put = put
sys.argv = sys.argv[3:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def disk_full(d):
    """D5 of S60.1: a system error after the first write names the way back, in update and in restore; and that way works."""
    drv = put(d / "full.py", FULL)
    r = old("5.6.1", "en", d / "p")
    t0 = snap(r)
    rc, out = py(drv, TREE / "engine", 60, ENG, "update", "--from", TREE, "--root", r)
    half = [k for k in diff(t0, snap(r)) if not k.startswith("swarmer.before-6.0")]
    check("D5.update-stopped", rc == 1 and len(half) > 20 and "No space left" in out and "swarmer.sh restore" in out and "Traceback" not in out,
          f"rc {rc}, {len(half)} changed | {out[-300:]}")
    rc, out = py(drv, TREE / "engine", 1, ENG, "restore", "--from", TREE, "--root", r)
    check("D5.restore-stopped", rc == 1 and "No space left" in out and "run it again" in out and "Traceback" not in out, f"rc {rc} | {out[-300:]}")
    rc, out = back(r)
    check("D5.restore-again", rc == 0 and not diff(t0, snap(r)), f"rc {rc} {diff(t0, snap(r))[:4]} | {out[-300:]}")


STOP = """import errno, os, runpy, sys
sys.path.insert(0, sys.argv[1])
import migrate as M
how, fn, name, nth, arg = sys.argv[2:7]
left = [int(nth)]


def at(real, me):
    def f(base, rel, *a, **k):
        if fn == me and not any(x in str(base) for x in (".before-6.0", ".saved-6.0")) and (not name or os.path.basename(str(rel)) == name):
            left[0] -= 1
            if left[0] == 0:
                if how == "error":
                    raise OSError(getattr(errno, arg), os.strerror(getattr(errno, arg)))
                if how == "limit":
                    import resource
                    resource.setrlimit(resource.RLIMIT_FSIZE, (int(arg), int(arg)))
                for x in arg.split("|") if how == "edit" else []:
                    with open(x, "a", encoding="utf-8") as g:
                        g.write("EDIT-OF-THE-USER " + os.path.basename(x) + "\\n")
        return real(base, rel, *a, **k)
    return f


M.put, M.drop = at(M.put, "put"), at(M.drop, "drop")
sys.argv = sys.argv[7:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def stopped(d, r, command, how, fn, name, nth, arg):
    """`update` or `restore` of r, with an error, a file size limit or an edit of the user at the nth put or drop of `name`."""
    drv = d / "stop.py"
    if not drv.is_file():
        put(drv, STOP)
    return py(drv, TREE / "engine", how, fn, name, nth, arg, ENG, command, "--from", TREE, "--root", r)


def way(out):
    """The last command that goes back, as printed."""
    m = re.findall(r"bash \S*(?:swarmer|sciame)\.sh (?:restore|ripristina)", out)
    return m[-1] if m else None


def go_back(r, out):
    """Runs the printed command unedited, in the project: (rc, output)."""
    cmd = way(out)
    return sh(["bash", "-c", cmd], r) if cmd else (None, "NO COMMAND | " + out[-200:])


def flips(r):
    return [k for k in snap(r) if ".swarmer-flip-" in k]


def stops(lang):
    """Criterion 2, H-001: EACCES, EIO, ENOSPC and a real short write at the edges of the writes; then the printed text."""
    def fn(d):
        base = old("5.6.1", lang, d / "base")
        t0 = snap(base)
        done = d / "done"
        shutil.copytree(str(base), str(done), symlinks=True)
        must(up(done))
        J = "MIGRATION_6.0.json"
        for command, src, points in (
                ("update", base, (("put", J, 1), ("put", "swarmer.sh", 1), ("put", "", 60), ("drop", "", 3), ("put", J, 2))),
                ("restore", done, (("put", J, 1), ("put", "", 40), ("put", "swarmer.sh", 1), ("drop", J, 1)))):
            bad = []
            for i, (what, name, nth) in enumerate(points):
                for e in ("EACCES", "EIO", "ENOSPC") if name else ("EACCES", "EIO", "ENOSPC")[i % 3:][:1]:
                    r = d / "p"
                    shutil.copytree(str(src), str(r), symlinks=True)
                    rc, out = stopped(d, r, command, "error", what, name, nth, e)
                    whole = command == "update" and not diff(t0, snap(r))      # stopped before its first change
                    rc2, out2 = (0, "") if whole else go_back(r, out)
                    ch = diff(t0, snap(r))
                    if rc != 1 or "Traceback" in out + out2 or rc2 != 0 or ch or flips(r):
                        bad.append((what, name, nth, e, rc, rc2, ch[:2], out2[-90:]))
                    shutil.rmtree(str(r))
            check(f"H-024.errors.{command}.{lang}", not bad, bad)
        r = d / "short"
        shutil.copytree(str(base), str(r), symlinks=True)
        rc, out = stopped(d, r, "update", "limit", "put", "swarmer.sh", 1, 2000000)
        left = flips(r)
        rc2, out2 = go_back(r, out)
        check(f"H-024.short-write.{lang}", rc == 1 and not left and rc2 == 0 and not diff(t0, snap(r)), f"rc {rc}, {rc2}; left {left} {diff(t0, snap(r))[:3]} | {out[-150:]} | {out2[-150:]}")
    return fn


def edits(lang):
    """U-3ed1fce62d6d: what the user writes while a migration is not finished is in a named copy after `restore`, and the
    rest is as before."""
    def fn(d):
        pre, folder = ("sciame", "sciame") if lang == "it" else ("swarmer", "swarmer")
        base = old("5.6.1", lang, d / "base")
        put(base / ".claude/agents/my-helper.md", OWN)
        put(base / "CLAUDE.md", "# Mine\n")
        card = put(local_file(base, folder), CARD.format(pre + "-house-rule")).relative_to(base).as_posix()
        must(sh(["bash", base / folder / "swarmer.sh", "regenerate"], base))
        t0 = snap(base)
        done = d / "done"
        shutil.copytree(str(base), str(done), symlinks=True)
        must(up(done))
        helper, written = ".claude/agents/my-helper.md", f".claude/agents/{pre}-tester.md"

        def case(n, src=base):
            shutil.copytree(str(src), str(d / n), symlinks=True)
            return d / n

        def kept(r, out, *rels):
            """[] when the text of each path is in a named copy of that path and only in copies (5.x generates files from a card), no name of a copy is one a tool loads, and the rest is T0."""
            now, bad = snap(r), []
            for rel in rels:
                has = [k for k in now if now[k][0] == "file" and ("EDIT-OF-THE-USER " + os.path.basename(rel)).encode() in (r / k).read_bytes()]
                if not all(".saved-6.0/" in k for k in has) or not any(x.startswith(rel + ":") and k in x for k in has for x in out.splitlines()):
                    bad.append((rel, has))
            for k, v in now.items():
                if k.split("/")[0].endswith(".saved-6.0") and (v[1] != (0o600 if v[0] == "file" else v[1]) or any(
                        x.startswith(".") for x in k.split("/")) or k.lower().endswith((".md", ".toml", ".json", ".bak"))):
                    bad.append((k, v))
            return bad + [k for k in diff(t0, now) if not k.split("/")[0].endswith(".saved-6.0")][:4] + flips(r)

        def write(r, *rels):
            for rel in rels:
                with open(str(r / rel), "a", encoding="utf-8") as g:
                    g.write("EDIT-OF-THE-USER " + os.path.basename(rel) + "\n")
        r = case("stopped")                                          # H-005
        rc, out = stopped(d, r, "update", "error", "put", "", 60, "ENOSPC")
        mine = [helper, "CLAUDE.md", card, written]
        write(r, *mine)
        rc2, out2 = go_back(r, out)
        bad = kept(r, out2, *mine)
        check(f"H-027.after-a-stop.{lang}", rc == 1 and rc2 == 0 and not bad, f"rc {rc}, {rc2} {bad[:4]} | {out2[-200:]}")
        r = case("window")                                           # H-006
        rc, out = stopped(d, r, "update", "error", "put", "swarmer.sh", 1, "ENOSPC")
        write(r, card)
        rc1, _ = sh(["bash", r / folder / "swarmer.sh", "regenerate"], r)
        rc2, out2 = go_back(r, out)
        bad = kept(r, out2, card)
        check(f"H-027.work-of-5.6.1.{lang}", (rc, rc1, rc2) == (1, 0, 0) and not bad, f"rc {rc}, {rc1}, {rc2} {bad[:4]} | {out2[-200:]}")
        r = case("during")                                           # H-007, H-008
        rc, out = stopped(d, r, "update", "edit", "put", "swarmer.sh", 1, f"{r / helper}|{r / written}")
        there = b"EDIT-OF-THE-USER" in (r / written).read_bytes()
        rc2, out2 = go_back(r, out)
        bad = kept(r, out2, helper, written)
        check(f"H-028.during-update.{lang}", rc == 1 and written in out and there and rc2 == 0 and not bad, f"rc {rc}, {rc2} {bad[:4]} | {out[-200:]}")
        r = case("to-come", done)                                    # H-031
        rc, out = stopped(d, r, "restore", "edit", "put", "", 3, f"{r / written}|{r / helper}")
        bad = kept(r, out, written, helper)
        r = case("back", done)
        rc2, out2 = stopped(d, r, "restore", "edit", "put", "swarmer.sh", 1, f"{r / written}|{r / helper}")
        bad += kept(r, out2, written, helper)
        check(f"H-031.during-restore.{lang}", rc == 0 and rc2 == 0 and not bad, f"rc {rc}, {rc2} {bad[:4]} | {out[-200:]} | {out2[-200:]}")
    return fn


def edges(d):
    """The edges of the way back: a name too long for the saved copy, a file of the user that has the name of the second
    script, the swarm folder as the source of `restore`, a folder in the place of a file."""
    sc = "swarmer/MIGRATION_6.0.swarmer.sh"
    base = old("5.6.1", "en", d / "base")
    longs = [".claude/agents/" + "m" * 242 + ".md", ".claude/agents/" + "\u30a8" * 80 + "abcd.md"]
    for x in longs:
        put(base / x, OWN)
    t0 = snap(base)
    done = d / "done"
    shutil.copytree(str(base), str(done), symlinks=True)
    must(up(done))

    def case(n, src=base):
        shutil.copytree(str(src), str(d / n), symlinks=True)
        return d / n

    def rest(r, t=t0):
        return [k for k in diff(t, snap(r)) if ".saved-6.0" not in k.split("/")[0]]

    def holding(r, text):
        return sorted(k for k, v in snap(r).items() if v[0] == "file" and text in (r / k).read_bytes())
    r = case("long")
    bad, seen = [], []
    for turn in (1, 2):                                               # the second time over copies that the user changed
        stopped(d, r, "update", "error", "put", "", 60, "ENOSPC")
        for x in longs:
            put(r / x, "LONG-TEXT\n")
        rc, out = go_back(r, out="bash swarmer/MIGRATION_6.0.swarmer.sh restore")
        has = [k for k in holding(r, b"LONG-TEXT") if k not in seen]
        if rc or rest(r) or len(has) != 2 or not all(k.startswith("swarmer.saved-6.0/") and k in out for k in has):
            bad.append((turn, rc, rest(r)[:2], [k[-30:] for k in has], out[-150:]))
        for k in has:
            put(r / k, f"NOTES-{turn}\n")
        seen += has
    check("H-024.long-name", not bad and len(holding(r, b"NOTES-1")) == 2 and "do not commit" in out, bad)
    r = case("mine")
    put(r / sc, "MY-OWN-FILE\n")
    refuses("H-024.second-script.update", r, lambda: up(r), sc)
    r = case("mine-later", done)
    put(r / sc, "MY-OWN-FILE\n")
    b = snap(r, True)
    rc, out = up(r)
    ch = diff(b, snap(r, True))
    rc2, out2 = back(r)
    ch2 = diff(b, snap(r, True))
    with contextlib.suppress(OSError):
        (r / sc).unlink()
    rc3, out3 = back(r)
    check("H-024.second-script.finished", (rc, rc2, rc3) == (0, 1, 0) and not ch and not ch2 and sc in out2 and not rest(r),
          f"rc {rc}, {rc2}, {rc3} {ch[:3]} {ch2[:3]} {rest(r)[:3]} | {out2[-200:]}")
    r = case("mine-meanwhile")
    stopped(d, r, "update", "error", "put", "", 60, "ENOSPC")
    put(r / sc, "MY-OWN-FILE\n")
    named = way(up(r)[1])
    rc, out = back(r)
    has = holding(r, b"MY-OWN-FILE")
    check("H-024.second-script.meanwhile", rc == 0 and sc not in str(named) and len(has) == 1 and ".saved-6.0/" in has[0] and has[0] in out
          and not rest(r), f"rc {rc}, names {named}, in {has} {rest(r)[:3]} | {out[-200:]}")
    r = case("own-script")
    with open(str(r / "swarmer/swarmer.sh"), "a", encoding="utf-8") as g:
        g.write("# a line of the project\n")
    t1 = snap(r)
    must(up(r))
    bad = []
    for n in ("put", "", 100), ("drop", "", 1), ("drop", "MIGRATION_6.0.json", 1):
        q = case(f"own-{n[0]}-{n[2]}{n[1]}", r)
        was = (q / sc).read_bytes()
        rc, out = py(d / "stop.py", TREE / "engine", "error", *n, "EACCES", ENG, "restore", "--from", q / "swarmer", "--root", q, "--yes")
        kept = (q / sc).is_file() and (q / sc).read_bytes() == was
        rc2, out2 = sh(["bash", "-c", (way(out) or "false") + " --yes"], q)
        if rc != 1 or not kept or rc2 or rest(q, t1):
            bad.append((n, rc, kept, rc2, rest(q, t1)[:2], out2[-120:]))
    check("H-024.source-is-the-swarm", not bad, bad)
    r = case("folder")
    stopped(d, r, "update", "error", "put", "", 60, "ENOSPC")
    x = ".claude/agents/swarmer-tester.md"
    (r / x).unlink()
    put(r / x / "note.txt", "MINE\n")
    b = snap(r, True)
    rc, out = back(r)
    ch = diff(b, snap(r, True))
    os.rename(str(r / x), str(d / "aside"))
    rc2, out2 = back(r)
    check("H-024.folder-for-a-file", rc == 1 and not ch and f"{x} is a folder" in out and "move it out" in out and rc2 == 0 and not rest(r),
          f"rc {rc}, {rc2} {ch[:3]} {rest(r)[:3]} | {out[-250:]} | {out2[-100:]}")
    # no script of the project has `restore`: the message says so, and the swarmer.sh of 6.0 does it
    bad = []
    for n, src, cmd, stop in (("journal", base, "update", ("put", "swarmer.sh", 1)), ("last", done, "restore", ("drop", "MIGRATION_6.0.json", 1))):
        for text in (None, "MY-OWN-FILE\n", ""):                         # one line more, another text, no file
            r = case(f"{n}-{len(bad)}-{text and len(text)}", src)
            rc, out = stopped(d, r, cmd, "error", *stop, "EACCES")
            first = way(out)
            if text == "":
                (r / sc).unlink()
            else:
                put(r / sc, text or (r / sc).read_text(encoding="utf-8") + "# mine\n")
            out = up(r)[1]
            rc2, out2 = back(r)
            if rc != 1 or sc not in str(first) or way(out) or f"-C {r} restore" not in out or rc2 or rest(r) or (text != "" and "is saved in" not in out2):
                bad.append((n, text, rc, first, way(out), rc2, rest(r)[:2], out[-200:]))
    check("H-024.no-script-left", not bad, bad)
    r = case("own-gone")
    with open(str(r / "swarmer/swarmer.sh"), "a", encoding="utf-8") as g:
        g.write("# a line of the project\n")
    t1 = snap(r)
    must(up(r))
    (r / sc).unlink()
    rc, out = py(d / "stop.py", TREE / "engine", "error", "drop", "MIGRATION_6.0.json", 1, "EACCES", ENG, "restore", "--from", r / "swarmer", "--root", r, "--yes")
    rc2, out2 = back(r, "--yes")
    check("H-024.own-script-alone", rc == 1 and way(out) is None and f"-C {r} restore" in out and rc2 == 0 and not rest(r, t1),
          f"rc {rc}, {rc2} {way(out)} {rest(r, t1)[:3]} | {out[-250:]}")
    bad = []
    for n, name in (("bytes", b"caf\xe9.md"), ("dot", b"." + b"d" * 249 + b".md")):
        r = case(f"name-{n}")
        with open(os.path.join(os.fsencode(str(r)), b".claude/agents", name), "wb") as g:
            g.write(b"MINE\n")
        b = snap(r, True)
        rc, out = up(r)
        if rc != 1 or diff(b, snap(r, True)) or "cannot hold this name" not in out or "Traceback" in out:
            bad.append((n, rc, diff(b, snap(r, True))[:2], out[-200:]))
        for src, stop in ((base, True), (done, False)):                 # written after the start
            r = case(f"name-{n}-{stop}", src)
            if stop:
                stopped(d, r, "update", "error", "put", "", 60, "ENOSPC")
            with open(os.path.join(os.fsencode(str(r)), b".claude/agents", name), "wb") as g:
                g.write(b"MINE\n")
            rc, out = back(r)
            if rc or [os.fsencode(k) for k in rest(r)] != [b".claude/agents/" + name]:
                bad.append((n, stop, rc, len(rest(r)), out[-200:]))
    check("H-024.name-not-kept", not bad, ascii(bad))
    # a hard-linked copy of the project (U-b24df945e0c5): refused with 0 files, and the message has the way out
    bad = []
    for lang, says in (("en", "remove that copy, then run the same command"), ("it", "togli quella copia, poi rilancia lo stesso comando")):
        r = old("5.6.1", lang, d / f"linked-{lang}")
        t = snap(r)
        must(up(r))
        done = snap(r, True)
        must(sh(["cp", "-al", r, d / f"copy-{lang}"], d))
        rc, out = back(r)
        same_ = not diff(done, snap(r, True))
        shutil.rmtree(str(d / f"copy-{lang}"))
        rc2, out2 = back(r)
        if (rc, same_, says in out, rc2) != (1, True, True, 0) or diff(t, snap(r)):
            bad.append((lang, rc, same_, rc2, diff(t, snap(r))[:3], out[-200:], out2[-200:]))
    check("H-024.hard-linked-copy", not bad, bad)


CLASSIC = """import json, os, sys
from pathlib import Path
tests, root, lang, stage, *folder = sys.argv[1:]
sys.path.insert(0, tests)
import test_convene as TC
s = object.__new__(TC.Swarm)
s.lang, s.it, s.root, s.t, s.n = lang, lang == "it", Path(root), TC.TEXTS[lang], 0
s.swarm = s.root / (folder[0] if folder else "sciame" if s.it else "swarmer")


def ok(got):
    assert got[0] == 0, got[1][-600:]


def write(a, b, text):
    (c / "f2" / s.N(a) / s.N(b)).write_text(text, encoding="utf-8")


ok(s.run("prepare", "--name", "br", "--strategy", "classic", "--profile", "data", "--question", "q", "--seed", "3"))
c = next(p for x in (".swarmer", ".sciame") for p in (s.root / x).glob("*-br"))
ct = c / s.N("CONTRACT.md")
ct.write_text(ct.read_text(encoding="utf-8").replace(s.line("<to fill in>", "<da compilare>"), "filled"), encoding="utf-8")
ok(s.run("gate", c, "f0", "--notes", "x"))
for t in sorted((c / "f1").glob("*/TASK.md")) + sorted((c / "f1").glob("*/INCARICO.md")):
    (t.parent / s.N("DELIVERABLE.md")).write_text(t.read_text(encoding="utf-8").splitlines()[0] + "\\n\\nDONE\\n\\nFATTO\\n\\ntext\\n", encoding="utf-8")
ok(s.run("snapshot", c))
ok(s.run("gate", c, "f1", "--notes", "x"))
write("01-translation", "CARDS.md", "cards\\n")
write("03-triage", "TRIAGE.md", "H-001 TEST\\nH-002 TEST\\n")
ok(s.run("seal", c, c / "f2" / s.N("03-triage") / s.N("TRIAGE.md")))
g = c / "f2" / s.N("02-signatures") / "logico.md"
g.write_text("faithful\\n", encoding="utf-8")
os.utime(g, (1, 1))
write("04-tournament", "TOURNAMENT.md", "ok\\n")
write("05-selection", "SELECTION.md", "H-001 H-002\\n" + TC.C.CONVENE_LINES["countersign"][lang] + "\\n")
if (c / "f2" / s.N("00-sentinel") / "TASK.md").is_file():
    write("00-sentinel", "SENTINEL.md", "checked\\n")
s.gate_f2(c)
ok(s.run("select", c, "H-001"))
if stage == "g3":
    s.f3(c, "H-001")
"""


def printed_close(lang):
    """INTERFACES 6, «the command that clears it»: a real classic of 5.6.1 with an open branch, before and after its G3; every
    printed command is run as it is, and the update then starts."""
    def fn(d):
        drv = put(d / "classic.py", CLASSIC)
        for stage in ("select", "g3"):
            r = old("5.6.1", lang, d / stage)
            folder = "sciame" if lang == "it" else "swarmer"
            must(sh(["bash", r / folder / "swarmer.sh", "extensions", "--add", "crossroads"], r))
            must(py(drv, r / folder / "tests", r, lang, stage))
            ran, seen = [], set()
            if stage == "select":                                     # each command once; every brief still has its line
                out = up(r, "--dry-run")[1]
                lines = re.findall(r"^  \S+/(?:TASK|INCARICO)\.md \(.*\): (.*)$", out, re.M)
                cmds = [x for x in lines if x.startswith(("bash", "python3"))]
                n = re.search(r": (\d+) ", out)
                check(f"H-024.printed-once.{lang}", len(cmds) == len(set(cmds)) and sum("close-branch" in x for x in cmds) == 1
                      and n and int(n.group(1)) == len(lines) > len(cmds), f"{len(lines)} lines, {len(cmds)} commands, {len(set(cmds))} different | {out[-300:]}")
            while len(seen) < 9:                                      # the closure's brief is written again by close-branch
                rc, out = up(r, "--dry-run")
                new = [x for x in dict.fromkeys(re.findall(r"^  .*\): ((?:bash|python3) .*)$", out, re.M)) if x not in seen]
                if rc == 0 or not new:
                    break
                for x in new:
                    seen.add(x)
                    got = sh(["bash", "-c", x], r)
                    ran.append((x.split(" --")[0], got[0], got[1][-120:] if got[0] else ""))
            check(f"H-024.printed-{stage}.{lang}", rc == 0 and ran and not any(x[1] for x in ran)
                  and any("close-branch" in x[0] for x in ran) == (stage == "select"), f"rc {rc} {[x for x in ran if x[1]][:2]} of {len(ran)} | {out[-200:]}")
    return fn


ODD = "tools/my swarm's $HOME & co"               # a swarm folder: every sign the shell would read


def printed(out):
    return list(dict.fromkeys(re.findall(r"^  .*\): ((?:bash|python3) .*)$", out, re.M)))


def run_printed(r):
    """Runs every printed command once, as it is, until none is new: (rc of the last dry run, commands run, those that failed)."""
    ran, bad = [], []
    while True:
        rc, out = up(r, "--dry-run")
        new = [x for x in printed(out) if x not in ran]
        if rc == 0 or not new or len(ran) > 12:
            return rc, ran, bad
        for x in new:
            ran.append(x)
            got = sh(["bash", "-c", x], r)
            bad += [(x[-160:], got[0], got[1][-160:])] if got[0] else []


def printed_paths(lang):
    """U-087bf70fb42e: a printed command runs as it is whatever the names of the folders are; where none can work the line gives
    the advice and the convening, no command, no traceback; the default folders are printed as before."""
    def fn(d):
        drv = put(d / "classic.py", CLASSIC)
        a, o = ("Agente", "Uscita") if lang == "it" else ("Agent", "Output")
        advice = "consegnalo, o chiudi la sua convocazione" if lang == "it" else "deliver it, or close its convening"
        home = "sciame" if lang == "it" else "swarmer"
        # the swarm folder: an open branch (close-branch), then what is left (decide)
        r = d / "odd"
        r.mkdir()
        must(sh(["bash", bundle("5.6.1"), "-C", r, "install", "--language", lang, "--targets", "claude", "--folder", ODD]))
        must(sh(["bash", r / ODD / "swarmer.sh", "extensions", "--add", "crossroads"], r))
        must(py(drv, r / ODD / "tests", r, lang, "select", ODD))
        rc, ran, bad = run_printed(r)
        check(f"P1.swarm-folder.{lang}", rc == 0 and not bad and any("close-branch" in x for x in ran) and any("crossroads decide" in x for x in ran),
              f"rc {rc}, {len(ran)} commands, failed {bad[:2]}")
        # the folder of the convening
        base = old("5.6.1", lang, d / "base")
        must(sh(["bash", base / home / "swarmer.sh", "extensions", "--add", "crossroads"], base))
        r = d / "conv"
        shutil.copytree(str(base), str(r), symlinks=True)
        must(py(drv, r / home / "tests", r, lang, "select"))
        c = next(p for x in (".swarmer", ".sciame") for p in (r / x).glob("*-br"))
        first = printed(up(r, "--dry-run")[1])
        plain = [x for x in first if "'" not in x and x.startswith((f"python3 -I {home}/convene.py close-branch {c.parent.name}/{c.name} H-", f"bash {home}/"))
                 and ('--evidence "br@' in x or "close-branch" in x)]
        c.rename(c.with_name(c.name + " it's $1; old"))
        rc, ran, bad = run_printed(r)
        check(f"P1.convening-folder.{lang}", rc == 0 and not bad and any("close-branch" in x for x in ran), f"rc {rc}, {len(ran)} commands, failed {bad[:2]}")
        check(f"P1.default-as-before.{lang}", first and plain == first, [x for x in first if x not in plain][:2])
        # one convening written by hand
        st = next(x for x in (".swarmer", ".sciame") if (base / x).is_dir())
        man = "MANIFESTO.json" if lang == "it" else "MANIFEST.json"
        good = {"version": "5.6", "name": "a", "strategy": "classic", "profile": "code", "created": "2026-12-01T10:00:00+01:00",
                "question": "q", "selected": ["H-001"], "radical": None, "f1": {}}

        def project(n, manifest, *where):
            r = d / n
            shutil.copytree(str(base), str(r), symlinks=True)
            c = r / st / "20261201-1000-a"
            put(c / man, "").write_bytes(manifest if isinstance(manifest, bytes) else json.dumps(manifest).encode("utf-8"))
            for x in where:
                put(c / x / "TASK.md", f"# Brief\n\n- **{a}:** `{home}-arbitro`\n- **{o}:** `{c / x / 'OUT.md'}`, one page\n")
            return r, c
        r, c = project("signs", good, "f1/$HOME", "f1/it's", "f1/a;b&c`d`")
        rc, ran, bad = run_printed(r)
        check(f"P1.signs-in-the-reference.{lang}", rc == 0 and len(ran) == 3 and not bad, f"rc {rc}, {len(ran)} commands, failed {bad[:2]}")
        wrong = []
        r, c = project("spaced", good, "f1/a b", "f1/a@b", "f1/a#b")
        out = refuses(f"P1.reference-with-a-space.{lang}", r, lambda: up(r), f"{advice}, {st}/{c.name}")
        if printed(out) or out.count(advice) != 3:
            wrong.append(("spaced", out[-300:]))
        # a damaged manifest: a brief of f1 and an open branch
        for n, m in (("empty", b""), ("cut", b"{"), ("list", b"[]"), ("null", b"null"), ("number", b"3"), ("text", b'"x"'), ("nothing", b"{}"), ("latin", b'{"name": "\xe8"}'),
                     ("deep", b"[" * 200000), ("no-name", {k: v for k, v in good.items() if k != "name"}), ("no-date", {k: v for k, v in good.items() if k != "created"})):
            r, c = project("m-" + n, m, "f1/x", "f3/H-001/01-x")
            t = snap(r, True)
            rc, out = up(r)
            if (rc != 1 or "Traceback" in out or printed(out) or out.count(f"{advice}, {st}/{c.name}") != 2 or "f1/x/TASK.md" not in out
                    or "f3/H-001/01-x/TASK.md" not in out or diff(t, snap(r, True))):
                wrong.append((n, rc, out[-200:]))
                continue
            put(c / "f1/x/OUT.md", "x\n"), put(c / "f3/H-001/01-x/OUT.md", "x\n")   # the advice, followed
            rc, out = up(r, "--dry-run")
            if rc != 0:
                wrong.append((n, "delivered", rc, out[-200:]))
            shutil.rmtree(str(r))
        check(f"P2.damaged-manifest.{lang}", not wrong, wrong)
        # a key that close-branch does not know: `decide` clears the branch
        r, c = project("key", dict(good, mine=1), "f3/H-001/01-x")
        rc, ran, bad = run_printed(r)
        check(f"P2.unknown-key.{lang}", rc == 0 and len(ran) == 1 and "decide" in ran[0] and not bad, f"rc {rc} {ran} failed {bad}")
    return fn


def broken_config(d):
    """U-087bf70fb42e: a config.json that is not JSON, or not an object, stops `update` with its name, 0 files, no traceback, by the
    swarmer.sh of this tree and by its engine alone; repaired, the update starts."""
    for lang in ("en", "it"):
        r = old("5.6.1", lang, d / lang)
        p = next(r / x / "config.json" for x in (".swarmer", ".sciame") if (r / x).is_dir())
        good, bad = p.read_bytes(), []
        for text in (b"", b"{", b"\xff\xfe{}", b"[" * 200000, b"[]", b"3", b"null"):
            p.write_bytes(text)
            t = snap(r, True)
            for name, run in (("swarmer.sh", lambda *a: sh(["bash", TREE / "swarmer.sh", "-C", r, "update", *a])), ("engine", lambda *a: up(r, *a))):
                for a in ((), ("--dry-run",)) if (text[:2], name) != (b"[[", "engine") else ():   # its error handler reads the file again
                    rc, out = run(*a)
                    if rc != 1 or str(p) not in out or "Traceback" in out or diff(t, snap(r, True)):
                        bad.append((text[:8], name, a, rc, out[-160:]))
        p.write_bytes(good)
        rc, out = sh(["bash", TREE / "swarmer.sh", "-C", r, "update", "--dry-run"])
        check(f"P3.config-not-json.{lang}", not bad and rc == 0, f"{len(bad)} of 26: {bad[:3]} repaired rc {rc} {out[-100:] if rc else ''}")


def point_alone(d):
    """H-002: `restore` killed after the journal went leaves the restore point beside a project that is whole."""
    base = old("5.6.1", "en", d / "base")
    done = d / "done"
    shutil.copytree(str(base), str(done), symlinks=True)
    must(up(done))
    point = "swarmer.before-6.0"

    def case(n):
        r = d / n
        shutil.copytree(str(base), str(r), symlinks=True)
        shutil.copytree(str(done / point), str(r / point), symlinks=True)
        put(r / ".claude/agents/new-one.md", OWN)
        t = snap(r)
        return r, {k: v for k, v in t.items() if k.split("/")[0] != point}
    r, t = case("restore")
    rc, out = back(r)
    check("H-025.restore", rc == 0 and not diff(t, snap(r)), f"rc {rc} {diff(t, snap(r))[:4]} | {out[-200:]}")
    r, t = case("update")
    rc, out = up(r)
    rc2, out2 = back(r)
    check("H-025.update", rc == 0 and rc2 == 0 and not diff(t, snap(r)), f"rc {rc}, {rc2} {diff(t, snap(r))[:4]} | {out[-200:]}")
    r = old("5.4.0", "en", d / "foreign")
    shutil.copytree(str(done / point), str(r / point), symlinks=True)
    refuses("H-025.foreign.restore", r, lambda: back(r), "MIGRATION_6.0.json")
    refuses("H-025.foreign.update", r, lambda: up(r), point)


def pending_answers(d):
    """H-029, U-aac3114e47e3: the printed crossroads command, really run, in both languages; to its question only a clear
    yes clears, and a record on another question that names the brief does. Also the Italian names of a fan-out and of the evidence."""
    for lang, folder, st, man, a, o in (("en", "swarmer", ".swarmer", "MANIFEST.json", "Agent", "Output"),
                                        ("it", "sciame", ".sciame", "MANIFESTO.json", "Agente", "Uscita")):
        base = old("5.6.1", lang, d / lang)
        must(sh(["bash", base / folder / "swarmer.sh", "extensions", "--add", "crossroads"], base))
        st = next(x for x in (".swarmer", ".sciame") if (base / x).is_dir())
        c = base / st / "20261201-1000-a"
        put(c / man, json.dumps({"version": "5.6", "name": "a", "strategy": "classic", "profile": "code", "created":
                                 "2026-12-01T10:00:00+01:00", "question": "q", "selected": [], "radical": None, "f1": {}}))
        put(c / "f1/x/TASK.md", f"# Brief\n\n- **{a}:** `{folder}-arbitro`\n- **{o}:** `{c / 'f1/x/OUT.md'}`, one page\n")

        def project(n):
            shutil.copytree(str(base), str(d / f"{lang}-{n}"), symlinks=True)
            return d / f"{lang}-{n}"

        def answer(r, change):
            out = up(r)[1]
            m = re.search(r"(bash \S+ crossroads decide .*)", out)
            return sh(["bash", "-c", change(m.group(1))], r) if m else (None, out[-200:])
        r = project("yes")
        rc, out = answer(r, lambda x: x)
        rc2, out2 = up(r)
        check(f"H-029.printed-yes.{lang}", rc == 0 and rc2 == 0, f"decide rc {rc}, update rc {rc2} | {out[-150:]} | {out2[-250:]}")
        r = project("no")
        rc, out = answer(r, lambda x: x.replace('--chose "(a)"', '--chose "(b)"'))
        blocked = snap(r, True)
        rc2, out2 = up(r)
        same_ = not diff(blocked, snap(r, True))
        rc3, _ = answer(r, lambda x: x)                               # a later yes
        rc4, out4 = up(r)
        check(f"H-030.printed-no.{lang}", (rc, rc2, rc3, rc4) == (0, 1, 0, 0) and same_ and "f1/x/TASK.md" in out2, f"rc {rc}, {rc2}, {rc3}, {rc4} | {out2[-200:]}")
        r = project("other")
        rc, out = answer(r, lambda x: x.replace("update to 6.0 with this brief pending?", "keep this brief?").replace('--chose "(a)"', '--chose "(b)"'))
        rc2, out2 = up(r)
        check(f"H-030.other-question.{lang}", rc == 0 and rc2 == 0, f"decide rc {rc}, update rc {rc2} | {out2[-200:]}")
        # U-aac3114e47e3: to its question only a clear yes clears; every other answer waits, a yes with more words too
        clear = (("(a) yes | (b) no", "(a)"), ("(s) sì. | (n) no", "(s)"), ("(y) yes | (n) no", "(y)"), ("(y) | (n)", "(y)"), ("(a) no | (b) yes", "(b)"),
                 ("(1) yes | (2) no", "(1)"), ("(a) y | (b) n", "(a)"), ("(A) YES! | (B) NO", "(A)"), ("(yes) sì | (no) no", "(yes)"), ("yes | no", "yes"),
                 ("a) no | b) yes", "b) yes"), ("(a) **yes** | (b) **no**", "(a)"), ("(a) - yes | (b) - no", "(a)"), ("(a) 'si' | (b) 'no'", "(a)"))
        waits = (  # a no, by its label, its first word or its letter
                 ("(yes) update now | (no) wait until it is delivered", "(no)"), ("a) yes | b) no", "b) no"), ("(y) go on | (n) wait", "(n)"),
                 ("(y) | (n)", "(n)"), ("(a) - yes | (b) - no", "(b)"), ("(a) 'yes' | (b) 'no'", "(b)"), ("(a) **yes** | (b) **no**", "(b)"),
                 ("(n) next | (y) yes", "(n)"), ("(n) wait | (u) update", "(n)"), ("(n) not yet | (u) update", "(n)"), ("(s) aggiorna | (n) aspetta", "(n)"),
                 ("(g) go | (s) no, stop", "(s)"), ("(n) nothing yet | (u) update", "(n)"), ("(a) sì | (b) no, aspetta", "(b)"),
                 ("(a) yes | (b) no—wait", "(b)"), ("(a) yes | (b) no/not yet", "(b)"), ("(a) yes | (b) no-go", "(b)"), ("(a) y | (b) n", "(b)"),
                 ("(opt 1) yes | (opt 2) no", "(opt 2)"), ("yes | no-go", "no-go"), ("(A) YES | (B) NO!", "(B)"),
                 # round 2 of f4, COUNTERCHECKS.md: section 2, then section 3
                 ("(u) update | (n) nope", "(n)"), ("(u) update | (n) nah, wait", "(n)"), ("(g) go | (n) nay", "(n)"),
                 ("(s) aggiorna | (n) nessun aggiornamento", "(n)"), ("(s) aggiorna | (n) negativo", "(n)"),
                 ("1. yes | 2. no", "2. no"), ("1) yes | 2) no", "2) no"), ("1. sì | 2. no", "2. no"), ("a. no | b. yes", "a. no"), ("a: no | b: yes", "a: no"),
                 ("[a] no | [b] yes", "[a] no"), ("option 1: yes | option 2: no", "option 2: no"), ("a. no | b. yes", "b. yes"), ("[a] no | [b] yes", "[b] yes"),
                 # neither
                 ("(a) yes | (b) wait", "(b)"), ("(a) yes | (b) not yet", "(b)"), ("(a) yes | (b) never", "(b)"), ("(a) sì | (b) si aspetta", "(b)"),
                 ("(n) now | (l) later", "(n)"), ("(n) next month | (u) update", "(n)"), ("(y) yesterday's plan | (l) later", "(l)"),
                 # a yes that is not a clear one: a label that says something else, more words, one label for two options
                 ("(n) yes | (y) no", "(n)"), ("(n) yes | (y) no", "(y)"), ("(no) yes | (yes) no", "(no)"), ("(later) yes | (b) no", "(later)"),
                 ("(opt 1) yes | (opt 2) no", "(opt 1)"), ("(y) update | (n) wait", "(y)"), ("(yes) no reason to wait | (no) wait", "(yes)"),
                 ("yes, update | no", "yes, update"), ("(a) yes, but not now | (b) no", "(a)"), ("(a) yes—go | (b) no—wait", "(a)"), ("(a) yes/no | (b) no", "(a)"),
                 ("(a) yes (later) | (b) no", "(a)"), ("yes | yes (later)", "yes (later)"), ("(a) yes | (a) no", "(a)"))
        for name, forms, want in (("clear-yes", clear, 0), ("any-other-waits", waits, 1)):
            bad = []
            for opts, chose in forms:
                r = project("form")
                rc, out = answer(r, lambda x: x.replace('"(a) yes | (b) no"', f'"{opts}"').replace('--chose "(a)"', f'--chose "{chose}"'))
                rc2, out2 = up(r, "--dry-run")
                if (rc, rc2) != (0, want) or ("f1/x/TASK.md" in out2) != bool(want):
                    bad.append((opts, chose, rc, rc2, (out if rc else out2)[-90:]))
                shutil.rmtree(str(r))
            check(f"H-030.{name}.{lang}", not bad, bad)
        # U-7bbf4805fef9: an answer that is not a clear yes and supersedes the very «yes» takes it back; nothing else does
        got = []

        def step(want, change=lambda x: x):
            rc, out = sh(["bash", "-c", change(cmd)], r)
            got.append((rc, up(r, "--dry-run")[0]) == (0, want) or (len(got) + 1, rc, out[-150:]))
            return out.split()[-1]

        def no(x, over=None):
            return x.replace('--chose "(a)"', '--chose "(b)"') + (f' --supersedes "{over}"' if over else "")
        for n in ("withdrawn", "not-withdrawn"):
            r = project(n)
            cmd = re.search(r"(bash \S+ crossroads decide .*)", up(r, "--dry-run")[1]).group(1)
            if n == "withdrawn":
                yes = step(0)
                step(1, lambda x: no(x, yes))
                again = step(0)                                       # a new yes clears again
                got.append(again != yes or "the second yes is the first record")
                step(1, lambda x: no(x.replace("(b) no", "(b) wait"), again))
            else:
                other = step(0, lambda x: x.replace("update to 6.0 with this brief pending?", "keep this brief?"))
                step(0, lambda x: no(x, other))                       # another question: it clears as before
                shutil.rmtree(str(r))
                r = project(n)
                yes = step(0)
                step(0, no)                                           # a no that supersedes nothing
                step(0, lambda x: no(x, yes).replace("update to 6.0 with this brief pending?", "keep this brief?"))
        check(f"H-030.withdrawn.{lang}", len(got) == 10 and all(x is True for x in got), got)
    # built records: both folders at once, each with one of two briefs; the Italian key; an Italian lane
    r = d / "en"
    st = r / ".swarmer"
    c = st / "20261201-1000-a"
    put(c / "f1/y/TASK.md", (c / "f1/x/TASK.md").read_text(encoding="utf-8").replace("/x/", "/y/"))
    ref = "a@2026-12-01T10:00:00+01:00/f1/{}/TASK.md"
    put(st / "crossroads/records/U-000000000001.md", f"KIND user\nEVIDENCE {ref.format('x')}\n")
    rc, out = up(r)
    put(st / "incroci/records/U-000000000002.md", f"KIND user\nEVIDENZA {ref.format('y')}\n")
    rc2, out2 = up(r)
    check("H-029.both-folders", rc == 1 and "/f1/y/" in out and "/f1/x/" not in out and rc2 == 0, f"rc {rc}, {rc2} | {out2[-200:]}")
    r = old("5.6.1", "it", d / "lane")
    cli = r / "sciame/convene.py"
    must(py(cli, "prepare", "--name", "fan", "--question", "q", "--profile", "code", "--seed", "5", "--strategy", "fan-out", "--n", "2",
            "--form", "slices", "--roles", "pianificatore,architetto", cwd=r))
    c = next(x for x in list(r.glob(".swarmer/*-fan")) + list(r.glob(".sciame/*-fan")))
    ct = next(x for x in (c / "CONTRACT.md", c / "CONTRATTO.md") if x.is_file())
    ct.write_text(ct.read_text(encoding="utf-8").replace("<to fill in>", "x").replace("<da compilare>", "x"), encoding="utf-8")
    must(gate(c, "f0", cli=cli))
    lanes = sorted(x.name for x in (c / "f1").iterdir())
    put(c / "f1" / lanes[1] / "CONSEGNA.md", "FATTO\n\ntesto\n")
    put(c / "f1" / lanes[1] / "DELIVERABLE.md", "FATTO\n\ntesto\n")
    rc, _ = up(r)
    must(gate(c, "f1", "--not-delivered", lanes[0], cli=cli))
    rc2, out2 = up(r)
    check("H-029.italian-lane", lanes[0] == "agente-1" and rc == 1 and rc2 == 0, f"{lanes} rc {rc}, {rc2} | {out2[-200:]}")


def own_links(d):
    """The user's own links in the agent and skill folders (U-fde2dc05dfcd): listed, not followed, not changed, in no
    restore point; a link under a name swarmer writes still stops the update."""
    out_ = d / "elsewhere"
    put(out_ / "mine/SKILL.md", "---\nname: mine\ndescription: d\n---\nOUTSIDE\n")
    put(out_ / "helper.md", OWN)
    r = old("5.6.1", "en", d / "p", "claude,codex")
    mine = {".claude/skills/mine": out_ / "mine", ".claude/skills/gone": d / "nowhere", ".claude/agents/helper.md": out_ / "helper.md",
            ".claude/skills/real/inner": out_ / "mine", ".agents/skills/mine": out_ / "mine"}
    (r / ".claude/skills/real").mkdir()
    for k, v in mine.items():
        (r / k).symlink_to(v)
    t0, away = snap(r), snap(out_, True)
    rc, out = up(r, "--dry-run")
    check("links.dry-run", rc == 0 and all(k in out for k in mine) and not diff(t0, snap(r)), f"rc {rc} | {out[:300]}")
    rc, out = up(r)
    t1 = snap(r)
    check("links.update", rc == 0 and all(k in out for k in mine) and all(t1.get(k) == t0[k] for k in mine) and not diff(away, snap(out_, True))
          and not any(x[0] == "link" or "mine" in k for k, x in t1.items() if k.startswith("swarmer.before")), f"rc {rc} | {out[:300]}")
    rc, out = up(r)
    check("links.twice", rc == 0 and not diff(t1, snap(r)), f"rc {rc} {diff(t1, snap(r))[:4]} | {out[-300:]}")
    rc, out = back(r)
    check("links.restore", rc == 0 and not diff(t0, snap(r)) and not diff(away, snap(out_, True)), f"rc {rc} {diff(t0, snap(r))[:4]} | {out[-300:]}")
    bad = []
    for k, was in ((".claude/skills/swarmer-full", True), (".claude/agents/swarmer-tester.md", True), (".claude/agents/swarmer-new.md", False),
                   (".agents/skills/Swarmer", False)):
        q = old("5.6.1", "en", d / ("q" + str(len(bad)) + Path(k).name), "claude,codex")
        if was:
            (shutil.rmtree if (q / k).is_dir() else os.unlink)(q / k)
        if not os.path.lexists(q / k):
            (q / k).symlink_to(out_ / "mine")
        a = snap(q, True)
        rc, out = up(q)
        if rc != 1 or k not in out or diff(a, snap(q, True)) or "Traceback" in out:
            bad.append((k, rc, out[-160:]))
    check("links.on-names-of-swarmer", not bad and not diff(away, snap(out_, True)), bad)
    up(r)
    f = r / ".claude/agents/swarmer-tester.md"
    f.unlink()
    f.symlink_to(out_ / "helper.md")
    refuses("links.restore-refuses", r, lambda: back(r), ".claude/agents/swarmer-tester.md")


def merge_text(d):
    """M10, K-002: 5.0 does not know `requires`: run over a 6.0 project it adds its own entries again. A text the project
    then writes in one of them must not vanish in silence at the next update of 6.0."""
    r = fresh(d / "p")
    sh(["bash", bundle("5.0"), "-C", r, "update"])                   # it stops after its writes: K-002
    p = r / "swarmer/db/professionals.json"
    db = json.loads(p.read_text(encoding="utf-8"))
    ids = [v["id"] for v in db["entries"]]
    if "arbitro" not in ids or "arbiter" not in ids:
        raise RuntimeError("the fixture has not both spellings")

    def write(i, mark):
        for v in db["entries"]:
            if v["id"] == i:
                v["texts"]["fr"] = json.loads(json.dumps(v["texts"]["en"]).replace(v["texts"]["en"]["name"], mark))
    write("arbitro", "TEXTE-DU-PROJET-5")
    write("arbiter", "TEXTE-DU-PROJET-6")
    p.write_text(json.dumps(db, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    rc, out = up(r)
    now = p.read_text(encoding="utf-8")
    check("M10.text-of-6.0-kept", rc == 0 and "TEXTE-DU-PROJET-6" in now, f"rc {rc} {out[-200:]}")
    one = [v["id"] for v in json.loads(now)["entries"]]
    check("M10.one-spelling", rc == 0 and "arbitro" not in one and one.count("arbiter") == 1, f"rc {rc}")
    there = any("TEXTE-DU-PROJET-5" in q.read_text(encoding="utf-8", errors="replace") for q in r.rglob("*")
                if q.is_file() and "tests" not in q.relative_to(r).parts)   # the installation carries this file too
    q = r / "swarmer/db/dropped_entries.json"
    kept = json.loads(q.read_text(encoding="utf-8"))["entries"] if q.is_file() else []
    check("D4.only-what-differs", [v["id"] for v in kept] == ["arbitro"] and "db/dropped_entries.json" in out and "arbitro" in out,
          f"{[v['id'] for v in kept][:5]} | {out[-300:]}")
    t1 = snap(r)
    rc, out = up(r)
    check("D4.said-once", rc == 0 and not diff(t1, snap(r)) and "dropped_entries" not in out, f"rc {rc} {diff(t1, snap(r))[:4]} | {out[-300:]}")
    check("M10.text-of-5.x-not-lost", there or "arbitro" in out, f"rc {rc}: the text the project wrote in «arbitro» is in no file "
          f"of the project and the update does not name it | {out[-200:]}")


# --- convenings ---

def conv_of(r, name):
    return next(p for p in sorted((r / ".swarmer").iterdir()) if p.is_dir() and p.name.endswith("-" + name))


def prepare(r, name, *a, cli=None):
    must(py(cli or r / "swarmer/convene.py", "prepare", "--name", name, "--question", "q", "--profile", "code", "--seed", "5", *a, cwd=r))
    c = conv_of(r, name)
    ct = next(x for x in (c / "CONTRACT.md", c / "CONTRATTO.md") if x.is_file())
    ct.write_text(ct.read_text(encoding="utf-8").replace("<to fill in>", "filled").replace("<da compilare>", "x"), encoding="utf-8")
    return c


def gate(c, label, *a, cli=None):
    return py(cli or c.parent.parent / "swarmer/convene.py", "gate", c, label, "--notes", "x", *a, cwd=c.parent.parent)


def spellings(c):
    """{role: the spellings it has in the names of the folders and in the keys of f1 of a container}"""
    m = json.loads(next(p for p in (c / "MANIFEST.json", c / "MANIFESTO.json") if p.is_file()).read_text(encoding="utf-8"))
    words = {re.sub(r"^\d\d-", "", p.name) for p in c.rglob("*") if p.is_dir()} | set(m["f1"])
    out = {}
    for w in words:
        if w in NOW or w in NOW.values():
            out.setdefault(NOW.get(w, w), set()).add(w)
    return out


def agents_of(c):
    return {m for p in c.rglob("*") if p.name in ("TASK.md", "INCARICO.md")
            for m in re.findall(r"^- \*\*(?:Agent|Agente):\*\* `([^`]+)`", p.read_text(encoding="utf-8"), re.M)}


def pending_rule(d):
    """LIVE_SET's rule and U-257118253160: each clause alone, and each just missed. Every gate is written by 5.6.1."""
    r = old("5.6.1", "en", d / "p")
    want, st = [], r / ".swarmer"

    def single(name, role="pianificatore"):
        c = prepare(r, name, "--strategy", "single", "--roles", role)
        return c, f"{c.name}/f1/{role}/TASK.md"

    def branch(c, where, role="arbitro"):
        folder = c / where / f"01-{role}"
        put(folder / "TASK.md", f"# Brief\n\n- **Agent:** `swarmer-{role}`\n- **Output:** `{folder / 'OUT.md'}`, one page\n")
        return f"{c.name}/{where}/01-{role}/TASK.md"

    def deliver(c):
        for t in sorted((c / "f1").glob("*/TASK.md")):
            put(t.parent / "DELIVERABLE.md", "DONE\n\ntext\n")
    c, t = single("plain")
    want.append(t)
    single("same", "tester")                                         # an id that does not change
    c, t = single("one")
    deliver(c)                                                       # 1
    c, t = single("one-miss")
    put(c / "f1/pianificatore/DELIVERABLE.md.partial", "x\n")
    want.append(t)
    c, _ = single("two")
    deliver(c)
    branch(c, "f4/H-001"), branch(c, "f3/H-002")
    put(c / "f3/H-002/EARLY_CLOSURE.json", "{}")                     # 2, an early closure
    want.append(branch(c, "f4_2/H-001"))                             # 2, a later round of the same branch clears the first
    want.append(branch(c, "f4/H-003"))                               # just missed: H-001's later round, H-002's closure
    for name, outcome, touch in (("three", "closed", False), ("three-open", "not closed", False), ("three-broken", "closed", True)):
        c, _ = single(name)
        must(gate(c, "f0"))
        deliver(c)
        must(gate(c, "f1"))
        put(c / "f5/CLOSURE.md", f"# Closure\n\nOutcome: {outcome}\n\ntext\n")
        must(gate(c, "f5"))
        t = branch(c, "f3/H-001")
        if touch:
            put(c / "f5/CLOSURE.md", "# Closure\n\nOutcome: closed\n\nanother text\n")
        want += [t] if name != "three" else []                       # 3
    recs = st / "crossroads/records"
    c, t = single("four")
    put(recs / "U-000000000001.md", f"KIND user\nEVIDENCE {t}\n")    # 4
    c, t = single("four-miss")
    want.append(t)
    put(recs / "U-000000000002.md", f"KIND user\nEVIDENCE {t.replace('four-miss', 'four-other')}\n")
    c, t = single("five")
    must(gate(c, "f0"))
    must(gate(c, "f1", "--not-delivered", "pianificatore"))          # 5
    c, t = single("five-broken")
    must(gate(c, "f0"))
    must(gate(c, "f1", "--not-delivered", "pianificatore"))
    q = c / "f1/pianificatore/TASK.md"
    q.write_text(q.read_text(encoding="utf-8") + "\nmore\n", encoding="utf-8")
    want.append(t)
    c, t = single("five-other-phase")
    must(gate(c, "f0"))
    must(gate(c, "f1", "--not-delivered", "pianificatore"))
    want.append(branch(c, "f3/H-001", "pianificatore"))              # G1 says nothing of f3
    c, t = single("unparsed")
    q = c / "f1/pianificatore/TASK.md"
    q.write_text(q.read_text(encoding="utf-8").replace("**Agent:**", "Agent:"), encoding="utf-8")
    want.append(t)                                                   # R-4
    a = snap(r, True)
    rc, out = up(r)
    ch = diff(a, snap(r, True))
    got = sorted(set(re.findall(r"\.swarmer/(\S+/TASK\.md) \(", out)))
    check("M5.exactly", rc == 1 and got == sorted(want), f"rc {rc}; missed {sorted(set(want) - set(got))}; extra {sorted(set(got) - set(want))} {out[-200:] if not got else ''}")
    check("M5.zero-files", rc == 1 and not ch, f"rc {rc} changed {ch[:4]}")
    check("R-3.off", rc == 1 and "crossroads decide" not in out and "close-branch" in out, out[-300:])
    rc2, out2 = up(r, "--dry-run")
    check("M5.dry-run-says-the-same", rc2 == 1 and out2 == out, out2[-200:])
    put(st / "config.json", json.dumps({"extensions": ["crossroads"]}) + "\n")
    rc, out = up(r)
    check("R-3.on", rc == 1 and "crossroads decide" in out and "--evidence" in out, out[-300:])
    refs = re.findall(r'--evidence "([^"]+)"', out)
    put(recs / "U-000000000003.md", "KIND user\nEVIDENCE " + " ".join(refs) + "\n")
    for h in re.findall(r"close-branch (\S+) (H-\d+)", out):
        put(r / h[0] / "f3" / h[1] / "EARLY_CLOSURE.json", "{}")
    keep = {k: v for k, v in snap(st).items() if k != "config.json"}
    rc, out = up(r)
    now = {k: v for k, v in snap(st).items() if k != "config.json"}
    check("M5.cleared-as-printed", rc == 0 and now == keep, f"rc {rc} changed {diff(keep, now)[:4]} {out[-300:]}")


def pending_fan_out(d):
    """U-257118253160: a brief declared not delivered in the gate of its own phase does not block. A fan-out's gate can
    only name it as its lane, agent-1: that is the key of f1 the engine asks for."""
    r = old("5.6.1", "en", d / "p")
    c = prepare(r, "fan", "--strategy", "fan-out", "--n", "2", "--form", "slices", "--roles", "pianificatore,architetto")
    must(gate(c, "f0"))
    put(c / "f1/agent-2/DELIVERABLE.md", "DONE\n\ntext\n")
    must(gate(c, "f1", "--not-delivered", "agent-1"))
    rc, out = up(r)
    check("M5.five.fan-out", rc == 0, f"rc {rc}: agent-1, declared not delivered at a G1 that holds, still blocks | {out[-300:]}")


def pending_records(d):
    """Clause 4 is about the path of the brief itself, not a text that contains it."""
    def project(name):
        r = old("5.6.1", "en", d / name)
        return r, r / ".swarmer", r / ".swarmer/crossroads/records/U-000000000001.md"

    def conv(st, folder, name):
        put(st / folder / "MANIFEST.json", json.dumps({"version": "5.6", "name": name, "strategy": "single", "profile": "code",
            "created": "2026-12-01T10:00:00+01:00", "question": "q", "selected": [], "radical": None, "f1": {}}))
        return st / folder

    def brief(c, where):
        put(c / where / "TASK.md", f"# Brief\n\n- **Agent:** `swarmer-arbitro`\n- **Output:** `{c / where / 'OUT.md'}`, one page\n")
    r, st, rec = project("link")
    c = conv(st, "20261201-1000-a", "a")
    brief(c, "f1/planner")
    brief(st.parent / "elsewhere", "x")
    (c / "f1/plan").symlink_to(st.parent / "elsewhere/x")
    put(rec, "KIND user\nEVIDENCE a@2026-12-01T10:00:00+01:00/f1/planner/TASK.md\n")
    rc, out = up(r)
    check("M5.four.linked-folder", rc == 1 and "20261201-1000-a/f1/plan " in out, f"rc {rc}: f1/plan, a linked brief, is cleared by a "
          f"record that names f1/planner/TASK.md | {out[-200:]}")
    r, st, rec = project("name")
    brief(conv(st, "20261201-1000-build", "build"), "f1/x")
    brief(conv(st, "20261201-1000-core-build", "core-build"), "f1/x")
    put(rec, "KIND user\nEVIDENCE core-build@2026-12-01T10:00:00+01:00/f1/x/TASK.md\n")
    rc, out = up(r)
    check("M5.four.name-suffix", rc == 1 and "20261201-1000-build/f1/x/TASK.md" in out and "-core-build/" not in out,
          f"rc {rc}: the brief of «build» is cleared by a record that names the one of «core-build» | {out[-200:]}")
    r, st, rec = project("longer")
    brief(conv(st, "20261201-1000-a", "a"), "f1/x")
    put(rec, "KIND user\nEVIDENCE a@2026-12-01T10:00:00+01:00/f1/x/TASK.md.old\n")
    rc, out = up(r)
    check("M5.four.longer-path", rc == 1 and "20261201-1000-a/f1/x/TASK.md" in out, f"rc {rc}: cleared by a record that names TASK.md.old | {out[-200:]}")


def born60(d):
    for lang, key, man in (("en", "ids", "MANIFEST.json"), ("it", "sigle", "MANIFESTO.json")):
        r = fresh(d / lang, lang)
        cli = next(p for p in (r / "swarmer/convene.py", r / "sciame/convene.py") if p.is_file())
        st = next((r / x for x in (".swarmer", ".sciame") if (r / x).is_dir()), r / ".swarmer")
        bad = []
        for s, extra in (("single", []), ("fan-out", ["--n", "2", "--form", "slices"]), ("classic", []), ("full", [])):
            rc, out = py(cli, "prepare", "--name", s, "--strategy", s, "--profile", "code", "--question", "q", "--seed", "5", *extra, cwd=r)
            st = next(x for x in (r / ".swarmer", r / ".sciame") if x.is_dir() and any(x.glob(f"*-{s}")))
            c = next(st.glob(f"*-{s}"))
            m = json.loads((c / man).read_text(encoding="utf-8"))
            words = {w for v in spellings(c).values() for w in v} & set(NOW)
            gone = {a for a in agents_of(c) if not (r / f".claude/agents/{a}.md").is_file()}
            if rc or m.get(key) != 2 or type(m.get(key)) is not int or words or gone or not agents_of(c):
                bad.append((s, rc, m.get(key), sorted(words)[:3], sorted(gone)[:3]))
        check(f"M3.born60.{lang}", not bad, bad)
        c = next(st.glob("*-single"))
        raw, wrong = (c / man).read_text(encoding="utf-8"), []
        for v in ("3", "true", '"2"', "0", "null", "2.0", "[2]"):
            (c / man).write_text(raw.replace(f'"{key}": 2', f'"{key}": {v}'), encoding="utf-8")
            a = snap(c)
            rc, out = py(cli, "gate", c, "f0", "--notes", "x", cwd=r)
            if rc == 0 or diff(a, snap(c)) or "Traceback" in out or "«%s»" % key not in out:
                wrong.append((v, rc, out[-80:]))
        check(f"N-1.bad-marker.{lang}", '"%s": 2' % key in raw and not wrong, wrong or "no marker in the manifest")


DRIVE = """import sys, types
sys.path.insert(0, sys.argv[1])
import convene as V
V.valid = lambda conv, label: True
V.select(types.SimpleNamespace(C=sys.argv[2], hypotheses=["H-001", "H-002"], radical="H-003", owner="pianificatore"))
V.fund(types.SimpleNamespace(C=sys.argv[2], hypothesis="H-003", owner=None))
"""


def drive(c, swarm):
    """select and fund, by the engine of an installation, on a convening whose f2 is taken as approved: the folders of f3, f4, f4_2, f5 and the sentinels."""
    for n, folder in (("TRIAGE.md", "03-triage"), ("SELECTION.md", "05-selection")):
        put(c / "f2" / folder / n, "# x\n\nH-001 H-002 H-003\n\nCountersign: arbiter\n")
    must(py("-c", DRIVE, swarm / "engine", c, cwd=swarm.parent))


def one_spelling(d):
    r = old("5.6.1", "en", d / "p")
    c5 = prepare(r, "born5", "--strategy", "classic")
    raw5 = (c5 / "MANIFEST.json").read_bytes()
    briefs = " ".join(str(p.relative_to(c5.parent)) for p in c5.rglob("TASK.md"))
    put(r / ".swarmer/crossroads/records/U-000000000001.md", f"KIND user\nEVIDENCE {briefs}\n")
    must(up(r))
    check("N-3.manifest-untouched", (c5 / "MANIFEST.json").read_bytes() == raw5 and b'"ids"' not in raw5)
    drive(c5, r / "swarmer")
    sp = spellings(c5)
    new = {k: v for k, v in sp.items() if len(v) != 1 or next(iter(v)) in set(NOW.values())}
    check("N-3.born5-one-spelling", not new and "arbiter" in sp and sp["planner"] == {"pianificatore"}, f"{new}")
    late = {a for t in list(c5.glob("f3/**/TASK.md")) + list(c5.glob("f4/**/TASK.md")) + list(c5.glob("f5/**/TASK.md"))
            for a in re.findall(r"^- \*\*Agent:\*\* `([^`]+)`", t.read_text(encoding="utf-8"), re.M)}
    gone = [a for a in late if not (r / f".claude/agents/{a}.md").is_file()]
    check("N-3.new-briefs-name-real-agents", late and not gone, gone or "no brief")
    check("N-3.no-marker-added", b'"ids"' not in (c5 / "MANIFEST.json").read_bytes(), "the marker was added to a 5.x manifest")
    c6 = prepare(r, "born6", "--strategy", "classic")
    drive(c6, r / "swarmer")
    sp = spellings(c6)
    bad = {k: v for k, v in sp.items() if v & set(NOW)}
    check("N-3.born6-one-spelling", not bad and "arbiter" in sp, bad)
    # the seed of an older convening draws the roles 5.6.1 draws
    q = old("5.6.1", "en", d / "q")
    c0 = prepare(q, "born5", "--strategy", "classic")
    drive(c0, q / "swarmer")

    def shape(c):
        return sorted(re.sub(r"/[0-9a-f]{12}(/|$)", r"/x\1", "/" + str(p.relative_to(c))) for p in c.rglob("*"))
    check("J1.same-folders-as-5.6.1", shape(c0) == shape(c5), sorted(set(shape(c0)) ^ set(shape(c5)))[:6])
    refuses("D4.rules4-refused", c5, lambda: gate(c5, "f0", "--rules", "4"), "rules 4")
    must(gate(c5, "f0"))
    g = json.loads((c5 / "GATE_f0.json").read_text(encoding="utf-8"))
    check("D4.old-keeps-rules-3", g.get("rules") == 3 and "root" not in g, {k: g.get(k) for k in ("rules", "root")})


def relocation(d):
    r = fresh(d / "one")
    c = prepare(r, "rel", "--strategy", "single")
    must(gate(c, "f0"))
    f1 = next((c / "f1").iterdir())
    put(f1 / "DELIVERABLE.md", "DONE\n\ntext\n")
    put(f1 / "work/data.txt", "data\n")
    put(f1 / "work/tree/leaf.txt", "leaf\n")
    (f1 / "abs.txt").symlink_to(f1 / "work/data.txt")
    (f1 / "rel.txt").symlink_to("work/data.txt")
    (f1 / "through").symlink_to(f1 / "work/tree")
    (f1 / "chain").symlink_to("abs.txt")
    put(c / "shared/s.txt", "data\n")                                # bound by nothing but the links to it
    put(c / "shared/t/leaf.txt", "leaf\n")
    (f1 / "shared.txt").symlink_to(c / "shared/s.txt")
    (f1 / "shared").symlink_to(c / "shared/t")
    must(gate(c, "f1"))
    g = json.loads((c / "GATE_f1.json").read_text(encoding="utf-8"))
    fp = {k.rsplit("/", 1)[-1] or k: v for k, v in g["fingerprints"].items()}
    rest = f1.relative_to(c).as_posix() + "/work/data.txt"
    want = f"link:@/{rest} -> " + hashlib.sha256(b"data\n").hexdigest()
    check("C-8.entry", g.get("rules") == 4 and fp.get("abs.txt") == want and "/".join(g.get("root") or []) == str(c),
          f"rules {g.get('rules')} root {g.get('root')} entry {fp.get('abs.txt')}")

    def moved(n, keep=False, edit=None):
        """The project copied to d/n, its convening rebased (the old path replaced in the top-level json files)."""
        q = d / n
        shutil.copytree(str(r), str(q), symlinks=True)
        cc = q / c.relative_to(r)
        for p in list(cc.glob("*.json")) + list(cc.glob("*.jsonl")):
            p.write_text(p.read_text(encoding="utf-8").replace(str(r), str(q)), encoding="utf-8")
        if edit:
            edit(cc, cc / f1.relative_to(c))
        if not keep:
            r.rename(d / "away")
        try:
            return gate(cc, "f1", "--verify")
        finally:
            if not keep:
                (d / "away").rename(r)
    rc, out = moved("two")
    check("C-8.copy-holds", rc == 0 and "not relocatable" not in out, f"rc {rc} {out[-300:]}")
    rc, out = moved("still", True)
    check("C-8.copy-beside-original", rc == 0, f"rc {rc} {out[-300:]}")
    rc, out = moved("three", True, lambda cc, f: put(cc / "shared/s.txt", "Data\n"))
    check("C-8.copy-changed", rc == 1 and "Traceback" not in out, f"rc {rc}: the original is still there with the old bytes {out[-200:]}")
    rc, out = moved("four", True, lambda cc, f: put(cc / "shared/t/leaf.txt", "Leaf\n"))
    check("C-8.copy-changed-tree", rc == 1 and "Traceback" not in out, f"rc {rc} {out[-200:]}")

    bad, p = [], c / "GATE_f1.json"                                 # in place: nothing but `root` is wrong
    raw = p.read_text(encoding="utf-8")
    for v in (None, "", str(c), [], ["", ".."], [1, 2], ["", "home", "..", "x"], ["relative", "x"], [""]):
        x = json.loads(raw)
        x.pop("root", None)
        if v is not None:
            x["root"] = v
        p.write_text(json.dumps(x), encoding="utf-8")
        rc, out = gate(c, "f1", "--verify")
        if rc != 1 or "Traceback" in out:
            bad.append((v, rc, out[-100:]))
    p.write_text(raw, encoding="utf-8")
    check("C-8.bad-root", not bad, bad)
    c2 = prepare(r, "out", "--strategy", "single")
    must(gate(c2, "f0"))
    f2 = next((c2 / "f1").iterdir())
    put(f2 / "DELIVERABLE.md", "DONE\n\ntext\n")
    put(Path(str(c2) + "-sibling") / "f.txt", "outside\n")
    (f2 / "sib.txt").symlink_to(Path(str(c2) + "-sibling") / "f.txt")
    (f2 / "dots.txt").symlink_to(str(f2) + "/../" + f2.name + "/DELIVERABLE.md")
    must(gate(c2, "f1"))
    e = {k.rsplit("/", 1)[-1]: v for k, v in json.loads((c2 / "GATE_f1.json").read_text(encoding="utf-8"))["fingerprints"].items()}
    rc, out = gate(c2, "f1", "--verify")
    check("C-8.outside", rc == 0 and "not relocatable" in out and "sib.txt" in out and e["sib.txt"].startswith(f"link:{c2}-sibling/")
          and e["dots.txt"].startswith(f"link:{f2}/../"), f"rc {rc} {e.get('sib.txt')} {e.get('dots.txt')} {out[-200:]}")


def agent_line(d):
    r = fresh(d / "p")
    c = prepare(r, "ag", "--strategy", "single", "--roles", "planner")
    must(gate(c, "f0"))
    put(c / "f1/planner/DELIVERABLE.md", "DONE\n\ntext\n")
    t = c / "f1/planner/TASK.md"
    raw = t.read_text(encoding="utf-8")
    for v in ("Planner", "planner", "pianificatore", "PLANNER "):
        t.write_text(raw.replace("`swarmer-planner`", f"`{v}`"), encoding="utf-8")
        refuses(f"llm-2-R3.refused.{v.strip()}", c, lambda: gate(c, "f1"), "swarmer-planner")
    t.write_text(raw.replace("`swarmer-planner`", "`Explore`"), encoding="utf-8")
    refuses("llm-2-R3.refused.other-tool", c, lambda: gate(c, "f1"), "Explore")
    bad = []
    for v in ("swarmer-planner", "sciame-planner", "swarmer-pianificatore", "sciame-pianificatore"):
        t.write_text(raw.replace("`swarmer-planner`", f"`{v}`"), encoding="utf-8")
        rc, out = gate(c, "f1")
        if rc:
            bad.append((v, out[-200:]))
        (c / "GATE_f1.json").unlink() if (c / "GATE_f1.json").is_file() else None
    check("llm-2-R3.full-names-pass", not bad, bad)


def old_engine(d):
    """D1 (U-359ba5fe84f1): 5.6.1 refuses a convening born on 6.0 and writes nothing."""
    r, q = fresh(d / "new"), old("5.6.1", "en", d / "old")
    c = prepare(r, "born6", "--strategy", "classic")
    cli = q / "swarmer/convene.py"
    own = prepare(q, "born5", "--strategy", "classic")
    bad, control = [], []
    for a in (["status", "@"], ["gate", "@", "f0", "--notes", "x"], ["seal", "@", "@/CONTRACT.md"], ["snapshot", "@"],
              ["select", "@", "H-001"], ["contradiction", "@", "@/CONTRACT.md", "--question", "q"]):
        s = snap(d / "new")
        rc, out = py(cli, *[x.replace("@", str(c)) for x in a], cwd=q)
        ch = diff(s, snap(d / "new"))
        if rc == 0 or ch or "Traceback" in out or "ids" not in out:
            bad.append((a[0], rc, ch[:2], out[-80:]))
        if a[0] != "select" and py(cli, *[x.replace("@", str(own)) for x in a], cwd=q)[0] != 0:
            control.append(a[0])
    check("D1.5.6.1-refuses", not bad and not control, f"{bad} control {control}")


def typed(d):
    r = fresh(d / "p")
    rc, out = py(r / "swarmer/convene.py", "prepare", "--name", "t", "--strategy", "single", "--profile", "code",
                 "--question", "q", "--roles", "pianificatore", cwd=r)
    c = conv_of(r, "t")
    check("N-4.prepare", rc == 0 and [p.name for p in (c / "f1").iterdir()] == ["planner"] and out.count("«pianificatore»") == 1, out[-300:])
    rc, out = py(r / "swarmer/engine/swarmer.py", "--swarm", r / "swarmer", "models", "arbitro=opus", cwd=r)
    cfg = next(p for p in (r / ".swarmer/config.json", r / ".sciame/config.json") if p.is_file())
    m = json.loads(cfg.read_text(encoding="utf-8")).get("models")
    check("N-4.models", rc == 0 and m == {"arbiter": "opus"} and "«arbitro»" in out and "«arbiter»" in out, f"rc {rc} {m} {out[-200:]}")
    q = old("5.6.1", "en", d / "q")
    must(sh(["bash", q / "swarmer/swarmer.sh", "models", "arbitro=opus"], q))
    rc, out = up(q)
    m = json.loads((q / ".swarmer/config.json").read_text(encoding="utf-8")).get("models")
    check("N-4.models-migrated", rc == 0 and m == {"arbiter": "opus"}, f"rc {rc} {m}")
    cat = json.loads((r / "swarmer/catalog.json").read_text(encoding="utf-8"))
    db = {k: {v["id"]: v["former"] for v in json.loads((TREE / "db" / f).read_text(encoding="utf-8"))[e] if v.get("former")}
          for k, f, e in (("former", "professionals.json", "entries"), ("former_cores", "cores.json", "cores"))}
    ids = {x["id"] for x in cat["roles"]}
    check("J8.catalog", cat.get("former") == db["former"] and cat.get("former_cores") == db["former_cores"]
          and len(cat["former"]) == 99 and len(cat["former_cores"]) == 7 and set(cat["former"]) <= ids and cat["former"]["arbiter"] == ["arbitro"],
          {k: len(cat.get(k) or {}) for k in db})


def juries(d):
    """J3: the same jury, counted by 5.6.1 and by this version, gives the same outcome, byte for byte."""
    src = HERE / "fixtures" / "juries-4.0"
    if not src.is_dir():
        raise Skip("tests/fixtures/juries-4.0 is not here (an installation)")
    q = old("5.6.1", "it", d / "old")
    r = fresh(d / "new", "it")
    clis = [next(x / f / "jury.py" for f in ("swarmer", "sciame") if (x / f / "jury.py").is_file()) for x in (q, r)]
    names, bad, n = sorted(p.name for p in src.iterdir() if p.is_dir()), [], 0
    for name in names:
        got = []
        for k, cli in enumerate(clis):
            f = d / f"{name}-{k}" / name
            shutil.copytree(str(src / name), str(f))
            for x in f.glob("ESITO_giro_*.json"):
                x.unlink()
            rc, out = py(cli, "conta", f, "0", cwd=f.parent)
            if "usage" in out or "invalid choice" in out:
                raise RuntimeError(out[-300:])
            res = {x.name: x.read_bytes() for x in f.glob("ESITO_giro_*.json")}
            got.append((rc, res, out.replace(str(f), "F").replace(str(cli), "J")))
            n += bool(res)
        if got[0] != got[1]:
            bad.append((name, got[0][0], got[1][0], got[1][2][-120:]))
    check("J3.recount", not bad and len(names) == 12 and n > 0, f"{bad} outcomes {n}")
    # N-1: the marker of a jury (sigle in giuria.json), sealed again: 2 counts as before, an unknown value is refused
    wrong = []
    for name in ("leggera_approvata", "leggera_ordinaria"):
        ref = None
        for v in (None, "2", "3", "true", '"2"', "null"):
            f = d / f"mark-{name}-{re.sub('[^a-z0-9]', '', str(v))}{len(str(v))}" / name
            shutil.copytree(str(src / name), str(f))
            for x in f.glob("ESITO_giro_*.json"):
                x.unlink()
            g, a = f / "giuria.json", (f / "giuria.json").read_bytes()
            if v is not None:
                g.write_bytes(a.replace(b"{", b'{"sigle": ' + v.encode() + b",", 1))
            b = g.read_bytes()
            shas = [hashlib.sha256(x).hexdigest() for x in (a, b)]
            seals = f / "SIGILLI.md"
            if v is not None and shas[0] not in seals.read_text(encoding="utf-8"):
                raise RuntimeError("the seal of giuria.json is not where the fixture looks for it")
            seals.write_text(seals.read_text(encoding="utf-8").replace(*shas), encoding="utf-8")
            s = snap(f)
            rc, out = py(clis[1], "conta", f, "0", cwd=f.parent)
            made = {x.name: x.read_text(encoding="utf-8").replace(shas[1], shas[0]) for x in f.glob("ESITO_giro_*.json")}
            if v is None:
                ref = (rc, made)
            elif v == "2":
                wrong += [] if (rc, made) == ref and made else [(name, v, rc, out[-120:])]
            elif rc == 0 or diff(s, snap(f)) or "Traceback" in out:
                wrong.append((name, v, rc, out[-120:]))
    check("N-1.jury", not wrong, wrong)
    check("J3.some-outcomes", n >= 12, f"{n} outcomes of 24 runs: the comparison may be empty")


def crossroads(d):
    r = fresh(d / "p")
    must(py(ENG, "--swarm", r / "swarmer", "extensions", "--add", "crossroads", cwd=r))
    c = prepare(r, "x6", "--strategy", "single")
    must(gate(c, "f0"))
    X = [ENG, "--swarm", r / "swarmer", "crossroads"]
    refuses("SHOW.no-view", r / ".swarmer", lambda: py(*X, "show", "U-0123456789ab", cwd=r), "unknown id")
    rc, out = py(*X, "derive", cwd=r)
    view = " ".join(p.read_text(encoding="utf-8", errors="replace") for p in (r / ".swarmer/crossroads").rglob("*") if p.is_file())
    check("X-ext.reads-ids-2", rc == 0 and "x6@" in view and "SOURCE-ERROR" not in out + view, f"rc {rc} {out[-300:]}")
    refuses("SHOW.with-view", r / ".swarmer", lambda: py(*X, "show", "U-0123456789ab", cwd=r), "unknown id")
    ids = []
    for by in ("arbitro", "arbiter"):
        q = d / by
        shutil.copytree(str(r), str(q), symlinks=True)
        rc, out = py(ENG, "--swarm", q / "swarmer", "crossroads", "decide", "--question", "q?", "--options", "(a) x | (b) y",
                     "--chose", "(a)", "--rationale", "z", "--by", by, "--authority", "delegated:who:" + by, "--time", "2026-12-20T09:00:00+01:00", cwd=q)
        recs = sorted((q / ".swarmer/crossroads/records").glob("U-*.md"))
        ids.append((rc, [p.name for p in recs], [p.read_text(encoding="utf-8") for p in recs], out[-200:]))
    check("X-ext.by", ids[0][:3] == ids[1][:3] and ids[0][0] == 0 and len(ids[0][1]) == 1 and "BY arbiter" in ids[0][2][0], [x[0::3] for x in ids])
    m = c / "MANIFEST.json"
    m.write_text(m.read_text(encoding="utf-8").replace('"ids": 2', '"ids": 3'), encoding="utf-8")
    rc, out = py(*X, "derive", cwd=r)
    log = " ".join(p.read_text(encoding="utf-8", errors="replace") for p in (r / ".swarmer/crossroads").rglob("*") if p.is_file())
    check("X-ext.bad-marker", "Traceback" not in out and "SOURCE-ERROR" in out + log, f"rc {rc} {out[-300:]}")


def b4c(d):
    if not FLOOR:
        raise Skip("checks.py needs Python 3.10")
    r = fresh(d / "p")
    must(py(r / "swarmer/convene.py", "prepare", "--name", "in", "--strategy", "single", "--profile", "code", "--question", "q", cwd=r))
    must(py(r / "swarmer/convene.py", "prepare", "--name", "out", "--strategy", "single", "--profile", "code", "--question", "q",
            "--dest", r / "elsewhere", cwd=r))
    got = {}
    for name, base in (("in", r / ".swarmer"), ("out", r / "elsewhere")):
        c = next(base.glob("*-" + name))
        ct = c / "CONTRACT.md"
        ct.write_text(ct.read_text(encoding="utf-8").replace("<to fill in>", "filled"), encoding="utf-8")
        a = snap(r / ".swarmer")
        rc, out = py(r / "swarmer/convene.py", "gate", c, "f0", "--notes", "x", "--checks", "", cwd=r)
        got[name] = (rc, out.count("not logged (Outside)"), [k for k in diff(a, snap(r / ".swarmer")) if k.startswith("checks")], out[-200:])
    check("B4c.outside", got["out"][:3] == (0, 1, []), got["out"])
    check("B4c.inside", got["in"][0] == 0 and got["in"][1] == 0 and "checks/FIRES.jsonl" in got["in"][2], got["in"])


# --- LOCK ---

def lock(d):
    """ITEM_SPECS §2 through main() of a copy of assemble.py's folder, with an owner store of the fixture."""
    if not FLOOR:
        raise Skip("checks.py needs Python 3.10")
    when = "2026-12-20T09:00:00+01:00"
    policy = {"default": {"cap": 2048, "class": "U", "kind": "other", "render": "verbatim", "tier": "T3"},
              "format": "swarmer-assembly-policy/2",
              "rules": [{"cap": 65536, "class": "L", "kind": "owner_record", "re": r"\.swarmer/crossroads/records/U-[0-9a-f]{12}\.md",
                         "render": "pointer", "tier": "T0"}]}
    path = TREE / "engine/ecc_core/assemble.py"

    def run(name, approve=True, after=None):
        root, store = d / name / "p", d / name / "owner"
        c, recs = root / ".swarmer/c1", root / ".swarmer/crossroads/records"
        put(c / "MANIFEST.json", json.dumps({"name": "c1", "created": when, "ids": 2}))
        put(c / "CONTRACT.md", "# Contract\n")
        put(root / ".swarmer/ecc/packs/i.md", "an item\n")
        put(root / ".swarmer/policy.json", json.dumps(policy))
        cert = json.dumps({"verdict": "admit", "admits": [hashlib.sha256(b"an item\n").hexdigest()], "section": "data", "rests_on": []})
        put(c / "CERT.json", cert)
        (store / "records").mkdir(parents=True)
        store.parent.chmod(0o700), store.chmod(0o700), (store / "records").chmod(0o700)

        def record(extra):
            b = (f"KIND user\nTIME {when}\nBY user\nAUTHORITY owner\nQUESTION admit\nOPTIONS (a) x | (b) y\nCHOSE (a)\n" + extra)
            rid = "U-" + hashlib.sha256(b.encode()).hexdigest()[:12]
            put(recs / f"{rid}.md", b)
            return rid

        def vouch(rid):
            b = (recs / f"{rid}.md").read_bytes()
            put(store / "records" / f"{rid}.md", b.decode(), 0o600)
            with open(str(store / "approved.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps({"id": rid, "sha256": hashlib.sha256(b).hexdigest(), "time": when}) + "\n")
            (store / "approved.jsonl").chmod(0o600)
        rid = record(f"EVIDENCE c1@{when}/CERT.json@{hashlib.sha256(cert.encode()).hexdigest()[:12]}\n")
        if approve:
            vouch(rid)
        if after:
            after(recs / f"{rid}.md", store, rid, record, vouch)
        spec = importlib.util.spec_from_file_location("assemble_o60", str(path))
        A = importlib.util.module_from_spec(spec)
        sys.modules["assemble_o60"] = A
        spec.loader.exec_module(A)
        if hasattr(A, "_checks"):
            A._checks().U2_OWNER_DIR = str(store)          # never the host's
        put(d / name / "cands", ".swarmer/ecc/packs/i.md\t*\t*\n")
        put(d / name / "finds", "")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            rc = A.main(["lock", str(root), ".swarmer/c1", ".swarmer/policy.json", str(d / name / "cands"), "--findings",
                         str(d / name / "finds"), "--findings-rc", "0", "--records-digest", A.records_digest(str(root), A.NAMES)])
        rows = [x.split("\t") for x in out.getvalue().splitlines()]
        return rc, sum(x[0] == "admit" for x in rows), next((x[4] for x in rows if x[0] == "owner" and x[1] == rid), None)

    def edit(p, a, b):
        p.write_text(p.read_text(encoding="utf-8").replace(a, b), encoding="utf-8")

    def later(vouched):
        def fn(p, store, rid, record, vouch):
            w = record(f"SUPERSEDES {rid}\n")
            if vouched:
                vouch(w)
        return fn
    got = run("yes")
    check("LOCK.approved", got == (0, 1, "live"), got)
    for name, kw in (("unapproved", {"approve": False}),
                     ("changed", {"after": lambda p, *a: edit(p, "QUESTION admit", "QUESTION admiT")}),
                     ("superseded", {"after": later(False)}),
                     ("superseded-approved", {"after": later(True)}),
                     ("store-file-changed", {"after": lambda p, s, rid, *a: edit(s / "records" / p.name, "QUESTION admit", "QUESTION admiT")}),
                     ("list-names-other-bytes", {"after": lambda p, s, rid, *a: edit(s / "approved.jsonl", '"sha256": "', '"sha256": "0')}),
                     ("list-empty", {"after": lambda p, s, *a: put(s / "approved.jsonl", "", 0o600)})):
        got = run(name, **kw)
        check(f"LOCK.{name}", got[0] == 0 and got[1] == 0 and got[2] not in (None, "", "live"), got)


def main():
    print(f"python {sys.version.split()[0]}; tree {'this one' if TREE == SOURCE else TREE}\ndeclared M {DECLARED}", flush=True)
    five = "claude,codex,antigravity,gemini,agents"
    for v, lang, targets in (("5.0", "en", "claude"), ("5.4.0", "en", five), ("5.6.1", "en", five), ("5.6.1", "it", "claude")):
        group(f"trip-{v}-{lang}", 7, round_trip(v, lang, targets))
    for name, n, fn in (("requires", 5, m2_j7), ("changed", 6, changed_between), ("odd", 5, odd_states), ("disk-full", 3, disk_full),
                        ("stops-en", 3, stops("en")), ("stops-it", 3, stops("it")), ("edits-en", 4, edits("en")), ("edits-it", 4, edits("it")),
                        ("edges", 10, edges), ("close-branch-en", 3, printed_close("en")), ("close-branch-it", 3, printed_close("it")),
                        ("printed-paths-en", 7, printed_paths("en")), ("printed-paths-it", 7, printed_paths("it")), ("broken-config", 2, broken_config),
                        ("point-alone", 4, point_alone), ("pending-answers", 14, pending_answers), ("links", 6, own_links), ("own-names", 8, own_names),
                        ("merge-db", 5, merge_text), ("pending", 6, pending_rule), ("pending-fan-out", 1, pending_fan_out),
                        ("pending-records", 3, pending_records), ("born60", 4, born60), ("one-spelling", 8, one_spelling),
                        ("relocation", 7, relocation), ("agent-line", 6, agent_line), ("old-engine", 1, old_engine), ("typed", 4, typed),
                        ("juries", 3, juries), ("crossroads", 5, crossroads), ("b4c", 2, b4c), ("lock", 8, lock)):
        group(name, n, fn)
    if not ONLY and len(results) != DECLARED:
        show("M.declared", "ERROR", f"{len(results)} checks, {DECLARED} declared")
    n = {s: sum(r[1] == s for r in results) for s in ("PASS", "FAIL", "ERROR", "SKIP")}
    print(f"\n{n['PASS']}/{max(len(results), 0 if ONLY else DECLARED)} checks passed; FAIL {n['FAIL']}, ERROR {n['ERROR']}, SKIP {n['SKIP']}")
    sys.exit(1 if n["FAIL"] or n["ERROR"] else 0)


if __name__ == "__main__":
    main()
