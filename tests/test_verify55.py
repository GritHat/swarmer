#!/usr/bin/env python3
"""Test battery of `gate --verify` as a recheck, the Italian aliases of 5.5 and the assembler's header (swarmer 5.5,
S5.4 slice 2): python3 -I -B tests/test_verify55.py

Uses the harness of tests/test_convene.py (V1, V2 from the debugger of swarmer-55-verify H-003, checked again here).
- V1 (DBG-1): `gate C X --verify` compares X's own fingerprints with its record, so a byte changed in a file that only
  the last gate of a convening binds is seen by the recheck;
- V2 (DBG-2): `gate C X --verify` replays the rules and the roles not delivered recorded in X's gate unless the caller
  names them (an explicit value, even empty, still wins: the negative control);
- V3 (DBG-3, F-1; U-05755ee4a4ba): a fingerprint of the record that contradicts the file's last seal in SEALS.jsonl
  made after the gate refuses the recheck (a forged GATE record, rc 1); a contradicting last seal earlier than the
  gate (the crossroads shape of the recheck's runs/c6_dbg3.txt: a file sealed, then changed, then bound by the gate)
  is one warning line and rc 0; a file with no seal cannot be cross-checked (the control states the limit);
- V4 (DBG-4, U-ea3797e7b79c option a): the recheck names an entry holding an absolute link «not relocatable», a link
  entry and a tree entry alike, and leaves the exit code as it was; a relative link is not named;
- V5: the Italian aliases --verifiche (--checks), --alla-data (--as-of) and unisci-arbitro (merge-arbiter) parse as
  their canonical forms;
- V6 (I.5): the assembler's header lines come from the i18n key «assembly_header», byte-identical to 5.5's (en, it),
  and assemble.py holds no escaped Italian word;
- V3d (5.6, C-3, D4 U-3c3987f0857b): a contradicting last seal whose time has no offset is not read in the host's
  time zone: the recheck fails closed (rc 1) under TZ=UTC and under TZ=Europe/Rome alike (5.5.0: rc 0 and a warning);
- V7 (5.6, C-1, D3 U-2a2bc58321d8; C1_PROBE.md's recipe): on a classic convening closed by G5, one line appended to an
  f1 deliverable (bound by G1 alone) makes `gate f5 --verify` print one warning naming f1, rc 0 kept; a gate f5 that
  would write (in place, or a new G5) refuses and writes nothing; the untouched closure rechecks with no such line.
- V8 (6.0, C-8, U-3c3987f0857b): under the rules 4 an absolute link into the convening is bound relative to it, so a
  copy, rebased, with the original removed, passes `gate --verify`; the copy's own file decides, never the original's;
  a link that leaves is named; older convenings keep their rules (5.6.1: the copy is refused).
One line per check (`ok   <name>` or `FAILED <name>`), the suite's M declared before the first check; the last line
`N/M checks passed; FAIL f, ERROR e, SKIP k` (INTERFACES §3; M the declared one). Exits with 1 if a check fails.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
import test_convene as TC  # noqa: E402

check = TC.check
V = TC.V
DECLARED_M = 66   # per language 30 (V1 2, V2 3, V3 3, V4 3, V3d 2, V7 4, V8 13) × 2, then V5 3 and V6 3 (6.0: 40 -> 66;
#                   S5.4 round 3: V3 2 -> 3)
# sha256 of "\n".join(HEADER[lang]) as 5.5's M1 (8392cfe8e486) wrote them in engine/ecc_core/assemble.py
HEADER_SHA = {"en": "aa71c576087c150d161ff38a1f532295f60d540b5b19dda18f1dfce05b3d5bfc",
              "it": "d8dfeb7422106ea1b3c196025638b9acc6550e946dd787bd4dcbe0e7e0b91926"}


def gate_fingerprints(s, c, phase):
    """(raw record, the key of its fingerprints in the dialect, the gate file)."""
    p = c / f"GATE_{phase.replace('/', '_')}.json"
    raw = json.loads(p.read_text(encoding="utf-8"))
    key = next(k for k, v in raw.items() if isinstance(v, dict) and v and all(isinstance(x, str) for x in v.values()))
    return raw, key, p


def v1_own_gate(s):
    c = s.classic(rules=2)
    s.gate_f2(c)
    rc, out = s.run("gate", c, "f2", "--notes", "x", "--verify")
    check(f"[{s.lang}] V1 control: an untouched f2 rechecks (rc 0)", rc == 0, out)
    p = c / "f2" / s.N("04-tournament") / s.N("TOURNAMENT.md")
    with open(p, "ab") as f:
        f.write(b"x")
    rc, out = s.run("gate", c, "f2", "--notes", "x", "--verify")
    check(f"[{s.lang}] V1 a byte appended to a file only GATE_f2 binds: `gate f2 --verify` refuses", rc != 0, out)


def v2_replay(s):
    c = s.classic(rules=2)
    lanes = next(p for p in c.parent.iterdir() if p.name.startswith("."))
    mp = json.loads(next(lanes.glob("*.json")).read_text(encoding="utf-8"))
    role, v = sorted(mp.items())[0]
    Path(v.get("folder") or v.get("cartella"), s.N("DELIVERABLE.md")).unlink()
    rc, out = s.run("gate", c, "f1", "--notes", "x", "--not-delivered", role)
    check(f"[{s.lang}] V2 setup: f1 approved with {role} not delivered", rc == 0, out)
    rc, out = s.run("gate", c, "f1", "--notes", "x", "--verify")
    check(f"[{s.lang}] V2 `gate f1 --verify` replays the recorded not_delivered (rc 0)", rc == 0, out)
    rc, out = s.run("gate", c, "f1", "--notes", "x", "--verify", "--not-delivered", "")
    check(f"[{s.lang}] V2 control: an explicit empty --not-delivered still refuses", rc != 0, out)


def forge(s, c, phase, p):
    """Appends one byte to p and rewrites its fingerprint in the gate record to match (a forged GATE record)."""
    with open(p, "ab") as f:
        f.write(b"x")
    raw, key, g = gate_fingerprints(s, c, phase)
    assert str(p) in raw[key], (str(p), list(raw[key])[:3])
    raw[key][str(p)] = hashlib.sha256(p.read_bytes()).hexdigest()
    g.write_text(json.dumps(raw, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def next_second():
    """Sleeps past the current second: gate and seal times are written to the second, and a seal at the gate's own
    second is not provably later or earlier."""
    time.sleep(1.05 - (time.time() % 1.0))


def v3_seal_bound(s):
    seals = s.N("SEALS.jsonl")
    # (a) a later seal: the file is sealed after G2, then the record is forged to a changed file
    c = s.classic(rules=2)
    s.gate_f2(c)
    tour = c / "f2" / s.N("04-tournament") / s.N("TOURNAMENT.md")
    next_second()
    assert s.run("seal", c, tour)[0] == 0
    forge(s, c, "f2", tour)
    rc, out = s.run("gate", c, "f2", "--notes", "x", "--verify")
    check(f"[{s.lang}] V3 a forged fingerprint contradicting a seal made after the gate: `gate f2 --verify` refuses "
          f"(rc 1) and names {seals}", rc == 1 and tour.name in out and seals in out, out)
    # (b) an earlier seal (the crossroads shape): sealed, then changed, then G2 binds the changed file; no forgery
    c = s.classic(rules=2)
    tour = c / "f2" / s.N("04-tournament") / s.N("TOURNAMENT.md")
    assert s.run("seal", c, tour)[0] == 0
    with open(tour, "ab") as f:
        f.write(b"x")
    next_second()
    s.gate_f2(c)
    rc, out = s.run("gate", c, "f2", "--notes", "x", "--verify")
    warned = [ln for ln in out.splitlines() if tour.name in ln and seals in ln]
    word = s.t["convene"]["gate_warning"].split("{")[0].strip()
    check(f"[{s.lang}] V3 a last seal earlier than the gate that the record contradicts: one warning line, rc 0",
          rc == 0 and len(warned) == 1 and word in warned[0], out)
    # (c) the stated limit: a forged fingerprint of a file with no seal is not refused, and no seal line is printed
    c = s.classic(rules=2)
    s.gate_f2(c)
    forge(s, c, "f2", c / "f2" / s.N("04-tournament") / s.N("TOURNAMENT.md"))
    rc, out = s.run("gate", c, "f2", "--notes", "x", "--verify")
    check(f"[{s.lang}] V3 control (the stated limit): a forged fingerprint of a file with no seal is not refused",
          rc == 0 and seals not in out, out)


def run_tz(s, tz, *args):
    """s.run with TZ set for the engine's process (clean_env copies os.environ)."""
    old = os.environ.get("TZ")
    os.environ["TZ"] = tz
    try:
        return s.run(*args)
    finally:
        if old is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = old


