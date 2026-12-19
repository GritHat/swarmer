#!/usr/bin/env python3
"""5.4 suite (PLAN_54 R-2, R-3, R-4, R-6, E-2): the reader is invisible. Canonical readers (_role_of, team, merge_db),
the line-anchored countersign through R (K-003), arbiter_verdict and the printed repair line for two arbiter folders,
the `requires`/"ids": 2 refusals before any write, giuria.json refusing the marker key, and a gate --verify with an
AMENDMENT under python 3.8 (K-007). python3 -I -B tests/test_reader54.py. Exit 1 if a check fails."""
import argparse
import hashlib
import importlib
import json
import os
import re
import shutil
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
sys.path.insert(0, str(HERE))
import test_convene as TC  # noqa: E402  (the Swarm helper only; its main() does not run)
results = []
SKIPPED = []   # not runnable here: counted in the summary, so `tests --strict` sees it
DECLARED_M = 22   # S5.4: the M this suite declares before it runs; a different count is a FAIL on the last line


def _py38():
    """python 3.8 for E-2: SWARMER_TEST_PY38, this interpreter when it is 3.8, the first SWARMER_TEST_PYTHONS entry named
    python3.8 that can run, python3.8 from the PATH (S5.4, D4: no machine path)."""
    listed = [x for x in os.environ.get("SWARMER_TEST_PYTHONS", "").split(os.pathsep) if x]
    for x in listed:
        if os.path.basename(x).startswith("python3.8") and os.path.isfile(x) and os.access(x, os.X_OK):
            return x
    return shutil.which("python3.8") or ""


PY38 = Path(os.environ.get("SWARMER_TEST_PY38") or (sys.executable if sys.version_info[:2] == (3, 8) else "")
            or _py38() or "/nonexistent/python3.8")
FIX = HERE / "fixtures" / "juries-4.0"


def check(row, name, fn):
    try:
        ok, detail = fn()
    except Exception as e:
        ok, detail = False, f"{type(e).__name__}: {e}"
    if ok is None:   # not runnable here (no python 3.8 on this machine): said, not counted
        SKIPPED.append((row, name))
        print(f"skip {row} {name}: {detail}")
        return
    results.append((row, name, bool(ok)))
    print(("ok   " if ok else "FAIL ") + f"{row} {name}" + ("" if ok or not detail else f"\n     {str(detail)[:600]}"))


