#!/usr/bin/env python3
"""swarmer-ecc 1.0: ECC (affaan-m/ECC, MIT) for swarmer, pinned, verified and bridged. Nothing of ECC is run here.

ecc status | sync --from DIR --commit C | ledger --from DIR [--research DIR] [--merge TSV] | check [--research DIR] |
install --plan --from DIR [--profile P --target T] | snapshot | record-install | uninstall --plan | restore [--yes] |
update --check --from DIR [--research DIR] | pin --move C [--yes] | pin --rollback [--yes] | audit | names | route ITEM |
pack ITEM --from DIR

Exit codes: 0 done (a plan printed counts); 1 cannot run (usage, or a missing prerequisite: no pin, no ledger, no
disclosure, no snapshot); 2 refused or found (a refused clone or update, a pin that does not verify, conflicts,
check or audit findings, DRIFTED or refused paths in a restore, a snapshot refused before any write).
f4_18 (AMENDMENT_26, AMENDMENT_27): without --research the ledger reads the research tables shipped in data/research/
(data/RESEARCH_PROVENANCE.tsv names each source file, its sha256 and its convening); a command that stops because an
earlier step is missing names that step and the command that provides it (no clone: without --from exit 1, with a --from
folder that is no git clone exit 2 as a refused clone; no active pin, no ledger, no disclosure, no snapshot: exit 1);
`route` without a ledger says the bridge is unavailable and gives no advice (no `use` key).
"""
# AMENDMENT_13 (K-075, sentinel11-1): no `from __future__` import (it imports the module __future__ at run time, before
# any check), and only os and sys, which the interpreter has loaded before any script runs (os: unless -S, f4_14 K-080
# below), until the engine folder is placed after the standard library on sys.path: a sibling with a stdlib name can
# then never shadow the stdlib
# >>> pathguard 1 (AMENDMENT_17, K-086): one text, byte-equal in H-035, H-049 and H-042; the sha256 of the lines from
# this one to the closing marker line, both included, is checked by each branch's test. Only sys is used until os is
# imported. Base: H-035's round-14 helper (f4_14 d4d0018f), plus vm-14-1 and K-087 (legacy finders), K-084 (the real
# file of a launcher link) and vm-14-3 (Windows separators); round 15 R15: debugger15-1 (only the stdlib FileFinder is
# trusted by its .path) and debugger15-2 (a finder cached under a non-text key is judged).
import sys
if "os" not in sys.modules:
    # K-080: under -S (with or without -I) the interpreter has not loaded os, so `import os` would search sys.path,
    # whose first entry may be the engine folder (the script folder, or one a loader inserted): os is imported with
    # sys.path holding only the stdlib folder the interpreter itself names (sys._stdlib_dir, 3.11+) or the folder it
    # loaded its codec package `encodings` from at start-up, before any script ran; with neither, sys.path is empty for
    # that import (fail closed: an ImportError, never a sibling os.py); sys.path is then restored. vm-14-3: on Windows
    # that file name is split on both separators (not verified on a Windows host).
    _p = list(sys.path)
    _e = getattr(sys.modules.get("encodings"), "__file__", None)
    if isinstance(_e, str) and sys.platform == "win32":
        _e = _e.replace("\\", "/")
    _s = getattr(sys, "_stdlib_dir", None) or (_e.rsplit("/", 2)[0] if isinstance(_e, str) and _e.count("/") >= 2 else None)
    sys.path[:] = [_s] if _s else []
    try:
        import os
    finally:
        sys.path[:] = _p
        del _p, _e, _s
import os

# K-084: the engine folder and the name the folder always holds come from the real file, a launcher link resolved (the
# interpreter puts the link target's folder at sys.path[0]), never from the text of __file__.
_ENG = os.path.dirname(os.path.realpath(__file__))
_PROBE = os.path.splitext(os.path.basename(os.path.realpath(__file__)))[0]
_NO = object()      # nothing cached for an entry
_BAD = object()     # K-087: a finder that cannot be judged; never trusted, so its entry is dropped
_FF = getattr(sys.modules.get("_frozen_importlib_external"), "FileFinder", None)   # the stdlib class


def _rp(p):
    """The real path of a sys.path entry, or None. A relative entry or '' resolves against the cwd; when the cwd has been
    removed, os.path.realpath raises FileNotFoundError and the entry resolves nowhere by its name, so the name cannot be
    the engine folder: None (K-077). A non-text entry, or one with a NUL, is None as well. Never an exception. A relative
    entry whose finder CPython cached earlier is judged by that finder's folder (_cached)."""
    if not isinstance(p, (str, bytes)):
        return None
    try:
        return os.path.realpath(os.fsdecode(p) or os.curdir)
    except (OSError, ValueError):
        return None


def _cached(p):
    """The real path of the folder that the finder for the sys.path entry p serves; None when it serves none that can be
    named (no finder, or nothing for _PROBE); _BAD when it cannot be judged. The finder is the one CPython cached for p
    in sys.path_importer_cache or, with nothing cached yet, the one sys.path_hooks gives now, as PathFinder would (not
    stored: the host's first import through p caches its own). A finder with a text .path serves that folder (a '.'
    cached while the cwd was the engine folder still serves it after a chdir); only the stdlib FileFinder class itself
    is trusted by its .path. Any other finder (DB14-1, a host hook) is judged by result, by the folder of the absolute
    file it serves for _PROBE, a name the engine folder always holds: through find_spec or, for a legacy finder
    (vm-14-1, K-087: CPython 3.8-3.11 still serve one), through find_loader or find_module and the loader's
    get_filename; a text .path it reports must name that folder, else _BAD (debugger15-1: a .path that misreports its
    folder), and with nothing served for _PROBE its .path is taken. A non-text entry is None (PathFinder skips it),
    unless a finder is cached under it, which is judged the same way (debugger15-2: _uncache pops it). A hook or finder
    that raises, an answer for _PROBE without an absolute file, and a finder with none of these methods are _BAD (K-087:
    never trusted). A host finder that answers per name is host code (K-078, K71-SELF (3))."""
    if not isinstance(p, (str, bytes)):     # PathFinder skips it; a finder cached under it is still judged (_uncache)
        try:
            if p not in sys.path_importer_cache:
                return None
        except Exception:                   # unhashable, or a host __hash__/__eq__ that raises: nothing can be cached
            return None
    try:
        f = sys.path_importer_cache.get(p, _NO)
        if f is _NO and isinstance(p, str) and p:
            for h in sys.path_hooks:
                try:
                    f = h(p)
                    break
                except ImportError:
                    continue
            else:
                f = None
        q = getattr(f, "path", None)
        if f is None or f is _NO or (isinstance(q, (str, bytes)) and type(f) is _FF):
            return _rp(q)
        q = _rp(q) if isinstance(q, (str, bytes)) else _NO     # another finder's .path is checked against its result
        fs = getattr(f, "find_spec", None)
        if fs is not None:
            s = fs(_PROBE)
            if s is None:
                return None if q is _NO else q
            o = s.origin
        else:
            fl = getattr(f, "find_loader", None)
            ld = fl(_PROBE)[0] if fl is not None else f.find_module(_PROBE)
            if ld is None:
                return None if q is _NO else q
            o = ld.get_filename(_PROBE)
        o = _rp(o) if isinstance(o, str) and os.path.isabs(o) else None
        o = os.path.dirname(o) if o else _BAD
        return o if q is _NO or o == q else _BAD
    except Exception:
        return _BAD


def _off(path, here):
    """sys.path without any entry that resolves to the folder here, by its name now (_rp, K-076) or by the folder its
    finder serves (_cached, AMENDMENT_16), and without any entry whose finder cannot be judged (_BAD, K-087)."""
    return [p for p in path if _rp(p) != here and _cached(p) not in (here, _BAD)]


def _uncache(here):
    """After the check: every sys.path_importer_cache key whose name or whose finder's folder resolves to the folder
    here, or whose finder cannot be judged (K-087), is popped, so no such finder stays cached for a later entry."""
    for k in list(sys.path_importer_cache):
        if _rp(k) == here or _cached(k) in (here, _BAD):
            sys.path_importer_cache.pop(k, None)
# <<< pathguard 1
sys.dont_write_bytecode = True     # debugger f4_11 D3: no sibling pyc is written by a launch without -B


def _place_here(path, here):
    """AMENDMENT_13: sys.path without any entry that resolves to the engine folder (the script folder python puts
    first, the folder a loader such as swarmer's extensions.entry or a test harness inserts at 0; AMENDMENT_16: or an
    entry whose cached finder serves it, as _off), and with the engine folder once, right after the last
    standard-library entry (the stdlib folder, its lib-dynload, the pythonXY.zip beside it), so before site-packages
    and dist-packages; at the end when no stdlib entry is found. Never before the stdlib."""
    std = os.path.realpath(getattr(sys, "_stdlib_dir", None) or os.path.dirname(os.__file__))
    rp = _rp
    keep = _off(path, here)
    last = -1
    for i, p in enumerate(keep):
        q = rp(p)
        if q is None:
            continue
        if q == std or (os.path.dirname(q) == std and os.path.basename(q).startswith("lib-dynload")) or \
                (q.endswith(".zip") and os.path.dirname(q) == os.path.dirname(std)):
            last = i
    keep.insert(last + 1 if last >= 0 else len(keep), here)
    return keep


# debugger f4_12 DB12-1: the engine folder is off sys.path while the standard library loads (pathlib and ntpath try
# `nt` and `_winapi` in try/except ImportError: with the folder on the path a sibling of that name runs before the allow-list)
sys.path[:] = _off(sys.path, _ENG)
import argparse, json, re, hashlib, stat, marshal, importlib.machinery, importlib.util
from pathlib import Path
sys.path[:] = _place_here(sys.path, _ENG)
HERE = Path(__file__).resolve().parent

COMMANDS = ("status", "sync", "ledger", "check", "install", "snapshot", "record-install", "uninstall", "restore",
            "update", "pin", "audit", "names", "route", "pack", "affected")


class Usage(Exception):
    pass


class Layout(Exception):
    pass


class StatePath(Exception):
    """f4_19 (AMENDMENT_29 item 7, vm-18-3): a state path that is not a plain folder (or a state file that is a link)."""


class _Parser(argparse.ArgumentParser):
    """f4_2 AT-035-3: a usage error is exit 1 (argparse's own 2 would read as «refused or found»)."""

    def error(self, message):
        raise Usage(message)