def v3d_naive_time(s):
    """C-3: the crossroads shape of V3 (b), then the last seal's time rewritten without its offset, 15 hours before
    the gate's wall time (earlier than the gate under any TZ when read in host time, as 5.5.0 did)."""
    seals = s.N("SEALS.jsonl")
    c = s.classic(rules=2)
    tour = c / "f2" / s.N("04-tournament") / s.N("TOURNAMENT.md")
    assert s.run("seal", c, tour)[0] == 0
    with open(tour, "ab") as f:
        f.write(b"x")
    next_second()
    s.gate_f2(c)
    raw = gate_fingerprints(s, c, "f2")[0]
    gtime = raw.get("ora", raw.get("time"))
    naive = (datetime.datetime.fromisoformat(gtime) - datetime.timedelta(hours=15)).replace(tzinfo=None)
    sp = c / seals
    rows = [json.loads(x) for x in sp.read_text(encoding="utf-8").splitlines() if x.strip()]
    last = [r for r in rows if r.get("file") == str(tour)][-1]
    last["ora" if "ora" in last else "time"] = naive.isoformat(timespec="seconds")
    sp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    for tz in ("UTC", "Europe/Rome"):
        rc, out = run_tz(s, tz, "gate", c, "f2", "--notes", "x", "--verify")
        check(f"[{s.lang}] V3d a contradicting seal time without offset ({naive.isoformat(timespec='seconds')}), "
              f"TZ={tz}: `gate f2 --verify` fails closed (rc 1) and names {seals}",
              rc == 1 and tour.name in out and seals in out, out)


