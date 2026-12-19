#!/usr/bin/env python3
"""Test battery of lane L1's rows of swarmer 5.5 (E-3, E-4, E-6, E-8 of PLAN_55 §1): python3 -I -B tests/test_rows55.py

Ported at the merge step (S5.2) from the lane author's harness (swarmer-55-build f1/agent-1 work/test_l1.py, 78 checks),
unchanged but for where it runs: the tree is this file's repo, the work folder a temporary one removed at the end.
- E-3: `gate C f4_<k>/H-NNN --verify` and `gate C f5_<k> --verify` verify an earlier round, and refuse it without --verify;
- E-4: `merge-arbiter C H` joins the arbiter's folder in two spellings, refusing on a collision with 0 files changed;
- E-6: the whole Countersigns line is ASCII-only;
- E-8: `criteria C --as-of T` is a replay snapshot, and `--check` names the sources it leaves out.
Uses the harness of tests/test_convene.py and the helpers of tests/test_rounds.py (shared with the code under test).
Prints one line per check «<id> PASS|FAIL <detail>» and the last line «N/M checks passed; FAIL f, ERROR e, SKIP k».
Exits with 1 if a check fails.
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

TREE = Path(__file__).resolve().parent.parent
WORK = Path(tempfile.mkdtemp(prefix="swarmer-rows55-")).resolve()
sys.dont_write_bytecode = True
sys.path.insert(0, str(TREE / "tests"))
import test_convene as TC  # noqa: E402
import test_rounds as TR   # noqa: E402

C = TC.C
ARB = C.ROLES["arbiter"]
res = {"PASS": 0, "FAIL": 0, "ERROR": 0, "SKIP": 0}
DECLARED_M = 78   # S5.4: the M this suite declares before it runs; a different count is a FAIL on the last line


def report(cid, ok, detail=""):
    st = "PASS" if ok else "FAIL"
    res[st] += 1
    print(f"{cid} {st} {str(detail).replace(chr(10), ' | ')[:300]}")


def tree(c):
    return {str(p): (p.read_bytes() if p.is_file() and not p.is_symlink() else ("L:" + os.readlink(p)
            if p.is_symlink() else "D")) for p in sorted(c.rglob("*"))}


def diff(a, b):
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


# --- E-3: per-round gate --verify ---
def e3_f4(s):
    c = s.classic()
    s.gate_f2(c)
    rc, out = s.run("select", c, "H-001")
    assert rc == 0, out
    s.f3(c, "H-001")
    s.f4(c, "H-001", correctness="refuted")
    rc, out = s.run("gate", c, "f4/H-001", "--notes", "round 1")
    assert rc == 0, out
    rc, out = s.run("repin", c, "H-001")
    assert rc == 0, out
    b2 = c / "f4_2" / "H-001"
    briefs = sorted(d.name for d in b2.iterdir() if d.is_dir())
    outs = TR.deliver(s, b2, correctness="refuted")
    TR.round_dossier(b2 / "H-001.md", "H-001")
    P = s.N("PREDICTIONS.md")
    preds = {"01": (5, "re-attack"), "02": (15, "no anomaly"), "00": (45, "pin unchanged")}
    extra = []
    for d in briefs:
        if d[:2] in preds:
            p = b2 / d / P
            p.write_text(preds[d[:2]][1] + "\n", encoding="utf-8")
            extra.append(TR.row(s, p, TR.at(preds[d[:2]][0])))
    TR.write_seals(s, c, TR.seal_rows(s, c) + extra + TR.output_rows(s, outs))
    rc, out = s.run("gate", c, "f4/H-001", "--notes", "round 2", "--rules", "3")
    assert rc == 0 and (c / "GATE_f4_2_H-001.json").is_file(), out
    snap = tree(c)
    rc, out = s.run("gate", c, "f4_1/H-001", "--notes", "x", "--verify")
    report("E-3.f4_1.verify", rc == 0 and s.st("gate_holds", phase="f4/H-001") in out and not diff(snap, tree(c)),
           f"rc {rc}; changed {len(diff(snap, tree(c)))}; {out.strip()[-160:]}")
    rc, out = s.run("gate", c, "f4_1/H-001", "--notes", "x")
    report("E-3.f4_1.write_refused", rc == 1 and "only --verify" in out and not diff(snap, tree(c)),
           f"rc {rc}; changed {len(diff(snap, tree(c)))}; {out.strip()[-160:]}")
    rc, out = s.run("gate", c, "f4_2/H-001", "--notes", "x", "--verify", "--rules", "3")
    report("E-3.f4_2.latest_verify", rc == 0 and s.st("gate_holds", phase="f4_2/H-001") in out
           and not diff(snap, tree(c)), f"rc {rc}; {out.strip()[-160:]}")
    rc, out = s.run("gate", c, "f4_3/H-001", "--notes", "x", "--verify")
    report("E-3.f4_3.above_latest_refused", rc == 1 and "no round 3" in out and not diff(snap, tree(c)),
           f"rc {rc}; {out.strip()[-160:]}")
    rc, out = s.run("gate", c, "f4/H-001", "--notes", "x", "--verify", "--rules", "3")
    report("E-3.f4.latest_as_5.4", rc == 0 and s.st("gate_holds", phase="f4_2/H-001") in out,
           f"rc {rc}; {out.strip()[-160:]}")
    for bad in ("f4_01/H-001", "f4_0/H-001", "f4_1", "f5_1/H-001", "f4_1/H-01"):
        rc, out = s.run("gate", c, bad, "--notes", "x", "--verify")
        report(f"E-3.malformed.{bad}", rc == 1 and "unknown phase" in out and not diff(snap, tree(c)),
               f"rc {rc}; {out.strip()[-120:]}")


def e3_f5(s):
    c = s.classic()
    s.gate_f2(c)
    rc, out = s.run("select", c, "H-001", "H-003", "--radical", "H-002")
    assert rc == 0, out
    for h, v in (("H-001", "proven"), ("H-003", "refuted")):
        s.f3(c, h)
        s.f4(c, h, correctness=v)
        rc, out = s.run("gate", c, f"f4/{h}", "--notes", "x")
        assert rc == 0, out
    s.sentinel(c)
    s.closure(c, closed=False, extra="H-002 never funded\n")
    rc, out = s.run("gate", c, "f5", "--notes", "x")
    assert rc == 0, out
    rc, out = s.run("fund", c, "H-002")
    assert rc == 0, out
    rc, out = s.run("close-branch", c, "H-002", "--reason", "no time", "--deciding-test", "the oracle")
    assert rc == 0, out
    f52 = c / "f5_2"
    (f52 / s.N("CLOSURE.md")).write_text(s.line("Outcome: closed", "Esito: chiuso") + "\n", encoding="utf-8")
    (f52 / s.N("00-sentinel") / s.N("SENTINEL.md")).write_text("checked again\n", encoding="utf-8")
    rc, out = s.run("gate", c, "f5", "--notes", "round 2")
    assert rc == 0 and (c / "GATE_f5_2.json").is_file(), out
    snap = tree(c)
    rc, out = s.run("gate", c, "f5_1", "--notes", "x", "--verify")
    report("E-3.f5_1.verify", rc == 0 and s.st("gate_holds", phase="f5") in out and not diff(snap, tree(c)),
           f"rc {rc}; changed {len(diff(snap, tree(c)))}; {out.strip()[-160:]}")
    rc, out = s.run("gate", c, "f5_1", "--notes", "x")
    report("E-3.f5_1.write_refused", rc == 1 and "only --verify" in out and not diff(snap, tree(c)),
           f"rc {rc}; {out.strip()[-160:]}")
    rc, out = s.run("gate", c, "f5_2", "--notes", "x", "--verify")
    report("E-3.f5_2.latest_verify", rc == 0 and s.st("gate_holds", phase="f5_2") in out, f"rc {rc}; {out.strip()[-160:]}")
    rc, out = s.run("gate", c, "f5_3", "--notes", "x", "--verify")
    report("E-3.f5_3.above_latest_refused", rc == 1 and "no closure 3" in out and not diff(snap, tree(c)),
           f"rc {rc}; {out.strip()[-160:]}")
    rc, out = s.run("gate", c, "f5", "--notes", "x", "--verify")
    report("E-3.f5.latest_as_5.4", rc == 0 and s.st("gate_holds", phase="f5_2") in out, f"rc {rc}; {out.strip()[-160:]}")


# --- E-4: merge-arbiter ---
def two_spellings(s, name):
    dest = s.root / name
    rc, out = s.run("prepare", "--name", "m", "--strategy", "classic", "--profile", "data", "--question", "q",
                    "--seed", "5", "--dest", dest)
    assert rc == 0, out
    c = next(p for p in dest.iterdir() if p.is_dir() and not p.name.startswith("."))
    h = c / "f4" / "H-001"
    for nm, val in ((f"09-{ARB}", "refuted"), ("09-arbiter" if ARB != "arbiter" else "09-arbitro", "verified")):
        (h / nm).mkdir(parents=True)
        (h / nm / s.N("VERDICT.md")).write_text(f"# Verdict\n\nCorrectness: {val}\n", encoding="utf-8")
    other = next(x for x in h.iterdir() if x.name != f"09-{ARB}")
    return c, h, h / f"09-{ARB}", other


def e4(s):
    V = TC.V
    c, h, keep, other = two_spellings(s, "m1")
    moved = hashlib.sha256((other / s.N("VERDICT.md")).read_bytes()).hexdigest()
    try:
        V.arbiter_verdict(V.Convening.load(c), "H-001")
        msg = "no refusal"
    except V.Error as e:
        msg = str(e)
    report("E-4.message_names_command", msg.endswith("Merge them with: merge-arbiter C H-001") and "mv -n" not in msg,
           msg[-160:])
    rc, out = s.run("merge-arbiter", c, "H-001")
    V2 = V.Convening.load(c)
    try:
        after = V.arbiter_verdict(V2, "H-001")
    except V.Error as e:
        after = Path(str(e))
    kept = [p for p in h.rglob(s.N("VERDICT.md")) if hashlib.sha256(p.read_bytes()).hexdigest() == moved]
    report("E-4.first_time_merged", rc == 0 and after == keep / s.N("VERDICT.md") and not other.exists()
           and V._correctness(V2, "H-001") == "refuted" and V._stray_correctness(V2, "H-001") == []
           and kept == [keep / s.N("work") / other.name / s.N("VERDICT.md")], f"rc {rc}; {out.strip()[-160:]}")
    snap = tree(c)
    rc, out = s.run("merge-arbiter", c, "H-001")
    report("E-4.nothing_to_merge", rc == 0 and not diff(snap, tree(c)), f"rc {rc}; {out.strip()[-120:]}")
    # REVISION A4 case 2: the destination work/<other> exists already
    c, h, keep, other = two_spellings(s, "m2")
    (keep / s.N("work") / other.name).mkdir(parents=True)
    (keep / s.N("work") / other.name / "old.md").write_text("an earlier merge\n", encoding="utf-8")
    snap = tree(c)
    rc, out = s.run("merge-arbiter", c, "H-001")
    report("E-4.collision_refused", rc == 1 and "collision" in out and other.name in out and not diff(snap, tree(c)),
           f"rc {rc}; changed {len(diff(snap, tree(c)))}; {out.strip()[-200:]}")
    # the workspace is a link: refused, nothing moved
    c, h, keep, other = two_spellings(s, "m3")
    outside = s.root / "outside"
    outside.mkdir()
    (keep / s.N("work")).symlink_to(outside, target_is_directory=True)
    snap, snap_out = tree(c), tree(outside)
    rc, out = s.run("merge-arbiter", c, "H-001")
    report("E-4.link_workspace_refused", rc == 1 and not diff(snap, tree(c)) and not diff(snap_out, tree(outside)),
           f"rc {rc}; {out.strip()[-160:]}")
    (keep / s.N("work")).unlink()
    # earlier round named exactly; a missing round refused
    rc, out = s.run("merge-arbiter", c, "f4_2/H-001")
    report("E-4.missing_round_refused", rc == 1 and "no round 2" in out, f"rc {rc}; {out.strip()[-120:]}")
    rc, out = s.run("merge-arbiter", c, "f4_1/H-001")
    report("E-4.round1_by_label", rc == 0 and not other.exists(), f"rc {rc}; {out.strip()[-120:]}")
    # forwarded by swarmer.py, like lane and criteria
    eng = s.swarm / "engine" / "swarmer.py"
    if not eng.is_file():
        eng = next(s.swarm.rglob("swarmer.py"))
    rc, out = TC.py(eng, "merge-arbiter", c, "H-001")
    report("E-4.forwarded_by_swarmer", rc == 0 and s.line("nothing to merge", "niente da unire") in out, f"rc {rc}; {out.strip()[-160:]}")


# --- E-6: the Countersigns line ASCII-only; E-8: --as-of ---
def crit_conv(s, name):
    dest = s.root / name
    rc, out = s.run("prepare", "--name", "q", "--strategy", "classic", "--profile", "data", "--question", "q",
                    "--seed", "5", "--dest", dest)
    assert rc == 0, out
    c = next(p for p in dest.iterdir() if p.is_dir() and not p.name.startswith("."))
    ct = c / s.N("CONTRACT.md")
    ct.write_text(ct.read_text(encoding="utf-8").replace(s.line("<to fill in>", "<da compilare>"), "filled"),
             encoding="utf-8")
    assert s.run("gate", c, "f0", "--notes", "ok")[0] == 0
    return c, ct


def e6(s):
    c, ct = crit_conv(s, "cs")
    ln = next(i for i, x in enumerate(ct.read_text(encoding="utf-8").split("\n"), 1) if x.strip())
    cases = (("ascii", "", " ", "", 0, 0), ("ascii_lead_space_tab", " \t", " ", "", 0, 0),
             ("ascii_crlf", "", " ", "\r", 0, 0), ("nbsp_before_line", " ", " ", "", 1, 0),
             ("nbsp_after_digest", "", " ", " ", 1, 0), ("nbsp_after_colon", "", " ", "", 1, 1))
    for var, lead, sp, tail, want, want540 in cases:
        mk = c / f"marks_{var}.tsv"
        mk.write_text(f"{ct.name}\t{ln}\tq {var}\n", encoding="utf-8")
        assert s.run("seal", c, mk)[0] == 0
        cs = c / f"cs_{var}.md"
        cs.write_bytes(("# countersign\n" + lead + "Countersigns:" + sp + hashlib.sha256(mk.read_bytes()).hexdigest()
                        + tail + "\n").encode("utf-8"))
        assert s.run("seal", c, cs)[0] == 0
        snap = tree(c)
        rc, out = s.run("criteria", c, "--marks", mk)
        report(f"E-6.{var}", rc == want and not diff(snap, tree(c)), f"rc {rc} (5.5 wants {want}, 5.4.0 gave "
               f"{want540} by PLAN); {out.strip().splitlines()[-1][:120] if out.strip() else ''}")


def e8(s):
    c, ct = crit_conv(s, "asof")
    g0 = C.to_canonical(json.loads((c / "GATE_f0.json").read_text(encoding="utf-8")), C.CONVENE_KEYS["gate"])
    t = g0["time"]
    time.sleep(1.2)
    a1 = c / s.N("AMENDMENT_1.md")
    a1.write_text("Amends: Criterion\n\n## Criterion\n\n- a later criterion\n", encoding="utf-8")
    assert s.run("seal", c, a1)[0] == 0
    snap = tree(c)
    rc, full = s.run("criteria", c, "H-001")
    report("E-8.without_as_of_counts_amendment", rc == 0 and f"- {a1.name} " in full and "As of: every sealed source"
           in full, f"rc {rc}")
    rc, out = s.run("criteria", c, "H-001", "--as-of", t)
    report("E-8.as_of_omits_later_source", rc == 0 and f"- {a1.name} " not in out and f"- {ct.name} " in out
           and f"As of: {t}" in out and "a later criterion" not in out and not diff(snap, tree(c)),
           f"rc {rc}; {out.strip()[-160:]}")
    sp = WORK / f"CRITERIA_H-001_{s.lang}.md"
    sp.write_text(out if rc == 0 else "", encoding="utf-8")
    rc, out = s.run("criteria", c, "--check", sp)
    report("E-8.check_names_left_out", rc == 0 and "check: ok" in out and a1.name in out and s.line("left out", "lasciate fuori") in out
           and not diff(snap, tree(c)), f"rc {rc}; {out.strip()[-200:]}")
    tampered = WORK / f"CRITERIA_tampered_{s.lang}.md"
    tampered.write_text(sp.read_text(encoding="utf-8").replace(f"As of: {t}", "As of: every sealed source"),
                        encoding="utf-8")
    rc, out = s.run("criteria", c, "--check", tampered)
    report("E-8.check_fails_on_dropped_as_of", rc == 1, f"rc {rc}; {out.strip()[-120:]}")
    for label, bad in (("date-only", "2026-12-16"), ("no-offset", t[:19]), ("z-suffix", t[:19] + "Z"),
                       ("word", "yesterday")):   # S5.4 (D5): a fixed id per case; the value carries the run's time
        rc, out = s.run("criteria", c, "--as-of", bad)
        # S5.4 (H-009): a usage error about --as-of itself, not argparse refusing an unknown option (v5.4.0's rc 2)
        report(f"E-8.usage.{label}", rc == 2 and "unrecognized arguments" not in out and not diff(snap, tree(c)),
               f"rc {rc}; --as-of {bad}; {out.strip()[-120:]}")
    rc, out = s.run("criteria", c, "--as-of", "2000-01-01T00:00:00+00:00")
    report("E-8.before_contract_refused", rc == 1 and "not sealed by --as-of" in out, f"rc {rc}; {out.strip()[-120:]}")
    rc, out = s.run("criteria", c, "--check", sp, "--as-of", t)
    report("E-8.check_with_as_of_refused", rc == 1, f"rc {rc}")


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    os.environ["GIT_CEILING_DIRECTORIES"] = str(WORK)
    for lang in ("en", "it"):
        s = TC.Swarm(WORK / f"s_{lang}", lang)
        for f in (e3_f4, e3_f5, e4, e6, e8):
            try:
                f(s)
            except Exception as e:   # a setup failure is an ERROR of that block, never a PASS
                res["ERROR"] += 1
                print(f"{f.__name__}.{lang} ERROR {type(e).__name__}: {str(e)[-200:]} "
                      f"{traceback.format_exc().splitlines()[-3][:120]}")
    shutil.rmtree(WORK, ignore_errors=True)
    n = sum(res.values())
    if n != DECLARED_M:   # S5.4: a block that stopped early (ERROR) drops its checks: the count says so
        print(f"M.declared FAIL declared {DECLARED_M}, counted {n}")
        res["FAIL"] += 1
    print(f"{res['PASS']}/{DECLARED_M} checks passed; FAIL {res['FAIL']}, ERROR {res['ERROR']}, SKIP {res['SKIP']}")
    sys.exit(0 if res["PASS"] == DECLARED_M and not res["FAIL"] else 1)


if __name__ == "__main__":
    main()
