#!/usr/bin/env python3
"""propolis 1.0: pull-side context tools as a pure swarmer 5.3 extension (standard library only, no network).

Navigation (the one engine, engine/nav.py; this file never ranks, reads or serves corpus bytes itself):
  propolis find "<question>" [-k N]   L0 rows `addr TAB kind TAB bytes TAB state TAB title` (L-id by reference), k <= 10
  propolis show <addr>                the exact bytes after a serve-time sha256 (5 STALE: run find again)
  propolis map <path>                 the L0 map of one file
  propolis check | audit | refresh | index [--cold] | why [<addr>] --realized <tsv> [--check]
Chooser: choose <items.json> <reader> <target> <budget> [--model ID] [--lang L] [--index F]  (engine/certchoose.py)
Maintenance: trace --gap3 F --gap1 F --slice14 F --plan F --closure F --acceptance F --contract F [--out D],
codec check|encode FILE TYPE|expand FILE, measure, block [--lang L] [--navigation], purge.
Standalone: python3 -I propolis.py --root R --state S <cmd> ...  (S = the swarmer state folder, paths.state_dir);
as an extension: main(argv, ctx) with ctx = {swarm, root, lang, state, i18n}.
Exit codes (SHARED_FORMATS §5): 0 ok, 1 negative or lint, 2 usage or out of bounds, 3 denied, 4 integrity, 5 stale,
6 tool missing (python below 3.10 too), 7 internal.
This file stays parsable by python 3.8: the engine is imported only after the version check."""
import argparse
import json
import os
import shutil
import stat
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True

VERSION = "1.0"
FLOOR = (3, 10)          # one floor (PLAN_R4 E3 2-10, D3 (a)); below it: exit 6 with one line
K_DEFAULT = 10           # nav.NAV["k"]; kept here so that build_parser works without the engine
NAV_CMDS = {"find", "show", "map", "check", "audit", "why", "index", "refresh"}
COMMANDS = ("find", "show", "map", "check", "audit", "refresh", "why", "index", "trace", "codec", "measure", "purge",
            "block", "choose")
STORE_KIDS = {".gitignore", "index", "log", "trace"}
INDEX_KIDS = {"x", ".lock", "files.tsv", "JOIN_STAMP", "postings.tsv", "postings.delta"}


def _nav():
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import nav  # noqa: E402  (engine/nav.py, the L-engine slice)
    return nav


def _aliases(al, section, canon):
    """the aliases of one canonical name in an alias table {commands, options, values} (swarmer aliases.py's shape);
    al None or {} gives none. Command aliases never start with '-' (aliases.command_aliases)."""
    names = ((al or {}).get(section) or {}).get(canon) or []
    names = [names] if isinstance(names, str) else list(names)
    return [a for a in names if a != canon and (section != "commands" or not a.startswith("-"))]


def build_parser(al=None):
    """the namespaces swarmer reads (cli_namespaces with an empty table, alias collisions); with an alias table `al`
    (swarmer's {commands, options, values}, e.g. the i18n sections of it.json) every command and option alias parses to
    its canonical name: ns.cmd is canonical, an option's dest is the canonical's. main() hands the navigation commands
    to nav.main, which parses them again (E3 2-9)."""
    ap = argparse.ArgumentParser(prog="propolis", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                 allow_abbrev=False)
    ap.add_argument("--root")
    ap.add_argument("--state")
    sp = ap.add_subparsers(dest="_cmd")
    sp.required = True

    def add(name):
        q = sp.add_parser(name, aliases=_aliases(al, "commands", name), allow_abbrev=False)
        q.set_defaults(cmd=name)
        return q

    def opt(q, name, **kw):
        kw.setdefault("dest", name.lstrip("-").replace("-", "_"))
        return q.add_argument(name, *_aliases(al, "options", name), **kw)

    x = add("find"); x.add_argument("Q"); x.add_argument("-k", type=int, default=K_DEFAULT)
    x = add("show"); x.add_argument("ADDR")
    x = add("map"); x.add_argument("PATH")
    add("check"); add("audit"); add("refresh")
    x = add("why"); x.add_argument("ADDR", nargs="?"); opt(x, "--realized"); opt(x, "--check", action="store_true")
    x = add("index"); opt(x, "--cold", action="store_true")
    x = add("trace"); opt(x, "--lint", action="store_true"); opt(x, "--out")
    for o in ("--gap3", "--gap1", "--slice14", "--plan", "--closure", "--acceptance", "--contract"):
        opt(x, o)
    x = add("codec"); x.add_argument("op", choices=["check", "encode", "expand"]); x.add_argument("FILE", nargs="?")
    x.add_argument("TYPE", nargs="?")
    add("measure"); add("purge")
    x = add("block"); opt(x, "--lang", default="en"); opt(x, "--navigation", action="store_true")
    x = add("choose"); x.add_argument("ARGS", nargs=argparse.REMAINDER)   # certchoose.py choose ITEMS READER TARGET BUDGET ...
    return ap


def split(argv):
    """-> (root, state, cmd, rest): the global options, then the command word, then its own arguments"""
    root = state = None
    i = 0
    while i < len(argv) and argv[i] in ("--root", "--state"):
        if i + 1 >= len(argv):
            raise ValueError("%s needs a value" % argv[i])
        if argv[i] == "--root":
            root = argv[i + 1]
        else:
            state = argv[i + 1]
        i += 2
    if i >= len(argv):
        raise ValueError("a command is needed")
    return root, state, argv[i], argv[i + 1:]