def v7_chain(s):
    """C-1: a classic convening closed by G5 (T7's second case), then one line appended to an f1 deliverable."""
    c = s.classic(rules=2)
    s.gate_f2(c)
    s.run("select", c, "H-001", "H-002")
    for h, v in (("H-001", "verified"), ("H-002", "refuted")):
        s.f3(c, h)
        s.f4(c, h, correctness=v)
        rc, out = s.run("gate", c, f"f4/{h}", "--notes", "x")
        assert rc == 0, out
    s.sentinel(c)
    s.closure(c)
    rc, out = s.run("gate", c, "f5", "--notes", "x")
    assert rc == 0, out
    mark = "no longer holds (checked from"
    rc, out = s.run("gate", c, "f5", "--notes", "x", "--verify")
    check(f"[{s.lang}] V7 control: the untouched closure rechecks (rc 0) with no chain warning",
          rc == 0 and mark not in out, out)
    lanes = next(p for p in c.parent.iterdir() if p.name.startswith("."))
    mp = json.loads(next(lanes.glob("*.json")).read_text(encoding="utf-8"))
    v = sorted(mp.items())[0][1]
    with open(Path(v.get("folder") or v.get("cartella"), s.N("DELIVERABLE.md")), "a", encoding="utf-8") as f:
        f.write("one more line\n")
    rc, out = s.run("gate", c, "f5", "--notes", "x", "--verify")
    word = s.t["convene"]["gate_warning"].split("{")[0].strip()
    warned = [ln for ln in out.splitlines() if mark in ln]
    check(f"[{s.lang}] V7 a G1-bound file changed after G5: `gate f5 --verify` keeps rc 0 and prints one warning "
          f"naming f1", rc == 0 and len(warned) == 1 and "the gate f1 " in warned[0] and word in warned[0], out)
    g5 = c / "GATE_f5.json"
    before = g5.read_bytes()
    rc, out = s.run("gate", c, "f5", "--notes", "x")
    check(f"[{s.lang}] V7 `gate f5` over the closed G5 (it would write) refuses naming f1, the record unchanged",
          rc == 1 and "the gate f1 no longer holds" in out and g5.read_bytes() == before, out)
    g5.unlink()
    rc, out = s.run("gate", c, "f5", "--notes", "x")
    check(f"[{s.lang}] V7 a new G5 with G1 invalid refuses (rc 1) and writes no gate file",
          rc == 1 and "the gate f1 no longer holds" in out and not g5.exists(), out)