def tree(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


def env(base, **kw):
    e = PY.env({k: v for k, v in os.environ.items() if not k.startswith(("SWARMER_", "SCIAME_"))})   # 5.5 (I3)
    e.update(GIT_CEILING_DIRECTORIES=str(base), PYTHONDONTWRITEBYTECODE="1", **kw)
    return e


def main():
    V = importlib.import_module("convene")
    SW = importlib.import_module("swarmer")
    check("R-2", "_role_of: NN-arbiter and NN-arbitro -> arbitro; unknown roles unchanged", lambda: (
        V._role_of("09-arbiter") == "arbitro" and V._role_of("09-arbitro") == "arbitro"
        and V._role_of("03-coordinator") == "coordinator" and V._role_of("notarole") == "notarole", ""))

    def merge():
        local = {"format": 2, "entries": [{"id": "arbiter", "texts": {"xx": {"name": "local"}}}]}
        new = {"format": 2, "entries": [{"id": "arbitro", "former": ["arbiter"], "texts": {"en": {"name": "n"}}}]}
        out = SW.merge_db(local, new)
        return len(out["entries"]) == 1, out
    check("R-2", "merge_db matches a local entry by former (E2): one entry, not two", merge)
    with tempfile.TemporaryDirectory() as b:
        base = Path(b)
        os.environ["GIT_CEILING_DIRECTORIES"] = str(base)
        s = TC.Swarm(base, "en")
        c = s.classic()
        conv = V.Convening.load(c)

        def team():
            for d in ("01-arbiter", "02-logico", "03-coordinator"):
                (c / "f3" / "H-009" / d).mkdir(parents=True, exist_ok=True)
            got = V.team(conv, "H-009")
            shutil.rmtree(c / "f3" / "H-009")
            return got == {"arbitro", "logico", "coordinator"}, got
        check("R-2", "team() gives canonical ids", team)

        sel = c / "f2" / s.N("05-selection") / s.N("SELECTION.md")
        head = "H-001 H-002 H-003\n"
        orig = sel.read_text(encoding="utf-8")

        def errs(form):
            sel.write_text(head + form, encoding="utf-8")
            return sorted(V.conditions(V.Convening.load(c), "f2", set(), 2)[0])
        try:
            good = errs("Countersign: arbitro\n")
            forms = [("Countersign: arbitro", True), ("Countersign: arbiter", True), ("Controfirma: arbitro", True),
                     ("Countersign:\tarbitro  ", True), ("Countersign: arbitrox", False),
                     ("xCountersign: arbitro", False), ("Countersign: arbitro extra", False),
                     ("Countersign: avversario", False), ("see Countersign: arbitro inline", False), ("", False)]
            for form, accepted in forms:
                check("R-3", f"countersign «{form}» {'accepted' if accepted else 'refused'} (line-anchored, through R)",
                      lambda form=form, accepted=accepted: ((errs(form + "\n") == good) == accepted, errs(form + "\n")))
        finally:
            sel.write_text(orig, encoding="utf-8")

        def verdict_former():
            d = c / "f4" / "H-009"
            (d / "09-arbiter").mkdir(parents=True)
            (d / "09-arbiter" / "VERDICT.md").write_text("Correctness: refuted\n", encoding="utf-8")
            got = V.arbiter_verdict(conv, "H-009", d)
            return got == d / "09-arbiter" / "VERDICT.md", got
        check("R-3", "arbiter_verdict finds the arbiter folder by its former name (J1)", verdict_former)

        def two():
            d = c / "f4" / "H-009"
            (d / "10-arbitro").mkdir(parents=True, exist_ok=True)
            (d / "10-arbitro" / "VERDICT.md").write_text("Correctness: proven\n", encoding="utf-8")
            try:
                got = V.arbiter_verdict(conv, "H-009", d)
                return False, f"no error, got {got}"
            except C.Error as e:
                # 5.5 (E-4, merge step S5.2): the error's last line ends with «Merge them with: merge-arbiter C <H>»
                # (5.4's printed mkdir/mv line is gone). The engine command is run, and must make the verdict readable.
                last = str(e).strip().splitlines()[-1]
                m = re.search(r"Merge them with: merge-arbiter C (\S+)$", last)
                if not m:
                    return False, str(e)
                try:
                    V.merge_arbiter(argparse.Namespace(C=str(c), hypothesis=m.group(1)))
                    rc = 0
                except C.Error as e2:
                    rc = f"1 ({e2})"
                after = V.arbiter_verdict(conv, "H-009", d)
                return (rc == 0 and "arbit" in last and after is not None and after.is_file()
                        and after.parent.parent == d), f"{e} | rc {rc} | after {after}"
            finally:
                shutil.rmtree(c / "f4" / "H-009")
        check("R-3", "two arbiter folders: an error ending with the merge-arbiter command (R-7 repair, E-4)", two)

        # R-4: refusals before any write
        for where in ("FACTORY.json", "db/professionals.json"):
            def marker(where=where):
                p = s.swarm / where
                keep = p.read_bytes()
                d = json.loads(keep)
                d["ids"] = 2
                p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                t0 = tree(s.root)
                try:
                    q = subprocess.run(["bash", str(s.swarm / "swarmer.sh"), "regenerate"],
                                       capture_output=True, text=True, cwd=s.root, env=env(base),
                                       stdin=subprocess.DEVNULL, timeout=240)
                    return q.returncode == 1 and tree(s.root) == t0, f"rc {q.returncode} {(q.stdout + q.stderr)[-300:]}"
                finally:
                    p.write_bytes(keep)
            check("R-4", f'"ids": 2 in {where}: regenerate refused, rc 1, 0 files', marker)

        def requires():
            src = base / "src_req"
            shutil.copytree(s.swarm, src, symlinks=True)
            f = json.loads((src / "FACTORY.json").read_text(encoding="utf-8"))
            f["requires"] = {"swarmer": ">=99.0"}
            (src / "FACTORY.json").write_text(json.dumps(f, indent=1) + "\n", encoding="utf-8")
            t0 = tree(s.root)
            try:
                SW.refuse_before_write(src, s.root, "swarmer")
                return False, "no refusal"
            except SW.Error as e:
                return tree(s.root) == t0, str(e)
        check("R-4", "refuse_before_write: a source requiring swarmer >=99.0 -> swarmer.Error, 0 files", requires)
        check("R-4", "refuse_before_write: a clean source passes", lambda: (
            SW.refuse_before_write(s.swarm, s.root, "swarmer") is None, ""))

        # E-2: gate --verify on a convening with an AMENDMENT under python 3.8
        def py38():
            if not PY38.is_file():
                return None, f"{PY38} missing: not run (the CI job of python 3.8 runs it)"
            c2 = s.classic()
            a1 = c2 / s.N("AMENDMENT_1.md")
            a1.write_text("Amends: Constraints\ngit allowed\n", encoding="utf-8")
            outs = []
            for args in (["seal", c2, a1], ["gate", c2, "A1", "--notes", "x"], ["gate", c2, "f2", "--notes", "x", "--verify"]):
                q = subprocess.run([str(PY38), "-I", "-B", str(s.swarm / "convene.py"), *map(str, args)],
                                   capture_output=True, text=True, env=env(base, PATH="/usr/bin:/bin"),
                                   stdin=subprocess.DEVNULL, timeout=240)
                outs.append((args[0], args[2] if args[0] == "gate" else "", q.returncode, (q.stdout + q.stderr)[-300:]))
            return all(o[2] == 0 for o in outs), outs
        check("E-2", "seal, gate A1 and gate f2 --verify of an AMENDMENT, all under python 3.8: rc 0 (K-007)", py38)

        # R-6: giuria.json refuses the marker key only
        if not (FIX / "EXPECTED.json").is_file():   # an installed copy does not carry the fixtures
            for key in ("ids", "unknown_4_0_key"):   # the two R-6 checks below, so M stays the same
                check("R-6", f"giuria.json with «{key}»", lambda: (None, f"{FIX} absent (an installation): not checked"))
        else:
            ag = base / "agents"
            ag.mkdir()
            exp = json.loads((FIX / "EXPECTED.json").read_text(encoding="utf-8"))
            for r in exp["roles"]:
                (ag / f"sciame-{r}.md").write_text("finto\n", encoding="utf-8")
            for key, refused in (("ids", True), ("unknown_4_0_key", False)):
                def jury(key=key, refused=refused):
                    w = base / f"jury-{key}"
                    shutil.copytree(FIX / "leggera_approvata", w)
                    g = w / "giuria.json"
                    d = json.loads(g.read_text(encoding="utf-8"))
                    d[key] = 1
                    old = hashlib.sha256(g.read_bytes()).hexdigest()
                    g.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                    seals = w / "SIGILLI.md"   # the jury is sealed before round 0: the edited giuria.json is sealed again
                    seals.write_text(seals.read_text(encoding="utf-8").replace(
                        old, hashlib.sha256(g.read_bytes()).hexdigest()), encoding="utf-8")
                    (w / "ESITO_giro_0.json").unlink()   # it binds the hash of the jury file: the edited jury is recounted
                    q = subprocess.run([sys.executable, "-I", "-B", str(SOURCE / "engine/jury.py"), "count", str(w), "0"],
                                       capture_output=True, text=True, env=env(base, SWARMER_AGENTS_DIR=str(ag)),
                                       stdin=subprocess.DEVNULL, timeout=120)
                    made = (w / "ESITO_giro_0.json").exists()
                    # jury.py's documented refusal code is 2 (L3 INTERFACE_DELTA 2, kept by the S4.2 contract)
                    ok = (q.returncode == 2 and not made) if refused else (q.returncode == 0 and made)
                    return ok, f"rc {q.returncode} {(q.stdout + q.stderr)[-300:]}"
                check("R-6", f"giuria.json with «{key}»: {'refused, rc 2, no outcome written' if refused else 'tolerated, counted'}",
                      jury)
    failed = [r for r in results if not r[2]]
    print(f"\nfailing rows: {', '.join(sorted({r[0] for r in failed})) or 'none'}")
    nf = len(failed)
    if len(results) + len(SKIPPED) != DECLARED_M:
        print(f"M.declared FAIL declared {DECLARED_M}, counted {len(results) + len(SKIPPED)}")
        nf += 1
    print(f"{len(results) - len(failed)}/{DECLARED_M} checks passed; FAIL {nf}, ERROR 0, SKIP {len(SKIPPED)}")
    sys.exit(1 if nf else 0)


if __name__ == "__main__":
    main()