def _own_store(d, files_head):
    """a propolis store = SF §1 AND D-10 (N23): <d>/.gitignore a regular file of exactly `*\\n`, and index/files.tsv a
    regular file starting with the engine's FILES_HEAD. Neither alone (a vendor `*` .gitignore, a copied files.tsv)"""
    f = d / "index" / "files.tsv"
    gi = d / ".gitignore"
    try:
        if os.path.islink(d / "index") or not stat.S_ISREG(os.lstat(f).st_mode):
            return False
        if not stat.S_ISREG(os.lstat(gi).st_mode) or os.path.getsize(gi) != 2:
            return False
        with open(gi, "rb") as h:
            if h.read() != b"*\n":
                return False
        with open(f, "rb") as h:
            return h.read(len(files_head)) == files_head
    except OSError:
        return False


def purge(nav, state, swarm=None, lang="en"):
    """D7: `extensions --remove propolis` keeps <state>/propolis/ (records are never deleted silently); purge removes it,
    and refuses (1) anything that is not exactly a propolis store (D-4): refuse beats delete"""
    d = nav.find_store(state, swarm, lang)
    if d.is_symlink():
        print("REFUSED purge: the store is a symlink", file=sys.stderr); return 1
    if d.is_dir():
        kids = {c.name for c in d.iterdir()}
        idx = d / "index"
        bare = (d / ".gitignore").is_file() and not (d / ".gitignore").is_symlink() \
            and (d / ".gitignore").read_bytes() == b"*\n" and (
                not idx.exists() or (idx.is_dir() and not idx.is_symlink() and {c.name for c in idx.iterdir()} <= INDEX_KIDS))
        head = getattr(nav, "FILES_HEAD", "")
        head = head.encode() if isinstance(head, str) else head
        if (d / "extension.json").exists() or not (_own_store(d, head) or bare) or not kids <= STORE_KIDS:
            print("REFUSED purge: not a propolis store", file=sys.stderr); return 1
        shutil.rmtree(d)
    print("purged %s/" % d.name); return 0


def measure(nav, state, swarm=None, lang="en"):
    p = nav.find_store(state, swarm, lang) / "log" / "reads.jsonl"
    recs = []
    if p.is_file() and not p.is_symlink():
        for l in p.read_bytes().split(b"\n"):
            if l:
                try:
                    r = json.loads(l)
                except ValueError:
                    continue
                if isinstance(r, dict):
                    recs.append(r)
    b = sum(r.get("served_bytes", 0) for r in recs if isinstance(r.get("served_bytes", 0), int))
    by = {}
    for r in recs:
        by[str(r.get("cmd"))] = by.get(str(r.get("cmd")), 0) + 1
    print(json.dumps({"calls": len(recs), "by_cmd": by, "served_bytes": b, "tokens_at_2.38": round(b * 100 / 238),
                      "note": "bill-eq needs the calls of both arms and the model row of PRICES.json (SHARED §8)"},
                     sort_keys=True))
    return 0


def main(argv=None, ctx=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    ctx = dict(ctx or {})
    if sys.version_info < FLOOR:
        print("TOOL-MISSING python %d.%d or newer is needed" % FLOOR, file=sys.stderr); return 6
    try:
        root, state, cmd, rest = split(argv)
    except ValueError as e:
        print("USAGE %s" % e, file=sys.stderr); return 2
    if cmd in ("-h", "--help"):
        build_parser().print_help(); return 0
    if ctx and (root or state):
        print("USAGE --root/--state are not accepted inside swarmer: the corpus is the project's", file=sys.stderr); return 2
    tr = ctx.get("i18n") or {}
    rev = {a: c for c, al in tr.get("commands", {}).items() for a in al}
    cmd = rev.get(cmd, cmd)
    orev = {a: o for o, al in tr.get("options", {}).items() for a in al}
    rest = [orev.get(x, x) for x in rest]                  # D-6: option aliases too (--da-zero = --cold)
    root = root or ctx.get("root")
    state = state or ctx.get("state")
    lang = "it" if ctx.get("lang") == "it" else "en"       # the store's name when none exists (it: propoli)
    swarm = ctx.get("swarm")
    try:
        if cmd == "choose":                                 # the L-id chooser (engine/certchoose.py, L-chooser)
            sys.path.insert(0, str(HERE)) if str(HERE) not in sys.path else None
            import certchoose
            return certchoose.main(["choose", *rest])
        if cmd in ("trace", "codec", "block"):
            sys.path.insert(0, str(HERE)) if str(HERE) not in sys.path else None
            import importlib
            mod = importlib.import_module({"trace": "trace_ledger", "codec": "pcodec", "block": "pblock"}[cmd])
            return mod.cli(rest, state)
        if not root or not state:
            print("USAGE --root and --state are needed outside swarmer (state = paths.state_dir)", file=sys.stderr)
            return 2
        nav = _nav()
        if cmd in ("purge", "measure"):
            try:
                return (purge if cmd == "purge" else measure)(nav, state, swarm, lang)
            except nav.NavError as e:
                print(str(e), file=sys.stderr); return e.code
        if cmd in NAV_CMDS:
            return nav.main(["--root", str(root), "--state", str(state), "--lang", lang,
                             "build" if cmd == "index" else cmd, *rest])
        print("USAGE unknown command %s" % cmd, file=sys.stderr); return 2
    except SystemExit as e:                                 # an argparse error inside a helper: its code, one line
        return e.code if isinstance(e.code, int) else 2
    except Exception as e:  # §5: never a traceback, never exit 1
        print("INTERNAL %s: %s" % (type(e).__name__, str(e)[:200]), file=sys.stderr); return 7


if __name__ == "__main__":
    sys.exit(main())