def v4_relocatable(s):
    c = s.classic(rules=2)
    tri = c / "f2" / s.N("03-triage")
    target = tri / s.N("TRIAGE.md")
    os.symlink(str(target), str(tri / "abs_link.md"))
    os.symlink(s.N("TRIAGE.md"), str(tri / "rel_link.md"))
    work = next(w for w in V.WORK_NAMES if w in ("work", "lavoro"))
    (tri / work).mkdir()
    os.symlink(str(target), str(tri / work / "inner_abs.md"))
    s.gate_f2(c)
    # the word of the notice; on an engine without the key (M1, the bite control) the 5.5 word of the language
    word = s.t["convene"].get("gate_not_relocatable", s.line("not relocatable", "non ricollocabile")).split(":")[0]
    rc, out = s.run("gate", c, "f2", "--notes", "x", "--verify")
    lines = [ln for ln in out.splitlines() if word in ln]
    check(f"[{s.lang}] V4 a link entry with an absolute target is named «{word}», rc 0 kept",
          rc == 0 and any("abs_link.md" in ln for ln in lines), out)
    check(f"[{s.lang}] V4 a tree entry holding an absolute link is named «{word}»",
          any(f"{work}/" in ln and "inner_abs.md" in ln for ln in lines), out)
    check(f"[{s.lang}] V4 control: a relative link is not named", not any("rel_link.md" in ln for ln in lines), out)


def rebased(s, c, to):
    """A copy of the convening `c` and of its hidden folder in `to`, with the old path replaced in its .json and .jsonl
    files, as every copy of a convening is made; the times of the files are kept."""
    TC.shutil.copytree(c.parent, to, symlinks=True)
    d = to / c.name
    for p in [*d.glob("*.json"), *d.glob("*.jsonl")]:
        st = p.stat()
        p.write_text(p.read_text(encoding="utf-8").replace(str(c.parent) + "/", str(to) + "/"), encoding="utf-8")
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
    return d


