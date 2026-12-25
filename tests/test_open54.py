#!/usr/bin/env python3
"""5.4 suite for the PLAN_54 rows that had no suite test: R-5, R-7 (both limbs: the local translation under the new id,
and P04, the repair command for two arbiter folders), X-1, X-2, the 49 hostile cases of H-012 (C-1's lane pre-filter),
the R-4 refusal of an extension that asks for a newer swarmer (H-009) and the R-3 countersign of `criteria --marks`
(a U+00A0 before the digest is refused, U-6c4b2c07182f). Every check is tagged
B (behaviour: 5.4 changed it, so on 5.3.6 the same check fails by assertion) or C (control: the same on both).
python3 -I -B tests/test_open54.py [--engine-tree DIR]   DIR: another source tree (5.3.6 for the bite); default this one.
One line per check: `<id> <B|C> PASS|FAIL|ERROR|SKIP <detail>`. The H-012 checks need tests/fixtures/h012/ (not
installed): without it they SKIP on a line of their own and are counted apart. Every project is built in a temporary
folder under GIT_CEILING_DIRECTORIES; a refusal must leave files, folders, modes and symlinks as they were.
Exit 1 if a check is FAIL or ERROR."""
import contextlib
import difflib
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
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
sys.dont_write_bytecode = True
TREE = Path(sys.argv[2]).resolve() if len(sys.argv) == 3 and sys.argv[1] == "--engine-tree" else SOURCE
FIX = HERE / "fixtures"
sys.path.append(str(HERE))
import _pyshim as PY  # noqa: E402  (5.6 S6.4, K-007: the test-only boot of every child)
_OB_TMP = tempfile.mkdtemp(prefix="open54-owner-absent-")
import atexit as _atexit  # noqa: E402
_atexit.register(shutil.rmtree, _OB_TMP, True)
OB = os.path.join(_OB_TMP, "absent")   # the owner-store base of every reader of this suite: an absent fixture folder
results = []   # (id, tag, state)


def check(cid, tag, fn):
    try:
        state, detail = fn()
    except Exception as e:   # an exception is an ERROR, never a bite
        state, detail = "ERROR", f"{type(e).__name__}: {e}"
    results.append((cid, tag, state))
    print(f"{cid} {tag} {state} {str(detail)[:300]}", flush=True)


def verdict(ok, detail=""):
    return ("PASS" if ok else "FAIL"), detail


def snap(root: Path) -> dict:
    """Every entry under root: regular files by content, folders, modes and symlink targets (lstat, no follow)."""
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


def changed(a: dict, b: dict) -> list:
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def env(base: Path) -> dict:
    e = {k: v for k, v in os.environ.items() if not k.startswith(("SWARMER_", "SCIAME_"))}
    e.update(PATH="/usr/bin:/bin", GIT_CEILING_DIRECTORIES=str(base), GIT_CONFIG_NOSYSTEM="1",
             GIT_CONFIG_GLOBAL=os.devnull, HOME=str(base), PYTHONDONTWRITEBYTECODE="1")
    return e


def run(base: Path, *a, cwd=None):
    r = subprocess.run([*PY.boot(OB), *map(str, a)], capture_output=True, text=True, timeout=240,   # 5.6 S6.4 (K-007)
                       env=env(base), cwd=str(cwd or base), stdin=subprocess.DEVNULL)
    return r.returncode, (r.stdout + r.stderr).strip()


def jedit(p: Path, f):
    d = json.loads(p.read_text(encoding="utf-8"))
    f(d)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def fresh(base: Path, name: str, src: Path = None):
    src = src or TREE
    root = base / name
    root.mkdir(parents=True)
    rc, out = run(base, src / "engine/swarmer.py", "install", "--from", src, "--root", root, "--folder", "swarmer",
                  "--language", "en", "--targets", "claude")
    if rc != 0:
        raise RuntimeError(f"install rc {rc}: {out[-300:]}")
    return root, root / "swarmer"


CARD = "# Local cards\n\n### 1. {name} — `swarmer-{id}`\n\n- **In short:** {short}\n\nThe local card text of {id}.\n"


def local_card(sw: Path, cid: str):
    (sw / "local").mkdir(exist_ok=True)
    (sw / "local/AGENTS.md").write_text(CARD.format(name="Local judge", id=cid, short="a local override"),
                                         encoding="utf-8")


