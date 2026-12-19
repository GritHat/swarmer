#!/usr/bin/env python3
"""5.4 suite (PLAN_54 C-2, C-3, C-4): `convene.py criteria` with the Supersedes grammar (INTERFACES §6), the cost lines
of a replay round's PREDICTIONS.md checked at the gate (§7, C-3), and a REVISION.md sealed before its round's
COUNTERCHECKS.md refused (C-4), every refusal with 0 files. python3 -I -B tests/test_cost54.py. Exit 1 if a check
fails."""
import hashlib
import importlib
import os
import re
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(SOURCE / "engine"))
import compat as C  # noqa: E402
C.engine_path(SOURCE / "engine")
sys.path.insert(0, str(HERE))
import test_convene as TC  # noqa: E402  (the Swarm helper only)
results = []


def check(row, name, fn):
    try:
        ok, detail = fn()
    except Exception as e:
        ok, detail = False, f"{type(e).__name__}: {e}"
    results.append((row, name, bool(ok)))
    print(("ok   " if ok else "FAIL ") + f"{row} {name}" + ("" if ok or not detail else f"\n     {str(detail)[:600]}"))


def tree(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


def set_criterion(contract: Path, items):
    text = contract.read_text(encoding="utf-8")
    m = re.search(r"^## (Criterion|Criterio)[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    assert m, "no Criterion section"
    body = "\n" + "".join(f"- {x}\n" for x in items) + "\n"
    contract.write_text(text[:m.start(2)] + body + text[m.end(2):], encoding="utf-8")


def rows(out: str) -> dict:
    return {p[0]: p[1:] for p in (l.split("\t") for l in out.splitlines()) if len(p) >= 3}


DECLARED_M = 12   # S5.4: the M this suite declares before it runs; a different count is a FAIL on the last line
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
    check("C-3", "COST_LINES and REPLAY_LINE as INTERFACES §7", lambda: (
        V.COST_LINES == {"en": ("Metric:", "Weights:", "Same-rule control:"),
                         "it": ("Metrica:", "Pesi:", "Controllo a pari regola:")}
        and V.REPLAY_LINE == {"en": "Replay: yes", "it": "Replica: sì"}, ""))
    with tempfile.TemporaryDirectory() as b:
        base = Path(b)
        os.environ["GIT_CEILING_DIRECTORIES"] = str(base)
        s = TC.Swarm(base, "en")
        # --- C-2: criteria ---
        dest = s.root / "crit"
        rc, out = s.run("prepare", "--name", "k", "--strategy", "classic", "--profile", "data", "--question", "q",
                        "--seed", "3", "--dest", dest)
        c = next(p for p in dest.iterdir() if not p.name.startswith("."))
        contract = c / s.N("CONTRACT.md")
        contract.write_text(contract.read_text(encoding="utf-8").replace("<to fill in>", "filled"), encoding="utf-8")
        set_criterion(contract, ["first criterion", "second criterion"])
        s.run("gate", c, "f0", "--notes", "ok")
        # The grammar is cost-policy f4_2/H-028's (INTERFACES §6: it wins over the sketch): items are whole sources,
        # «Supersedes: <earlier source> <sha256 prefix, 12+ hex>» on a later sealed source; Part A rows
        # «- <source> <sha256> <bytes> <live|superseded by X>».
        a1 = c / s.N("AMENDMENT_1.md")
        a1.write_text("Amends: Criterion\n\n## Criterion\n\n- the new first criterion\n", encoding="utf-8")
        s.run("seal", c, a1)
        s.run("gate", c, "A1", "--notes", "x")

        def amend2(body):
            a2 = c / s.N("AMENDMENT_2.md")
            a2.write_text(f"Amends: Criterion\n\n## Criterion\n\n{body}\n", encoding="utf-8")
            s.run("seal", c, a2)
            s.run("gate", c, "A2", "--notes", "x")
            return a2

        def drop2(a2):
            for p in (a2, c / "GATE_A2.json"):
                if p.exists():
                    p.unlink()

        def part_a(out: str) -> dict:
            return {m.group(1): m.group(2) for m in re.finditer(r"^- (\S+) [0-9a-f]{64} \d+ (.+)$", out, re.M)}

        def crit():
            a2 = amend2("Supersedes: " + a1.name + " " + hashlib.sha256(a1.read_bytes()).hexdigest()[:12] +
                        "\n\n- the new first criterion, again")
            t0 = tree(c)
            r, o = s.run("criteria", c)
            got, same = part_a(o), tree(c) == t0
            drop2(a2)
            return (r == 0 and same and got.get(contract.name) == "live"
                    and got.get(a1.name) == "superseded by " + a2.name and got.get(a2.name) == "live"), \
                f"rc {r} {o[-400:]}"
        check("C-2", "criteria: AMENDMENT_1 superseded by AMENDMENT_2, CONTRACT and AMENDMENT_2 live, rc 0, "
              "writes nothing", crit)
        check("C-2", "criteria --as-of 2026-12-16 (no time, no offset): usage error rc 2", lambda: (
            s.run("criteria", c, "--as-of", "2026-12-16")[0] == 2, ""))
        for label, line in (("an unknown source", "Supersedes: " + s.N("AMENDMENT_9.md") + " " + "0" * 12),
                            ("itself", "Supersedes: " + s.N("AMENDMENT_2.md") + " " + "0" * 12)):
            def bad(line=line):
                a2 = amend2(line)
                t0 = tree(c)
                r, o = s.run("criteria", c)
                ok = r == 1 and tree(c) == t0 and re.search(r"AMENDMENT_2\.md:\d+", o)
                drop2(a2)
                return bool(ok), f"rc {r} {o[-300:]}"
            check("C-2", f"criteria: Supersedes {label} -> rc 1 naming file:line, 0 files", bad)
        try:
            from_cr = V.criteria
            check("C-2", "convene.criteria is importable (INTERFACES §8)", lambda: (callable(from_cr), ""))
        except AttributeError as e:
            check("C-2", "convene.criteria is importable (INTERFACES §8)", lambda e=e: (False, str(e)))

        # --- a classic of the rules 3 up to f4/H-001 ---
        c = s.classic(rules=3)
        s.gate_f2(c)
        s.run("select", c, "H-001")
        s.f3(c, "H-001")
        r4 = c / "f4" / "H-001"
        conv = V.Convening.load(c)

        # --- C-4: revision before counterchecks ---
        rev = next(r4.glob("00-*")) / s.N("REVISION.md")
        cc = next(r4.glob("01-*")) / s.N("COUNTERCHECKS.md")
        rev.write_text("revision\n", encoding="utf-8")
        cc.write_text("counterchecks\n", encoding="utf-8")
        check("C-4", "revision_order_refusal: a REVISION.md with no sealed COUNTERCHECKS -> a refusal", lambda: (
            isinstance(V.revision_order_refusal(conv, rev), str), ""))

        def seal_refused():
            t0 = tree(c)
            r, o = s.run("seal", c, rev)
            return r == 1 and tree(c) == t0, f"rc {r} {o[-300:]}"
        check("C-4", "seal REVISION.md before COUNTERCHECKS.md: rc 1, 0 files", seal_refused)

        def after():
            r1, o1 = s.run("seal", c, cc)
            r2, o2 = s.run("seal", c, rev)
            return r1 == 0 and r2 == 0 and V.revision_order_refusal(V.Convening.load(c), rev) is None, o1 + o2
        check("C-4", "control: COUNTERCHECKS sealed first, then REVISION seals (rc 0)", after)

        # --- C-3: replay rounds, each sealed in the order the rules 3 ask (one second apart: seal times are seconds) ---
        def f4_sealed(replay, lines):
            c = s.classic(rules=3)
            s.gate_f2(c)
            s.run("select", c, "H-001")
            s.f3(c, "H-001")
            r4 = c / "f4" / "H-001"
            if replay:
                for t in r4.glob("*/TASK.md"):
                    t.write_text(t.read_text(encoding="utf-8") + "\n" + V.REPLAY_LINE["en"] + "\n", encoding="utf-8")
            pred = next(r4.glob("03-*")) / s.N("PREDICTIONS.md")
            pred.write_text(("Metric: tokens\nWeights: 1\nSame-rule control: base 5.3.6\n" if lines else "threshold 1\n")
                            + "decides: yes\n", encoding="utf-8")
            assert s.run("seal", c, pred)[0] == 0
            time.sleep(1.1)
            s.f4(c, "H-001", correctness="refuted")
            dirs = sorted(d for d in r4.iterdir() if d.is_dir())
            for d in [d for d in dirs if d.name[:2] not in ("00", "09")] + [d for d in dirs if d.name[:2] == "00"] \
                    + [d for d in dirs if d.name[:2] == "09"]:
                if d.name[:2] in ("00", "09"):
                    time.sleep(1.1)
                for f in sorted(d.iterdir()):
                    if f.is_file() and f.name not in ("TASK.md", s.N("PREDICTIONS.md")):
                        r, o = s.run("seal", c, f)
                        assert r == 0, o
            return c

        def gate_case(replay, lines, want_rc, want_cost):
            c = f4_sealed(replay, lines)
            n = len(V.cost_checks(V.Convening.load(c), "f4/H-001", 3))
            t0 = tree(c)
            r, o = s.run("gate", c, "f4/H-001", "--notes", "x")
            ok = r == want_rc and (n >= 1) == want_cost and (r == 0 or tree(c) == t0)
            return ok, f"rc {r} cost_checks {n} {o[-400:]}"
        check("C-3", "control: not a replay round, PREDICTIONS without the lines: gate rc 0, no cost error",
              lambda: gate_case(False, False, 0, False))
        check("C-3", "replay round, PREDICTIONS lacking Metric/Weights/Same-rule control: gate refused, 0 files",
              lambda: gate_case(True, False, 1, True))
        check("C-3", "replay round, PREDICTIONS with the three lines, sealed first: gate rc 0 (holds)",
              lambda: gate_case(True, True, 0, False))
    failed = [r for r in results if not r[2]]
    print(f"\nfailing rows: {', '.join(sorted({r[0] for r in failed})) or 'none'}")
    sys.exit(declared_end(len(results) - len(failed), len(failed)))


if __name__ == "__main__":
    main()