def v8_rules4(s):
    """6.0 (C-8, U-3c3987f0857b): under the rules 4 a link into the convening is bound by the copy's own file."""
    L, base = f"[{s.lang}] V8", s.root / "v8"
    word = s.t["convene"]["gate_not_relocatable"].split(":")[0]
    mark = "itself no longer holds"
    c = s.classic(rules=4)
    tri = c / "f2" / s.N("03-triage")
    sig = c / "f2" / s.N("02-signatures")
    (c / "notes.txt").write_text("bound by the links alone\n", encoding="utf-8")
    os.symlink(str(c / "notes.txt"), str(c / "alias.txt"))
    os.symlink(str(c / "notes.txt"), str(tri / "abs.txt"))
    os.symlink("../../alias.txt", str(tri / "rel_abs.txt"))   # relative, through an absolute one
    os.symlink(str(sig), str(tri / "abs_dir"))
    work = next(w for w in V.WORK_NAMES if w in ("work", "lavoro"))
    (tri / work).mkdir()
    os.symlink(str(c / "notes.txt"), str(tri / work / "inner.txt"))
    s.gate_f2(c)
    raw, key, _ = gate_fingerprints(s, c, "f2")
    rec = s.gate_json(c, "f2")[1]
    check(f"{L} the record has the rules 4 and the folder as path parts", rec.get("rules") == 4
          and rec.get("root") == str(c).split("/") and raw.get(s.line("root", "radice")) == rec["root"], raw)
    sha = hashlib.sha256((c / "notes.txt").read_bytes()).hexdigest()
    check(f"{L} an absolute link inside is written relative to the convening",
          raw[key].get(str(tri / "abs.txt")) == f"link:@/notes.txt -> {sha}"
          and raw[key].get(str(tri / "abs_dir"), "").startswith(f"link:@/f2/{sig.name} -> tree:"), raw[key])
    rc, out = s.run("gate", c, "f2", "--notes", "x", "--verify")
    check(f"{L} the recheck in place holds and names no link", rc == 0 and word not in out, out)
    g = c / "GATE_f2.json"
    good, rcs = g.read_text(encoding="utf-8"), []
    for bad in (None, "/x", [], ["x"], ["", "a", ".."], ["", 1], ["a", "b"]):
        r = json.loads(good)
        r[s.line("root", "radice")] = bad
        g.write_text(json.dumps(r), encoding="utf-8")
        rc, out = s.run("gate", c, "f2", "--notes", "x", "--verify")
        rcs.append((rc, mark in out))
    g.write_text(good, encoding="utf-8")
    rcs.append((s.run("gate", c, "f2", "--notes", "x", "--verify")[0], False))   # the control: the good record holds
    check(f"{L} a record of the rules 4 without a well-formed root is not valid", rcs == [(1, True)] * 7 + [(0, False)], rcs)
    d = rebased(s, c, base / "copy")
    (d / "notes.txt").write_text("changed in the copy\n", encoding="utf-8")
    rc, out = s.run("gate", d, "f2", "--notes", "x", "--verify")
    check(f"{L} a copy beside its original, its own linked file changed: refused", rc == 1 and mark in out, out)
    (d / "notes.txt").unlink()
    rc, out = s.run("gate", d, "f2", "--notes", "x", "--verify")
    check(f"{L} the linked file missing in the copy, present in the original: refused", rc == 1 and mark in out, out)
    rel = [V._link(x / "f2" / s.N("03-triage") / "rel_abs.txt", set(), frozenset(), x, c) for x in (c, d)]
    check(f"{L} a relative link that only the original could follow dangles in the copy",
          rel == [f"link:../../alias.txt -> {sha}", "link:../../alias.txt"], rel)
    TC.shutil.copy2(c / "notes.txt", d / "notes.txt")
    c.parent.rename(base / "away")
    rcs = [s.run("gate", d, ph, "--notes", "x", "--verify") for ph in ("f0", "f1", "f2")]
    check(f"{L} copy, rebase, original removed: G0, G1 and G2 hold (rc 0)", [r[0] for r in rcs] == [0, 0, 0]
          and word not in rcs[2][1], rcs)
    (d / "notes.txt").write_text("Bound by the links alone\n", encoding="utf-8")
    rc, out = s.run("gate", d, "f2", "--notes", "x", "--verify")
    check(f"{L} one byte of the copy's linked file changed: refused", rc == 1 and mark in out, out)
    # links that leave the convening, one to a folder with its same name
    c = s.classic(rules=4)
    tri = c / "f2" / s.N("03-triage")
    twin = base / "twin" / c.name
    twin.mkdir(parents=True)
    (twin / "x.txt").write_text("elsewhere\n", encoding="utf-8")
    os.symlink(str(twin / "x.txt"), str(tri / "out_abs.txt"))
    os.symlink(os.path.relpath(twin / "x.txt", tri), str(tri / "out_rel.txt"))
    os.symlink(s.N("TRIAGE.md"), str(tri / "in_rel.txt"))
    s.gate_f2(c)
    raw, key, _ = gate_fingerprints(s, c, "f2")
    check(f"{L} a link out of the convening keeps its raw text, to a folder of the same name too",
          raw[key].get(str(tri / "out_abs.txt"), "").startswith(f"link:{twin}/x.txt -> "), raw[key])
    rc, out = s.run("gate", c, "f2", "--notes", "x", "--verify")
    lines = [ln for ln in out.splitlines() if word in ln]
    check(f"{L} a link that leaves is named, absolute or relative, rc 0 kept; one inside is not", rc == 0
          and len(lines) == 2 and any("out_abs" in x for x in lines) and any("out_rel" in x for x in lines), out)
    # an older convening keeps its rules
    c = s.classic(rules=3, old=True)
    tri = c / "f2" / s.N("03-triage")
    os.symlink(str(tri / s.N("TRIAGE.md")), str(tri / "abs.txt"))
    rc, out = s.run("gate", c, "f2", "--notes", "x", "--rules", "4")
    check(f"{L} rules 4 are refused in a convening without the marker, no gate file", rc == 1
          and s.t["gate_rules4_old"] in out and not (c / "GATE_f2.json").exists(), out)
    s.gate_f2(c)
    raw, key, _ = gate_fingerprints(s, c, "f2")
    sha = hashlib.sha256((tri / s.N("TRIAGE.md")).read_bytes()).hexdigest()
    check(f"{L} under the rules 3 the text of a link and the record's keys are as before",
          raw[key][str(tri / "abs.txt")] == f"link:{tri / s.N('TRIAGE.md')} -> {sha}"
          and s.line("root", "radice") not in raw, raw)