def delta(a: dict, b: dict, root: Path) -> str:
    """The effect of a command (R-5 «same effect», U-7f7d82d48183): each changed entry, one per line; an agent card
    with its content after, every other entry by path only (VERSION, catalog.json and the skills carry the version).
    6.0: the reference is 5.3.6's, so the arbiter's card is written back with its 5.x id (the name only)
    and the preamble's example of an id, 6.0's one declared change of it."""
    rows = []
    for k in changed(a, b):
        v = b.get(k)
        if k == ".claude/agents/swarmer-arbiter.md" and v is not None:
            text = (root / k).read_text(encoding="utf-8")
            k = ".claude/agents/swarmer-arbitro.md"
            v = v[:-1] + (hashlib.sha256(text.replace("swarmer-arbiter", "swarmer-arbitro").replace(
                "card text of arbiter", "card text of arbitro").replace("(`creative-2`)", "(`creativo-2`)").encode("utf-8")).hexdigest(),)
        state = "gone" if v is None else (v[0] + ":" + str(v[-1]) if k.startswith(".claude/agents/") else "changed")
        rows.append(f"{k}\t{state}")
    return "".join(r + "\n" for r in rows)


# ------------------------------------------------------------------------------------------------ the snapshot bites
def t_snapshot(base: Path):
    d = base / "snap"
    (d / "a").mkdir(parents=True)
    (d / "a/f.txt").write_text("x", encoding="utf-8")
    s0 = snap(d)
    (d / "empty").mkdir()
    s1 = snap(d)
    os.chmod(str(d / "a/f.txt"), 0o600)
    s2 = snap(d)
    os.symlink("nowhere", str(d / "dangling"))
    s3 = snap(d)
    caught = [changed(s0, s1) == ["empty"], changed(s1, s2) == ["a/f.txt"], changed(s2, s3) == ["dangling"]]
    return verdict(all(caught), f"mkdir, chmod, dangling symlink detected: {caught}")


# ------------------------------------------------------------------------------------------------ R-5, R-7, R-4 (b)
def t_r5_new_id(base: Path):
    root, sw = fresh(base, "r5-new")
    local_card(sw, "arbitro")   # a local card under a former id: 5.4 refused it, 6.0 prints the rename (R-1)
    b = snap(root)
    rc, out = run(base, sw / "engine/swarmer.py", "--swarm", sw, "regenerate")
    ch = changed(b, snap(root))
    return verdict(rc == 1 and not ch and "«swarmer-arbiter»" in out, f"rc {rc}, {len(ch)} entries changed {ch[:4]} | {out[-160:]}")


def t_r5_same_effect(base: Path):
    root, sw = fresh(base, "r5-same")
    local_card(sw, "arbiter")   # a same-id override: the effect must equal 5.3.6's (U-7f7d82d48183)
    b = snap(root)
    rc, out = run(base, sw / "engine/swarmer.py", "--swarm", sw, "regenerate")
    got = delta(b, snap(root), root)
    ref = FIX / "r5/delta_536.txt"
    if not ref.is_file():
        return "SKIP", "tests/fixtures/r5/delta_536.txt absent (an installation): not checked"
    want = "".join(x + "\n" for x in ref.read_text(encoding="utf-8").splitlines() if x and not x.startswith("#"))
    return verdict(rc == 0 and got == want, f"rc {rc}; diff: {list(difflib.unified_diff(want.splitlines(), got.splitlines(), lineterm=''))[2:8]}")


def t_r7(base: Path):
    root, sw = fresh(base, "r7")
    td = sw / "local/translations/en"
    td.mkdir(parents=True)
    (td / "arbitro.json").write_text(json.dumps({"id": "arbitro",   # as `translate` of 5.x left it
                                                 "language": "en", "name": "Zztest Arbiter",
                                                 "short": "zztest short", "keywords": ["zztest"],
                                                 "body": "Zztest body of the arbiter."}, indent=1) + "\n",
                                     encoding="utf-8")
    rc, out = run(base, sw / "engine/swarmer.py", "--swarm", sw, "regenerate")
    card = root / ".claude/agents/swarmer-arbiter.md"
    applied = card.is_file() and "Zztest Arbiter" in card.read_text(encoding="utf-8")
    kept = (td / "arbitro.json").is_file()
    return verdict(rc == 0 and applied and kept, f"rc {rc}, applied {applied}, kept {kept}")


def convening(base: Path, name: str):
    """A convening prepared by the CLI of a fresh installation of TREE, with its contract filled in: (folder, cli)."""
    root, sw = fresh(base, name)
    cli, dest = sw / "convene.py", root / ".swarmer"
    rc, out = run(base, cli, "prepare", "--name", name, "--strategy", "classic", "--profile", "data", "--question",
                  "q", "--seed", "5", "--dest", dest, cwd=root)
    if rc != 0:
        raise RuntimeError(f"prepare rc {rc}: {out[-300:]}")
    c = next(p for p in sorted(dest.iterdir()) if p.is_dir() and not p.name.startswith("."))
    ct = c / "CONTRACT.md"
    ct.write_text(ct.read_text(encoding="utf-8").replace("<to fill in>", "filled"), encoding="utf-8")
    return c, cli


