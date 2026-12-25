#!/usr/bin/env python3
"""5.4 suite (PLAN_54 R-1, R-8, C-1 db part), 6.0 (PLAN_60 S6, N-2, R-2, M10): the resolver R(kind, token) of
engine/resolver.py on the db with English ids, `former` in the db, the names check, a new id that is a former.
python3 -I -B tests/test_resolver.py. Imports only INTERFACES §8 names. Exit 1 if a check fails."""
import contextlib
import importlib
import io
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


DECLARED_M = 26   # S5.4: the M this suite declares before it runs; a different count is a FAIL on the last line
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
        and RS().IDS_WRITTEN == 2 and RS().GENERALIST == "generalist", ""))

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

    def flipped():
        got = {f: [e for e in entries(f) if e.get("former")] for f in ("professionals.json", "cores.json")}
        ids = {e["id"] for f in got for e in entries(f)}
        return ([len(v) for v in got.values()] == [99, 7] and all(len(e["former"]) == 1 for v in got.values() for e in v)
                and {"arbiter", "logician", "data-engineer", "theory", "critical"} <= ids
                and not ids & {"arbitro", "logico", "dati", "teorico", "critico"}), {k: len(v) for k, v in got.items()}
    check("S6", "the ids are English: 99 roles and 7 cores have `former` = the one 5.x id", flipped)

    def refs():
        cores = {e["id"] for e in entries("cores.json")}
        roles = {e["id"] for e in entries("professionals.json")}
        bad = [e["id"] for e in entries("professionals.json") if e["core"] not in cores or (e["parent"] or e["id"]) not in roles]
        return not bad, bad[:10]
    check("S6", "every core and parent of the db file is an id, not a former", refs)
    check("R-1", "R(role, arbiter) == R(role, arbitro) == arbiter", lambda: (
        RS().R("role", "arbiter") == "arbiter" and RS().R("role", "arbitro") == "arbiter", ""))

    def five():
        bad = []
        for kind, f in (("role", "professionals.json"), ("core", "cores.json")):
            for e in entries(f):
                old = (e["former"] or [e["id"]])[0]
                bad += [(kind, t) for t in {e["id"], old} if RS().id5(kind, t) != old]
        return (not bad and RS().id5("role", "arbiter") == "arbitro" and RS().id5("role", "generalist") == "generalist"
                and raises(RS().UnknownToken, RS().id5, "role", "coordinator")), bad[:10]
    check("S6", "id5: the 5.x id from either spelling, the id where there is no former; unknown raises", five)
    check("S6", "compat.ROLES holds the ids of the db; both countersign lines name the arbiter", lambda: (
        len(C.ROLES) == 9 and all(k == v == RS().R("role", v) for k, v in C.ROLES.items())
        and C.CONVENE_LINES["countersign"] == {"en": "Countersign: arbiter", "it": "Controfirma: arbiter"}, C.ROLES))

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
        and RS().canon("role", "user") == "user" and RS().canon("role", "arbitro") == "arbiter"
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
            return RS().R("role", "arbitro", swarm=s) == "arbiter", ""
        check("R-1", "V2-3 inverted: a format-1 db resolves through professionals.load", fmt1)

        def dup_former(p, c):
            a, z = p["entries"][0], p["entries"][1]
            z.setdefault("former", []).append(a["id"])
            z["former"] = sorted(set(z["former"]))
        s = tmp_swarm(base, dup_former)
        check("R-1", "fail closed: a former equal to another entry's id -> ResolveError at the table build", lambda: (
            raises(RS().ResolveError, RS().R, "role", "arbitro", swarm=s), ""))
        check("R-8", "check_names() == [] on the shipped db (M11)", lambda: (RS().check_names() == [], RS().check_names()))
        def named(kind, field, tok):
            """check_names of the shipped db whose logician, or core critical, has the id or the former `tok`."""
            def ed(p, c):
                e = next(x for x in (p["entries"] if kind == "role" else c["cores"]) if x["id"] in ("logician", "critical"))
                e[field] = tok if field == "id" else [tok]
            return RS().check_names(tmp_swarm(base, ed))
        for kind, label, tok in (("role", "a strategy", "jury"), ("role", "a command word", "install"),
                                 ("role", "a non-ASCII id", "arbìter"), ("role", "a core", "theory"),
                                 ("core", "a command word", "verify")):
            def caught(kind=kind, tok=tok):
                got = named(kind, "id", tok)
                return any(x.startswith(f"{kind} {tok}: «{tok}» is ") for x in got), got
            check("N-2", f"check_names bites on the id of a {kind} of 3.0 equal to {label} ({tok})", caught)

        def formers():
            ok, wide, twice = (named("role", "former", x) for x in ("install", "arbìtro", "arbitro"))
            return ok == [] and len(wide) >= 1 and len(twice) >= 1, (ok, wide, twice)
        check("N-2", "a former may be a command word; a non-ASCII one, or one claimed twice, is a problem", formers)

        def new_id():
            P = importlib.import_module("professionals")
            s = tmp_swarm(base, lambda p, c: None)
            (s / "i18n").mkdir()
            (s / "i18n" / "it.json").write_text('{"ids_former_new": "{id} era {new}"}', encoding="utf-8")
            (s / "LANGUAGE").write_text("it\n", encoding="utf-8")
            d = P.load(s / "db")
            old = [e["id"] for e in d["entries"]]
            d["entries"].append(dict(d["entries"][0], id="arbitro", former=[]))
            errors = P.validate(d, existing=old, required=())
            said = []
            for swarm in (None, s):
                try:
                    RS().refuse_former(["my-card", "arbitro"], swarm=swarm)
                except RS().ResolveError as e:
                    said.append(str(e))
            RS().refuse_former(["my-card", "arbiter"])
            return (errors == [P.FORMER_NEW.format(id="arbitro", new="arbiter")] and len(said) == 2
                    and "arbitro" in said[0] and "«arbiter»" in said[0] and said[1] == "arbitro era arbiter"), (errors, said)
        check("R-2", "a new id that is a former: an error of validate, refused by refuse_former in the language", new_id)

        def imported():
            P = importlib.import_module("professionals")
            card = "### 1. {n} — `swarmer-{i}`\n\n- **In short:** x.\n- **Core:** Software and systems.\n- **Keywords:** a.\n\nBody.\n\n"
            f = base / "cards.md"
            f.write_text(card.format(n="Mine", i="my-card") + card.format(n="Old", i="arbitro"), encoding="utf-8")
            d = P.load(SOURCE / "db")
            n = len(d["entries"])
            refused = raises(P.Error, P.import_cards, f, "en", d)
            return refused and len(d["entries"]) == n, len(d["entries"]) - n
        check("R-2", "import_cards refuses a card named by a former, before it adds any", imported)

        def refs_read():
            P = importlib.import_module("professionals")

            def ed(p, c):
                e = p["entries"][0]
                p["entries"] += [dict(e, id="mine-1", former=[], type="subprofessional", parent="architetto", core="software"),
                                 dict(e, id="mine-2", former=[], core="critico")]
            d = P.load(tmp_swarm(base, ed) / "db")
            got = [(e["parent"], e["core"]) for e in d["entries"][-2:]]
            errors = P.validate(d, existing=[e["id"] for e in d["entries"]], required=())
            return got == [("architect", "software"), (None, "critical")] and errors == [], (got, errors)
        check("M10", "a project entry with parent architetto, or core critico, is read with the English ones", refs_read)

        def said_once():
            RS()._NOTED.clear()
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                got = [RS().typed("role", x) for x in ("arbitro", "arbitro", "arbiter", "coordinator")]
            lines = err.getvalue().splitlines()
            return (got == ["arbiter", "arbiter", "arbiter", "coordinator"] and len(lines) == 1
                    and "arbitro" in lines[0] and "arbiter" in lines[0]), (got, lines)
        check("N-4", "typed: canon, and one note on stderr per former id typed", said_once)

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