def parse(argv):
    try:
        ns = V.build_parser(V.A.load(V.BASE)).parse_args([str(a) for a in argv])
    except SystemExit as e:
        return f"usage error {e.code}"
    return {k: v for k, v in vars(ns).items() if k != "_command"}


def v5_aliases():
    for canon, alias in ((["gate", "C", "f0", "--notes", "x", "--checks", "R"],
                          ["cancello", "C", "f0", "--note", "x", "--verifiche", "R"]),
                         (["criteria", "C", "--as-of", "2026-12-18T00:00:00+01:00"],
                          ["criteri", "C", "--alla-data", "2026-12-18T00:00:00+01:00"]),
                         (["merge-arbiter", "C", "H-001"], ["unisci-arbitro", "C", "H-001"])):
        a, b = parse(canon), parse(alias)
        check(f"V5 {alias[0]} {alias[-2] if alias[-2].startswith('--') else alias[-1]} parses as {canon[0]} "
              f"{canon[-2] if canon[-2].startswith('--') else canon[-1]}", isinstance(a, dict) and a == b, (a, b))


def v6_header():
    AS = V._assemble()
    for lang in ("en", "it"):
        try:
            h = AS.header(lang)
            got = hashlib.sha256("\n".join(h).encode("utf-8")).hexdigest()
        except Exception as e:   # M1 has no header(): its lines are a dict in the code
            h, got = None, f"{type(e).__name__}: {e}"
        check(f"V6 [{lang}] the assembler's header is the i18n key assembly_header, byte-identical to 5.5's",
              got == HEADER_SHA[lang], (got, h))
    src = (V.HERE / "ecc_core" / "assemble.py").read_text(encoding="utf-8")
    check("V6 assemble.py holds no escaped Italian header (I.5 without an escape)",
          "\\u004f" not in src and "gni riga" not in src, "")


def main():
    print(f"declared M {DECLARED_M}", flush=True)
    with tempfile.TemporaryDirectory() as b:
        base = Path(b)
        for lang in ("en", "it"):
            s = TC.Swarm(base, lang)
            for t in (v1_own_gate, v2_replay, v3_seal_bound, v4_relocatable, v3d_naive_time, v7_chain, v8_rules4):
                try:
                    t(s)
                except Exception as e:   # a setup failure is a failed check, never a smaller M
                    check(f"[{lang}] {t.__name__} setup", False, f"{type(e).__name__}: {e}")
        v5_aliases()
        v6_header()
    # S5.4 round 2: the full INTERFACES §3 last line, with M the declared one (a different count is one more FAIL)
    f = len([n for n, ok in TC.results if not ok])
    k = len(TC.SKIPPED)
    counted = len(TC.results) + k
    if counted != DECLARED_M:
        f += 1
        print(f"FAILED M: {counted} checks counted, {DECLARED_M} declared")
    print(f"\n{len(TC.results) - len([n for n, ok in TC.results if not ok])}/{DECLARED_M} checks passed; "
          f"FAIL {f}, ERROR 0, SKIP {k}")
    sys.exit(1 if f else 0)


if __name__ == "__main__":
    main()