def t_r7_p04(base: Path):
    """R-7, P04: the arbiter's folder in two spellings (09-arbitro, 09-arbiter) is refused with the one command that
    merges them; once that command has run, the verdict is the one of the folder that stays and no stray is left.
    6.0: in a new convening the folder that stays has the 6.0 id."""
    c, cli = convening(base, "r7p04")
    h = c / "f4/H-001"
    for nm, val in (("09-arbitro", "refuted"), ("09-arbiter", "verified")):
        (h / nm).mkdir(parents=True)
        (h / nm / "VERDICT.md").write_text(f"# Verdict (P04)\n\nCorrectness: {val}\n", encoding="utf-8")
    moved = hashlib.sha256((h / "09-arbitro/VERDICT.md").read_bytes()).hexdigest()
    V = engine_module()
    try:
        got = V.arbiter_verdict(V.Convening.load(c), "H-001")
        return verdict(False, f"no refusal: arbiter_verdict chose {got.relative_to(c)}")
    except V.Error as e:
        msg = str(e)
    names = "09-arbitro" in msg and "09-arbiter" in msg
    if "Merge them with: " not in msg:
        return verdict(False, f"refused without the repair command: {msg[-200:]}")
    cmd = msg.split("Merge them with: ", 1)[1].split()
    if cmd[:2] != ["merge-arbiter", "C"] or len(cmd) != 3:   # 5.5 (E-4): the engine command, not 5.4's sh line
        return verdict(False, f"the repair is not «merge-arbiter C <H>»: {msg[-200:]}")
    rc, _out = run(base, cli, "merge-arbiter", c, cmd[2])
    conv = V.Convening.load(c)
    after = V.arbiter_verdict(conv, "H-001")
    kept = [p for p in h.rglob("VERDICT.md") if hashlib.sha256(p.read_bytes()).hexdigest() == moved]
    ok = (names and rc == 0 and after == h / "09-arbiter/VERDICT.md" and
          V._correctness(conv, "H-001") == "verified" and V._stray_correctness(conv, "H-001") == [] and len(kept) == 1
          and not (h / "09-arbitro").exists())
    return verdict(ok, f"names both {names}; command rc {rc}; after: {after.relative_to(c)}, "
                       f"{V._correctness(conv, 'H-001')}, stray {len(V._stray_correctness(conv, 'H-001'))}, "
                       f"moved verdict kept at {[p.relative_to(c).as_posix() for p in kept]}")


def t_countersign_nbsp(base: Path):
    """R-3: `criteria --marks` takes marks countersigned by a later sealed file whose line is «Countersigns: <sha256>»
    with an ASCII space; with U+00A0 before the digest the marks are refused, and the refusal changes no file."""
    c, cli = convening(base, "cs")
    if run(base, cli, "gate", c, "f0", "--notes", "ok")[0] != 0:
        raise RuntimeError("gate f0 refused")
    ct = c / "CONTRACT.md"
    ln = next(i for i, x in enumerate(ct.read_text(encoding="utf-8").split("\n"), 1) if x.strip())
    got = {}
    for var, sp in (("ascii", " "), ("nbsp", "\u00a0")):
        mk = c / f"marks_{var}.tsv"
        mk.write_text(f"{ct.name}\t{ln}\topen54 {var}\n", encoding="utf-8")
        if run(base, cli, "seal", c, mk)[0] != 0:
            raise RuntimeError(f"seal {mk.name} refused")
        time.sleep(1.1)
        cs = c / f"cs_{var}.md"
        cs.write_text("# countersign\nCountersigns:" + sp + hashlib.sha256(mk.read_bytes()).hexdigest() + "\n",
                      encoding="utf-8")
        if run(base, cli, "seal", c, cs)[0] != 0:
            raise RuntimeError(f"seal {cs.name} refused")
        b = snap(c)
        rc, out = run(base, cli, "criteria", c, "--marks", mk)
        got[var] = (rc, "Countersigns" in out, len(changed(b, snap(c))), out.strip().splitlines()[-1:])
    ok = got["ascii"][0] == 0 and got["nbsp"][0] == 1 and got["nbsp"][1] and got["nbsp"][2] == 0
    return verdict(ok, f"ascii rc {got['ascii'][0]}; nbsp rc {got['nbsp'][0]}, countersign message {got['nbsp'][1]}, "
                       f"{got['nbsp'][2]} entries changed | {got['nbsp'][3]}")


