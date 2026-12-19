#!/usr/bin/env python3
"""5.4 suite (PLAN_54 R-1, R-8, C-1 db part): the resolver R(kind, token) of engine/resolver.py, `former` in the db.
python3 -I -B tests/test_resolver.py. Imports only INTERFACES §8 names. Exit 1 if a check fails."""
import importlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(SOURCE / "engine"))
import compat as C  # noqa: E402
C.engine_path(SOURCE / "engine")
results = []


def check(row, name, fn):
    try:
        ok, detail = fn()
    except Exception as e:  # a missing 5.4 name is a failure of the row, not a crash of the suite
        ok, detail = False, f"{type(e).__name__}: {e}"
    results.append((row, name, bool(ok)))
    print(("ok   " if ok else "FAIL ") + f"{row} {name}" + ("" if ok or not detail else f"\n     {str(detail)[:600]}"))


def RS():
    return importlib.import_module("resolver")


def raises(exc, f, *a, **k):
    try:
        f(*a, **k)
    except exc:
        return True
    except Exception:
        return False
    return False


def raw(name):
    return json.loads((SOURCE / "db" / name).read_text(encoding="utf-8"))


def entries(name):
    d = raw(name)
    return d["entries"] if name == "professionals.json" else d["cores"]


def tmp_swarm(base: Path, edit) -> Path:
    """A swarm folder holding only db/ (a copy of the shipped one), edited by `edit(professionals, cores)`."""
    s = base / f"s{len(list(base.iterdir()))}"
    shutil.copytree(SOURCE / "db", s / "db")
    p, c = json.loads((s / "db/professionals.json").read_text("utf-8")), json.loads((s / "db/cores.json").read_text("utf-8"))
    edit(p, c)
    (s / "db/professionals.json").write_text(json.dumps(p, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (s / "db/cores.json").write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return s


DECLARED_M = 15   # S5.4: the M this suite declares before it runs; a different count is a FAIL on the last line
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
    check("R-1", "constants of INTERFACES §1", lambda: (
        RS().KINDS == ("role", "core") and RS().MARKER_KEY == "ids" and tuple(RS().IDS_READ) == (1, 2)
        and RS().IDS_WRITTEN == 1 and RS().GENERALIST == "generalist", ""))

    def former_layout():
        bad = []
        for f in ("professionals.json", "cores.json"):
            for e in entries(f):
                k = list(e)
                fo = e.get("former")
                if k[:2] != ["id", "former"] or not isinstance(fo, list) or fo != sorted(set(fo)) \
                        or not all(isinstance(x, str) and x.isascii() for x in fo):
                    bad.append(f"{f}:{e.get('id')}")
        return not bad, bad[:10]
    check("R-1", "every db entry and core has `former` right after `id`, sorted unique ASCII", former_layout)
    check("R-1", "R(role, arbiter) == R(role, arbitro) == arbitro (INTERFACES §2 example)", lambda: (
        RS().R("role", "arbiter") == "arbitro" and RS().R("role", "arbitro") == "arbitro", ""))

    def idem_inj():
        bad, seen = [], {}
        for kind, f in (("role", "professionals.json"), ("core", "cores.json")):
            for e in entries(f):
                for t in [e["id"]] + list(e.get("former", [])):
                    r = RS().R(kind, t)
                    if r != e["id"] or RS().R(kind, r) != r:
                        bad.append((kind, t, r))
                    if (kind, t) in seen and seen[(kind, t)] != e["id"]:
                        bad.append(("two owners", kind, t))
                    seen[(kind, t)] = e["id"]
        return not bad and len(seen) > 100, bad[:10]
    check("R-1", "R idempotent and injective per kind on every id and former of the shipped db", idem_inj)

    def guard():
        role_ids = {e["id"] for e in entries("professionals.json")}
        core_only = next(e["id"] for e in entries("cores.json") if e["id"] not in role_ids)
        R = RS()
        return (raises(R.WrongKind, R.R, "role", core_only) and raises(R.WrongKind, R.R, "core", "arbitro")
                and raises(R.UnknownToken, R.R, "role", "no-such-role-xyz")
                and raises(R.ResolveError, R.R, "agent", "arbitro")
                and issubclass(R.WrongKind, R.ResolveError) and issubclass(R.UnknownToken, R.ResolveError)
                and issubclass(R.ResolveError, C.Error) and issubclass(R.MarkerError, C.Error), core_only)
    check("R-1", "p05 kind guard: a core id in a role slot raises WrongKind; unknown -> UnknownToken", guard)
    check("R-1", "exact match: no case folding, no strip", lambda: (
        raises(RS().UnknownToken, RS().R, "role", "Arbitro") and raises(RS().UnknownToken, RS().R, "role", " arbitro")
        and raises(RS().UnknownToken, RS().R, "role", "swarmer-arbitro"), ""))
    check("R-1", "R_or_none / canon: unknown -> None / identity; wrong kind still raises", lambda: (
        RS().R_or_none("role", "coordinator") is None and RS().canon("role", "coordinator") == "coordinator"
        and RS().canon("role", "user") == "user" and RS().canon("role", "arbiter") == "arbitro"
        and raises(RS().WrongKind, RS().R_or_none, "core", "arbitro"), ""))
    check("R-1", "ids_marker: absent 1, 1, 2; 3 and '2' -> MarkerError", lambda: (
        RS().ids_marker({}, "x") == 1 and RS().ids_marker({"ids": 1}, "x") == 1
        and RS().ids_marker({"ids": 2}, "x") == 2 and raises(RS().MarkerError, RS().ids_marker, {"ids": 3}, "x")
        and raises(RS().MarkerError, RS().ids_marker, {"ids": "2"}, "x"), ""))

    with tempfile.TemporaryDirectory() as b:
        base = Path(b)

        def fmt1():
            # V2-3 inverted: a format-1 db read through professionals.load (C.db_to_v1 if the engine has it)
            if not hasattr(C, "db_to_v1"):
                return False, "compat has no db_to_v1: format-1 fixture not buildable (declared gap)"
            s = tmp_swarm(base, lambda p, c: None)
            v1 = C.db_to_v1(json.loads((s / "db/professionals.json").read_text("utf-8")))
            (s / "db/professionals.json").write_text(json.dumps(v1, ensure_ascii=False, indent=1) + "\n", "utf-8")
            return RS().R("role", "arbitro", swarm=s) == "arbitro", ""
        check("R-1", "V2-3 inverted: a format-1 db resolves through professionals.load", fmt1)

        def dup_former(p, c):
            a, z = p["entries"][0], p["entries"][1]
            z.setdefault("former", []).append(a["id"])
            z["former"] = sorted(set(z["former"]))
        s = tmp_swarm(base, dup_former)
        check("R-1", "fail closed: a former equal to another entry's id -> ResolveError at the table build", lambda: (
            raises(RS().ResolveError, RS().R, "role", "arbitro", swarm=s), ""))
        check("R-8", "check_names() == [] on the shipped db (M11)", lambda: (RS().check_names() == [], RS().check_names()))
        for label, tok in (("a strategy", "classic"), ("a command word", "install"), ("a non-ASCII id", "arbìtro")):
            def ed(p, c, tok=tok):
                e = next(x for x in p["entries"] if x["id"] == "logico")
                e["former"] = sorted(set(e.get("former", []) + [tok]))
            s2 = tmp_swarm(base, ed)
            check("R-8", f"check_names bites on a former equal to {label} ({tok})", lambda s2=s2: (
                len(RS().check_names(s2)) >= 1, ""))

    P = importlib.import_module("professionals")
    check("C-1", "the generalist entry: GENERALIST_ID, in the db, former [], resolves", lambda: (
        P.GENERALIST_ID == "generalist"
        and any(e["id"] == "generalist" and e.get("former") == [] for e in entries("professionals.json"))
        and RS().R("role", "generalist") == "generalist", ""))

    failed = [r for r in results if not r[2]]
    print(f"\nfailing rows: {', '.join(sorted({r[0] for r in failed})) or 'none'}")
    sys.exit(declared_end(len(results) - len(failed), len(failed)))


if __name__ == "__main__":
    main()