def build_parser(al=None):
    p = _Parser(prog="ecc", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd")
    # f4_19 revision RV2 (avversario R2, debugger D2): the localized names of i18n/<lang>.json `commands`, which swarmer
    # passes in ctx["i18n"], are aliases of each subcommand; p.canon maps every name typed back to its command
    al = al if isinstance(al, dict) else {}
    p.canon, used = {}, set(COMMANDS)
    for c in COMMANDS:
        names = al.get(c) or []
        names = [x for x in ([names] if isinstance(names, str) else names if isinstance(names, list) else [])
                 if isinstance(x, str) and x and not x.startswith("-") and x not in used]
        used.update(names); p.canon.update({x: c for x in names})
        q = sub.add_parser(c, aliases=names)
        q.add_argument("--from", dest="src"); q.add_argument("--commit"); q.add_argument("--profile", default="minimal")
        q.add_argument("--target", default="claude"); q.add_argument("--plan", action="store_true")
        q.add_argument("--yes", action="store_true"); q.add_argument("--check", action="store_true")
        q.add_argument("--move"); q.add_argument("--rollback", action="store_true")
        q.add_argument("--research"); q.add_argument("--merge"); q.add_argument("--force", action="append", default=[])
        q.add_argument("--since"); q.add_argument("--until")      # f4_19 (AMENDMENT_30 item 15): ecc affected
        q.add_argument("--seed", action="store_true")      # f4_20 (AMENDMENT_31 item 7): ecc affected --seed
        q.add_argument("--enable-hooks", dest="enable_hooks", action="store_true")    # RV7 (I3, D6): named, then refused
        q.add_argument("item", nargs="?")
    return p


def out(o) -> None:
    """f4_6 K-040 (VERDICT §6.2, V5-3b): ASCII JSON, so a name that is not UTF-8 (a surrogate escape) is printed as
    \\udcxx under any locale and the finding is delivered, never a UnicodeEncodeError with 0 bytes on stdout."""
    print(json.dumps(o, ensure_ascii=True, sort_keys=True))


def state_name() -> str:
    """The extension's state folder name, as extension.json declares it (`state: ["ecc"]`), never a literal."""
    return json.loads((HERE.parent / "extension.json").read_text(encoding="utf-8"))["state"][0]


def state_of(ctx: dict) -> Path:
    """f4_2 AT-035-1 (K-035-1, H-A): swarmer passes ctx["state"] = paths.state_dir(root, lang) (.swarmer, .sciame);
    the extension's own folder is <that>/<state name>. Without a ctx state there is no project: exit 1."""
    if not ctx.get("state"):
        raise Usage("no state folder: run it as `swarmer ecc …` in an installed project")
    base = Path(ctx["state"]); own = base / state_name()
    if not own.exists() and any((base / n).exists() for n in ("ACTIVE", "pins", "DISPOSITIONS.tsv")):
        # fail closed: a caller that passes the extension's own folder (the f3 layout) must not read «absent»
        raise Layout(f"{base} holds ecc's own files: ctx state must be swarmer's state folder, not {base.name}/")
    return own


def _plain_state(own: Path) -> None:
    """f4_19 (AMENDMENT_29 item 7, vm-18-3). Security: the adversary is the author of a repository the user clones, who
    commits .swarmer/ecc (or a folder or file below it) as a symlink; the boundary is the project folder → any folder the
    user can write (`sync` and `pin` wrote 4 files of swarmer's state there). Before any command reads or writes, swarmer's
    state folder, ecc's own folder and every entry ecc keeps in it, down to pins/<C>/ and state/<id>/, must be a plain
    folder, or a file that is no link; anything else is refused by name (exit 2). objects/ is checked as a folder; its
    entries are content addresses, each hashed before use. packs/ and references/, which only `ecc pack` touches, keep
    that command's own refusal by name (pack-layout, f4_9 K-068: a folder that is a link or a file, a pack name that is
    not a regular file), applied before any write."""
    def bad(p, what):
        raise StatePath(f"{p} is {what}, not a plain folder or file: ecc keeps its state only in plain folders (a cloned "
                        "repository may carry such a link); remove it, then run the command again")

    def kind(p):
        try:
            st = os.lstat(p)
        except FileNotFoundError:
            return None
        if stat.S_ISLNK(st.st_mode):
            bad(p, f"a symlink to {os.readlink(p)}")
        return "dir" if stat.S_ISDIR(st.st_mode) else "file" if stat.S_ISREG(st.st_mode) else bad(p, "neither a folder nor a regular file")

    for p in (own.parent, own):
        k = kind(p)
        if k is None:
            return
        if k != "dir":
            bad(p, "a file")
    todo = [(own, 0)]
    while todo:
        d, depth = todo.pop()
        for n in sorted(os.listdir(d)):
            q = d / n
            if depth == 0 and n in ("packs", "references"):
                continue
            if depth == 0 and n == INTERVALS and kind(q) == "dir":     # f4_20 revision RV1 (debugger D1, avversario N11a)
                raise StatePath(f"{q} is a folder, where ecc keeps its install-interval history as a plain file (a cloned "
                                "repository may carry such a folder); remove it, then run the command again")
            if kind(q) == "dir" and depth < 2 and n != "objects":
                todo.append((q, depth + 1))


def _env(ctx):
    return ctx.get("env")


def _home(ctx) -> Path:
    return Path(ctx.get("home") or os.path.expanduser("~"))


def _pin(state: Path):
    """The active pin (PIN.json + MANIFEST) when it verifies; else the empty pin, so that any ECC found is «other-version»."""
    import ecc_update, ecc_util as U
    act = state / "ACTIVE"
    if os.path.lexists(act) and not act.is_file():      # debugger F1 (N02): present but not a file
        return "<ACTIVE is not a regular file>", {"commit": None, "version": None}, {}
    c = act.read_text(encoding="utf-8").strip() if act.is_file() else ""
    if act.is_file() and not (len(c) == 40 and all(x in "0123456789abcdef" for x in c)):
        return c or "<ACTIVE is empty>", {"commit": None, "version": None}, {}
    if c and ecc_update.stored_ok(state, c)[0]:
        d = state / "pins" / c
        pin = json.loads((d / "PIN.json").read_text(encoding="utf-8"))
        man = {r["path"]: (r["sha256"], r["mode"]) for r in U.read_tsv(d / "MANIFEST.tsv")}
        return c, pin, man
    return c, {"commit": None, "version": None}, {}


def _need_pin(state: Path):
    import ecc_util as U
    active, pin, man = _pin(state)
    if not active:
        raise Usage("no active pin: ecc sync --from DIR --commit C, then ecc pin --move C --yes")
    if not pin["commit"]:
        return active, None, None
    return active, pin, U.read_tsv(state / "pins" / active / "MANIFEST.tsv")


def _verified_clone(src, commit):
    """The clone, verified at the pin before any of its bytes is read as data (f4 C03)."""
    import ecc_pin as P
    if not src:
        raise Usage("no clone: --from DIR (the user's ECC clone) is needed; " + CLONE_CMD)
    rep = P.verify(Path(src), commit)
    return rep


# f4_18 (AMENDMENT_27, arbitro-25-1): the command that provides a missing clone; swarmer never runs it
CLONE_CMD = "git clone https://github.com/affaan-m/ECC DIR provides it (the user's own command)"


def _no_clone(src) -> dict:
    """The `next` of a refusal whose --from folder is no git clone at all (no .git folder in it): the missing step, named."""
    if src and not os.path.isdir(os.path.join(str(src), ".git")):
        return {"next": f"no clone at {src}: " + CLONE_CMD + ", then ecc sync --from DIR --commit C"}
    return {}


# f4_19 (AMENDMENT_29 item 5, f4_18 VERDICT §6 items 2 and 4, vm-18-2, avversario-18-10): swarmer-ecc 1.0 is verified
# with ECC 2.2.3 at this commit only; `sync`, `status` and `install --plan` say so at any other pin
VERIFIED_AT = "4adeee6732a12d1540f49a4d50a38ce8c97f9a53"
# the sources the disclosure's `programs` table was read from (ecc_disclose.PROGRAMS), with their sha256 at VERIFIED_AT
# (its MANIFEST.tsv); `install --plan` marks `programs` unverified at a pin where one of them differs
PROGRAM_SOURCES = {
    "install.sh": "d34996035ca0fb0fa8bedb3926cf06aa7bd25b559f9a456d2d7b8a95ea3589cb",
    "scripts/ecc.js": "0031d5a40aad4dc2cdddaeed915dd7a6fecc6f333230a9957512178b8fc5fba1",
    "scripts/install-apply.js": "4dd71bae4ce1a8b1c50c3238b6888bfa6f319d025c4c05f43686fc5d7d2058dd",
    "scripts/lib/install-executor.js": "209ef15218d0051f910bb3c45cc53c3d1a44e5d412361ec3d9efda0f8a676896",
    "scripts/lib/install/plan.js": "fbe124c0264e94616039787cf7d7c6e2517e2acc96f87b8af65a8e4afc844c79",
    "scripts/uninstall.js": "2496764c5593bad4bbacbe60aa031cb902ac72145fac7d8c3b0863a06fdece90",
}


def _pin_note(c) -> dict:
    """The sentence for a pin that is not the one 1.0 was verified at ({} at VERIFIED_AT or with no pin)."""
    if not c or c == VERIFIED_AT:
        return {}
    return {"verified_at": VERIFIED_AT,
            "pin_note": f"swarmer-ecc 1.0 is verified with ECC 2.2.3 at {VERIFIED_AT} only, not at {c}: the disclosure's "
                        "programs table is the one read there, and ecc install --plan compares the sources it cites; to use "
                        f"the verified commit: git -C DIR checkout {VERIFIED_AT}, then ecc sync --from DIR --commit "
                        f"{VERIFIED_AT}"}


def _q(p) -> str:
    import shlex
    return shlex.quote(str(p))


def _clone_next(src, commit, problems, rep=None) -> dict:
    """The `next` of a refused clone (f4_19 item 5): no clone at all (_no_clone); a clone whose files are another
    commit's (avversario-18-10): `git -C DIR checkout C`; a tool's own key in the clone's git config (vm-18-4): its removal.
    f4_19 revision RV3 (avversario R3, debugger D3): the paths verify found are named (`changed`, `extra`), and the
    repair covers changed and extra files, git-ignored ones too (node_modules/ after npm ran in the clone), which
    `checkout C` and a plain `git status` never show, so the printed repair cannot loop."""
    nc = _no_clone(src)
    if nc or not src:
        return nc
    d = _q(src)
    for pr in problems or []:
        if re.match(r"\d+ mismatched, \d+ missing, \d+ extra", pr):
            rep = rep if isinstance(rep, dict) else {}
            ch = sorted(set(rep.get("mismatch") or []) | set(rep.get("missing") or []))
            ex = sorted(rep.get("extra") or [])
            nm = lambda l: ", ".join(l[:5]) + (f" and {len(l) - 5} more" if len(l) > 5 else "")
            # f4_20 (AMENDMENT_31 item 3): N1, a git repository nested in the clone survives `clean -xdf` (git needs a
            # second -f), so the repair is `clean -xdff`; N6, no command sits inside parentheses (a fragment pasted with
            # its parenthesis is a bash syntax error), and `commands` holds each one whole, in order
            cmds = [f"git -C {d} checkout {commit} --force"]
            fix = [f"to put back the files of {commit}, discarding the changes" + (f" to {nm(ch)}" if ch else "")
                   + f": {cmds[0]}"]
            if ex:
                cmds += [f"git -C {d} clean -xdffn", f"git -C {d} clean -xdff"]
                fix += [f"to list what the next command removes, every file {commit} does not hold, git-ignored files and "
                        f"nested repositories too, such as {nm(ex)}: {cmds[1]}", f"to remove them: {cmds[2]}"]
            cmds.append(f"git -C {d} status --ignored --short")
            fix.append(f"to see that nothing is left, it must list nothing: {cmds[-1]}")
            return {"next": f"the clone's files are not those of {commit}, because another commit is checked out or files "
                            "were changed or added; " + "; then ".join(fix) + "; then this command again. Or clone ECC "
                            "again into a new folder",
                    "commands": cmds, "changed": ch[:20], "extra": ex[:20]}
        if pr.startswith("git config keys outside the allowlist: "):
            keys = [k.strip() for k in pr.split(": ", 1)[1].split(",") if k.strip()]
            return {"next": "another tool wrote a key in the clone's .git/config, and swarmer reads only git's own keys; "
                            "to remove it: " + "; then ".join(f"git -C {d} config --unset-all {_q(k)}" for k in keys) +
                            "; then this command again"}
        if pr == "the pin is not a commit":
            return {"next": f"{commit} is not in the clone: git -C {d} fetch origin, then git -C {d} checkout {commit}"}
    return {}


def _front_paths(text: str):
    """The `paths:` globs of a rule file's front matter ([] when it has none: the harness loads it in every session)."""
    if not text.startswith("---\n"):
        return []
    end = text.find("\n---", 4)
    globs, on = [], False
    for l in text[4:end if end > 0 else 0].split("\n"):
        if re.match(r"paths\s*:", l):
            on = True; v = l.split(":", 1)[1].strip()
            if v.startswith("["):
                globs += [x.strip().strip("'\"") for x in v.strip("[]").split(",") if x.strip()]
            continue
        if on and re.match(r"\s+-\s*", l):
            globs.append(l.split("-", 1)[1].strip().strip("'\""))
        elif on and l.strip():
            on = False
    return globs


def _context(files) -> dict:
    """f4_19 (AMENDMENT_30 item 13, llm-2-R4): what an ECC install puts in the context of every session and subagent of
    the project. files: (installed path, text or None) of the rule files, rules/ecc/README.md and AGENTS.md."""
    every, on, py = [], {}, []
    for path, text in files:
        g = _front_paths(text or "") if "/rules/ecc/" in path and not path.endswith("/rules/ecc/README.md") else []
        if g:
            lang = path.rsplit("/rules/ecc/", 1)[1].split("/", 1)[0]
            on[lang] = on.get(lang, 0) + 1
            if any(x in ("**/*.py", "*.py") for x in g):
                py.append(path)
        else:
            every.append(path)
    return {"every_session": sorted(every), "on_read": dict(sorted(on.items())), "python_on_any_py_read": sorted(py),
            "says": f"{len(every)} files of ECC (its common rules, rules/ecc/README.md, AGENTS.md) load into every session "
                    "and every subagent of the project, before any brief, under the harness's own heading; "
                    f"{sum(on.values())} language rules load when a session reads a matching file "
                    f"({len(py)} python rules on a read of any .py). Their orders (proactive agents, parallel tasks, web "
                    "search, commit and push) contradict swarmer's sealed briefs; a brief that says it is above them holds "
                    "them off (lab self-check ecc-selfcheck, n = 3; f5_27 LAB, 10 + 10 runs)",
            **CONTEXT_MEASURED}


# f4_20 (AMENDMENT_31 item 6, valutazione-1; K-119 settled by f5_27/LAB): the measured cost of the files above, the
# trigger of the language rules, and the user's own switch; measured on one model and one CLI, as stated
CONTEXT_MEASURED = {
    "measured": {"session_start_tokens": 15176, "first_py_read_tokens": "about 1 400 (1 378 to 1 418)",
                 "model": "claude-opus-5-5", "cli": "Claude Code 2.1.337", "target": "claude-project, profile minimal",
                 "how": "the usage fields of 10 + 10 lab runs with and without these files (f5_27/LAB): 61 059 against "
                        "45 883 input tokens at the first prompt of every run"},
    "triggers": "the language rules load once per session, at the first Read, Edit or Write of a matching file, or at a "
                "Bash read of one such file (cat, sed -n, head, tail or nl, with no pipe, redirect or second command); "
                "a read of two files in one command did not load them (K-119, f5_27/LAB)",
    "switch": "claudeMdExcludes, in your own Claude Code settings, drops them all: for claude-project the globs "
              "<project>/.claude/rules/** and <project>/.claude/AGENTS.md (verified on 10 runs and a probe, f5_27/LAB; "
              "for target claude, ~/.claude/rules/** and ~/.claude/AGENTS.md, not measured); it is your switch, and "
              "swarmer never writes it"}


def _installed_context(root: Path) -> dict:
    """_context over an installed harness folder (status)."""
    fs = []
    r = root / "rules" / "ecc"
    for q in sorted(r.rglob("*.md")) if r.is_dir() else []:
        try:
            fs.append((str(q), q.read_text(encoding="utf-8", errors="replace")[:4096]))
        except OSError:
            fs.append((str(q), None))
    if (root / "AGENTS.md").is_file():
        fs.append((str(root / "AGENTS.md"), None))
    return _context(fs) if fs else {}


def _cited(state: Path, rows=None) -> dict:
    """{ECC source path: never-adopt number} for every ledger row whose original_disposition cites a never-adopt item
    (f4_19 item 12: status names instinct-import, #4 by its entry); {} without a readable ledger. 1.0.1 (§3 E,
    prestazioni-20-1): status passes the rows its own ledger check read, so the ledger is read once."""
    if rows is None:
        if not (state / "DISPOSITIONS.tsv").is_file():
            return {}
        try:
            rows = _ledger(state)
        except Usage:
            return {}
    out_ = {}
    for r in rows:
        m = re.match(r"never-adopt#(\d+)", r.get("original_disposition", ""))
        if m and r["source"].startswith("manifest@"):
            out_[r["item"].split("#", 1)[0]] = m.group(1)
    return out_


def _nothing_installed(store: Path) -> bool:
    """1.0.1 (§2, I1): the store's POST.tsv records the same paths as its SNAPSHOT.tsv (record-install's `installed:
    nothing`); False when either is absent or unreadable (the steps that read them name it)."""
    import ecc_state as S
    if not ((store / "POST.tsv").is_file() and (store / "SNAPSHOT.tsv").is_file()):
        return False
    try:
        a, b = S.load(store, "SNAPSHOT.tsv"), S.load(store, "POST.tsv")
    except (OSError, ValueError, S.StateRefused):
        return False
    return {p: v[:3] for p, v in a.items()} == {p: v[:3] for p, v in b.items()}


def _invokes(pin) -> dict:
    """1.0.1 (DESIGN_REVIEW_1_0_1 §3 D, slice 1 R1, llm-3-R3): {command path: (never-adopt number, the file it runs)} for the
    commands of the active pin whose usual invocation runs a file of a never-adopt item (data/INVOKES.tsv, derived from
    the pin's bytes by ecc_bridge.invoking_commands; tests/gen_invokes.py); {} at a pin the table was not derived for."""
    import ecc_util as U
    c = (pin or {}).get("commit") if isinstance(pin, dict) else None
    try:
        rows = U.read_tsv(HERE.parent / "data" / "INVOKES.tsv")
    except (OSError, ValueError):
        return {}
    return {r["item"]: (r["never_adopt"], r["runs"]) for r in rows if c and r["commit"] == c}


def _launcher(sw: Path, lang: str) -> str:
    """1.0.1 revision (avversario D3): the swarm's launcher is swarmer.sh (sciame.sh in an Italian swarm) whatever the
    folder is called: the one of the swarm's language when it exists, else the other one that exists, else the language's."""
    names = ("sciame.sh", "swarmer.sh") if lang == "it" else ("swarmer.sh", "sciame.sh")
    return next((n for n in names if (sw / n).is_file()), names[0])


def _guide(ctx: dict) -> str:
    """1.0.1 (DESIGN_REVIEW_1_0_1 §3 C, arbitro-1-0-R1, affidabilita-3b-P1, slice 1 R3, U-b4cc82dfdd2b): "" when the swarm
    folder's ECC.md is what `regenerate` writes from the enabled extension's docs/<lang>/ECC.md, else the sentence that
    names it. regenerate (swarmer 5.3, engine/generate.py swarm_files) does not copy the file byte for byte: it writes its
    GENERATED note as line 1, then the text adapted to the swarm folder (`adapt`: swarmer/ becomes the folder's name when
    it is not the default; the guides name no local folder, so that is the whole change). The comparison is with that."""
    sw = ctx.get("swarm"); root = ctx.get("root")
    if not sw:
        return ""
    sw = Path(sw); lang = str(ctx.get("lang") or "en")
    docs = HERE.parent / "docs"; dl = lang if (docs / lang).is_dir() else "en"
    try:
        want = (docs / dl / "ECC.md").read_text(encoding="utf-8")
    except (OSError, ValueError):
        return ""
    try:
        folder = sw.resolve().relative_to(Path(root or ".").resolve()).as_posix()
    except ValueError:
        folder = sw.name
    dflt = "sciame" if lang == "it" else "swarmer"
    if folder != dflt:
        want = re.sub(r"(?<![A-Za-z0-9_.-])" + re.escape(dflt) + r"/(?=[A-Za-z_.`])", folder + "/", want)
    gen = sw / "ECC.md"; cmd = f"bash {folder}/{_launcher(sw, lang)} {'rigenera' if lang == 'it' else 'regenerate'}"
    if not gen.is_file():
        return f"{gen} is missing: {cmd} writes it from the enabled extension's docs/{dl}/ECC.md"
    try:
        have = gen.read_text(encoding="utf-8")
    except (OSError, ValueError):
        have = ""
    first, _, body = have.partition("\n")
    if first.startswith("<!--") and first.endswith("-->") and body == want:
        return ""
    return (f"{gen} is not the enabled extension's guide (docs/{dl}/ECC.md): it was generated before the extension was "
            f"upgraded, or edited; {cmd} writes it again")


def status(state: Path, ctx: dict) -> int:
    """f4 C37, E10: the state word and the conflicts, from detect and conflicts; exit 2 on any conflict (APPENDIX §1)."""
    import ecc_bridge as B, ecc_util as U
    home = _home(ctx); project = Path(ctx.get("root", "."))
    active, pin, man = _pin(state)
    det = B.detect(home, project, pin, man, env=_env(ctx))
    na = U.read_tsv(HERE.parent / "data" / "NEVER_ADOPT.tsv")
    extra, lrows = {}, None
    if (state / "DISPOSITIONS.tsv").is_file():
        try:        # f4_19 RV1: a ledger status cannot read is said (its never-adopt rows are then not listed); no exit change
            lrows = _ledger(state)      # 1.0.1 (§3 E, prestazioni-20-1): read once, for this check and for _cited
        except Usage as e:
            extra["ledger"] = f"{e}; until then route, check and pack refuse it and status lists no ledger row"
    cf = B.conflicts(home, project, det, na, env=_env(ctx), cited=(_cited(state, lrows) if lrows is not None else {})
                     if det["state"] != "absent" else None, invokes=_invokes(pin) if det["state"] != "absent" else None)
    word = det["state"]
    if active and not pin["commit"]:
        cf.append({"id": "pin-unverified", "what": f"ACTIVE {active} does not verify", "guarantee": "a verified pin",
                   "where": str(state / "pins" / active), "choices": ["ecc sync again", "ecc pin --rollback"]})
        word = "unverified"     # f4_3 (VERDICT must-fix 4, N02 residual): never the word «absent» beside pin-unverified
    if det.get("why"):
        cf.append({"id": "ecc-unreadable", "what": det["why"], "guarantee": "every ECC root named",
                   "where": "CLAUDE_CONFIG_DIR", "choices": ["set CLAUDE_CONFIG_DIR to an absolute path", "unset it"]})
    roots = [r["root"] for r in det["roots"]]
    if det["state"] != "absent":
        # f4_19 (AMENDMENT_30 item 12, slice 1): ECC's state store (state.db) is a root of the install too
        eccd = Path(os.path.realpath(home / ".claude")) / "ecc"
        # f4_20 (AMENDMENT_31 item 4, Q2 proposal 8): named for target claude too, where ~/.claude holds it
        if eccd.is_dir() and str(eccd) not in roots:
            roots.append(str(eccd))
        if det["roots"] and det["roots"][0]["channel"] != "plugin":
            ctxf = _installed_context(Path(det["roots"][0]["root"]))
            if ctxf:
                extra["context"] = ctxf          # f4_19 (AMENDMENT_30 item 13)
    if det["state"] == "absent" and cf:
        extra["owner"] = "the conflicts come from your own settings: ECC is absent (exit 2 says only that they meet a guarantee)"
    try:            # f4_20 revision RV1 (debugger D1): an unreadable history is said; status keeps its shape and exit
        ivs_, ibad = _intervals(state)
    except Usage as e:
        ivs_, ibad = [], []; extra["interval_history"] = str(e)
    uns = [x["store"] for x in ivs_ if x.get("source") == "unseeded"]
    try:
        cur = json.loads((state / "DISCLOSURE.json").read_text(encoding="utf-8"))["sha256"][:12]
    except (OSError, ValueError, KeyError, TypeError):
        cur = None
    # f4_20 revision RV6 and 1.0.1 (DESIGN_REVIEW_1_0_1 §2, «I1 in code»): every interval still open (no close, or suspect
    # and not settled) is named when its store folder no longer exists, whatever the plan; when its record-install
    # recorded nothing installed; or when its snapshot is not this plan's and no install was recorded in it. No exit change
    opn = []
    for x in ivs_:
        if x.get("source") not in ("history", "recorded") or (x.get("closes") and not x.get("suspect")) or \
                (x.get("reads") or {}).get("to", "now") not in ("now", "no end"):
            continue
        sdir = state / "state" / x["store"]
        why = ("its store folder no longer exists" if not sdir.is_dir() else
               "its record-install recorded nothing installed" if _nothing_installed(sdir) else
               "its snapshot is not this plan's and no install was recorded in it"
               if x["store"] != cur and not (sdir / "POST.tsv").is_file() else "")
        if why and x["store"] not in {o[0] for o in opn}:
            opn.append((x["store"], why))
    if opn:
        extra["interval_open"] = ("the install interval of " + "; of ".join(f"the store {sid} is still open: {w}"
                                                                           for sid, w in opn) +
                                  ", so ecc affected lists every later convening; ecc affected --since T --until T gives "
                                  "the bounded answer")
    sus = [b for b in ibad if " is suspect " in b or " has no time that parses " in b]
    if sus:         # 1.0.1 (§2): a suspect interval, read as open by affected; no exit change
        extra["interval_suspect"] = sus
    rec = _adopt_stores(state) if (state / "state").is_dir() else []       # 1.0.1 (§3 A)
    if rec:
        extra["store_recorded"] = rec
    g = _guide(ctx)                 # 1.0.1 (§3 C, arbitro-1-0-R1): a generated guide that is not the extension's
    if g:
        extra["guide"] = g
    if uns:         # f4_20 (AMENDMENT_31 item 7): a store of an earlier swarmer-ecc records no install interval; no exit change
        extra["interval"] = (f"the store {', '.join(uns)} records no install interval (written by an earlier swarmer-ecc): "
                             "ecc affected --seed records it from the store's own file times, or ecc affected --seed STORE --since T "
                             "from the opening you know")
    out({"ecc": word, "detected": det["state"], "active": active or None, "roots": roots,
         "other_targets": det["other_targets"], "conflicts": cf, "state_folder": str(state),
         "note": "nothing of ECC is run by swarmer; install on request: ecc install --plan", **_pin_note(active), **extra})
    return 2 if cf else 0


def _records_store(ctx: dict) -> "list[Path]":
    """The crossroads record folders of the project, under their localized names (crossroads i18n `files`)."""
    names = {"crossroads"}
    sw = ctx.get("swarm")
    for f in sorted((Path(sw) / "extensions" / "crossroads" / "i18n").glob("*.json")) if sw else []:
        try:
            names.add(json.loads(f.read_text(encoding="utf-8")).get("files", {}).get("crossroads", "crossroads"))
        except ValueError:
            pass
    return [Path(ctx["state"]) / n / "records" for n in sorted(names)]


def owner_records_for(ctx: dict, item: str) -> "list[str]":
    """f4 C39 (K-035-4), under U-b96c56db6828: route reads the U records that name this item as ecc-first, and it
    reads no owner channel (6.0: the assembler's lock does), so an owner record is listed, never applied."""
    ids = []
    for d in _records_store(ctx):
        for f in sorted(d.glob("U-*.md")) if d.is_dir() else []:
            t = f.read_text(encoding="utf-8", errors="replace")
            stem = item.rsplit("/", 1)[-1].rsplit(".", 1)[0] if not item.endswith("/SKILL.md") else item.split("/")[-2]
            if "ecc-first" in t and (item in t or re.search(r"(?<![\w/.-])" + re.escape(stem) + r"(?![\w/-])", t)):   # F5 (N13)
                ids.append(f.stem)
    return ids


# f4_19 (AMENDMENT_29 item 10, f4_18 §6 item 7): `ecc ledger` stores the ledger's sha256 beside it, in the form
# `sha256sum -c` reads; route, check and pack refuse a ledger whose bytes differ. f4_19 revision RV1 (avversario R1,
# debugger D1): a ledger with no such file (an earlier version's, kept by an upgrade, or placed by hand) is refused too,
# never read unverified: `ecc ledger --from DIR` writes both again
LEDGER_SUM = "DISPOSITIONS_SHA256.txt"


_LEDGER_SHA = {}     # 1.0.1 (§3 E): {state folder: the sha256 _ledger verified}, so check prints it without a second read


def _ledger(state: Path) -> list:
    """debugger-18 D4: the stored ledger as route, check and pack read it. A file that is cut, empty, not UTF-8 or not a
    ledger (an interrupted `ecc ledger`, a hand edit) is a missing prerequisite: exit 1, the step named, never a traceback."""
    import ecc_util as U, ecc_ledger as L
    s = state / LEDGER_SUM      # f4_19 (AMENDMENT_29 item 10): the sha256 `ecc ledger` stored beside the ledger
    if not s.is_file():         # f4_19 RV1: no sha256 beside it, so its bytes cannot be checked
        raise Usage(f"no readable ledger (no {LEDGER_SUM} beside it: a ledger of an earlier swarmer-ecc, kept by an "
                    "upgrade, or placed by hand): ecc ledger --from DIR writes it again")
    b = None
    if s.is_file():
        try:        # 1.0.1 (§3 E, prestazioni-19-1's rest): the ledger's bytes read once, hashed and parsed
            m = re.fullmatch(r"([0-9a-f]{64})  DISPOSITIONS\.tsv\n", s.read_text(encoding="utf-8"))
            b = (state / "DISPOSITIONS.tsv").read_bytes()
            ok = bool(m) and U.sha256_bytes(b) == m.group(1)
        except (OSError, ValueError):
            ok = False
        if not ok:      # a ledger cut at a line end, a hand edit, an interrupted write: never read as a shorter table
            raise Usage(f"no readable ledger (its bytes differ from the sha256 stored beside it in {LEDGER_SUM}): "
                        "ecc ledger --from DIR writes it again")
        _LEDGER_SHA[str(state)] = m.group(1)
    try:
        rows = U.parse_tsv(b, state / "DISPOSITIONS.tsv")
        if rows and any(h not in rows[0] for h in L.HEADER):
            raise ValueError("not a ledger: a column of DISPOSITIONS.tsv is missing")
    except (ValueError, OSError) as e:      # TSVRefused and UnicodeDecodeError are ValueError
        raise Usage(f"no readable ledger ({type(e).__name__}: {str(e)[-120:]}): ecc ledger --from DIR writes it again") from None
    return rows


def route_cli(state: Path, ctx: dict, item: str) -> int:
    """economista E14 (the CLI was a stub): the route of one item, from DISPOSITIONS.tsv of the active pin. An entry
    is named by its MANIFEST path or, for a command, by its bare name (`ecc route pr`)."""
    import ecc_bridge as B, ecc_util as U
    led = state / "DISPOSITIONS.tsv"
    if not led.is_file():
        # f4_18 (AMENDMENT_27, arbitro-25-1): without a ledger the bridge has no route to give: no advice, no `use` key
        out({"item": item, "bridge": "unavailable", "why": "no ledger: the bridge is unavailable and gives no advice "
             "until the ledger exists", "next": "ecc sync, then ecc pin --move C --yes, then ecc ledger --from DIR"}); return 1
    try:
        rows = _ledger(state)
    except Usage as e:      # debugger-18 D4: as without a ledger: no advice, no `use` key
        out({"item": item, "bridge": "unavailable", "why": str(e), "next": "ecc ledger --from DIR"}); return 1
    # f4_19 (AMENDMENT_29 item 10, f4_18 §6 item 5, avversario-18-11): route checks the pin as check does; a ledger with
    # no verified pin, or of another pin, gives no advice
    active, pin, man = _pin(state)
    if not active:
        out({"item": item, "bridge": "unavailable", "why": "no active pin: the ledger on disk is checked against no pin, "
             "so the bridge gives no advice", "next": "ecc sync --from DIR --commit C, then ecc pin --move C --yes"}); return 1
    if not pin["commit"]:
        out({"item": item, "bridge": "unavailable", "why": f"ACTIVE {active} does not verify: no advice",
             "next": "ecc sync --from DIR --commit C again, or ecc pin --rollback"}); return 2
    other = sorted({r["ecc_pin"] or "(none named)" for r in rows if r["source"].startswith("manifest@") and r["ecc_pin"] != active})
    if other:
        out({"item": item, "bridge": "unavailable", "why": f"the ledger is of the pin {other[0]}, the active pin is "
             f"{active}: no advice", "next": "ecc ledger --from DIR"}); return 1
    m = re.fullmatch(r"never-adopt-?#?0*(\d{1,2})", item, re.ASCII)   # 1.0.1 revision (avversario D4): ASCII digits only
    if m:       # 1.0.1 (§3 D, slice 1 R4): a never-adopt item by its id, so a deny on a file name does not block the query
        return _route_never_adopt(state, ctx, item, int(m.group(1)), rows, pin, man)
    hit = [r for r in rows if r["item"] == item]
    if not hit and "/" not in item:
        # debugger F5 (N14), f4_3 K-012: a bare name is a command, an agent or a skill; with more than one of them
        # (13 commands have a skill twin at 4adeee67, e.g. security-scan) it is ambiguous: rc 1, every entry listed
        want = (f"commands/{item}.md", f"agents/{item}.md", f"skills/{item}/SKILL.md")
        hit = sorted((r for r in rows if r["item"] in want), key=lambda r: want.index(r["item"]))
        if len(hit) > 1:
            out({"item": item, "use": "unavailable", "why": "ambiguous: " + ", ".join(r["item"] for r in hit),
                 "candidates": [{"item": r["item"], "disposition": r["disposition"], "default": r["default"],
                                 "path": r["path"]} for r in hit],
                 "hint": "name the entry by its path: ecc route " + hit[0]["item"]}); return 1
    if not hit:
        out({"item": item, "use": "unavailable", "why": "no row"}); return 1
    row = hit[0]
    home = _home(ctx); project = Path(ctx.get("root", "."))
    det = B.detect(home, project, pin, man, env=_env(ctx))
    try:
        mp = json.loads((state / "MODULE_PATHS.json").read_text(encoding="utf-8")) if (state / "MODULE_PATHS.json").is_file() else {}
    except ValueError:      # debugger-18 D4, same class
        raise Usage("MODULE_PATHS.json does not parse: ecc install --plan --from DIR writes it again") from None
    res = {"item": row["item"], **B.route(row, det, mp)}
    if "/" not in item:     # 1.0.1 (§3 D, slice 1 R2): the owner of the bare word, as ecc names says it
        bw = _bare_word(ctx, item, row, det)
        if bw:
            res["bare_word"] = bw
    rec = owner_records_for(ctx, row["item"])
    if rec:
        res["records_not_applied"] = rec
        res["records_why"] = "ecc route reads no owner channel, so an owner record is listed and not applied (U-b96c56db6828)"
    out(res)
    return 0


def _bare_word(ctx: dict, item: str, row: dict, det: dict) -> dict:
    """1.0.1 (DESIGN_REVIEW_1_0_1 §3 D, slice 1 R2): when an ECC command, agent or skill named by its bare word has the
    name of a swarmer or extension command or role (ecc names' exact and translation rows), route names that owner: the
    bare word stays theirs, as names' rule says, so `route plan` and `names` no longer give opposite advice."""
    import ecc_names as N
    if not ctx.get("swarm"):
        return {}
    kind = row["item"].split("/", 1)[0].rstrip("s")
    try:
        c = [x for x in N.collisions([{"kind": kind, "name": item, "path": row["item"]}], N.register(Path(ctx["swarm"])))
             if x["how"] in ("exact", "translation")]
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    if not c:
        return {}
    ch = det["roots"][0]["channel"] if len(det.get("roots", [])) == 1 else ""
    x = c[0]
    return {"owner": x["owner"], "swarmer": x["swarmer"], "swarmer_kind": x["swarmer_kind"], "how": x["how"],
            "says": f"the bare word {item} is {x['owner']}'s {x['swarmer_kind']} ({x['swarmer']}): it stays theirs. "
                    + (f"ECC's {kind} is served as ecc:{item}" if ch == "plugin" else
                       f"An ECC install by hand (claude, claude-project) serves ECC's {kind} under the bare name {item}, "
                       f"and the plugin as ecc:{item}") + "; type swarmer's own commands as swarmer.sh …, as ecc names says"}


def _route_never_adopt(state: Path, ctx: dict, item: str, n: int, rows, pin, man) -> int:
    """1.0.1 (DESIGN_REVIEW_1_0_1 §3 D, slice 1 R4): `ecc route never-adopt-06` answers for a never-adopt item by its
    number: what it is, its anchor files, their ledger rows and routes, and which of them the install wrote. The query
    then names no file, so a user's deny on a file name (the lab's `Bash(*auto-update.js*)`) does not refuse it."""
    import ecc_bridge as B, ecc_util as U
    na = {int(r["n"]): r for r in U.read_tsv(HERE.parent / "data" / "NEVER_ADOPT.tsv")}
    if n not in na:
        out({"item": item, "use": "unavailable", "why": f"no never-adopt item {n}: they are 1 to {max(na)}"}); return 1
    r = na[n]; anchors = r["anchors"].split(",")
    det = B.detect(_home(ctx), Path(ctx.get("root", ".")), pin, man, env=_env(ctx))
    inst = set(det.get("installed", []))
    led = [x for x in rows if any(x["item"].split("#", 1)[0] == a or (a.endswith("/") and x["item"].startswith(a))
                                  for a in anchors)]
    out({"item": f"never-adopt-{n:02d}", "never_adopt": n, "gap3": r["gap3"], "what": r["what"], "use": "native",
         "why": "rejected natively (gap-3 §5); swarmer never runs it", "anchors": anchors,
         "installed": sorted(a for a in anchors if a in inst or (a.endswith("/") and any(i.startswith(a) for i in inst))),
         "rows": [{"item": x["item"], "disposition": x["disposition"], **B.route(x, det, {})} for x in led[:40]],
         "rows_count": len(led), "ecc": det["state"]})
    return 0


def _research(a):
    """f4_18 (AMENDMENT_26): without --research, the research tables the extension ships (data/research/, with their
    source sha256 in data/RESEARCH_PROVENANCE.tsv); with it, the folder is read as before."""
    if not a.research:
        import ecc_ledger as L
        return L.shipped_research(HERE.parent / "data")
    R = Path(a.research)
    fs = R / "gap-3.md", R / "gap-5.md", R / "gap-5" / "UNITS.tsv", R / "gap-6" / "UNITS.tsv"
    miss = [str(p.relative_to(R)) for p in fs if not p.is_file()]      # architetto f4_10 E14: a named Usage, never a traceback
    if miss:
        raise Usage(f"--research {R}: missing or not a regular file: {', '.join(miss)}")
    return fs


def _check(state: Path, rows, a, man_rows) -> "list[str]":
    import ecc_ledger as L, ecc_util as U
    D = HERE.parent / "data"
    na = U.read_tsv(D / "NEVER_ADOPT.tsv"); cw = U.read_tsv(D / "CROSSWALK.tsv")
    ef, ef_new = _entry_family(state)
    g3, _, g5u, g6u = _research(a)      # f4_18: the shipped tables without --research (the same expected items)
    exp = L.expected_items(g3, g5u, g6u, [])
    g3ids = {i for s, i in exp if s == "gap-3"}
    # arbitro f4_9 K-069: every ECC row's original_disposition re-derived at the pin (no --research needed)
    return ef_new + L.check(rows, exp, {r["path"] for r in man_rows}, na, cw, g3ids, ef) + L.derivation(rows, man_rows, na, ef,
                                                                                    U.read_tsv(D / "MERGE_DECISIONS.tsv"))


def _entry_family(state: Path, derived=None):
    """f4_3 K-014: data/ENTRY_FAMILY.tsv joined with the table `ecc ledger` derived at the active pin
    (<state>/pins/<active>/ENTRY_FAMILY.tsv), and an ENTRY-FAMILY-NEW finding for every name only the pin has."""
    import ecc_ledger as L, ecc_util as U
    shipped = U.read_tsv(HERE.parent / "data" / "ENTRY_FAMILY.tsv")
    if derived is None:
        act = state / "ACTIVE"
        c = act.read_text(encoding="utf-8").strip() if act.is_file() else ""
        f = state / "pins" / c / "ENTRY_FAMILY.tsv" if c else None
        derived = U.read_tsv(f) if f and f.is_file() else []
    return L.family_union(shipped, derived)


def cmd_ledger(state, ctx, a) -> int:
    import ecc_ledger as L, ecc_util as U, ecc_inventory as I
    active, pin, man_rows = _need_pin(state)
    if pin is None:
        out({"ledger": "refused", "why": f"ACTIVE {active} does not verify"}); return 2
    g3, g5, g5u, g6u = _research(a)
    rep = _verified_clone(a.src, active)
    if rep["verdict"] != "verified":
        out({"ledger": "refused", "problems": rep["problems"], **_clone_next(a.src, active, rep["problems"], rep)}); return 2
    D = HERE.parent / "data"; pd = state / "pins" / active
    feats = I.inventory(man_rows, Path(a.src))
    try:        # f4_3 K-014: the family table of this pin, derived from its bytes by the engine's rules
        derived = L.derive_entry_family(man_rows, lambda p: (Path(a.src) / p).read_bytes())
    except (OSError, ValueError) as e:
        out({"ledger": "refused", "why": f"entry family not derivable at the pin: {e}"}); return 2
    U.write_tsv(pd / "ENTRY_FAMILY.tsv", L.EF_HEAD, derived)
    ef, _ = _entry_family(state, derived)
    rows = L.build(g3, g5, g5u, g6u, D / "CROSSWALK.tsv", D / "NEVER_ADOPT.tsv", pd / "MANIFEST.tsv", pd / "PIN.json",
                   feats, ef)
    log = []
    if a.merge:
        rows, log = L.merge(rows, U.read_tsv(a.merge), U.read_tsv(D / "MERGE_DECISIONS.tsv"), active)
    (state / LEDGER_SUM).unlink(missing_ok=True)        # f4_19 item 10: no sha of the old ledger beside the new one
    sha = U.write_tsv(state / "DISPOSITIONS.tsv", L.HEADER, rows)
    U.write_text(state / LEDGER_SUM, f"{sha}  DISPOSITIONS.tsv\n")
    f = _check(state, rows, a, man_rows)
    adopted = _adopt_stores(state)      # 1.0.1 (§3 A): the upgrade's first step records an earlier store's sha256
    out({"ledger": str(state / "DISPOSITIONS.tsv"), "sha256": sha, "rows": len(rows), "merged": len(log),
         "findings": f[:50], "findings_count": len(f), **({"store_recorded": adopted} if adopted else {})})
    return 2 if f else 0


def cmd_check(state, ctx, a) -> int:
    import ecc_util as U
    led = state / "DISPOSITIONS.tsv"
    if not led.is_file():
        raise Usage("no ledger: ecc ledger --from DIR first")
    active, pin, man_rows = _need_pin(state)
    if pin is None:
        out({"check": "refused", "why": f"ACTIVE {active} does not verify"}); return 2
    rows = _ledger(state)
    # f4_20 (AMENDMENT_31 item 3, N3): a ledger whose rows name another pin is refused, as route refuses it
    other = sorted({r["ecc_pin"] or "(none named)" for r in rows if r["source"].startswith("manifest@") and r["ecc_pin"] != active})
    if other:
        out({"check": "refused", "why": f"the ledger is of the pin {other[0]}, the active pin is {active}",
             "next": "ecc ledger --from DIR"}); return 1
    try:
        f = _check(state, rows, a, man_rows)
    except U.TSVRefused as e:       # debugger-18 D4, same class: a stored table of the pin (ENTRY_FAMILY.tsv) cut or edited
        raise Usage(f"a stored table is unreadable ({str(e)[-120:]}): ecc ledger --from DIR writes it again") from None
    # f4_19 (AMENDMENT_30 item 12, slice 1): the ledger checked, by its sha256 and its row count
    out({"check": "findings" if f else "clean", "findings": f[:50], "findings_count": len(f),
         "ledger_sha256": _LEDGER_SHA.get(str(state)) or U.sha256_file(led), "rows": len(rows), "pin": active})
    return 2 if f else 0


def cmd_sync(state, ctx, a) -> int:
    import ecc_pin as P, ecc_update as Up
    if not a.src:
        raise Usage("no clone: ecc sync --from DIR --commit C needs the user's ECC clone; " + CLONE_CMD)
    if not a.commit:
        raise Usage("ecc sync --from DIR --commit C")
    rep = P.verify(Path(a.src), a.commit)
    if rep["verdict"] != "verified":
        out({"sync": "refused", "problems": rep["problems"], "admitted": 0, **_clone_next(a.src, a.commit, rep["problems"], rep)})
        return 2
    tmp = state / "pins" / f".new-{a.commit}"
    m = P.write_manifest(rep, tmp)
    try:
        c = Up.store_pin(state, tmp / "MANIFEST.tsv", tmp / "PIN.json")
    finally:
        for f in (tmp / "MANIFEST.tsv", tmp / "PIN.json"):
            f.unlink(missing_ok=True)
        tmp.rmdir()
    out({"sync": "verified", "commit": c, "entries": m["entries"], "admitted_text": rep["admitted_text"],
         "manifest_sha256": m["manifest_sha256"], "next": f"ecc pin --move {c} --yes",
         "record": f"crossroads decide --question \"Adopt the ECC pin {c[:12]}?\" --options \"(a) adopt {c[:12]} | "
                   f"(b) keep none\" --chose \"(a)\" --reject \"(b) keep none\" --rationale \"pin {c} MANIFEST "
                   f"{m['manifest_sha256'][:12]}\" --impact extensions", **_pin_note(c)})
    return 0


def cmd_install(state, ctx, a) -> int:
    import ecc_disclose as X, ecc_inventory as I, ecc_util as U
    if not a.plan:
        out({"install": "swarmer never runs ECC's installer", "next": "ecc install --plan --from DIR prints its "
             "official command, item by item; the user runs it"}); return 1
    active, pin, man_rows = _need_pin(state)
    if pin is None:
        out({"install": "refused", "why": f"ACTIVE {active} does not verify"}); return 2
    rep = _verified_clone(a.src, active)
    if rep["verdict"] != "verified":
        out({"install": "refused", "problems": rep["problems"], **_clone_next(a.src, active, rep["problems"], rep)}); return 2
    import ecc_bridge as B
    feats = I.inventory(man_rows, Path(a.src))
    try:
        cfg = (_env(ctx) if _env(ctx) is not None else os.environ).get("CLAUDE_CONFIG_DIR", "").strip()
        cdir = str(B.claude_dir(_home(ctx), _env(ctx))) if cfg else None     # f4_3 K-011: the folder, named
        d = X.plan(Path(a.src), man_rows, feats, a.profile, a.target, active, claude_dir=cdir)
    except (X.Refused, KeyError, B.ConfigDirRefused) as e:
        out({"install": "refused", "why": str(e)}); return 2
    U.write_text(state / "DISCLOSURE.json", U.jdump(d))
    try:
        mods, _ = X.modules_of(Path(a.src), a.profile, a.target, manifest_rows=man_rows)
        U.write_text(state / "MODULE_PATHS.json", U.jdump({m["id"]: m.get("paths", []) for m in mods}))
    except Exception as e:      # the routes then serve no module: fail closed, said
        print(f"ecc: module paths not written: {e}", file=sys.stderr)
    res = {"install": "plan", "items": len(d["items"]), "official_command": d["official_command"],
           "official_dry_run": d["official_dry_run"], "run_in": d["run_in"], "sha256": d["sha256"],
           "conflicts": [i["what"] for i in d["items"] if i.get("conflict")],
           "next": "ecc snapshot, then the official command (dry run first), then ecc record-install"}
    hooks = _hooks_consent(Path(a.src), man_rows, d, a.profile, a.target)      # f4_19 item 2
    res["run"] = _run_steps(ctx, a.src, a.profile, a.target, bool(hooks))      # f4_19 item 1
    if hooks:
        hooks["supported"] = res["run"]["steps"][4]
        res["hooks"] = hooks
    res.update(_pin_note(active))                                              # f4_19 item 5
    diff = sorted(p for p, h in PROGRAM_SOURCES.items() if {r["path"]: r["sha256"] for r in man_rows}.get(p) != h)
    res["programs"] = (f"read at {VERIFIED_AT[:8]}; its cited sources are byte-equal at this pin" if not diff else
                       f"unverified at this pin: {', '.join(diff)} differ from {VERIFIED_AT[:8]}, where the table was "
                       "read; the programs ECC's installer runs here may differ")
    root = next((w[:-len("/ecc/install-state.json")] for w in d["write_set"] if w.endswith("/ecc/install-state.json")), "")
    srcs = {r["path"] for r in man_rows}
    cf = []
    for w in d["write_set"]:            # f4_19 item 13: the files the harness loads into a session, from the write set
        rel = w[len(root) + 1:] if root and w.startswith(root + "/") else ""
        if rel == "AGENTS.md" or (rel.startswith("rules/ecc/") and rel.endswith(".md")):
            src = "rules/" + rel[len("rules/ecc/"):] if rel.startswith("rules/ecc/") else rel
            t = (Path(a.src) / src).read_text(encoding="utf-8", errors="replace")[:4096] if src in srcs else None
            cf.append((w, t))
    res["context"] = _context(cf)
    out(res)
    return 0


def _run_steps(ctx: dict, src, profile: str, target: str, no_hooks: bool) -> dict:
    """f4_19 (AMENDMENT_29 item 1, the lab install; AMENDMENT_30 item 14, affidabilita-3-P2): the official commands as a
    user types them: the fresh copy (`cp -a`), npm's step as Q2 ran it, and the installer, its dry run and its uninstall
    typed in the project folder with the copy's absolute path (ECC takes the project from the folder it runs in)."""
    proj = Path(os.path.abspath(str(ctx.get("root", "."))))
    clone = os.path.abspath(str(src)) if src else "DIR"
    copy = clone.rstrip(os.sep) + "_run" if src else "COPY"
    flag = " --no-hooks" if no_hooks else ""
    # f4_19 revision RV6 (avversario I2, debugger D5): every step is a command as typed (`bash -n` reads it); swarmer's
    # own steps name swarmer's launcher by its path, never a bare `ecc` (the bin name of ECC's npm package)
    swp = Path(os.path.abspath(str(ctx["swarm"]))) if ctx.get("swarm") else None
    sw = f"bash {_q(swp / _launcher(swp, str(ctx.get('lang') or 'en')))} ecc" if swp else "bash swarmer/swarmer.sh ecc"
    # cp -a into a folder that exists nests the copy inside it, and the steps below would run the older copy
    # f4_20 (AMENDMENT_31 item 3, N6): the command stands outside any parenthesis
    old = {"copy_exists": f"{copy} exists, and cp -a would nest the new copy inside it, so that the steps below run the "
                          f"older one; remove it first: rm -rf {_q(copy)}"} if src and os.path.lexists(copy) else {}
    return {"folder": str(proj), "copy": copy, **old, "premise": _window(target),
            "why": "ECC's installer adds node_modules/ (and rewrites yarn.lock) where it runs, and the verified clone would "
                   "then be refused: it runs from a fresh copy, which must not exist before cp -a; for claude-project ECC "
                   "takes the project from the folder it runs in, so every command is typed in the project folder with "
                   "the copy's absolute path (Q2 ran both targets so)",
            "npm_note": "step 2 downloads from the hosts this plan names; install.sh runs the same step itself when "
                        "node_modules is absent",
            "steps": [f"cp -a {_q(clone)} {_q(copy)}",
                      f"cd {_q(copy)} && npm install --ignore-scripts --no-audit --no-fund --loglevel=error",
                      f"cd {_q(proj)} && node {_q(copy + '/scripts/ecc.js')} install --profile {profile} --target {target}"
                      f"{flag} --dry-run",
                      f"cd {_q(proj)} && {sw} snapshot",
                      f"cd {_q(proj)} && {_q(copy + '/install.sh')} --profile {profile} --target {target}{flag}",
                      f"cd {_q(proj)} && {sw} record-install"],
            "uninstall": _uninstall_steps(proj, copy, target)}


# f4_20 (AMENDMENT_31 item 2, K-120, U-5c0e845ed51b): the premise of the install window, stated where the steps are printed
INSTALL_WINDOW = ("between ecc snapshot (step 4) and ecc record-install (step 6) nothing but ECC's installer may change the "
                  "roots: no edit of yours and no Claude Code session in the project (an «always allow» writes its "
                  "settings), and ecc record-install is typed once. restore takes every change of that window as ECC's "
                  "and puts back the state of the snapshot, so a change of yours made there is lost (K-120)")
# 1.0.1 (DESIGN_REVIEW_1_0_1 §3 C, V2 ha-20-2): for target claude the roots are ~/.claude, which every project shares
INSTALL_WINDOW_CLAUDE = INSTALL_WINDOW.replace(
    "no edit of yours and no Claude Code session in the project (an «always allow» writes its settings)",
    "no Claude Code session at all, in any project, and no edit under ~/.claude (target claude: the roots are your "
    "~/.claude, which every project shares, and an «always allow» or a user-scope agent made there is lost)")


def _window(target) -> str:
    return INSTALL_WINDOW_CLAUDE if target == "claude" else INSTALL_WINDOW


def _uninstall_steps(proj, copy, target) -> "list[str]":
    return [f"cd {_q(proj)} && node {_q(str(copy) + '/scripts/ecc.js')} uninstall --target {target} --dry-run",
            f"cd {_q(proj)} && node {_q(str(copy) + '/scripts/ecc.js')} uninstall --target {target}"]


def _hooks_consent(clone: Path, man_rows, d: dict, profile: str, target: str) -> dict:
    """f4_19 (AMENDMENT_29 item 2, Q2 RUN §6.1, sentinel26-1; HA10, U-ab96aecc1f56): a profile that selects ECC's
    hooks-runtime module needs the user's hook decision, or ECC's installer refuses the plain command (ECC's consent
    rule, scripts/lib/install/hook-consent.js assertHookConsentReady, read as text at 4adeee67). swarmer-ecc 1.0
    supports `--no-hooks` only. Its write set is the disclosure's without what ECC's own rule drops
    (isHookRuntimeOperation: every operation of hooks-runtime, every hooks/ source, every settings hooks merge)."""
    import ecc_disclose as X
    if "hooks-runtime" not in d.get("modules", []):
        return {}
    sel, _ = X.modules_of(clone, profile, target, manifest_rows=man_rows)
    root = next((w[:-len("/ecc/install-state.json")] for w in d["write_set"] if w.endswith("/ecc/install-state.json")), "")
    hooks_dst, other_dst = set(), set()
    for m in sel:
        for p in m.get("paths", []):
            for r in man_rows:
                if r["path"] == p or r["path"].startswith(p.rstrip("/") + "/"):
                    dq = X.destination(r["path"], target, m["id"])
                    if dq is None:
                        continue
                    if m["id"] == "hooks-runtime" or r["path"].startswith("hooks/") or dq.endswith("hooks.json"):
                        hooks_dst.add(root + "/" + dq)
                    else:
                        other_dst.add(root + "/" + dq)
    if target == "claude-project":
        hooks_dst |= {root + "/scripts/hooks/package.json", root + "/scripts/lib/package.json"}
    gone = sorted((hooks_dst - other_dst) & set(d["write_set"]))
    ws = [w for w in d["write_set"] if w not in set(gone)]
    return {"consent": "this profile selects ECC's hooks-runtime: ECC's installer refuses ./install.sh --profile "
                       f"{profile} --target {target} until the user decides about hooks (its consent rule, "
                       "scripts/lib/install/hook-consent.js; the dry run only warns)",
            "supported": f"<copy>/install.sh --profile {profile} --target {target} --no-hooks",
            "no_hooks_write_set": len(ws), "no_hooks_not_written": gone,
            # f4_20 (AMENDMENT_31 item 4, Q2 proposal 3): a bound, not the count written
            "no_hooks_write_set_bound": "at most",
            "no_hooks_write_set_note": f"at most {len(ws)} paths: ECC writes fewer, never more (Q2, f5_27: 11 fewer on "
                                       "each target, the scripts/lib files of commands-core that hooks-runtime's copy "
                                       "shadows and its consent rule then drops); the disclosure's write set holds every "
                                       "one it writes",
            "no_hooks_settings": "includeCoAuthoredBy: false (only when no attribution preference is set); no hooks key "
                                 "(ECC drops every settings hooks merge, config-health's included)",
            "no_hooks_hook_items": f"the {sum(1 for i in d['items'] if i['kind'] == 'hook')} hook items of the disclosure "
                                   "are not installed",
            "not_supported": "--enable-hooks: not supported by swarmer-ecc 1.0, which is verified without ECC's hook "
                             "runtime (HA10, U-ab96aecc1f56)",
            "verified": "the --no-hooks write set is derived from ECC's rule read as text; one Q2 sandbox run on the final "
                        "pin shows it (AMENDMENT_29)"}


def _roots(state: Path, ctx: dict, target: str) -> "list[Path]":
    """The write set's roots: the target's harness folder and the project files ECC's installer may write."""
    import ecc_bridge as B
    project = Path(ctx.get("root", ".")); home = _home(ctx)
    # f4_3 K-011 (V2 Q1): the folder ECC's installer writes, CLAUDE_CONFIG_DIR included, the same one the bridge reads;
    # a value swarmer cannot place raises ConfigDirRefused, and snapshot and restore refuse by name (exit 2)
    base = B.claude_dir(home, _env(ctx)) if target == "claude" else project / ".claude"
    # f4_4 K-026 (V2 Q1): a harness folder that is a symlink (stow, chezmoi: ~/.claude → ~/dotfiles/claude) is resolved,
    # so the scan sees the folder ECC's installer writes through the link; the store records the resolved root
    # (ROOTS.json) and a later step whose root resolves elsewhere is refused by name (ecc.py _same_roots)
    base = Path(os.path.realpath(base))
    # debugger f4_3 D5 (A2): a harness folder that is HOME or holds it (CLAUDE_CONFIG_DIR=~ or /) would snapshot the
    # whole home into the store: refused by name. f4_4 K-026 (V2 Q2): compared after realpath, normcase and casefold
    # (a link to HOME, /Users/U against /Users/u on a case-insensitive volume), and by inode against HOME and each
    # folder above it, so no spelling of HOME passes
    if _holds_home(home, base):
        raise B.ConfigDirRefused(f"the harness folder {base} is HOME or holds it: set CLAUDE_CONFIG_DIR to a folder of its own")
    rts = [base, project / ".mcp.json", project / "AGENTS.md", project / "CLAUDE.md"]
    # f4_6 sicurezza-difensiva-2 (M13): ECC writes its state store at HOME/.claude/ecc/state.db for every target; when
    # that folder is not under the harness folder (claude-project, or CLAUDE_CONFIG_DIR elsewhere) it is a root too
    eccd = Path(os.path.realpath(Path(home) / ".claude")) / "ecc"
    if not str(eccd).startswith(str(base).rstrip(os.sep) + os.sep):
        rts.append(eccd)
    return rts


def _holds_home(home, base) -> bool:
    """f4_4 K-026: True when the folder base is HOME or one of the folders above it, under any spelling."""
    canon = lambda x: os.path.normcase(os.path.realpath(x)).casefold().rstrip(os.sep) or os.sep
    h, b = canon(home), canon(base)
    if h == b or h.startswith(b.rstrip(os.sep) + os.sep) or b == os.sep:
        return True
    try:
        bs = os.stat(base)
    except OSError:         # a folder that does not exist yet holds nothing
        return False
    cur = os.path.realpath(home)
    while True:
        try:
            st = os.stat(cur)
            if (st.st_dev, st.st_ino) == (bs.st_dev, bs.st_ino):
                return True
        except OSError:
            pass
        up = os.path.dirname(cur)
        if up == cur:
            return False
        cur = up


def _keep(d: dict) -> set:
    """f4_4 K-027: the top-level names under the harness folder that the disclosure's write set names (its
    install-state path gives the root); ecc_state.KEEP is added to them in the scan."""
    ws = d.get("write_set", [])
    root = next((w[:-len("/ecc/install-state.json")] for w in ws if w.endswith("/ecc/install-state.json")), None)
    return {w[len(root) + 1:].split("/", 1)[0] for w in ws if root and w.startswith(root + "/")}


def _same_roots(store: Path, rts, first: bool):
    """f4_4 K-026: the snapshot writes ROOTS.json (the resolved roots); every later step must resolve to the same
    roots, else it is refused by name (a retargeted symlink would make restore act on another folder)."""
    want = [str(r) for r in rts]
    f = store / "ROOTS.json"
    if first:
        return want
    if not f.is_file():
        raise _refused("no ROOTS.json in the store: snapshot again with this version of swarmer-ecc")
    try:        # debugger f4_4 F7 (A04): an edited ROOTS.json is refused by name, never a traceback
        have = json.loads(f.read_text(encoding="utf-8"))
    except ValueError:
        have = None
    if not (isinstance(have, list) and have and all(isinstance(x, str) for x in have)):
        raise _refused("ROOTS.json in the store is not a list of folders (it was edited): snapshot again")
    if have != want:
        raise _refused(f"the write set now resolves to {want[0]}, the snapshot was of {have[0]}: the harness folder "
                        "or its symlink changed; put it back, or snapshot again")
    return want


def _refused(msg):
    import ecc_bridge as B
    return B.ConfigDirRefused(msg)


def _store(state: Path):
    p = state / "DISCLOSURE.json"
    if not p.is_file():
        raise Usage("no disclosure: ecc install --plan --from DIR first")
    try:        # debugger f4_4 F7 (same class): a DISCLOSURE.json that does not parse is said, never a traceback
        d = json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        d = None
    if not (isinstance(d, dict) and isinstance(d.get("sha256"), str) and len(d["sha256"]) == 64
            and all(x in "0123456789abcdef" for x in d["sha256"]) and "target" in d):
        raise Usage("DISCLOSURE.json does not parse or has no sha256 and target: ecc install --plan again")
    return state / "state" / d["sha256"][:12], d


# f4_19 (AMENDMENT_30 item 14, affidabilita-3-P3): the store records the sha256 of the files every later step reads, in
# the form `sha256sum -c` reads; a later step refuses a recorded file whose bytes differ, by name, before it reads it
STORE_SUM = "STORE_SHA256.txt"
STORE_FILES = ("SNAPSHOT.tsv", "ROOTS.json", "POST.tsv", "U0.tsv")
# f4_19 (AMENDMENT_30 item 15, U-8a4eb59a2937): the install interval, from `ecc snapshot` (the last point before ECC's
# installer could run) through `ecc record-install` to `ecc restore --yes`, which closes it
INTERVAL = "INTERVAL.json"
# f4_19 (AMENDMENT_29 item 9; security: no adversary, the user's own `git add -A`; boundary: HOME configuration → the
# project's repository): the store holds plaintext copies of the user's files, so git ignores it
GITIGNORE = "# swarmer-ecc: the snapshot store holds plaintext copies of your settings; never commit it\n*\n"


def _now() -> str:
    import datetime
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def _store_record(store: Path) -> dict:
    """{file: sha256} from STORE_SHA256.txt ({} when there is none: a store of an earlier version); a record that does
    not parse is refused by name. f4_19 revision RV5 (avversario I1, debugger D4's second half): a store with an
    INTERVAL.json was written by this version, which writes the record first, so a missing record there is refused."""
    import ecc_state as S
    f = store / STORE_SUM
    if not f.is_file():
        if os.path.lexists(store / INTERVAL):
            raise S.StateRefused(f"{f} is missing, but {INTERVAL} shows that this version of swarmer-ecc wrote the store "
                                 "and its record: the store was changed after the step that wrote it; put the file back, "
                                 "or start again from ecc snapshot (after ECC's install, the snapshot of the state before "
                                 "it is lost and restore cannot run; ECC's own uninstaller still can)")
        return {}
    rec = {}
    try:
        lines = f.read_text(encoding="utf-8").split("\n")
    except (OSError, ValueError):
        lines = ["?"]
    for l in lines[:-1] if lines and lines[-1] == "" else lines + ["?"]:
        m = re.fullmatch(r"([0-9a-f]{64})  (" + "|".join(re.escape(n) for n in STORE_FILES) + ")", l)
        if not m or m.group(2) in rec:
            raise S.StateRefused(f"{f} does not parse (it was edited): snapshot again")
        rec[m.group(2)] = m.group(1)
    if not rec:         # swarmer-ecc never writes an empty record
        raise S.StateRefused(f"{f} is empty (it was edited): snapshot again")
    return rec


def _store_check(store: Path) -> dict:
    """The recorded files, each hashed before any step reads it: a difference is refused by name (exit 2)."""
    import ecc_state as S, ecc_util as U
    rec = _store_record(store)
    for n, h in rec.items():
        p = store / n
        have = U.sha256_file(p) if p.is_file() else "absent"
        if have != h:
            raise S.StateRefused(f"{p}: its sha256 is {have[:12]}, {STORE_SUM} records {h[:12]}: the store was changed "
                                 "after the step that wrote it; put the file back, or start again from ecc snapshot")
    return {"verified": sorted(rec), "unrecorded": [n for n in STORE_FILES if n not in rec and (store / n).is_file()]}


def _store_write(store: Path, rec: dict) -> None:
    import ecc_util as U
    U.write_text(store / STORE_SUM, "".join(f"{rec[n]}  {n}\n" for n in STORE_FILES if n in rec))


ADOPT_FILES = ("SNAPSHOT.tsv", "ROOTS.json", "POST.tsv")


def _adopt(store: Path) -> list:
    """swarmer-ecc 1.0.1 (DESIGN_REVIEW_1_0_1 §3 A, U-bed601cbcbb1 (a), RUN proposal 2): a store an earlier swarmer-ecc wrote
    (912ba348: no STORE_SHA256.txt, or one that holds U0.tsv only) gets the sha256 of its SNAPSHOT.tsv, ROOTS.json and
    POST.tsv recorded by the first 1.0.1 step that reads it, and printed, so the user can compare them with a value they
    recorded earlier; every later step then refuses a changed one by name. It guards the rest of the interval, not the
    time before. Never for a store whose INTERVAL.json holds an opening (round 19 and later record at write time, so a
    missing entry there is a change, refused by name), nor for a record that does not parse (refused by the next step)."""
    import ecc_state as S, ecc_util as U
    if store.is_symlink() or not (store / "SNAPSHOT.tsv").is_file() or "snapshot" in _read_interval(store):
        return []
    try:
        rec = _store_record(store)
    except S.StateRefused:
        return []
    new = [n for n in ADOPT_FILES if n not in rec and (store / n).is_file() and not (store / n).is_symlink()]
    if not new:
        return []
    for n in new:
        rec[n] = U.sha256_file(store / n)
    _store_write(store, rec)
    return [{"store": store.name, "file": n, "sha256": rec[n], "recorded_in": str(store / STORE_SUM)} for n in new]


def _adopt_stores(state: Path) -> list:
    """_adopt over every store of the project (status, ledger --from, affected --seed)."""
    sd = state / "state"; got = []
    for s in sorted(p for p in sd.iterdir() if p.is_dir() and not p.is_symlink()) if sd.is_dir() and not sd.is_symlink() else []:
        got += _adopt(s)
    return got


def _read_interval(store: Path) -> dict:
    """The store's INTERVAL.json as {snapshot, record_install, restore} (strings only); {} when absent or unreadable."""
    f = store / INTERVAL
    try:
        iv = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except (OSError, ValueError):
        iv = {}
    return {k: v for k, v in iv.items() if k in IV_KEYS and isinstance(v, str)} if isinstance(iv, dict) else {}


def _interval(state: Path, store: Path, key: str, target: str) -> dict:
    """Adds `key: now` to the store's INTERVAL.json (written by rename); a snapshot starts a new interval. f4_20 (AMENDMENT_31
    item 1, V2 vm-19-3): each step also appends its row to the interval history (INTERVALS.tsv), which no later step
    rewrites; an interval INTERVAL.json holds that the history lacks (a store of round 19's pin) is put there first. A
    store with no opening at all (an earlier version's, as the lab's a5f96d817a21) is seeded first, as `ecc affected
    --seed` seeds it, so a record-install or a restore typed before --seed keeps the interval (item 7)."""
    with _hist_lock(state):     # f4_20 revision RV2: the read, the decision and the writes under one lock
        return _interval_locked(state, store, key, target)


def _interval_locked(state: Path, store: Path, key: str, target: str) -> dict:
    import ecc_util as U
    iv = _read_interval(store)
    hist = _history_rows(state)[0]
    have = {(r["store"], r["event"], r["time"]) for r in hist}
    old = [(k, iv[k]) for k in IV_KEYS if k in iv and (store.name, k, iv[k]) not in have] if "snapshot" in iv else []
    if old and (store.name, "snapshot", iv["snapshot"]) not in have:
        _history(state, [(t, k, store.name, target, "from INTERVAL.json") for k, t in old])
    seeded = []
    if key != "snapshot" and "snapshot" not in iv and (store / "SNAPSHOT.tsv").is_file() \
            and not any(r["store"] == store.name and r["event"] == "snapshot" for r in hist):
        seeded = [(_mtime(store / "SNAPSHOT.tsv"), "snapshot", store.name, target, "seeded: the mtime of SNAPSHOT.tsv")]
        if key == "restore" and "record_install" not in iv and (store / "POST.tsv").is_file():
            seeded.append((_mtime(store / "POST.tsv"), "record_install", store.name, target, "seeded: the mtime of POST.tsv"))
        _history(state, seeded)
    iv = {} if key == "snapshot" else iv
    iv[key] = _now()
    U.write_text(store / INTERVAL, U.jdump(iv))
    _history(state, [(iv[key], key, store.name, target, "recorded")])
    return dict(iv, seeded=[{"event": r[1], "time": r[0], "how": r[4]} for r in seeded]) if seeded else iv


# f4_20 (AMENDMENT_31 item 1, V2 vm-19-3 proposal 3): the install intervals of every store, append-only, beside the stores
# (<state>/ecc/INTERVALS.tsv), so a second `ecc snapshot` on the same store and the deletion of the store the guide asks
# for keep every past interval; each write keeps the old bytes as they are and adds rows after them, by rename
INTERVALS = "INTERVALS.tsv"
IV_KEYS = ("snapshot", "record_install", "restore")
IV_HEAD = "time\tevent\tstore\ttarget\thow\n"


class _hist_lock:
    """f4_20 revision RV2 (debugger D2, avversario N8): one writer of the interval history at a time. An exclusive flock
    on ecc's state folder, held from the history's read to its rename; re-entrant inside one process (a nested use holds
    the lock already), released when the folder's descriptor is closed, so a killed process leaves no stale lock."""
    depth = 0; fd = None

    def __init__(self, state: Path):
        self.state = state

    def __enter__(self):
        if _hist_lock.depth == 0:
            import fcntl
            self.state.mkdir(parents=True, exist_ok=True)
            fd = os.open(self.state, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX)
            except BaseException:
                os.close(fd); raise
            _hist_lock.fd = fd
        _hist_lock.depth += 1
        return self

    def __exit__(self, *exc):
        _hist_lock.depth -= 1
        if _hist_lock.depth == 0 and _hist_lock.fd is not None:
            os.close(_hist_lock.fd); _hist_lock.fd = None
        return False


def _hist_read(f: Path) -> bytes:
    try:
        return f.read_bytes()
    except OSError as e:        # f4_20 revision RV1 (debugger D1, avversario N11a): never a traceback
        raise Usage(f"{f} cannot be read: {e.strerror}. It is the install-interval history that ecc affected reads; give "
                    "it back its read and write permission, for example chmod u+rw on it, then run the command again") from None


def _history(state: Path, rows) -> None:
    with _hist_lock(state):
        _history_locked(state, rows)


def _history_locked(state: Path, rows) -> None:
    import ecc_util as U
    f = state / INTERVALS
    old = _hist_read(f) if f.is_file() else b""
    if not old:
        old = IV_HEAD.encode()
    elif not old.endswith(b"\n"):
        old += b"\n"
    add = "".join("\t".join(re.sub(r"[\t\n\r]", " ", str(c)) for c in r) + "\n" for r in rows)
    U.write_bytes(f, old + add.encode("utf-8"))


def _history_rows(state: Path):
    """(rows, unreadable): the history's rows in order, each {time, event, store, target, how}; a line that is not a row
    (a cut write, a hand edit) is listed by its number and never read as an interval."""
    import datetime
    f = state / INTERVALS
    if not f.is_file():
        return [], []
    lines = _hist_read(f).decode("utf-8", errors="replace").split("\n")
    rows, bad = [], []
    for i, l in enumerate(lines[1:], 2):
        if not l:
            continue
        c = l.split("\t")
        try:
            ok = len(c) == 5 and c[1] in IV_KEYS and re.fullmatch(r"[0-9a-f]{12}", c[2]) is not None \
                and datetime.datetime.fromisoformat(c[0]).tzinfo is not None
        except ValueError:
            ok = False
        if ok:
            rows.append(dict(zip(("time", "event", "store", "target", "how"), c), line=i))
        else:
            bad.append(f"{f}:{i}")
    if lines[0] + "\n" != IV_HEAD:
        bad.insert(0, f"{f}:1")
    return rows, bad


def _time(s):
    """A time with its offset, or None (1.0.1: the reader never trusts a value it cannot parse)."""
    import datetime
    try:
        t = datetime.datetime.fromisoformat(s) if isinstance(s, str) else None
    except ValueError:
        t = None
    return t if t is not None and t.tzinfo is not None else None


def _judge(iv: dict, chain, later, now, where: str, bad: list, force: str = "") -> None:
    """swarmer-ecc 1.0.1 (DESIGN_REVIEW_1_0_1 §2, U-e04828401d10, U-2ffe64fd432d (a)): the conservative reader of one
    interval. chain: its times in the order the steps write them (the opening, each record-install, the close), as
    strings; later: the `restore` rows of its store written after its close (and before the store's next snapshot).
    - well-formed: every time parses and opening ≤ record-install ≤ close ≤ now: read as recorded;
    - suspect (a time that does not parse, a reversed order, a time in the future): read as open from the earliest time
      it records to now, and named in `unreadable` with the reason, so `affected` can only list more (the safe side);
    - settled: a suspect interval closes at a later `restore` row whose time parses, is ≤ now and ≥ every other time of
      the interval (§2 point 3 as written, AMENDMENT_35 item 1, D7/K-121): a restore earlier than a recorded time, a
      future one included, leaves it suspect, so it over-lists until that time passes, and it is named.
    Sets iv["t"] = (from, to) when some time parses; the history keeps every row as it is (append-only evidence).
    1.0.1 revision (avversario D1): a closed suspect interval not settled reads to now or to its latest time, whichever is
    later, so a time in the future (a clock that was ahead) never shortens the envelope. (D2): force names a reason the
    rows alone do not show (rows of a store with no readable opening row before them; AMENDMENT_35 item 3, D8: a
    record_install row after its store's interval closed), which makes the interval suspect. AMENDMENT_35 item 2 (D6): a
    suspect interval with no close reads from its earliest time with no end: its latest time is not an end."""
    ts = [_time(x) for x in chain]
    ok = [t for t in ts if t is not None]
    why = [w for w, c in (("a time that does not parse", len(ok) < len(ts)), ("a time in the future", any(t > now for t in ok)),
                          ("a reversed order", any(a > b for a, b in zip(ok, ok[1:])))) if c]
    if force:
        why.insert(0, force)
    if not why:
        iv["t"] = (ok[0], ok[-1] if iv.get("closes") else now)
        return
    if not ok:
        iv["why"] = "its times do not parse: give --since T"
        bad.append(f"{where}: the install interval of the store {iv['store']} has no time that parses ({', '.join(why)}): "
                   "not read; ecc affected --since T --until T gives the interval you know")
        return
    import datetime
    no_end = datetime.datetime.max.replace(tzinfo=datetime.timezone.utc)     # round 22 (AMENDMENT_35 item 2, D6)
    t0 = min(ok); t1 = None
    for r in later:
        tr = _time(r.get("time"))
        if tr is not None and tr <= now and tr >= max(ok):
            t1 = tr; iv["settled_by"] = f"the restore of {r['time']}" + (f" ({where.split(':', 1)[0]}:{r['line']})"
                                                                         if r.get("line") else ""); break
    iv["suspect"] = "; ".join(why)
    end = t1 or (max([now] + ok) if iv.get("closes") else no_end)
    iv["reads"] = {"from": t0.isoformat(), "to": t1.isoformat() if t1 else "no end" if end == no_end else "now" if end == now
                   else end.isoformat()}
    iv["t"] = (t0, end)
    bad.append(f"{where}: the install interval of the store {iv['store']} is suspect ({'; '.join(why)}): read as open from "
               f"{t0.isoformat()} " + (f"to {t1.isoformat()}, where a later restore settles it" if t1 else
                                       "with no end, since it records no close" if end == no_end else "to now" if end == now
                                       else f"to {end.isoformat()}, its latest time, which is after now"))


def _intervals(state: Path, now=None):
    """(intervals, unreadable): every install interval this project's stores record. From the history: each `snapshot` row
    opens one, the later `record_install` and `restore` rows of that store complete its latest; a store's interval still
    open at that store's next `snapshot` row closes there (the next one opens at the same instant, so no time between is
    left out, vm-19-4's snapshot typed after the install included). Then each store's
    INTERVAL.json whose opening the history lacks (round 19's pin). Then every store with a SNAPSHOT.tsv and no interval
    at all is named (`unseeded`: written by an earlier swarmer-ecc), with the step that records it.
    1.0.1: each interval is then read by `_judge` (well-formed / suspect / settled), which sets its envelope "t"."""
    import datetime
    now = now or datetime.datetime.now().astimezone()
    rows, bad = _history_rows(state)
    f = state / INTERVALS
    ivs, last, orph = [], {}, {}
    for r in rows:
        if r["event"] == "snapshot":
            orph.pop(r["store"], None)
            prev = last.get(r["store"])
            if prev is not None and prev["closes"] is None:
                prev["closes"], prev["closed_by"] = r["time"], "the next ecc snapshot of the store"
                prev["_chain"].append(r)
            last[r["store"]] = iv = {"source": "history", "store": r["store"], "target": r["target"], "opens": r["time"],
                                     "record_install": None, "closes": None, "how": r["how"], "_chain": [r], "_later": []}
            ivs.append(iv)
        elif r["store"] in last and last[r["store"]]["closes"] is None:
            last[r["store"]]["record_install" if r["event"] == "record_install" else "closes"] = r["time"]
            last[r["store"]]["_chain"].append(r)
        elif r["store"] in last and r["event"] == "restore":
            last[r["store"]]["_later"].append(r)
        elif r["store"] in last:
            # 1.0.1 revision of round 22 (AMENDMENT_35 item 3, D8): a record_install row after its store's interval closed
            # opens a suspect interval, named in `unreadable`, never dropped (§2 point 2); its later rows complete it
            last[r["store"]] = iv = {"source": "history", "store": r["store"], "target": r["target"], "opens": None,
                                     "record_install": r["time"], "closes": None, "how": r["how"], "_chain": [r],
                                     "_later": [], "_force": "a record_install row after its store's interval closed"}
            ivs.append(iv)
        elif r["store"] not in last:
            # 1.0.1 revision (avversario D2): the rows of a store with no readable opening row before them (its snapshot
            # row did not parse, or was typed without its offset) are one suspect interval, never dropped (§2 point 2)
            iv = orph.get(r["store"])
            if iv is None:
                orph[r["store"]] = iv = {"source": "history", "store": r["store"], "target": r["target"], "opens": None,
                                         "record_install": None, "closes": None, "how": r["how"], "_chain": [], "_later": [],
                                         "_force": "no readable opening row before it"}
                ivs.append(iv)
            iv["record_install" if r["event"] == "record_install" else "closes"] = r["time"]
            iv["_chain"].append(r)
    for iv in ivs:
        ch = iv.pop("_chain")
        _judge(iv, [r["time"] for r in ch], iv.pop("_later"), now, f"{f}:{','.join(str(r['line']) for r in ch)}", bad,
               iv.pop("_force", ""))
    sd = state / "state"
    for s in sorted(p for p in sd.iterdir() if p.is_dir() and not p.is_symlink()) if sd.is_dir() else []:
        iv = _read_interval(s)
        if iv.get("snapshot") and not any(x["store"] == s.name and x["opens"] == iv["snapshot"] for x in ivs):
            ivs.append({"source": "recorded", "store": s.name, "opens": iv["snapshot"],
                        "record_install": iv.get("record_install"), "closes": iv.get("restore")})
            _judge(ivs[-1], [iv[k] for k in IV_KEYS if iv.get(k)], [], now, str(s / INTERVAL), bad)
        elif not iv.get("snapshot") and (s / "SNAPSHOT.tsv").is_file() and not any(x["store"] == s.name for x in ivs):
            ivs.append({"source": "unseeded", "store": s.name,
                        "why": "the store records no install interval (written by an earlier swarmer-ecc)",
                        "next": f"ecc affected --seed {s.name} records it from the store's own file times; or give the "
                                "opening you know: ecc affected --seed " + s.name + " --since T"})
    return ivs, bad


def _mtime(p: Path):
    import datetime
    return datetime.datetime.fromtimestamp(p.stat().st_mtime).astimezone().isoformat(timespec="seconds")


def _gitignore(store: Path) -> str:
    """The store's parent folder (<state>/ecc/state/) gets a .gitignore holding «*» when it has none."""
    import ecc_util as U
    g = store.parent / ".gitignore"
    if not g.exists():
        U.write_text(g, GITIGNORE)
    ign = g.is_file() and "*" in g.read_text(encoding="utf-8", errors="replace").splitlines()
    return (f"ignored by git ({g} holds «*»)" if ign else f"not ignored by git ({g} is not swarmer-ecc's)") + \
        ": never commit the store, it holds plaintext copies of your settings"


def _ignore_store(state: Path) -> None:
    """1.0.1 (DESIGN_REVIEW_1_0_1 §3 B, V2 proposal 4, ha-20-3): `affected` and `affected --seed` write the stores'
    .gitignore when it is missing (a store of an earlier swarmer-ecc, as 912ba348's, has none); a folder that takes no new
    file is left as it is here (the command still answers; `ecc snapshot` names it)."""
    sd = state / "state"
    if sd.is_dir() and not sd.is_symlink() and not os.path.lexists(sd / ".gitignore") and \
            any(p.is_dir() for p in sd.iterdir()):
        try:
            _gitignore(next(p for p in sorted(sd.iterdir()) if p.is_dir()))
        except OSError:
            pass


# 1.0.1 (DESIGN_REVIEW_1_0_1 §3 E, P20-4): swarmer's gates begin with {"phase": …, "time": …}; a gate larger than GATE_WHOLE
# is read by its head (the two keys) and its last byte (a gate cut by an interrupted write does not end with «}»), not
# parsed whole: the lab's 11 such gates hold 86.9 MB of fingerprints that affected never reads. Any other shape, or a
# "time" key repeated in the head, falls back to the whole parse, so the result is the same on every gate swarmer writes.
GATE_WHOLE = 262144
GATE_HEAD = re.compile(rb'\A\{\s*"phase"\s*:\s*("(?:[^"\\]|\\.)*"|null)\s*,\s*"time"\s*:\s*("(?:[^"\\]|\\.)*")\s*[,}]')


def _gate_head(g: Path) -> dict:
    with open(g, "rb") as fh:
        size = os.fstat(fh.fileno()).st_size
        if size > GATE_WHOLE:
            head = fh.read(4096); m = GATE_HEAD.match(head)
            fh.seek(max(size - 64, 0)); tail = fh.read().rstrip()
            # 1.0.1 revision (avversario D5): swarmer writes its gates indented (convene.json_bytes, indent=1), where the
            # only «}» at the start of a line is the last one; a gate cut after an inner «}» ends «\n  }» and takes the
            # whole parse, which names it. A gate not in that form takes the whole parse too.
            if m and head.startswith(b"{\n") and tail.endswith(b"\n}") and head.count(b'"time"') == 1:
                return {"phase": json.loads(m.group(1)), "time": json.loads(m.group(2))}
            fh.seek(0)
        return json.loads(fh.read().decode("utf-8"))


def _elsewhere(state: Path, store: Path) -> str:
    """f4_20 (AMENDMENT_31 item 2, V2 vm-19-4): the other stores that hold an install (a POST.tsv), named with the step
    that makes this plan's store theirs again; "" when there is none."""
    sd = state / "state"; hold = []
    for s in sorted(p for p in sd.iterdir() if p.is_dir() and not p.is_symlink()) if sd.is_dir() else []:
        if s != store and (s / "POST.tsv").is_file():
            try:
                r = json.loads((s / "ROOTS.json").read_text(encoding="utf-8"))[0]
            except (OSError, ValueError, IndexError, KeyError, TypeError):
                r = "?"
            hold.append(f"{s.name} (harness folder {r})")
    if not hold:
        return ""
    return (f"; the install is recorded in the store {', '.join(hold)}, not in this plan's store {store.name}: ecc install "
            "--plan was run again with another profile or target. ecc install --plan --from DIR with the profile and target "
            "of that install writes its plan again (its sha256 begins with the store's name), then this command again")


def cmd_snap(state, ctx, a, name) -> int:
    import ecc_state as S, ecc_util as U
    store, d = _store(state)
    if name != "U0.tsv":
        _history_rows(state)        # f4_20 revision RV1 (debugger D1): an unreadable history stops the step before it writes
    if name != "SNAPSHOT.tsv" and not (store / "SNAPSHOT.tsv").is_file():
        raise Usage("no snapshot: ecc snapshot before the install" + _elsewhere(state, store))
    import ecc_bridge as B
    found = {}
    adopted, chk = [], None
    try:
        adopted = [] if name == "SNAPSHOT.tsv" else _adopt(store)        # 1.0.1 (§3 A): an earlier version's store
        rec = {} if name == "SNAPSHOT.tsv" else _store_record(store)
        chk = None if name == "SNAPSHOT.tsv" else _store_check(store)       # f4_19 item 14: before ROOTS.json is read
        if name == "U0.tsv":    # f4_20 (AMENDMENT_31 item 3, N2): the files restore needs are read before the step speaks
            S.load(store, "SNAPSHOT.tsv")
            if (store / "POST.tsv").is_file():
                S.load(store, "POST.tsv")
        if name == "SNAPSHOT.tsv":      # f4_20 (AMENDMENT_31 item 2, V2 vm-19-4): an ECC already installed is said
            _a, pin, man = _pin(state)
            det = B.detect(_home(ctx), Path(ctx.get("root", ".")), pin, man, env=_env(ctx))
            if det["state"] != "absent":
                found = {"ecc_found": det["state"],
                         "warning": f"ECC is already installed, ecc status reads it as {det['state']}: this snapshot takes ECC's "
                                    "files as yours, so restore would keep them, and the install interval opens after the "
                                    "install. If ECC's installer ran after your last ecc snapshot, that snapshot holds the "
                                    "state before it: run ecc record-install instead of ecc snapshot"
                                    + _elsewhere(state, store)}
        rts = _roots(state, ctx, d["target"]); want = _same_roots(store, rts, name == "SNAPSHOT.tsv")
        snap = S.scan(rts, harness=rts[0], keep=_keep(d))
        out_links = S.links_out(snap, rts) if name == "SNAPSHOT.tsv" else []
        if out_links:       # debugger f4_4 F5 (A01): ECC would write through it where no later scan looks
            raise S.StateRefused(f"{out_links[0]} is a symlink to {os.path.realpath(out_links[0])}, outside the write set: "
                                 "ECC's installer would write through it and restore could not see it; replace the link "
                                 "by the folder or file it points to, then snapshot again")
        hl = S.hard_links(snap) if name == "SNAPSHOT.tsv" else []
        if hl:              # f4_5 K-032 (AMENDMENT_6 D2): a hard link is refused like a symlink, before any write
            raise S.hard_link_refusal(hl, "the snapshot")
        before = S.load(store, "SNAPSHOT.tsv") if name == "POST.tsv" else None
        sha = S.save(store, name, snap)
        rec[name] = sha
        if name == "SNAPSHOT.tsv":      # f4_4 K-026: the resolved roots the later steps must match
            rec["ROOTS.json"] = U.write_text(store / "ROOTS.json", U.jdump(want))
        _store_write(store, rec)        # f4_19 item 14: the sha256 of every file this step wrote, by rename
    except (S.StateRefused, B.ConfigDirRefused) as e:
        out({"snapshot": "refused", "why": str(e), "written": 0, **({"store_recorded": adopted} if adopted else {}),
             **({"store_record": chk} if chk else {})}); return 2      # 1.0.1: what was verified before the refusal
    except ValueError as e:     # f4_19 (AMENDMENT_29 item 5, avversario-18-8): a cut store file names the step that repairs
        raise Usage(_store_unreadable(store, e)) from None
    res = {"store": str(store), "file": name, "sha256": sha, "paths": len(snap), "recorded_in": STORE_SUM,
           "store_git": _gitignore(store)}
    if chk is not None:
        res["store_record"] = chk
    if adopted:
        res["store_recorded"] = adopted
    res.update(found)
    if name == "SNAPSHOT.tsv":
        res["premise"] = _window(d["target"])   # f4_20 (AMENDMENT_31 item 2, K-120); 1.0.1 ha-20-2
    if name in ("SNAPSHOT.tsv", "POST.tsv"):        # f4_19 item 15: the interval opens at the snapshot
        res["interval"] = _interval(state, store, "snapshot" if name == "SNAPSHOT.tsv" else "record_install", d["target"])
    if name == "POST.tsv":      # f4_19 (AMENDMENT_29 item 3, Q2 RUN §6.2): a refused or absent install is said
        changed = sum(1 for p in set(before) | {p for p in snap} if before.get(p) != (snap[p][:3] if p in snap else None))
        res["changed_paths"] = changed
        if not changed:
            res["installed"] = "nothing"
            res["why"] = ("POST.tsv equals SNAPSHOT.tsv: no path under the roots changed since ecc snapshot, so ECC's "
                          "installer was refused, failed or was not run")
            res["next"] = "run ECC's official command, which ecc install --plan names, then ecc record-install again"
    if name == "U0.tsv":
        # f4_19 (AMENDMENT_30 item 14, affidabilita-3-P4): `uninstall --plan` runs nothing of ECC and writes U0.tsv
        res["wrote"] = (f"{store / name}: the state right before ECC's uninstall; ecc uninstall --plan writes it and "
                        "runs nothing, so take it right before ECC's uninstall")
        # 1.0.1 (§3 C, R2 of the first self-check): only the absolute path is printed; the disclosure's relative
        # `node scripts/ecc.js …` (official_uninstall in DISCLOSURE.json, unchanged) works only inside the copy
        # f4_19 (AMENDMENT_30 item 14, affidabilita-3-P2): typed in the project folder with the copy's absolute path
        proj = Path(os.path.abspath(str(ctx.get("root", "."))))
        copy = os.path.abspath(str(a.src)).rstrip(os.sep) + "_run" if a.src else "COPY"
        res["type_in_project"] = _uninstall_steps(proj, copy, d["target"])
        if not a.src:
            res["copy"] = ("COPY: the absolute path of the copy you installed from, which ecc install --plan --from DIR "
                           "names DIR_run and ecc uninstall --plan --from DIR prints")
        res["next"] = ("run ECC's uninstall now, nothing in between (dry run first), then ecc restore, then ecc restore "
                       "--yes; only ECC's uninstaller may change the roots between this step and the restore")
    out(res)
    return 0


def cmd_restore(state, ctx, a) -> int:
    import ecc_state as S
    store, d = _store(state)
    for n in ("SNAPSHOT.tsv", "POST.tsv", "U0.tsv"):
        if not (store / n).is_file():
            raise Usage(f"no {n}: ecc snapshot, ecc record-install and ecc uninstall --plan come first"
                        + _elsewhere(state, store))
    import ecc_bridge as B
    if a.yes:
        _history_rows(state)        # f4_20 revision RV1 (debugger D1): read before the restore writes anything
    adopted, chk = [], None
    try:
        adopted = _adopt(store)         # 1.0.1 (§3 A): an earlier version's store, recorded before it is checked
        chk = _store_check(store)       # f4_19 item 14: SNAPSHOT, ROOTS, POST and U0 as their steps wrote them
        rts = _roots(state, ctx, d["target"]); _same_roots(store, rts, False)
        rep = S.restore(store, rts, yes=a.yes, force=a.force, harness=rts[0], keep=_keep(d), ecc_keys=_ecc_keys(d))
    except (S.StateRefused, B.ConfigDirRefused) as e:
        out({"restore": "refused", "why": str(e), **({"store_recorded": adopted} if adopted else {}),
             **({"store_record": chk} if chk else {})}); return 2
    except ValueError as e:     # f4_19 item 5 (avversario-18-8)
        raise Usage(_store_unreadable(store, e)) from None
    res = {"restore": "done" if a.yes else "plan", **{k: v for k, v in rep.items() if k != "ok"}, "ok": len(rep["ok"]),
           "store_record": chk, **({"store_recorded": adopted} if adopted else {})}
    if a.yes:       # f4_19 (AMENDMENT_30 item 15): the restore closes the install interval
        res["interval"] = _interval(state, store, "restore", d["target"])
        res["store_git"] = _gitignore(store)
    out(res)
    return 2 if rep["drifted"] or rep["refused"] else 0


def _store_unreadable(store: Path, e) -> str:
    return (f"a file of the snapshot store {store} is unreadable ({type(e).__name__}: {str(e)[-120:]}): the store is "
            "written by ecc snapshot (SNAPSHOT.tsv, ROOTS.json), ecc record-install (POST.tsv) and ecc uninstall --plan "
            "(U0.tsv); ecc ledger and ecc install --plan do not repair it. Before ECC's install: ecc snapshot again. After "
            "it: the snapshot of the state before the install is lost, and restore cannot run; ECC's own uninstaller "
            "still can")


def _ecc_keys(d: dict) -> list:
    """f4_19 (AMENDMENT_29 item 4): the settings.json keys the disclosure names as ECC's (its «settings keys written»
    item: «includeCoAuthoredBy: false (…); hooks (…)»), by name; [] when it names none."""
    keys = set()
    for it in d.get("items") if isinstance(d.get("items"), list) else []:
        if isinstance(it, dict) and it.get("what") == "settings keys written" and isinstance(it.get("detail"), str):
            for part in it["detail"].split(";"):
                m = re.match(r"\s*([A-Za-z][A-Za-z0-9]*)\b", part)
                if m and m.group(1) != "none":
                    keys.add(m.group(1))
    return sorted(keys)


def cmd_affected(state, ctx, a) -> int:
    """f4_19 (AMENDMENT_30 item 15, U-8a4eb59a2937): the convenings and gates of this project's swarm that fall inside an
    ECC install interval: from `ecc snapshot` to `ecc restore --yes` (now while it is open). With --since T [--until T]
    the interval is the one given; without, every interval the stores record, past ones included (f4_20: the interval
    history INTERVALS.tsv, then INTERVAL.json, and a store with none is named). A convening is listed when it was created
    inside the interval or has a gate inside it. Exit 1 when no interval is known. It reads the convenings; it writes only
    in ecc's state: --seed appends to the history, and 1.0.1 writes a store's missing .gitignore (§3 B; 1.0.1 revision,
    avversario RP2: no longer «read only» on a store an earlier version wrote)."""
    import datetime

    def when(s, what):
        try:
            t = datetime.datetime.fromisoformat(s)
        except (TypeError, ValueError):
            t = None
        if t is None or t.tzinfo is None:
            raise Usage(f"{what} {s!r}: a time with its offset, as `date -Is` prints it (2026-12-05T17:10:27+01:00)")
        return t
    now = datetime.datetime.now().astimezone()
    if a.seed:
        return _seed(state, a, when)
    ivs, hbad = [], []
    if a.since:
        t0 = when(a.since, "--since"); t1 = when(a.until, "--until") if a.until else now
        if t1 < t0:     # f4_20 revision RV3 (debugger D3, avversario N9)
            raise Usage(f"--until {a.until or 'now'} is before --since {a.since}: an interval closes after it opens")
        ivs.append({"source": "given", "opens": a.since, "closes": a.until, "t": (t0, t1)})
    elif a.until:
        raise Usage("ecc affected --since T [--until T]")
    else:
        # f4_20 (AMENDMENT_31 items 1 and 7): the history first, then INTERVAL.json, then the stores with no interval;
        # 1.0.1 (DESIGN_REVIEW_1_0_1 §2): each read by the conservative reader, which gives its envelope "t"
        ivs, hbad = _intervals(state, now)
        _ignore_store(state)        # 1.0.1 (§3 B, V2 proposal 4): the store's .gitignore when it is missing
    known = [iv for iv in ivs if "t" in iv]
    if not known:
        out({"affected": [], "intervals": ivs, "why": "no install interval is known", "unreadable": hbad,
             "next": "ecc snapshot records one; a store of an earlier swarmer-ecc: ecc affected --seed; or give it: ecc "
                     "affected --since T [--until T]"}); return 1
    base = state.parent; rows, unread = [], list(hbad)
    # f4_20: one row per convening, its gates once each, whatever the number of intervals it falls in
    for c in sorted(base.iterdir()) if base.is_dir() else []:
        m = c / "MANIFEST.json"
        if c.is_symlink() or not c.is_dir() or not m.is_file():
            continue
        try:
            created = when(json.loads(m.read_text(encoding="utf-8")).get("created"), "created")
        except (OSError, ValueError, AttributeError, Usage):
            unread.append(str(m)); continue
        gates = []
        for g in sorted(c.glob("GATE_*.json")):
            try:
                gj = _gate_head(g); gt = when(gj.get("time"), "time")
            except (OSError, ValueError, AttributeError, Usage):
                unread.append(str(g)); continue
            gates.append((g.name, gj.get("phase"), gj.get("time"), gt))
        row = None
        for iv in known:
            t0, t1 = iv["t"]
            inside = [{"gate": n, "phase": ph, "time": ts} for n, ph, ts, gt in gates if t0 <= gt <= t1]
            if t0 <= created <= t1 or inside:
                if row is None:
                    row = {"convening": c.name, "created": created.isoformat(), "created_inside": False,
                           "interval_opens": iv["opens"], "gates": []}
                    rows.append(row)
                row["created_inside"] = row["created_inside"] or t0 <= created <= t1
                row["gates"] += [g for g in inside if g["gate"] not in {x["gate"] for x in row["gates"]}]
        if row is not None:
            row["gates"].sort(key=lambda g: g["gate"])
    for iv in ivs:
        iv.pop("t", None)
    out({"affected": rows, "convenings": len({r["convening"] for r in rows}), "gates": sum(len(r["gates"]) for r in rows),
         "intervals": ivs, "unreadable": unread, "state_folder": str(base)})
    return 0


def _seed(state: Path, a, when) -> int:
    """f4_20 (AMENDMENT_31 item 7): `ecc affected --seed [STORE] [--since T] [--until T]` records, in the interval history
    only, the interval of each store that has none (written by an earlier swarmer-ecc, as the lab's a5f96d817a21): it
    opens at --since T, or at the time SNAPSHOT.tsv was written (its mtime: `ecc snapshot` writes it once); record-install
    is the time POST.tsv was written; --until T closes it. The store itself is not touched (an INTERVAL.json there would
    make the store's missing record a refusal). Prints what it recorded, so the user can check it against their own.
    f4_20 revision: under the history's lock (RV2); an opening after its close or in the future is refused, nothing
    written (RV3); bare --seed also copies into the history an interval only INTERVAL.json holds (a store of round 19's
    pin), so deleting that store keeps it (RV4, debugger D4, avversario N10).
    1.0.1: with no ecc state it writes nothing and says so (I6); it carries only times that parse and that the history
    lacks (I4); it records the sha256 of the stores' files an earlier version left unrecorded (§3 A) and writes their
    .gitignore when it is missing (§3 B)."""
    if not (state / "state").is_dir():      # 1.0.1 (I6): no folder is created for an answer that writes nothing
        out({"seeded": [], "why": f"no ecc state in {state}: there is no snapshot store to seed",
             "next": "ecc install --plan --from DIR, then ecc snapshot, records an interval"}); return 1
    with _hist_lock(state):
        return _seed_locked(state, a, when)


def _seed_locked(state: Path, a, when) -> int:
    import datetime
    now = datetime.datetime.now().astimezone()
    ivs, _ = _intervals(state, now)
    todo = [x["store"] for x in ivs if x["source"] == "unseeded"]
    hist = {(r["store"], r["event"], r["time"]) for r in _history_rows(state)[0]}
    ev_ = {"opens": "snapshot", "record_install": "record_install", "closes": "restore"}
    # 1.0.1 (I4): a time that does not parse is never carried again, nor one the history already holds; a store whose
    # opening does not parse carries nothing (its rows would open no interval) and is said
    nocarry = [x["store"] for x in ivs if x["source"] == "recorded" and _time(x.get("opens")) is None]
    carry = [] if a.item or a.since or a.until else [(x["store"], k, x[k]) for x in ivs if x["source"] == "recorded"
                                                   and x["store"] not in nocarry for k in ("opens", "record_install", "closes")
                                                   if _time(x.get(k)) is not None and (x["store"], ev_[k], x[k]) not in hist]
    if a.item:
        if a.item not in todo:
            raise Usage(f"ecc affected --seed {a.item}: no store of that name without an interval"
                        + (f" (stores without one: {', '.join(todo)})" if todo else ""))
        todo = [a.item]
    if (a.since or a.until) and len(todo) != 1:
        raise Usage("--since and --until give the times of one store: ecc affected --seed STORE --since T [--until T]")
    for t, what in ((a.since, "--since"), (a.until, "--until")):
        if t:
            when(t, what)
    try:
        d = json.loads((state / "DISCLOSURE.json").read_text(encoding="utf-8"))
        cur = (d["sha256"][:12], d["target"]) if isinstance(d, dict) else None
    except (OSError, ValueError, KeyError, TypeError):
        cur = None
    rows, done = [], []
    for sid in todo:
        s = state / "state" / sid
        tg = cur[1] if cur and cur[0] == sid else "unknown"
        op = (a.since, "seeded: given --since") if a.since else (_mtime(s / "SNAPSHOT.tsv"), "seeded: the mtime of SNAPSHOT.tsv")
        t_op = when(op[0], "the opening")       # f4_20 revision RV3: before anything is written
        if t_op > now:
            raise Usage(f"the opening {op[0]} of the store {sid} is in the future: give the opening you know, ecc affected "
                        f"--seed {sid} --since T")
        if a.until and when(a.until, "--until") < t_op:
            raise Usage(f"--until {a.until} is before the opening {op[0]} of the store {sid}: an interval closes after it opens")
        new = [(op[0], "snapshot", sid, tg, op[1])]
        if (s / "POST.tsv").is_file():
            new.append((_mtime(s / "POST.tsv"), "record_install", sid, tg, "seeded: the mtime of POST.tsv"))
        rs = _read_interval(s).get("restore")      # a restore an earlier version recorded alone (no opening)
        rs = rs if _time(rs) is not None else None  # 1.0.1 (I4): a value that does not parse is never carried
        if a.until or rs:
            new.append((a.until, "restore", sid, tg, "seeded: given --until") if a.until else
                       (rs, "restore", sid, tg, "from INTERVAL.json"))
        rows += new
        done.append({"store": sid, "target": tg, "opens": op[0], "how": op[1],
                     "record_install": next((r[0] for r in new if r[1] == "record_install"), None),
                     "closes": next((r[0] for r in new if r[1] == "restore"), None)})
    ev = {"opens": "snapshot", "record_install": "record_install", "closes": "restore"}
    for sid in sorted({c[0] for c in carry}):       # RV4: in the order snapshot, record_install, restore
        tg = cur[1] if cur and cur[0] == sid else "unknown"
        rows += [(t, ev[k], sid, tg, "from INTERVAL.json") for s_, k, t in carry if s_ == sid]
        done.append({"store": sid, "target": tg, "carried": "from INTERVAL.json",
                     **{k: t for s_, k, t in carry if s_ == sid}})
    if rows:
        _history(state, rows)
    extra = {}
    if nocarry and not (a.item or a.since or a.until):
        extra["not_carried"] = [{"store": sid, "why": f"the opening in {state / 'state' / sid / INTERVAL} does not parse, so "
                                 "nothing of it is carried; ecc affected reads it as suspect and names it; ecc affected "
                                 "--since T --until T gives the interval you know"} for sid in nocarry]
    _ignore_store(state)                    # 1.0.1 (§3 B, V2 proposal 4)
    rec = _adopt_stores(state)              # 1.0.1 (§3 A, U-bed601cbcbb1)
    if rec:
        extra["store_recorded"] = rec
    out({"seeded": done, "history": str(state / INTERVALS), **extra,
         **({"next": "ecc affected lists the convenings and gates inside it; check the opening against your own record "
                     "; a copy that did not keep the file times gives them wrong, and then --since T gives the opening"} if done else
            {"why": "every store already records its interval"})})
    return 0


def cmd_update(state, ctx, a) -> int:
    import ecc_update as Up, ecc_pin as P, ecc_inventory as I, ecc_util as U
    if not a.check:
        raise Usage("ecc update --check --from DIR")
    if not a.src:
        raise Usage("no clone: ecc update --check --from DIR needs the user's ECC clone; " + CLONE_CMD)
    act = state / "ACTIVE"
    if os.path.lexists(act) and not act.is_file():      # r2 (DEFECTS D1, same class): never «no pin»
        out({"update": "refused", "why": "ACTIVE is not a regular file"}); return 2
    active = act.read_text(encoding="utf-8").strip() if act.is_file() else ""
    if act.is_file() and not (len(active) == 40 and all(x in "0123456789abcdef" for x in active)):
        out({"update": "refused", "why": "ACTIVE does not hold a 40-hex commit id"}); return 2
    try:
        det = Up.detect_upstream(Path(a.src), active)
    except Up.UpdateRefused as e:
        out({"update": "refused", "why": str(e)}); return 2
    if not det["new"]:
        out({"update": "up to date", **det}); return 0
    rep = P.verify(Path(a.src), det["head"])
    if rep["verdict"] != "verified":
        out({"update": "refused", "head": det["head"], "problems": rep["problems"]}); return 2
    tmp = state / "pins" / f".new-{det['head']}"
    m = P.write_manifest(rep, tmp)
    try:
        Up.store_pin(state, tmp / "MANIFEST.tsv", tmp / "PIN.json")
    finally:
        for f in (tmp / "MANIFEST.tsv", tmp / "PIN.json"):
            f.unlink(missing_ok=True)
        tmp.rmdir()
    new_rows = U.read_tsv(state / "pins" / det["head"] / "MANIFEST.tsv")
    fe = lambda rows: [{"item": r["path"], "sha256": r["sha256"], **dict(zip(("kind", "family"), I.kind_family(r["path"], r["mode"]))),
                        "executes": "y" if I.executes(r["path"], r["mode"]) else "n"} for r in rows]
    old_rows = U.read_tsv(state / "pins" / active / "MANIFEST.tsv") if active and Up.stored_ok(state, active)[0] else []
    df = Up.diff(fe(old_rows), fe(new_rows))
    res = {"update": "new", **det, "manifest_sha256": m["manifest_sha256"],
           "diff": {k: (len(v) if isinstance(v, list) else v) for k, v in df.items() if k in ("added", "removed", "changed")},
           "renamed": df["renamed"][:50], "executes": {k: len(v) for k, v in df["executes"].items()},
           "next": f"ecc ledger --from DIR on the new pin, ecc check, then ecc pin --move {det['head']} --yes"}
    out(res)
    return 0


def cmd_pin(state, ctx, a) -> int:
    import ecc_update as Up
    if a.rollback:
        r = Up.rollback(state, a.yes); out(r)
        return 0 if r["rolled_back"] or r.get("why") == "needs the user's yes" else 2
    if not a.move:
        raise Usage("ecc pin --move C [--yes] | ecc pin --rollback [--yes]")
    r = Up.move(state, a.move, a.yes)
    if r.get("why") == "pin not stored":       # f4_18 (AMENDMENT_27): the missing step, named
        r["next"] = f"ecc sync --from DIR --commit {a.move}"
    out(r)
    return 0 if r["moved"] or r.get("why") == "needs the user's yes" else 2


def cmd_audit(state, ctx, a) -> int:
    import ecc_audit as A
    r = A.audit(Path(ctx.get("root", ".")), env=_env(ctx), home=_home(ctx)); out(r)
    # f4_6 K-041 (VERDICT §6.3): «not read» fails closed, as «set» does: rc 0 only for no finding and hooksPath «clean»
    return 0 if not r["findings"] and r["hooksPath"].get("state") == "clean" else 2


def cmd_names(state, ctx, a) -> int:
    import ecc_names as N, ecc_util as U
    active, pin, man_rows = _need_pin(state)
    if pin is None:
        out({"names": "refused", "why": f"ACTIVE {active} does not verify"}); return 2
    if not ctx.get("swarm"):
        raise Usage("no swarmer register (ctx swarm)")
    en = N.ecc_names([r["path"] for r in man_rows])
    c = N.collisions(en, N.register(Path(ctx["swarm"])))
    # f4_19 (AMENDMENT_30 item 12, slice 1, llm-2-R2): which entries are installed, and the name the target serves
    import ecc_bridge as B
    det = B.detect(_home(ctx), Path(ctx.get("root", ".")), pin, {r["path"]: (r["sha256"], r["mode"]) for r in man_rows},
                   env=_env(ctx))
    ch = det["roots"][0]["channel"] if len(det.get("roots", [])) == 1 else ""
    inst = set(det.get("installed", [])) if det["state"] in ("at-pin", "partial") else set()
    path_of = {(e["kind"], e["name"]): e["path"] for e in en}
    for x in c:
        x["installed"] = path_of.get((x["ecc_kind"], x["ecc"])) in inst
        x["served_as"] = (f"ecc:{x['ecc']}" if ch == "plugin" else x["ecc"] if ch else
                          f"{x['ecc']} (a manual install: claude, claude-project) or ecc:{x['ecc']} (the plugin)")
    out({"collisions": c, "count": len(c), "installed_count": sum(x["installed"] for x in c), "ecc": det["state"],
         "rule": "the bare word stays swarmer's. A plugin install serves ECC's item as ecc:<name>; a manual install "
                 "(claude, claude-project) serves it under its bare name, so call swarmer's roles by their swarmer-* "
                 "agent name and type swarmer's commands as swarmer.sh …"})
    return 0


def cmd_pack(state, ctx, a) -> int:
    """architetto f4_9 JT-1 (U-d38154353c66): one E02, E09 or E14 item of the active pin's ledger, as data, at the path
    H-042 serves as ecc_pack or ecc_reference (ecc_pack.py). The stored pin must verify and the clone's bytes of the
    item must equal its MANIFEST row; nothing of ECC is run."""
    import ecc_pack as K, ecc_util as U
    if not a.item:
        raise Usage("ecc pack ITEM --from DIR (ITEM: a ledger item whose original_disposition is E02, E09 or E14)")
    if not a.src:
        raise Usage("no clone: ecc pack ITEM --from DIR needs the user's ECC clone; " + CLONE_CMD)
    led = state / "DISPOSITIONS.tsv"
    if not led.is_file():
        raise Usage("no ledger: ecc ledger --from DIR first")
    active, pin, man_rows = _need_pin(state)
    if pin is None:
        out({"pack": "refused", "why": f"ACTIVE {active} does not verify"}); return 2
    row = next((r for r in _ledger(state) if r["item"] == a.item), None)
    fam = K.FAMILIES.get(row["original_disposition"]) if row else None
    try:
        if fam is None:
            raise K.PackRefused("pack-family", f"{a.item}: the ledger does not dispose it as E02, E09 or E14"
                                if row else f"{a.item}: no row in the ledger")
        man = {r["path"]: r["sha256"] for r in man_rows}
        src = Path(a.src); q = src / a.item
        if a.item not in man or not os.path.lexists(q) or not U.safe_regular(q, src):
            raise K.PackRefused("pack-sha", f"{a.item}: not a regular file of the pin in the clone")
        mrow = next(r for r in man_rows if r["path"] == a.item)
        if os.lstat(q).st_size != int(mrow["bytes"]):    # debugger f4_10 DB-2: the size before the read, never a whole big file
            raise K.PackRefused("pack-sha", f"{a.item}: its size differs from the pin {active[:12]}")
        data = q.read_bytes()
        if U.sha256_bytes(data) != man[a.item]:
            raise K.PackRefused("pack-sha", f"{a.item}: its bytes differ from the pin {active[:12]}")
        import ecc_inventory as I      # debugger f4_9 PK-LED: the family the engine derives at the pin, not the ledger column alone
        ff = [f for f in I.inventory(man_rows, src) if f["item"] == a.item]
        if len(ff) != 1 or ff[0]["family"] != fam[0] or ff[0].get("executes") == "y":
            raise K.PackRefused("pack-family", f"{a.item}: the ledger says {fam[0]}, the engine derives "
                                f"{ff[0]['family'] if len(ff) == 1 else 'no single entry'} at the pin")
        import ecc_ledger as L       # arbitro f4_9 K-069: the row as `check` re-derives it, the same rule
        ef, _ = _entry_family(state)
        dv = L.derivation([row], man_rows, U.read_tsv(HERE.parent / "data" / "NEVER_ADOPT.tsv"), ef,
                          U.read_tsv(HERE.parent / "data" / "MERGE_DECISIONS.tsv"))     # arbitro f4_10 K-070
        if dv:
            raise K.PackRefused("pack-family", dv[0])
        pid = K.pack_id(fam[0], a.item)
        b = K.render(fam[0], a.item, active, data)
        try:
            p = K.write(state, fam[0], fam[1], pid, a.item, b)
        except OSError as e:        # arbitro f4_9 K-068: any write error is a named refusal, never a traceback
            raise K.PackRefused("pack-layout", f"{state / fam[1]}: the pack cannot be written ({type(e).__name__}: {e})") from None
    except K.PackRefused as e:
        out({"pack": "refused", "code": e.code, "why": str(e)}); return 2
    st = K.stale_temps(state, fam[1])
    out({"pack": str(p), "family": fam[0], "item": a.item, "pin": active, "bytes": len(b), "sha256": U.sha256_bytes(b),
         "class": "U", "next": "served as data only with an H-042 CERT.json admitting this sha256 and the owner's U record",
         **({"stale_temp": st, "note": "temporary files of an earlier run left in the folder; remove them when no ecc "
             "pack is running"} if st else {})})
    return 0


def bytecode(roots) -> "list[str]":
    """f5_10 K-071 (a): every `__pycache__` folder and every .pyc/.pyo file under the given folders, recursively, links
    not followed. Python reads a timestamp-valid .pyc in place of its .py even under -I -B, so a planted one would run
    instead of the pinned source; the engine refuses to run while any is there (no sibling module is imported first)."""
    hits = []
    own = _own_cache()
    pfx = getattr(sys, "pycache_prefix", None)      # debugger f4_11 D5: -X pycache_prefix survives -I
    if pfx:
        roots = list(roots) + [pfx + os.path.realpath(r) for r in roots]
    for root in roots:
        if os.path.islink(root):        # debugger f4_11 D1: a linked root is refused, never skipped (and never followed)
            hits.append(root); continue
        if not os.path.isdir(root):
            continue
        for dp, dns, fns in os.walk(root, followlinks=False):
            for n in sorted(dns) + sorted(fns):
                q = os.path.join(dp, n)
                if (n == "__pycache__" or n.lower().endswith((".pyc", ".pyo"))) and q not in own:
                    hits.append(q)
                elif n in dns and os.path.islink(q):
                    hits.append(q)      # debugger f4_11 D2: a linked subfolder is refused (the pin and the install hold none)
            dns[:] = [d for d in dns if d != "__pycache__"]
    return sorted(hits)


def _own_cache() -> set:
    """debugger f4_11 D3: the one pyc importlib wrote for this very module while loading it (a launch without -B), and its
    folder when it holds nothing else, are not refused when that pyc holds exactly the code of ecc.py as it is now.
    A forged one (other code) is still refused; it has already run (K71-SELF, the limit stays)."""
    c = globals().get("__cached__")
    if not c or not os.path.isfile(c) or os.path.islink(c):
        return set()
    try:
        import marshal
        with open(c, "rb") as f:
            b = f.read()
        src = Path(__file__).read_bytes()
        if marshal.loads(b[16:]) != compile(src, __file__, "exec", dont_inherit=True):
            return set()
    except Exception:
        return set()
    d = os.path.dirname(c)
    return {c, d} if os.listdir(d) == [os.path.basename(c)] else {c}


def _refuse_bytecode(ctx) -> "int | None":
    """f5_10 K-071 (a), the folders: the installed extension folder (engine, data, docs, i18n) and the pinned folders (<state>/ecc/pins)."""
    roots = [str(HERE.parent)]
    if ctx.get("state"):
        roots.append(os.path.join(str(ctx["state"]), state_name(), "pins"))
    hits = bytecode(roots)
    if not hits:
        return None
    out({"ecc": "refused", "refused": "engine-bytecode", "paths": hits[:50], "paths_count": len(hits),
         "conflicts": [{"id": "engine-bytecode", "what": f"{len(hits)} __pycache__ folder(s), .pyc file(s) or linked folder(s) in the installed "
                        "or pinned folders: Python could run them in place of the pinned source, since a launch without -B writes "
                        "__pycache__ and swarmer runs python3 -I -B",
                        "guarantee": "only the pinned .py sources run", "where": hits[0],
                        "choices": ["remove them (rm -r), then run the command again"] +
                                   (["a linked folder listed here: replace the link by a real folder holding a copy of its "
                                     "content, or remove the link (rm -r removes the link only, and the engine then no longer "
                                     "sees what it pointed to)"] if any(os.path.islink(h) for h in hits) else [])}]})     # V11-5
    return 2


# AMENDMENT_13 (K-075, sentinel11-1): the run-time allow-list. ENGINE_MANIFEST.tsv lists every file of the installed
# extension folder (path, bytes, sha256), ecc.py by name only; its own sha256 is this constant, so the list cannot be
# edited without editing ecc.py, which is the trust root (K71-SELF). tests/gen_engine_manifest.py writes both.
ENGINE_MANIFEST = "ENGINE_MANIFEST.tsv"
ENGINE_MANIFEST_SHA256 = "8c34d64968b1210d43dfd4873d3970371745e03ac314f3af1847b793669b0650"


def unpinned(root) -> "list[str]":
    """AMENDMENT_13: every entry of the installed extension folder that the pinned ENGINE_MANIFEST.tsv does not list as
    it is: an extra file (a sibling with a stdlib name, an extension module .so/.pyd), an extra folder (a package
    folder), any link (a linked file or folder), a non-regular file, a listed file that is missing or whose size or
    sha256 differs; then every engine module that the import system would not load from this folder. Links are never
    followed. A manifest that is missing, linked, unreadable or not the pinned one is itself a hit (fail closed)."""
    import hashlib, stat
    root = str(root); mp = os.path.join(root, ENGINE_MANIFEST)
    try:
        st = os.lstat(mp)
        if not stat.S_ISREG(st.st_mode) or st.st_size > (1 << 20):
            return [mp]
        with open(mp, "rb") as f:
            mb = f.read()
    except OSError:
        return [mp]
    if hashlib.sha256(mb).hexdigest() != ENGINE_MANIFEST_SHA256:
        return [mp]
    want = {}
    for ln in mb.decode("utf-8", "replace").splitlines()[1:]:
        c = ln.split("\t")
        if len(c) == 3:
            want[c[0]] = (c[1], c[2])
    dirs = {""}
    for q in want:
        parts = q.split("/")[:-1]
        dirs |= {"/".join(parts[:i]) for i in range(1, len(parts) + 1)}
    own = _own_cache(); hits = []; seen = set(); blobs = {}
    if os.path.islink(root) or not os.path.isdir(root):
        return [root]
    for dp, dns, fns in os.walk(root, followlinks=False):
        rel = os.path.relpath(dp, root); rel = "" if rel == "." else rel.replace(os.sep, "/")
        keep = []
        for n in sorted(dns):
            q = os.path.join(dp, n); r = (rel + "/" if rel else "") + n
            if q in own:
                continue
            if os.path.islink(q) or r not in dirs:
                hits.append(q)
            else:
                keep.append(n)
        dns[:] = keep
        for n in sorted(fns):
            q = os.path.join(dp, n); r = (rel + "/" if rel else "") + n
            if q in own or r == ENGINE_MANIFEST:
                continue
            seen.add(r)
            try:
                st = os.lstat(q)
            except OSError:
                hits.append(q); continue
            w = want.get(r)
            if w is None or not stat.S_ISREG(st.st_mode):
                hits.append(q); continue
            if w[1] == "-":         # ecc.py itself: by name only (K71-SELF)
                continue
            if str(st.st_size) != w[0]:
                hits.append(q); continue
            with open(q, "rb") as f:
                b = f.read()
            if hashlib.sha256(b).hexdigest() != w[1]:
                hits.append(q)
            else:
                blobs[os.path.realpath(q)] = b      # debugger f4_12 DB12-2: the bytes hashed are the bytes run
    hits += [os.path.join(root, *q.split("/")) for q in sorted(set(want) - seen)]
    if not hits:        # the modules: each engine sibling must resolve to its pinned file, never to another sys.path entry
        import importlib.machinery as M
        eng = os.path.realpath(os.path.join(root, "engine"))
        for q in sorted(want):
            if not (q.startswith("engine/") and q.endswith(".py") and q.count("/") == 1) or q == "engine/ecc.py":
                continue
            m = q[len("engine/"):-3]; f = os.path.join(eng, m + ".py")
            spec = M.PathFinder.find_spec(m)
            got = getattr(sys.modules.get(m), "__file__", None)
            if spec is None or not spec.origin or os.path.realpath(spec.origin) != f or \
                    (got is not None and os.path.realpath(got) != f):
                hits.append(f + " (resolves to " + str(spec.origin if spec else None) + ("" if got is None else ", loaded from " + str(got)) + ")")
            else:
                _PINNED[m] = (f, blobs[f], want[q][1])
    return sorted(hits)


_PINNED = {}


class _PinnedLoader(importlib.machinery.SourceFileLoader):
    """debugger f4_12 DB12-2 (AX-RACE): an engine module is compiled from the very bytes unpinned() hashed, never
    re-read from disk after the check (no check-then-use window), and no pyc is read or written for it.
    f4_13 K-076: the sha256 test below is defence only, outside the guarantee: _PINNED holds only bytes whose sha256
    already equals the manifest's, so it can fail only after an in-process write to _PINNED (debugger f4_13 DP-5, an
    equivalent mutant: no test can fail without it)."""
    def get_code(self, fullname):
        f, b, h = _PINNED[fullname]
        if hashlib.sha256(b).hexdigest() != h:
            raise ImportError("engine-unpinned: " + f)
        return compile(b, self.path, "exec", dont_inherit=True)


class _PinnedFinder:
    """The only finder that serves an engine module once the check passes (meta_path[0]); the engine folder is then off
    sys.path (f4_13 K-076), so no other name can be served from it, whatever is written there later. f4_13 DB13-1/DB13-2:
    asked for any name it does not serve, it takes off sys.path again every entry that resolves to the engine folder
    now (a relative entry or '' that does so only after a chdir of the host), before PathFinder looks; side effect: such
    an entry is then gone from the host's sys.path."""
    @staticmethod
    def find_spec(name, path=None, target=None):
        e = _PINNED.get(name)
        if e is None:       # debugger f4_13 DB13-1: a relative entry (or '') that resolves to the folder only after a chdir
            sys.path[:] = _off(sys.path, _ENG)
        return importlib.util.spec_from_file_location(name, e[0], loader=_PinnedLoader(name, e[0])) if e else None


def _refuse_unpinned(root=None) -> "int | None":
    """AMENDMENT_13: rc 2 `engine-unpinned` when the installed extension folder is not exactly the pinned list.
    f4_13 K-076 + sentinel12-1 (AMENDMENT_14): the check runs with the engine folder right after the stdlib (placed again,
    so a second main() in one process checks as the first), and whatever its outcome the folder is then taken off
    sys.path before anything else is imported: an engine module is served only by _PinnedFinder from its verified
    bytes, and a name the running stdlib lacks (msvcrt, tomllib on 3.8-3.10, fcntl, nt, _winapi, any other) can no
    longer fall through to a file written in the folder after the check."""
    _PINNED.clear()
    sys.path[:] = _place_here(sys.path, _ENG)
    try:
        hits = unpinned(root or HERE.parent)
    finally:
        sys.path[:] = _off(sys.path, _ENG)
        _uncache(_ENG)      # AMENDMENT_16 (arbitro14-1)
    if not hits:
        if _PinnedFinder in sys.meta_path:
            sys.meta_path.remove(_PinnedFinder)
        sys.meta_path.insert(0, _PinnedFinder)
        return None
    _PINNED.clear()
    # f4_19 (AMENDMENT_29 item 5, avversario-18-9): the repair names the project's own swarm folder (sciame/ in Italian)
    ext = HERE.parent
    sw = f"{ext.parent.parent.name}/extensions/ecc" if ext.parent.name == "extensions" else "swarmer/extensions/ecc"
    out({"ecc": "refused", "refused": "engine-unpinned", "paths": hits[:50], "paths_count": len(hits),
         "conflicts": [{"id": "engine-unpinned", "what": f"{len(hits)} entr{'y' if len(hits) == 1 else 'ies'} of the installed "
                        "extension folder that its pinned ENGINE_MANIFEST.tsv does not list as they are (an extra file, folder "
                        "or link, a changed or missing file, or an engine module that would load from elsewhere): Python could "
                        "run them in place of the pinned source",
                        "guarantee": "only the files of the pinned manifest are in the extension folder, and the engine "
                                     "modules load from their bytes as checked, with the folder off sys.path after "
                                     "the check (ecc.py itself is the trust root: K71-SELF)",
                        "where": hits[0],
                        "choices": [f"copy the extension folder again from its pin: rm -rf {sw}, then "
                                    f"cp -R PACKAGE/ecc {sw}, since `extensions --remove` and `--add` do not "
                                    "change the folder; or remove the extra entries; then run the command again"]}]})
    return 2


def main(argv=None, ctx=None):
    try:
        ctx = dict(ctx or {})
        rb = _refuse_bytecode(ctx)      # f5_10 K-071 (a): before any argument is parsed and any sibling module is imported
        if rb is None:
            rb = _refuse_unpinned()     # AMENDMENT_13 (K-075, sentinel11-1): the allow-list, before any sibling import
        if rb is not None:
            return rb
        i18n = ctx.get("i18n") if isinstance(ctx.get("i18n"), dict) else {}
        ps = build_parser(i18n.get("commands"))     # f4_19 RV2: the aliases of the install's language
        a = ps.parse_args(list(sys.argv[1:] if argv is None else argv))
        state = state_of(ctx)
        _plain_state(state)         # f4_19 (AMENDMENT_29 item 7): before any read or write of ecc's state
        c = ps.canon.get(a.cmd, a.cmd) or "status"      # f4_19 RV2: an alias runs its command
        if a.enable_hooks:          # f4_19 RV7 (avversario I3, debugger D6; HA10, U-ab96aecc1f56)
            raise Usage("--enable-hooks: not supported by swarmer-ecc 1.0, which is verified without ECC's hook runtime "
                        "(HA10, U-ab96aecc1f56); ecc install --plan names the --no-hooks command")
        if c == "status":
            return status(state, ctx)
        if c == "route":
            if not a.item:
                raise Usage("ecc route ITEM")
            return route_cli(state, ctx, a.item)
        if c == "uninstall" and not a.plan:
            raise Usage("ecc uninstall --plan: swarmer never runs ECC's uninstaller")
        fn = {"sync": cmd_sync, "ledger": cmd_ledger, "check": cmd_check, "install": cmd_install,
              "snapshot": lambda s, x, y: cmd_snap(s, x, y, "SNAPSHOT.tsv"),
              "record-install": lambda s, x, y: cmd_snap(s, x, y, "POST.tsv"),
              "uninstall": lambda s, x, y: cmd_snap(s, x, y, "U0.tsv"),
              "restore": cmd_restore, "update": cmd_update, "pin": cmd_pin, "audit": cmd_audit, "names": cmd_names,
              "pack": cmd_pack, "affected": cmd_affected}[c]
        return fn(state, ctx, a)
    except StatePath as e:      # f4_19 (AMENDMENT_29 item 7): the status shape, so no reader of status sees «absent»
        out({"ecc": "refused", "refused": "state path", "roots": [], "other_targets": [],
             "conflicts": [{"id": "state-path", "what": str(e), "guarantee": "ecc's state stays in the project's plain folders",
                            "where": str(ctx.get("state")), "choices": ["remove the link or file it names, then run again"]}]})
        return 2
    except Usage as e:
        print(f"ecc: {e}", file=sys.stderr)
        return 1
    except PermissionError as e:    # f4_20 revision RV7 (debugger D7): a state file ecc cannot read or write is named
        print(f"ecc: {e.filename or e} cannot be read or written: {e.strerror}. Give it back its permissions, for example "
              "chmod u+rw on it, then run the command again", file=sys.stderr)
        return 1
    except OSError as e:
        # 1.0.1 (DESIGN_REVIEW_1_0_1 §3 B, I5 and debugger D7's class; adversary: the author of a repository the user
        # clones, boundary: the project folder, AMENDMENT_26 rule 2): one boundary for every other OSError of a state
        # file (a folder where a file is kept, a FIFO, a full disk): the path named, exit 1, never a traceback
        what = ("is a folder, where ecc keeps a plain file" if isinstance(e, IsADirectoryError) else
                "is not a folder, where ecc keeps one" if isinstance(e, NotADirectoryError) else
                f"cannot be read or written: {e.strerror or e}")
        print(f"ecc: {e.filename or e} {what}. Put back the file the step wrote (or remove what stands in its place), "
              "then run the command again", file=sys.stderr)
        return 1
    except ValueError as e:     # debugger F3 (N10): a merge without a ruling is a finding, exit 2
        if type(e).__name__ in ("TSVRefused", "UnicodeDecodeError", "JSONDecodeError"):   # debugger-18 D4: never a traceback
            print(f"ecc: a stored file is unreadable ({str(e)[-200:]}): run again the command that writes it: ecc ledger "
                  "--from DIR for the ledger and the pin's tables, ecc install --plan --from DIR for the plan, ecc snapshot "
                  "for the snapshot store before ECC's install", file=sys.stderr)
            return 1
        if not str(e).startswith("MERGE-UNDECIDED"):
            raise
        out({"ledger": "unchanged", "findings_count": 1, "findings": [str(e)]})
        return 2
    except Layout as e:     # the status shape, so that every reader of status sees a conflict, never «absent»
        act = Path(ctx["state"]) / "ACTIVE"
        out({"ecc": "unreadable", "active": act.read_text(encoding="utf-8").strip() if act.is_file() else None,
             "roots": [], "other_targets": [], "refused": "state layout",
             "conflicts": [{"id": "state-layout", "what": str(e), "guarantee": "the state folder swarmer passes",
                            "where": str(ctx["state"]), "choices": ["run it as `swarmer ecc …`"]}]})
        return 2


if __name__ == "__main__":
    sys.exit(main())