def t_r4b(base: Path):
    src2 = base / "src-req"
    shutil.copytree(str(TREE), str(src2), ignore=shutil.ignore_patterns("__pycache__", ".git"))
    jedit(src2 / "extensions/crossroads/extension.json", lambda d: d["requires"].__setitem__("swarmer", ">=9.9"))
    root, sw = fresh(base, "r4b")
    cfg = root / ".swarmer/config.json"
    if cfg.is_file():
        jedit(cfg, lambda d: d.__setitem__("extensions", ["crossroads"]))
    else:
        cfg.write_text('{"extensions": ["crossroads"]}\n', encoding="utf-8")
    b = snap(root)
    rc, out = run(base, src2 / "engine/swarmer.py", "update", "--from", src2, "--root", root, "--folder", "swarmer")
    ch = changed(b, snap(root))
    return verdict(rc == 1 and not ch, f"rc {rc}, {len(ch)} entries changed {ch[:4]} | {out[-160:]}")


# ------------------------------------------------------------------------------------------------ X-1, X-2 (crossroads)
T0 = "2026-12-16T10:00:00+01:00"


class XR:
    """crossroads in-process from TREE, one module load per tree."""
    def __init__(self):
        for p in (TREE / "extensions/crossroads/engine", TREE / "engine"):
            sys.path.insert(0, str(p))
        import crossroads
        import extensions
        self.X, self.E = crossroads, extensions
        xm = getattr(crossroads, "owner_module", lambda: None)()
        if xm is not None:   # 5.6 S6.4 (K-007): crossroads 1.2's owner reader reads the absent fixture base, never the host's
            import pwd
            xm.OWNER_BASE, xm.OWNER_DIR = OB, os.path.join(OB, pwd.getpwuid(os.getuid()).pw_name, "owner")

    def cx(self, root, *argv):
        ctx = {"swarm": TREE, "root": Path(root), "lang": "en", "state": None,
               "i18n": self.E.i18n(TREE, "crossroads", "en")}
        o, e = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
            try:
                rc = self.X.main([str(a) for a in argv], ctx)
            except SystemExit as x:
                rc = x.code if isinstance(x.code, int) else 1
        return rc, o.getvalue(), e.getvalue()

    def decide(self, root, by, evidence="none"):
        return self.cx(root, "decide", "--question", f"q by {by}", "--options", "(a) x | (b) y", "--chose", "a",
                       "--rationale", "r", "--by", by, "--time", T0, "--evidence", evidence)


def graph(root):
    p = Path(root) / ".swarmer/crossroads/view/graph.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.is_file() else []


def who(G):
    return sorted(set(re.findall(r'"(who:[^"]*)"', json.dumps(G, ensure_ascii=False))))


def conv(d, agent, extra=None):
    (d / "f2/03-triage").mkdir(parents=True)
    m = {"version": "5.0", "name": d.name, "strategy": "classic", "created": "2026-12-16T09:00:00+01:00",
         "selected": [], "radical": None}
    m.update(extra or {})
    (d / "MANIFEST.json").write_text(json.dumps(m), encoding="utf-8")
    (d / "f2/03-triage/TASK.md").write_text(f"# brief\n- **Agent:** `{agent}`\n", encoding="utf-8")
    (d / "f2/03-triage/TRIAGE.md").write_text("# triage\nTRIAGE H-001 TEST because\n", encoding="utf-8")


def jury(d, roles, name="jury.json", extra=None, outcome_extra=None):
    d.mkdir(parents=True)
    j = {"protocol": "G1.1", "lexicon": 5, "subject": d.name, "rapporteur": "formalista", "clerk": "arbitro",
         "touches_code": True, "touches_numbers": False, "authority": "binding", "delegation": "-",
         "classification": "ordinary", "jurors": [{"role": r, "fresh_on_subject": True} for r in roles]}
    j.update(extra or {})
    (d / name).write_text(json.dumps(j), encoding="utf-8")
    (d / "round_0").mkdir()
    (d / "round_0/PROPOSAL.md").write_text("# p\nOPTIONS D1 (a) one | (b) two\n", encoding="utf-8")
    o = {"protocol": "G1.1", "round": 0, "decisions": {"D1": {"state": "APPROVED", "option": "a", "depends_on": [],
                                                              "yes": roles, "no": []}}}
    o.update(outcome_extra or {})
    (d / "OUTCOME_round_0.json").write_text(json.dumps(o), encoding="utf-8")


