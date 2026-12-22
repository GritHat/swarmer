#!/usr/bin/env python3
"""Tests of crossroads 1.2 (swarmer 5.6, lane L4b): the owner store channel (O-4, T9) and K-057's hunks (O-10).

python3 -I -B tests/test_crossroads12.py   (stdlib only; no network, no model, no root; writes only in a temporary
folder, removed at the end). The owner store is a fixture folder of this uid, set through owner.py's harness hooks
(OWNER_DIR, OWNER_BASE) in this process; the real /var/lib/swarmer is never read or written. Checks that need two real
uids are not here: they are the user's tests/real_uid run (O-8). checks.py's floor is Python 3.10: below it the
owner_bytes check tests checks.py's refusal and counts it as PASS.
Each check prints «<id> PASS|FAIL|ERROR <detail>»; the last line is «N/M checks passed; FAIL f, ERROR e, SKIP k».
"""
import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
EXT = SOURCE / "extensions" / "crossroads"
sys.dont_write_bytecode = True
for _p in (str(EXT / "engine"), str(SOURCE / "engine")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
for _k in [k for k in os.environ if k.startswith(("SWARMER_", "SCIAME_"))]:
    del os.environ[_k]
import crossroads as X  # noqa: E402
import extensions as E  # noqa: E402

DECLARED_M = 14   # S6.4 (swarmer-56-fix3, U-56f57a002d6f): + o11-pin-one-byte (x11), + o4e-owner-base-alone
T0 = "2026-12-19T08:00:00+01:00"
RESULTS = []
ENGINE_NAMES = ["backtrack.py", "crossroads.py", "hunksha.py", "owner.py"]   # checks.py's ENGINE_MANIFEST names


def check(cid, ok, detail=""):
    RESULTS.append(bool(ok))
    print(f"{cid} {'PASS' if ok else 'FAIL'} {' '.join(str(detail).split())[:300]}".rstrip(), flush=True)


def error(cid, e):
    RESULTS.append(None)
    print(f"{cid} ERROR {type(e).__name__}: {' '.join(str(e).split())[:300]}", flush=True)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def cx(root, *argv, lang="en"):
    """crossroads in this process, as the extension mechanism calls it: (rc, stdout, stderr)."""
    ctx = {"swarm": SOURCE, "root": Path(root), "lang": lang, "state": None, "i18n": E.i18n(SOURCE, "crossroads", lang)}
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = X.main([str(a) for a in argv], ctx)
        except SystemExit as e:
            rc = e.code if isinstance(e.code, int) else 1
            if not isinstance(e.code, int) and e.code is not None:
                print(e.code, file=sys.stderr)
    return rc, out.getvalue(), err.getvalue()


def project(base, name):
    r = base / name
    (r / ".swarmer").mkdir(parents=True)
    return r


def records(r):
    d = r / ".swarmer" / "crossroads" / "records"
    return {p.name: p.read_bytes() for p in sorted(d.glob("*.md"))} if d.is_dir() else {}


def decide(r, *extra, q="q", lang="en"):
    argv = ["decide", "--question", q, "--options", "(a) x | (b) y", "--chose", "a", "--rationale", "r", "--time", T0]
    if lang == "it":
        argv = ["decide", "--domanda", q, "--opzioni", "(a) x | (b) y", "--scelta", "a", "--motivazione", "r", "--time", T0]
    return cx(r, *argv, *extra, lang=lang)


def view(r):
    p = r / ".swarmer" / "crossroads" / "view" / "graph.jsonl"
    return {o["id"]: o for o in (json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip())}


def finds(r):
    p = r / ".swarmer" / "crossroads" / "view" / "REPORT.tsv"
    return [x.split("\t") for x in p.read_text(encoding="utf-8").splitlines()] if p.is_file() else []


class Store:
    """A fixture owner store of this uid: <base>/<user>/owner/{records/<id>.md 0600, approved.jsonl 0600}, folders 0700."""

    def __init__(s, base, user="owner-fixture"):
        s.base = base / "var-lib-swarmer"
        s.dir = s.base / user / "owner"
        (s.dir / "records").mkdir(parents=True)
        for d in (s.base, s.base / user):
            os.chmod(d, 0o755)
        for d in (s.dir, s.dir / "records"):
            os.chmod(d, 0o700)
        s.log = s.dir / "approved.jsonl"
        s.log.write_bytes(b"")
        os.chmod(s.log, 0o600)

    def approve(s, rid, b, line_sha=None):
        p = s.dir / "records" / f"{rid}.md"
        if not p.exists():
            p.write_bytes(b)
            os.chmod(p, 0o600)
        with open(s.log, "ab") as fh:
            fh.write((json.dumps({"id": rid, "sha256": line_sha or sha(b), "time": T0}) + "\n").encode())

    def hook(s, m, owner_dir=None):
        if m is None:   # v5.5.0 (the bite control): no owner store channel to point at the fixture
            return
        m.OWNER_BASE = str(s.base)
        m.OWNER_DIR = str(owner_dir or s.dir)


def owner_mod():
    """crossroads' owner.py, or None (v5.5.0: no owner store channel; the behaviour checks then run unhooked)."""
    m = getattr(X, "owner_module", None)
    return m() if m is not None else None


def unhook():
    m = getattr(X, "owner_module", None)
    o = m() if m else None
    if o is not None:
        o.OWNER_DIR, o.OWNER_BASE = None, "/var/lib/swarmer"


def body(authority="owner", extra=()):
    lines = ["KIND user", f"TIME {T0}", "BY user", f"AUTHORITY {authority}", "QUESTION q", "OPTIONS (a) x | (b) y",
             "CHOSE (a)", "REJECTED none", "RATIONALE r", "IMPACT none", "EVIDENCE none", "DEPENDS-ON none", *extra]
    return ("\n".join(lines) + "\n").encode()


# ------------------------------------------------------------------------------------------------------------- checks
def t_version(base):
    m = json.loads((EXT / "extension.json").read_text(encoding="utf-8"))
    check("v12-version", m.get("version") == "1.2" and X.VERSION == "1.2", f"extension.json {m.get('version')}, "
          f"crossroads.VERSION {X.VERSION}")


def t_owner_accepts(base):
    o = owner_mod()
    if o is None:
        return check("o4a-store-vouches", False, "extensions/crossroads/engine/owner.py is absent (no owner store reader)")
    s = Store(base / "acc")
    b = body()
    rid = "U-" + sha(b)[:12]
    s.approve(rid, b)
    s.hook(o)
    v, got = o.verified_bytes("ignored", rid)
    check("o4a-store-vouches", v.get("ok") is True and got == b and o.verify("x", rid).get("ok") is True, v)


def t_owner_refuses(base):
    o = owner_mod()
    if o is None:
        return check("o4b-store-refuses", False, "extensions/crossroads/engine/owner.py is absent (no owner store reader)")
    s = Store(base / "ref")
    s.hook(o)
    cases = {}

    def put(tag, b, name=None, mode=0o600, line_sha=None):
        rid = name or "U-" + sha(b)[:12]
        p = s.dir / "records" / f"{rid}.md"
        p.write_bytes(b)
        os.chmod(p, mode)
        s.approve(rid, b, line_sha)
        return rid

    cases["absent"] = "U-" + sha(body(extra=("SUPERSEDES none",)))[:12]
    cases["sha-mismatch"] = put("m", body("owner", ("ADMITS a",)), line_sha="0" * 64)
    b = body("owner", ("ADMITS b",))
    rid = put("l", b)
    s.approve(rid, b, "1" * 64)                     # a later approval line for other bytes wins
    cases["not-last-line"] = rid
    cases["group-writable"] = put("g", body("owner", ("ADMITS c",)), mode=0o620)
    cases["other-writable"] = put("w", body("owner", ("ADMITS d",)), mode=0o602)
    b = body("owner", ("ADMITS e",))
    rid = "U-" + sha(b)[:12]
    (base / "elsewhere.md").write_bytes(b)
    os.symlink(base / "elsewhere.md", s.dir / "records" / f"{rid}.md")
    s.approve(rid, b)
    cases["symlink"] = rid
    b = body("owner", ("ADMITS f",))
    cases["id-not-sha"] = put("i", b, name="U-0123456789ab")
    b = body("owner", ("ADMITS g",))
    rid = put("h", b)
    os.link(s.dir / "records" / f"{rid}.md", base / "hardlink.md")
    cases["two-links"] = rid
    got = {k: o.verified_bytes("x", v) for k, v in cases.items()}
    got["bad-id"] = o.verified_bytes("x", "U-XYZ")
    s.hook(o, owner_dir=base / "ref" / "nowhere" / "owner")
    got["store-missing"] = o.verified_bytes("x", cases["sha-mismatch"])
    s.hook(o)
    bad = {k: v for k, v in got.items() if v[0].get("ok") is not False or v[1] is not None}
    check("o4b-store-refuses", len(got) == 10 and not bad, f"{len(got) - len(bad)}/{len(got)} refused; not: {sorted(bad)}")


def t_checks_owner_bytes(base):
    o = owner_mod()
    src = SOURCE / "engine" / "ecc_core" / "checks.py"
    if sys.version_info < (3, 10):
        try:
            m = types.ModuleType("checks_floor_probe")
            m.__file__ = str(src)
            exec(compile(src.read_bytes(), str(src), "exec", dont_inherit=True), m.__dict__)
            ok, why = False, "checks.py loaded below 3.10"
        except Exception as e:   # the floor: checks.py refuses to load below 3.10 (counted PASS, never SKIP)
            ok, why = ("3.10" in str(e) or isinstance(e, (SyntaxError, TypeError))), f"{type(e).__name__}: {e}"
        check("o4a-checks-owner-bytes", ok, f"floor refusal on {sys.version.split()[0]}: {why}")
        return
    saved = dict(sys.modules)
    try:
        m = types.ModuleType("checks")
        m.__file__ = str(src)
        sys.modules["checks"] = m
        exec(compile(src.read_bytes(), str(src), "exec", dont_inherit=True), m.__dict__)
        r = project(base, "chk")
        s = Store(base / "chkstore")
        b = body()
        rid = "U-" + sha(b)[:12]
        recs = r / ".swarmer" / "crossroads" / "records"
        recs.mkdir(parents=True)
        (recs / f"{rid}.md").write_bytes(b)
        ab = body("user", ("SUPERSEDES " + rid,))   # the agent's record, in records/ only
        aid = "U-" + sha(ab)[:12]
        (recs / f"{aid}.md").write_bytes(ab)
        s.approve(rid, b)
        st = str(r / ".swarmer")
        shipped = tuple(m.ENGINE_MANIFEST)
        # S6.2 (the merge re-pinned O-11 in checks.py): the 5.5.0 stub pin is set here, so the refusal is still shown
        m.ENGINE_MANIFEST = (("owner.py", 3283, "e7553f357c7d17903643a4290521da216c01af0682f8522f2c9ecdfe8f474275"),) \
            + shipped[1:]
        m._U2_MOD.clear()
        u = m._u2()
        unpinned = m.owner_bytes(st, rid) is None and "engine-unpinned" in str(m.U2_LOAD_ERROR)   # 5.5.0's pin
        op = EXT / "engine" / "owner.py"
        if not op.is_file():   # v5.5.0: no owner.py; checks.py says so and refuses every owner record
            return check("o4a-checks-owner-bytes", False, f"owner.py absent; 5.5.0 owner_bytes "
                         f"{m.owner_bytes(st, rid)!r}, load error {m.U2_LOAD_ERROR}")
        ob = op.read_bytes()
        m.ENGINE_MANIFEST = shipped   # S6.2: checks.py's own O-11 tuple, which must pin this very owner.py
        unpinned = unpinned and shipped[0] == ("owner.py", len(ob), sha(ob))
        m._U2_MOD.clear()
        u = m._u2()
        if u is not None and hasattr(u, "OWNER_DIR"):
            s.hook(u)
        got, agent = m.owner_bytes(st, rid), m.owner_bytes(st, aid)
        check("o4a-checks-owner-bytes", unpinned and got == b and agent is None and m.U2_LOAD_ERROR is None,
              f"5.5.0 pin refused: {unpinned}; re-pinned: owner record {got == b}, agent record {agent is None}; "
              f"load error {m.U2_LOAD_ERROR}")
    finally:
        for k in [k for k in sys.modules if k not in saved]:
            del sys.modules[k]


def t_supersede(base):
    o = owner_mod()
    s = Store(base / "sup")
    s.hook(o)
    r = project(base, "sup")
    rc, u1, e = decide(r, "--authority", "owner", q="owner decision")
    u1 = u1.strip()
    s.approve(u1, records(r)[f"{u1}.md"])
    rc2, u2, e2 = decide(r, "--authority", "user", "--supersedes", u1, q="agent says user")
    rc3, u3, e3 = decide(r, "--authority", "owner", "--supersedes", u1, q="agent says owner")
    cx(r, "derive", "--git", "no")
    v, fs = view(r), finds(r)
    au = [f for f in fs if f[0] == "AUTHORITY" and "does not vouch" in f[-1]]
    check("o4c-t9-unvouched-not-applied", rc == rc2 == rc3 == 0 and v[u1]["lifecycle"] == "decided" and len(au) == 2,
          f"rc {rc} {rc2} {rc3}; lifecycle {v.get(u1, {}).get('lifecycle')}; AUTHORITY findings {len(au)}; {e2}{e3}")
    # the 1.1 order among unvouched records, and a vouched record superseding a vouched one
    r2 = project(base, "order")
    _, a1, _ = decide(r2, "--authority", "owner", q="a1")
    _, a2, _ = decide(r2, "--authority", "user", "--supersedes", a1.strip(), q="a2")
    _, b1, _ = decide(r2, "--authority", "owner", q="b1")
    _, b2, _ = decide(r2, "--authority", "owner", "--supersedes", b1.strip(), q="b2")
    _, c1, _ = decide(r2, "--authority", "owner", q="c1")
    _, c2, _ = decide(r2, "--authority", "binding", "--supersedes", c1.strip(), q="c2")
    a1, a2, b1, b2, c1, c2 = (x.strip() for x in (a1, a2, b1, b2, c1, c2))
    rs = records(r2)
    s.approve(b1, rs[f"{b1}.md"])
    s.approve(b2, rs[f"{b2}.md"])
    cx(r2, "derive", "--git", "no")
    v = view(r2)
    check("o4c-order-kept", v[a1]["lifecycle"] == "superseded" and v[b1]["lifecycle"] == "superseded"
          and v[c1]["lifecycle"] == "decided",
          f"unvouched→unvouched {v[a1]['lifecycle']}, vouched→vouched {v[b1]['lifecycle']}, binding→owner {v[c1]['lifecycle']}")


def t_default_and_agent(base):
    o = owner_mod()
    if o is not None:
        o.OWNER_BASE, o.OWNER_DIR = str(base / "no-owner-base"), None   # a host without an owner setup
    r = project(base, "dflt")
    rc, rid, e = decide(r)
    b = records(r).get(f"{rid.strip()}.md", b"")
    check("o4d-default-user", rc == 0 and b"\nAUTHORITY user\n" in b and b"AUTHORITY owner" not in b, (rc, e, b[:80]))
    s = Store(base / "agent")
    s.hook(o, owner_dir=s.base / "swarmer-agent" / "owner")   # a host set up for an owner, this uid has no store
    r = project(base, "agent")
    before = records(r)
    outs = [decide(r, *x, q=f"agent {i}") for i, x in enumerate((("--authority", "owner"), ("--authority", "user"), ()))]
    same = records(r) == before
    rc_b, _, _ = decide(r, "--authority", "binding", q="agent binding")
    rc_it, _, e_it = decide(r, "--autorita", "owner", q="agente", lang="it")
    check("o4d-agent-refused", [x[0] for x in outs] == [1, 1, 1] and same and rc_b == 0 and rc_it == 1
          and "nulla scritto" in e_it and all("nothing written" in x[2] for x in outs),
          f"rc {[x[0] for x in outs]}, 0 files {same}, binding rc {rc_b}, it rc {rc_it}")
    s.hook(o)


def t_admits(base):
    o = owner_mod()
    s = Store(base / "adm")
    s.hook(o)
    r = project(base, "adm")
    cut = "ab" * 32
    rc, rid, e = decide(r, "--authority", "owner", "--admits", "row-b row-a row-a", "--recovery", cut)
    want = body("owner", ("ADMITS row-a row-b", f"RECOVERY {cut}"))
    rc_it, rid_it, e_it = decide(r, "--autorita", "owner", "--ammette", "row-a", q="it", lang="it")
    b_it = records(r).get(f"{rid_it.strip()}.md", b"")
    check("o10a-admits-recovery", rc == 0 and rid.strip() == "U-" + sha(want)[:12]
          and records(r).get(f"{rid.strip()}.md") == want and rc_it == 0 and b"\nADMITS row-a\n" in b_it,
          f"rc {rc} {e[-120:]}; it rc {rc_it} {e_it[-80:]}")
    before = records(r)
    bad = [decide(r, "--authority", "binding", "--admits", "row-a", q="b1"),
           decide(r, "--authority", "owner", "--admits", "Bad_Row", q="b2"),
           decide(r, "--authority", "owner", "--recovery", "xyz", q="b3")]
    check("o10b-admits-refused", [x[0] for x in bad] == [1, 1, 1] and records(r) == before
          and "ADMITS needs AUTHORITY owner" in bad[0][2] and "not sorted distinct row ids" in bad[1][2]
          and "not sorted distinct sha256 cuts" in bad[2][2], [(x[0], x[2][-80:]) for x in bad])
    nb = body("owner", ()).replace(b"RATIONALE r", b"RATIONALE r\x00hidden")
    nid = "U-" + sha(nb)[:12]
    (r / ".swarmer" / "crossroads" / "records").mkdir(parents=True, exist_ok=True)
    (r / ".swarmer" / "crossroads" / "records" / f"{nid}.md").write_bytes(nb)
    before = records(r)
    rc_n, _, e_n = decide(r, "--authority", "owner", "--admits", "row-a\x00row-b", q="nul")
    cx(r, "derive", "--git", "no")
    inv = [f for f in finds(r) if f[0] == "INVALID-RECORD" and f[1] == nid and "NUL" in f[-1]]
    check("o10c-nul-refused", inv and rc_n == 1 and records(r) == before, f"INVALID-RECORD {len(inv)}; decide rc {rc_n}")


def t_pin_one_byte(base):
    """x11 (U-56f57a002d6f, the metrologo's): checks.py's ENGINE_MANIFEST pin refuses a 1-byte flip and a 1-byte append to
    crossroads' owner.py (in a scratch copy of its engine folder) and admits the shipped bytes. Below checks.py's 3.10
    floor the floor refusal is counted, as o4a-checks-owner-bytes does."""
    src = SOURCE / "engine" / "ecc_core" / "checks.py"
    if sys.version_info < (3, 10):
        try:
            m = types.ModuleType("checks_floor_probe")
            m.__file__ = str(src)
            exec(compile(src.read_bytes(), str(src), "exec", dont_inherit=True), m.__dict__)
            ok, why = False, "checks.py loaded below 3.10"
        except Exception as e:   # the floor (counted PASS, never SKIP)
            ok, why = ("3.10" in str(e) or isinstance(e, (SyntaxError, TypeError))), f"{type(e).__name__}: {e}"
        return check("o11-pin-one-byte", ok, f"floor refusal on {sys.version.split()[0]}: {why}")
    saved = dict(sys.modules)
    try:
        m = types.ModuleType("checks")
        m.__file__ = str(src)
        sys.modules["checks"] = m
        exec(compile(src.read_bytes(), str(src), "exec", dont_inherit=True), m.__dict__)
        eng = Path(os.path.realpath(str(base))) / "engine"
        shutil.copytree(str(EXT / "engine"), str(eng))
        op = str(eng / "owner.py")
        ob = Path(op).read_bytes()
        got = {}
        h, b = m.unpinned(op)
        got["shipped"] = h == [] and b == ob
        Path(op).write_bytes(ob[:-1] + bytes([ob[-1] ^ 1]))
        h, b = m.unpinned(op)
        got["flip"] = h == [op] and b is None
        Path(op).write_bytes(ob + b" ")
        h, b = m.unpinned(op)
        got["append"] = h == [op] and b is None
        check("o11-pin-one-byte", all(got.values()), f"{got}; pin {m.ENGINE_MANIFEST[0][1]} {m.ENGINE_MANIFEST[0][2][:12]}")
    finally:
        for k in [k for k in sys.modules if k not in saved]:
            del sys.modules[k]


def t_owner_base_alone(base):
    """U-56f57a002d6f (the debugger's nit 1): owner_dir() reads OWNER_BASE when called, so OWNER_BASE alone (OWNER_DIR
    None) moves owner_dir() and owner_refuses(). owner_refuses() is asked only once owner_dir() is under the fixture
    base: a reader that still names the host's path is shown by its string, never stat'ed."""
    o = owner_mod()
    if o is None:
        return check("o4e-owner-base-alone", False, "extensions/crossroads/engine/owner.py is absent (no owner store reader)")
    import pwd
    fb = Path(os.path.realpath(str(base))) / "var-lib-swarmer"
    fb.mkdir()
    o.OWNER_BASE, o.OWNER_DIR = str(fb), None
    want = os.path.join(str(fb), pwd.getpwuid(os.getuid()).pw_name, "owner")
    got = o.owner_dir()
    if got != want:
        return check("o4e-owner-base-alone", False, f"owner_dir() {got!r}, not under the fixture base {str(fb)!r} "
                     "(owner_refuses not asked)")
    no_folder = X.owner_refuses()   # a set-up host where this uid has no owner folder: refused (the agent's case)
    os.makedirs(want)
    with_folder = X.owner_refuses()   # the owner's folder exists: not refused
    check("o4e-owner-base-alone", no_folder is True and with_folder is False,
          f"owner_dir() {got!r}; owner_refuses without the folder {no_folder}, with it {with_folder}")


def t_folder(base):
    names = sorted(os.listdir(EXT / "engine"))
    check("o4-folder-pinned", names == ENGINE_NAMES, f"{names}")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        os.environ["GIT_CEILING_DIRECTORIES"] = str(base.resolve().parent)
        for name, fn in (("version", t_version), ("accepts", t_owner_accepts), ("refuses", t_owner_refuses),
                         ("checks", t_checks_owner_bytes), ("supersede", t_supersede), ("default", t_default_and_agent),
                         ("admits", t_admits), ("folder", t_folder), ("pin", t_pin_one_byte),
                         ("base", t_owner_base_alone)):
            d = base / name
            d.mkdir()
            n = len(RESULTS)
            try:
                fn(d)
            except Exception as e:   # a crash of a group is its checks' failure, never a traceback that hides the others
                error(f"{name}.crash", e)
            finally:
                unhook()
            del n
    passed = sum(1 for x in RESULTS if x is True)
    failed = sum(1 for x in RESULTS if x is False)
    errors = sum(1 for x in RESULTS if x is None)
    if len(RESULTS) != DECLARED_M:
        print(f"M.declared FAIL declared {DECLARED_M}, counted {len(RESULTS)}", flush=True)
        failed += 1
    print(f"{passed}/{DECLARED_M} checks passed; FAIL {failed}, ERROR {errors}, SKIP 0", flush=True)
    return 1 if failed or errors else 0


if __name__ == "__main__":
    sys.exit(main())
