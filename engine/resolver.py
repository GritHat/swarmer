#!/usr/bin/env python3
"""R(kind, token): the one home of the canonical id of a role or a core (5.4, R-1).

Every reader that compares a role or a core id calls this module. An entry of db/professionals.json or db/cores.json is
reached by its `id` (6.0: English) and by its `former` id (the one of 5.x, which containers born before 6.0 keep). The
match is exact: no case folding, no strip; the prefixes (`swarmer-`, `sciame-`, `NN-`) are stripped by the caller.

R returns the db `id`, id5 the 5.x spelling, typed R with a note for an id a person typed. No other module reads
`former` to translate an id. The table refuses, fail closed, a token claimed by two entries of one kind.

Importing this module imports only compat, json and pathlib: professionals is imported at the first call.
Standard library only; Python 3.8.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if not hasattr(sys.modules.get("compat"), "engine_path"):   # K-100: compat from its source, as professionals does
    _c = type(sys)("compat")
    _c.__file__ = str(HERE / "compat.py")
    exec(compile((HERE / "compat.py").read_bytes(), _c.__file__, "exec", dont_inherit=True), _c.__dict__)
    sys.modules["compat"] = _c
sys.modules["compat"].engine_path(HERE)
import compat as C  # noqa: E402

KINDS = ("role", "core")
MARKER_KEY = "ids"          # the marker key of a container (D4)
IDS_READ = (1, 2)           # absent key == 1: a container born before 6.0, with 5.x ids; 2: English ids
IDS_WRITTEN = 2             # what a new container carries
GENERALIST = "generalist"   # C-1's card id (also professionals.GENERALIST_ID)
SWARM = HERE.parent         # the engine's own swarm folder (the repository, or <root>/<folder>)
# 5.4 command words that other lanes add (C-1 `lane`, C-2 `criteria`): checked before they reach extensions.RESERVED
NEW_COMMANDS = ("lane", "corsia", "criteria", "criteri")
_ID_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")


class ResolveError(C.Error):
    pass


class UnknownToken(ResolveError):
    pass


class WrongKind(ResolveError):
    pass


class MarkerError(C.Error):
    pass


_CACHE = {}


def _stamp(p: Path):
    try:
        s = p.stat()
        return (str(p), s.st_mtime_ns, s.st_size)
    except OSError:
        return (str(p), None, None)


def _db(swarm) -> Path:
    return Path(SWARM if swarm is None else swarm) / "db"


def _stamps(db: Path) -> tuple:
    return tuple(_stamp(db / n) for n in ("professionals.json", "cores.json", C.OLD_DB["professionals.json"],
                                         C.OLD_DB["cores.json"]))


def _build(db: Path) -> dict:
    """{kind: {token: id}} for the db folder `db`; ResolveError when a token is claimed by two entries of one kind."""
    import professionals as P   # lazy: the dispatch never pays it (P-1)
    try:
        d = P.load(db)
    except P.Error as x:
        raise ResolveError(str(x))
    tables = {}
    for kind, items in (("role", d["entries"]), ("core", d["cores"])):
        t = {}
        ids = [v.get("id") for v in items if isinstance(v, dict)]
        for v in items:
            if not isinstance(v, dict) or not isinstance(v.get("id"), str):
                raise ResolveError(f"{kind}: an entry without an id in {db}")
            former = v.get("former", [])
            if not isinstance(former, list) or not all(isinstance(x, str) for x in former):
                raise ResolveError(f"{kind} {v['id']}: «former» is not a list of ids")
            for tok in [v["id"]] + former:
                if tok in t and t[tok] != v["id"]:
                    raise ResolveError(f"{kind}: «{tok}» is claimed by «{t[tok]}» and «{v['id']}»")
                if tok != v["id"] and tok in ids:
                    raise ResolveError(f"{kind}: the former id «{tok}» of «{v['id']}» is the id of another entry")
                t[tok] = v["id"]
        tables[kind] = t
        tables[kind, "id5"] = {v["id"]: v["former"][0] for v in items if v.get("former")}
    return tables


def _tables(swarm=None) -> dict:
    db = _db(swarm).resolve()
    key = _stamps(db)
    hit = _CACHE.get(str(db))
    if hit is None or hit[0] != key:
        hit = (key, _build(db))
        _CACHE[str(db)] = hit
    return hit[1]


def R(kind: str, token: str, *, swarm=None) -> str:
    """The canonical id of `token` in `kind`. WrongKind when the token belongs only
    to another kind, UnknownToken when it belongs to none, ResolveError for an unknown kind."""
    if kind not in KINDS:
        raise ResolveError(f"unknown kind «{kind}»: the kinds are {', '.join(KINDS)}")
    t = _tables(swarm)
    if isinstance(token, str) and token in t[kind]:
        return t[kind][token]
    for other in KINDS:
        if other != kind and isinstance(token, str) and token in t[other]:
            raise WrongKind(f"«{token}» is a {other}, not a {kind}")
    raise UnknownToken(f"unknown {kind} «{token}»")


def R_or_none(kind: str, token: str, *, swarm=None) -> "str | None":
    """R, with None for an unknown token; WrongKind still raises."""
    try:
        return R(kind, token, swarm=swarm)
    except WrongKind:
        raise
    except UnknownToken:
        return None


def canon(kind: str, token: str, *, swarm=None) -> str:
    """What readers call: R, or the token itself when it is unknown (a local role, `coordinator`, `user`), so an
    unknown token compares exactly as in 5.3.6. WrongKind still raises (the kind guard, INTERFACES §1)."""
    got = R_or_none(kind, token, swarm=swarm)
    return token if got is None else got


def id5(kind: str, token: str, *, swarm=None) -> str:
    """The 5.x id of what `token` names in any spelling: the entry's `former`, or its id when it has none (an id that
    never changed, a role born later). It raises as R does: an unknown token has no 5.x id."""
    i = R(kind, token, swarm=swarm)
    return _tables(swarm)[kind, "id5"].get(i, i)


def text(key: str, default: str, *, lang=None, swarm=None, **kw) -> str:
    """A message of i18n/<lang>.json (`lang` None: the language of `swarm`), else of en.json, else `default`."""
    swarm = Path(SWARM if swarm is None else swarm)
    for l in dict.fromkeys((lang or C.language(swarm), "en")):
        try:
            t = json.loads((swarm / "i18n" / f"{l}.json").read_text(encoding="utf-8")).get(key)
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(t, str):
            return t.format(**kw)
    return default.format(**kw)


_NOTED = set()


def typed(kind: str, token: str, *, swarm=None) -> str:
    """canon, for an id a person typed on the command line: a former id is taken, and said once per token on stderr."""
    got = canon(kind, token, swarm=swarm)
    if got != token and (kind, token) not in _NOTED:
        _NOTED.add((kind, token))
        print(text("ids_typed", "note: «{old}» is the former id of «{new}»: using «{new}»", swarm=swarm, old=token,
                   new=got), file=sys.stderr)
    return got


def refuse_former(ids, *, swarm=None) -> None:
    """R-2: ResolveError, one line per id, when a new id (a card, an entry) is the former id of a role: called before
    the first write."""
    import professionals as P
    try:
        later = P.former_ids(P.load(_db(swarm)))
    except P.Error as x:
        raise ResolveError(str(x))
    bad = [text("ids_former_new", P.FORMER_NEW, swarm=swarm, id=i, new=later[i]) for i in ids if i in later]
    if bad:
        raise ResolveError("\n".join(bad))


def ids_marker(obj: dict, where: str) -> int:
    """The ids generation of a container object with canonical keys (after to_canonical): 1 when the marker key is
    absent, else its value if this version reads it; anything else is a MarkerError."""
    if not isinstance(obj, dict) or MARKER_KEY not in obj:
        return 1
    v = obj[MARKER_KEY]
    if isinstance(v, bool) or not isinstance(v, int) or v not in IDS_READ:
        key = "sigle" if Path(where).name in ("MANIFESTO.json", "giuria.json") else MARKER_KEY   # as the file spells it
        raise MarkerError(f"{where}: «{key}»: {v!r} is not an ids generation this version reads "
                          f"({', '.join(map(str, IDS_READ))})")
    return v


# --- M11 / R-8: the names check ---

def _words(swarm: Path) -> dict:
    """Spelling -> what it is, for every input word a role or core id must not take: strategies and reserved ids,
    command words (engine, i18n aliases, extensions, the 5.4 additions), profile ids."""
    import professionals as P
    words = {}

    def put(w, what):
        if isinstance(w, str) and w:
            words.setdefault(w, what)
    for w in P.RESERVED:
        put(w, "a strategy or reserved id")
    try:
        import extensions as X
        for w in X.RESERVED:
            put(w, "a command word")
    except (ImportError, C.Error, SyntaxError):
        pass
    for w in NEW_COMMANDS:
        put(w, "a command word")
    for lang in C.LANGUAGES:
        p = swarm / "i18n" / f"{lang}.json"
        if p.is_file():
            cmds = json.loads(p.read_text(encoding="utf-8")).get("commands", {})
            for k, v in cmds.items():
                put(k, "a command word")
                for a in v if isinstance(v, list) else []:
                    put(a, "a command word")
    for p in sorted((swarm / "extensions").glob("*/extension.json")):
        try:
            put(p.parent.name, "an extension name")
            for k in json.loads(p.read_text(encoding="utf-8")).get("commands", {}):
                put(k, "a command word")
        except (OSError, ValueError, AttributeError):
            pass
    for lang in C.LANGUAGES:
        p = swarm / "docs" / lang / "PIPELINE.md"
        if p.is_file():
            for line in p.read_text(encoding="utf-8").splitlines():
                m = re.match(r"^\| `([a-z-]+)` \|.*\|\s*$", line)
                if m:
                    put(m.group(1), "a profile id")
    return words


def check_names(swarm=None) -> list:
    """The problems of the ids of the db of `swarm` (M11, R-8, N-2), [] when clean: the table builds (injective per
    kind); every id and every `former` is an ASCII id, and not an id or former of the other kind; no id, whatever the
    version of its entry, is a strategy, a reserved id, a command word, an extension name or a profile id. A `former`
    may be one: it is only read where a role or a core is expected."""
    import professionals as P
    swarm = Path(SWARM if swarm is None else swarm)
    problems = []
    try:
        d = P.load(swarm / "db")
    except P.Error as x:
        return [str(x)]
    try:
        t = _build((swarm / "db").resolve())
    except ResolveError as x:
        problems.append(str(x))
        t = None
    words = _words(swarm)
    for kind, items in (("role", d["entries"]), ("core", d["cores"])):
        other = "core" if kind == "role" else "role"
        for v in items:
            vid = v.get("id")
            problems += P.former_problems(v, f"{kind} {vid}")
            for tok in [vid] + (v["former"] if isinstance(v.get("former"), list) else []):
                if not isinstance(tok, str):
                    continue
                if not (tok.isascii() and _ID_RE.match(tok)):
                    problems.append(f"{kind} {vid}: «{tok}» is not an ASCII id")
                if tok == vid and tok in words:
                    problems.append(f"{kind} {vid}: «{tok}» is {words[tok]}")
                if t is not None and tok in t[other]:
                    problems.append(f"{kind} {vid}: «{tok}» is also a {other} («{t[other][tok]}»)")
    return problems


def main(argv=None) -> None:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["check"]:
        p = check_names(Path(a[1]) if len(a) > 1 else None)
        print("\n".join(p) if p else "names: no problems")
        sys.exit(1 if p else 0)
    if len(a) == 2 and a[0] in KINDS:
        try:
            print(R(a[0], a[1]))
        except ResolveError as x:
            print(f"resolver: {x}", file=sys.stderr)
            sys.exit(1)
        return
    print("usage: resolver.py check [SWARM] | resolver.py role|core TOKEN", file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