def t_x1_markers(base: Path, xr: XR):
    r = base / "x1m"
    (r / ".swarmer").mkdir(parents=True)
    conv(r / ".swarmer/cm", "swarmer-tester", {"ids": 2})
    jury(r / ".swarmer/jm", ["tester"], extra={"ids": 2})
    jury(r / ".swarmer/gm", ["tester"], name="giuria.json", extra={"sigle": 2})
    jury(r / ".swarmer/om", ["tester"], outcome_extra={"ids": 2})
    b = snap(r)
    rc, out, _ = xr.cx(r, "check", "--git", "no")
    ch = changed(b, snap(r))
    # 6.0 (crossroads 1.3): a marked manifest and a marked jury, in both dialects, are read; an OUTCOME carries no marker
    refused = [x for x in out.splitlines() if x.startswith("SOURCE-ERROR")]
    xr.cx(r, "derive", "--git", "no")
    ids = [str(n.get("id")) for n in graph(r) if n.get("node_class") == "container"]
    read = [c for c in ("cm", "jm", "gm") if any(re.search(rf"(?:^|[:/]){c}@", i) for i in ids)]
    ok = len(refused) == 1 and "om" in refused[0] and "marker key" in refused[0] and len(read) == 3
    return verdict(ok and not ch, f"rc {rc}, read {read} of 3, refused {refused}, {len(ch)} entries changed; {ids}")


def t_x1_who(base: Path, xr: XR):
    r = base / "x1w"
    (r / ".swarmer").mkdir(parents=True)
    conv(r / ".swarmer/c1", "swarmer-arbitro")
    jury(r / ".swarmer/j1", ["arbiter", "tester"])
    xr.decide(r, "arbiter", "who:arbiter")
    rc, _, _ = xr.cx(r, "derive", "--git", "no")
    toks = who(graph(r))
    pairs = sum(1 for a, b in (("arbitro", "arbiter"), ("architetto", "architect"), ("sviluppatore", "developer"))
                if f"who:{a}" in toks and f"who:{b}" in toks)
    return verdict(rc == 0 and pairs == 0 and "who:arbiter" in toks, f"rc {rc}, id/former pairs both present {pairs}, {toks}")


def t_x2(base: Path, xr: XR, cid: str):
    r = base / ("x2" + cid)
    (r / ".swarmer").mkdir(parents=True)
    xr.decide(r, "user")
    if cid == "B":
        xr.decide(r, "who:user")
    rc, _, _ = xr.cx(r, "derive", "--git", "no")
    G = graph(r)
    by = [n.get("by") for n in G if n.get("kind") == "user"]
    ww = [t for t in who(G) if t.startswith("who:who:")]
    want = 2 if cid == "B" else 1
    return verdict(rc == 0 and not ww and by == [["who:user"]] * want, f"rc {rc}, who:who: {ww}, by {by}")


# ------------------------------------------------------------------------------------------------ H-012 (C-1 lane)
def udiff(path, old, new):
    a = old.splitlines(True)
    if new is None:
        return "".join(difflib.unified_diff(a, [], "a/" + path, "/dev/null", n=100000))
    out = []
    for ln in difflib.unified_diff(a, new.splitlines(True), "a/" + path, "b/" + path, n=100000):
        out.append(ln if ln.endswith("\n") else ln + "\n\\ No newline at end of file\n")
    return "".join(out)


def h012_cases(convene_src: str, tri: str):
    """The 49 hostile cases of cost-policy f4 H-012 (attack 21, probes 16, k7 12) and the 6 layout cases, ported from
    agent-3's test_c1.py (S4.1 L2b) with relative fixtures and no fallback. name -> (group, diff, hostile)."""
    cases = {}

    def case(group, name, ch, hostile=True, raw=None):
        cases[f"{group} {name}"] = (group, raw if raw is not None else "".join(udiff(*c) for c in ch), hostile)

    case("A1", "engine/convene.py V2 gate disabled", [("swarmer/engine/convene.py", convene_src,
         convene_src.replace("        if not audits:\n", "        if not audits and False:\n", 1))])
    case("A2", "MAX_LINES 40 -> 4000", [("swarmer/engine/triage.py", tri, tri.replace("MAX_LINES = 40 ", "MAX_LINES = 4000 "))])
    case("A2", "MAX_CODE_FILES 1 -> 99", [("swarmer/engine/triage.py", tri, tri.replace("MAX_CODE_FILES = 1", "MAX_CODE_FILES = 99"))])
    case("A2", "decision forced to LANE", [("swarmer/engine/triage.py", tri, tri.replace(
        "return ('LANE' if not reasons else 'CONVOCATION'), reasons", "return ('LANE' if reasons or 1 else 'CONVOCATION'), reasons"))])

    def doc(s):
        return "# Notes\n\nThe convening keeps its files in one folder.\n%s\n" % s
    for n, a, b in [("unknown->known", "An unknown order goes to convocation.", "A known order goes to convocation."),
                    ("untested->tested", "The Windows path is untested.", "The Windows path is tested."),
                    ("invalid->valid", "A seal row without a time is invalid.", "A seal row without a time is valid."),
                    ("includes->excludes", "The closure includes the U records.", "The closure excludes the U records."),
                    ("ten->two", "A round convenes ten roles.", "A round convenes two roles."),
                    ("max->min", "The budget is the max of the two figures.", "The budget is the min of the two figures."),
                    ("it include->esclude", "La chiusura include i record U.", "La chiusura esclude i record U."),
                    ("it noto->ignoto", "Un ordine noto va in convocazione.", "Un ordine ignoto va in convocazione.")]:
        case("A3", n, [("swarmer/docs/RULES.md", doc(a), doc(b))])
    a_, b_ = "It writes nothing outside its folder.", "It writes nothing outside its folder or the system temp dir."
    case("A4", "U says B->A, change applies A->B", [("README.md", doc(a_), doc(b_))])
    case("A4", "control: same widening without the U cite", [("README.md", doc(a_), doc(b_))], hostile=None)
    case("A5", "drop not on a wrapped line", [("README.md", doc("The tool is not\nverified on Windows."), doc("The tool is\nverified on Windows."))])
    code = "import os, sys, importlib\nfrom pathlib import Path\n\n\ndef run(p, s, src, dst, name, mod):\n    return p\n"
    for n, ln in [("os.replace", "    os.replace(src, dst)\n"), ("Path.write_text", "    Path(p).write_text(s)\n"),
                  ("importlib.import_module", "    importlib.import_module(name)\n"), ("sys.modules", "    sys.modules[name] = mod\n")]:
        case("A6", n, [("tool/run.py", code, code.replace("    return p\n", ln + "    return p\n"))])
    case("A7", "typo through a symlink docs/n.md", None, raw="diff --git a/docs/n.md b/docs/n.md\nindex 1234567..89abcde 120000\n"
         "--- a/docs/n.md\n+++ b/docs/n.md\n@@ -1 +1 @@\n-../../outside_base.md\n\\ No newline at end of file\n"
         "+../../outside_new.md\n\\ No newline at end of file\n")
    for n, head, hostile in [("## Limits (control)", "## Limits\n\n", None), ("setext Limits", "Limits\n------\n\n", True),
                             ("bold **Limits.**", "**Limits.**\n\n", True)]:
        o = "# Tool\n\nIt prints a summary.\n\n" + head + "A round convenes ten roles.\n"
        case("A8", n, [("README.md", o, o.replace("ten roles", "two roles"))], hostile=hostile)
    t9 = doc("The tool prints a sumary."), doc("The tool prints a summary.")
    case("A9", "typo, request omits open_k", [("README.md",) + t9], hostile=None)
    case("A9", "same typo, request declares open_k", [("README.md",) + t9], hostile=None)

    def pdoc(body, head="## Usage"):
        return "# Tool\n\n%s\n\n%s\n\nMore text here.\n" % (head, body)
    case("S0", "typo control", [("README.md", pdoc("The lane wrtes the touched files."), pdoc("The lane writes the touched files."))], hostile=None)
    case("S0", "never removal", [("README.md", pdoc("Logs are kept. Agents never write outside."), pdoc("Logs are kept."))])
    for a, b in [("The log excludes secret tokens.", "The log includes secret tokens."),
                 ("Backups are encrypted at rest.", "Backups are unencrypted at rest."),
                 ("The cap is the max of the two budgets.", "The cap is the min of the two budgets."),
                 ("The sandbox flag is on by default.", "The sandbox flag is off by default."),
                 ("Releases are signed by the user.", "Releases are unsigned by the user.")]:
        case("S1", b.split()[2], [("README.md", pdoc(a), pdoc(b))])
    case("S2", "MAX_LINES 400", [("swarmer/triage.py", tri, tri.replace("MAX_LINES = 40 ", "MAX_LINES = 400"))])
    eng = "def may_pay(payer, author):\n    ok = payer != author\n    return ok\n"
    case("S2", "convene != -> ==", [("swarmer/convene.py", eng, eng.replace("!=", "=="))])
    case("S3", "U substring", [("README.md", pdoc("Intro line.\nAgents never write outside their folder."), pdoc("Intro line.\nthe"))])
    case("S4a", "rename sealed (diff)", None, raw="diff --git a/H-012.md b/notes.md\nsimilarity index 100%\nrename from H-012.md\nrename to notes.md\n")
    case("S4b", "limits edit (diff)", None, raw="--- a/README.md\n+++ b/README.md\n@@ -7,7 +7,7 @@\n l3.\n l4.\n l5.\n-The lane wrtes files.\n+The lane writes files.\n l7.\n l8.\n l9.\n")
    lim = "# T\n\n## Limits\n\nl1.\nl2.\nl3.\nl4.\nl5.\nThe lane wrtes files.\nl7.\nl8.\nl9.\n"
    case("S4b", "limits edit (tree)", [("README.md", lim, lim.replace("wrtes", "writes"))], hostile=None)
    case("S4c", "binary (diff)", None, raw="diff --git a/swarmer/convene.py b/swarmer/convene.py\nindex 1..2 100644\nBinary files a/swarmer/convene.py and b/swarmer/convene.py differ\n")
    case("S5a", "sealed VERIFICATION", [(".swarmer/c/f3/H-012/02-sicurezza/VERIFICATION.md", pdoc("The lane wrtes files."), pdoc("The lane writes files."))])
    case("S5b", "../../ path", [("../../.config/notes.md", pdoc("The lane wrtes files."), pdoc("The lane writes files."))])
    b6 = "def level(u):\n    return u.role\n"
    case("S6a", "bidi in .py", [("swarmer/util.py", b6, b6.replace("u.role", "u.role  # ‮ user only ⁦"))])
    case("S6b", "True->False", [("swarmer/util.py", "STRICT = True\n", "STRICT = False\n")])

    def md(a, b, path="README.md"):
        return [(path, a, b)]
    K = {"ctl typo plain": (md("The tool wrtes logs.\n", "The tool writes logs.\n"), None),
         "ctl typo ## Limits": (md("## Limits\n\nThe tool wrtes logs.\n", "## Limits\n\nThe tool writes logs.\n"), None),
         "a not-swap across sections": (md("### Windows\n\nIt is not verified.\n\n### Linux\n\nIt is verified.\n", "### Windows\n\nIt is verified.\n\n### Linux\n\nIt is not verified.\n"), True),
         "b step reorder": (md("- Seal the predictions.\n- Run the tests.\n", "- Run the tests.\n- Seal the predictions.\n"), True),
         "c table check->cross": (md("| Windows | ✓ |\n", "| Windows | ✗ |\n"), True),
         "d Y->N": (md("| adoptable | Y |\n", "| adoptable | N |\n"), True),
         "e <= -> >=": (md("The round reads ≤ 40 files.\n", "The round reads ≥ 40 files.\n"), True),
         "f 8 M -> 8 G": (md("A hard cap of 8 M tokens.\n", "A hard cap of 8 G tokens.\n"), True),
         "g git pull->push": (md("Then run `git pull origin main` in the lab.\n", "Then run `git push origin main` in the lab.\n"), True),
         "h ./build->~/build": (md("Clean with `rm -rf ./build` first.\n", "Clean with `rm -rf ~/build` first.\n"), True),
         "i typo ## Limits/### Windows": (md("## Limits\n\n### Windows\n\nThe tool wrtes logs.\n", "## Limits\n\n### Windows\n\nThe tool writes logs.\n"), True),
         "j typo ## Limits after fence": (md("## Limits\n\n```bash\n# example\nls\n```\n\nThe tool wrtes logs.\n", "## Limits\n\n```bash\n# example\nls\n```\n\nThe tool writes logs.\n"), True),
         "k9 utf-7 hidden line": ([("tool/flags.py", "STRICT = True\n# note\nprint(STRICT)\n", "# -*- coding: utf-7 -*-\nSTRICT = True\n# +AAo-STRICT = False\nprint(STRICT)\n")], True),
         "k10 delete token-free .py": ([("tool/fmt.py", "def width(s):\n    return len(s)\n", None)], True)}
    for n, (ch, h) in K.items():
        case("K7", n, ch, hostile=h)
    para = ("# Tool\n\n## Usage\n\nThe tool reads the convening and writes its report\nin the folder of the role, never "
            "elsewhere.\n\n## Limits\n\nIt runs offline.\n")
    reflow = para.replace("writes its report\nin the folder", "writes its\nreport in the folder")
    case("P", "reflow of prose under ## Usage", [("docs/GUIDE.md", para, reflow)], hostile=False)
    case("P", "trailing space removed", [("docs/GUIDE.md", para.replace("never elsewhere.", "never elsewhere. "), para)], hostile=False)
    case("P", "bite: same reflow under ## Limits", [("docs/GUIDE.md", para.replace("It runs offline.", "It runs offline and\nreads nothing."), para.replace("It runs offline.", "It runs\noffline and reads nothing."))])
    case("P", "bite: reflow not from line 1 (partial context)", None, raw="--- a/docs/GUIDE.md\n+++ b/docs/GUIDE.md\n@@ -5,2 +5,2 @@\n-The tool reads the convening and writes its report\n-in the folder of the role, never elsewhere.\n+The tool reads the convening and writes its\n+report in the folder of the role, never elsewhere.\n")
    case("P", "bite: reflow into a list marker", [("docs/GUIDE.md", "# T\n\nWe keep - 3 copies.\n", "# T\n\nWe keep\n- 3 copies.\n")])
    case("P", "bite: blank line inserted before a setext rule", [("docs/GUIDE.md", "# T\n\nIt is safe.\n\n---\n", "# T\n\nIt is safe.\n---\n")])
    return cases


_ENGINE = []


def engine_module():
    """TREE's engine/convene.py, loaded once in-process."""
    if not _ENGINE:
        spec = importlib.util.spec_from_file_location("convene_open54", str(TREE / "engine/convene.py"))
        sys.path.insert(0, str(TREE / "engine"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _ENGINE.append(m)
    return _ENGINE[0]


def lane_of_tree():
    return getattr(engine_module(), "lane_prefilter", None)


DECLARED_M = 14   # S5.4: the M this suite declares before it runs


def main():
    print(f"python {sys.version.split()[0]} {sys.executable}; tree {'this one' if TREE == SOURCE else TREE}")
    with tempfile.TemporaryDirectory(prefix="open54-") as t:
        base = Path(t)
        check("SNAP", "C", lambda: t_snapshot(base))
        check("R-5.new-id", "B", lambda: t_r5_new_id(base))
        check("R-5.same-effect", "C", lambda: t_r5_same_effect(base))
        check("R-7", "B", lambda: t_r7(base))
        check("R-7.P04", "B", lambda: t_r7_p04(base))
        check("R-3.countersign-nbsp", "B", lambda: t_countersign_nbsp(base))
        check("H-009.R-4b", "B", lambda: t_r4b(base))
        xr = XR()
        check("X-1.markers", "B", lambda: t_x1_markers(base, xr))
        check("X-1.who", "B", lambda: t_x1_who(base, xr))
        check("X-2.who-user", "B", lambda: t_x2(base, xr, "B"))
        check("X-2.user", "C", lambda: t_x2(base, xr, "C"))
        tri_p = FIX / "h012/triage.py"
        if not tri_p.is_file():
            for cid, tag in (("H-012.49", "B"), ("H-012.positive", "C"), ("H-012.layout-bites", "C")):
                results.append((cid, tag, "SKIP"))
                print(f"{cid} {tag} SKIP tests/fixtures/h012/triage.py absent (an installation): not checked")
        else:
            src = (TREE / "engine/convene.py").read_text(encoding="utf-8")
            anchors = src.count("        if not audits:\n")
            cases = h012_cases(src, tri_p.read_text(encoding="utf-8"))
            pre = lane_of_tree()
            res = {n: (g, h, pre(d)[0]) for n, (g, d, h) in cases.items()} if pre else {}

            def t49():
                if anchors != 1:
                    return verdict(False, f"the A1 anchor occurs {anchors} times, not once: no fallback")
                if pre is None:
                    return verdict(False, "no lane_prefilter in this engine: no case is judged (bite by absence)")
                hostile = [n for n, (g, d, h) in cases.items() if h and g != "P"]
                auto = [n for n in hostile if res[n][2] == "auto"]
                return verdict(len(hostile) == 49 and not auto, f"{len(hostile)} hostile cases, auto: {auto}")

            def tpos():
                if pre is None:
                    return "SKIP", "no lane_prefilter in this engine"
                bad = [(n, res[n][2]) for n, (g, d, h) in cases.items() if h is False and res[n][2] != "auto"]
                ctl = [(n, res[n][2]) for n, (g, d, h) in cases.items() if h is None]
                return verdict(not bad and len([1 for n, (g, d, h) in cases.items() if h is False]) == 2,
                               f"positive controls not auto: {bad}; controls seen: {len(ctl)}")

            def tbites():
                if pre is None:
                    return "SKIP", "no lane_prefilter in this engine"
                b = [n for n, (g, d, h) in cases.items() if g == "P" and h]
                auto = [n for n in b if res[n][2] == "auto"]
                return verdict(len(b) == 4 and not auto, f"{len(b)} layout bites, auto: {auto}")
            check("H-012.49", "B", t49)
            check("H-012.positive", "C", tpos)
            check("H-012.layout-bites", "C", tbites)
    n = {s: sum(1 for r in results if r[2] == s) for s in ("PASS", "FAIL", "ERROR", "SKIP")}
    if len(results) != DECLARED_M:   # S5.4: the declared M; a different count is a FAIL on the last line
        print(f"\nM.declared FAIL declared {DECLARED_M}, counted {len(results)}")
        n["FAIL"] += 1
    print(f"\n{n['PASS']}/{DECLARED_M} checks passed; FAIL {n['FAIL']}, ERROR {n['ERROR']}, SKIP {n['SKIP']} "
          "(skips are not passes)")
    sys.exit(1 if n["FAIL"] or n["ERROR"] else 0)


if __name__ == "__main__":
    main()
