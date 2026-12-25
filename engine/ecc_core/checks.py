#!/usr/bin/env python3
"""H-049 prototype: lessons and ECC rules as gate check rows, 0 bytes to briefs (stdlib only, read only).

A row is data, never code: `id kind scope arg1 arg2 from since` (TSV, 7 columns, UTF-8, LF).
Kinds and patterns are a closed table in this file; a row can only name them. Findings are printed in a fixed
grammar that carries the row id, the kind and an escaped relative path, never an argument, so a row cannot instruct
the coordinator who reads the gate.

Usage (python3 -I -B checks.py ...):
  run ROWS LANE_DIR [--root R] [--base BASE.json]   findings of every row on one lane folder (exit 0 always)
  replay ROWS LAB_DOT_SWARMER [--exclude NAME] [--json]  every passed lane of the lab, split at each row's `since`
  baseline ROWS ROOT OUT.json                       the sha256 baseline of the fingerprint-protected globs
  replay ... --k K                                  also states, per lane row, whether it is admissible (R-A1)
  run ... --verify-from                             R2-MF4: a row whose `from` does not resolve is withheld, one line each
  cert ROWS LAB OUT --conv C --created T [--k K] [--ecc ECC --map E17_MAP.tsv] [--root R]
                                                    R2-MF2: one CHECKCERT.json per lane row, under OUT/<C>@<T>/checks/<id>/
  stale CHECKCERT.json ECC                          R2-MF7: STALE when a file of the row's rests_on set changed (exit 0)
  probation FIRES.jsonl [--seals S ...]             R2-MF8: the chained fire log, verified, counted per row
                                                    R4-1 (K-001): with seals, every sealed state must be a prefix; the
                                                    counts cover the longest sealed prefix
  mapcheck E17_MAP.tsv ECC                          R4-5 (K-007): where every mapped hook id is tracked, text only
  recover FIRES.jsonl --seals S ... --record U-ID --seal-to SEALS.jsonl --time T
                                                    R10-5 (R3-N15): a log cut inside sealed bytes, rebuilt from its
                                                    longest sealed prefix when the user record U-ID holds the line
                                                    «RECOVERY <sha256 of the cut log>»; anything else refuses (exit 1)
"""
# R20-1 (K-071, AMENDMENT_15): H-035's run-time allow-list (f4_13 K-075, K-076, K-077), ported. No `from __future__`
# import (it imports the module __future__ at run time, before any check), and only sys (built in) until os is loaded
# from the standard library's own folder, and only os and sys until the engine folders are off sys.path.
# R24-5 (AMENDMENT_17 1 (a), K-086): the path helper below, from «# >>> pathguard 1» to «# <<< pathguard 1», is H-035's
# text byte for byte (its sha256 is checked by r26/t_helper.py). It replaces R22-2's os import and R22-1's _cached, _off
# and _forget. _ENG (swarmer's engine folder) is the block's own: the real file's folder (K-084). R26-1 (AMENDMENT_18
# 1 (a), K-090): the text is H-035's revised one, sha256 8d8e3c86...7801 (f4_15/H-035/00-architetto/proto_r2 ecc.py).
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


def _off_all(path, *folders):
    """R24-5: sys.path without any entry that pathguard's _off removes for one of `folders` (H-049 has two engine
    folders, swarmer's and crossroads'). For crossroads' folder a finder without a .path is judged by _PROBE
    («checks»), which that folder does not hold: such a host finder (a path hook) is host code (K-078, K71-SELF (3))."""
    for d in folders:
        path = _off(path, d)
    return path


def _uncache_all(*folders):
    """R24-5: pathguard's _uncache for each of `folders`: every cached finder of them is popped. A relative key is
    popped like any other (R22-1's re-made finder is gone with _forget): when the host's cwd has been removed, its next
    import through that entry raises FileNotFoundError, as plain CPython does for an uncached relative entry."""
    for d in folders:
        _uncache(d)


# 5.5 (L3b, PINS_ECC.md): this file is engine/ecc_core/checks.py; _ENG is its own folder (the pathguard block's),
# _HOST_ENG swarmer's engine folder (its parent, convene.py's), kept off sys.path like _ENG while the stdlib loads.
_HOST_ENG = os.path.dirname(_ENG)
_OWN = os.path.normpath(os.path.join(_HOST_ENG, "..", "extensions", "crossroads", "engine"))   # owner.py's folder
# R20-3 (P10-30, AMENDMENT_15): this file's floor is Python 3.10 (sys.stdlib_module_names, `X | Y` annotations). owner.py
# keeps the 3.8 floor (verifica-8e). Below 3.10 nothing is checked and the caller is told why: run as a script it exits
# 2, imported it raises ImportError with the same text, and convene's gate with --checks is refused (fails closed).
# R22-1 (arbitro14-1): before it refuses, the cached finders of the engine folders are forgotten, so a host
# that goes on after the refusal is not served from them either; os is loaded by pathguard's rule above (R24-5).
FLOOR = (3, 10)
FLOOR_TEXT = ("checks.py needs Python 3.10 or later (this is {v}): no check row ran; run it with Python 3.10-3.14, "
              "or the gate without --checks")


class FloorError(ImportError):
    """5.5 (INTERFACES §2, merge step): the import below FLOOR, with FLOOR_TEXT; an ImportError, as before."""


if sys.version_info < FLOOR:
    _uncache_all(_ENG, _HOST_ENG, _OWN)
    if __name__ == "__main__":
        print("checks: " + FLOOR_TEXT.format(v=sys.version.split()[0]), file=sys.stderr)
        sys.exit(2)
    raise FloorError(FLOOR_TEXT.format(v=sys.version.split()[0]))

# R20-1: the standard library loads with both engine folders off sys.path, so a sibling with a stdlib name (ast.py,
# datetime.py, fnmatch.py), or a name the running stdlib lacks (fcntl, pwd off POSIX), can never be served from them.
# The host's sys.path is then given back as it was: swarmer's engine folder is the host's (its own modules load from
# it later, convene.py:181), outside this file's reach (K71-SELF (3)); checks.py imports nothing after this block.
_HOST_PATH = list(sys.path)
sys.path[:] = _off_all(_HOST_PATH, _ENG, _HOST_ENG, _OWN)
try:
    import __future__   # noqa: F401  owner.py's `from __future__ import annotations` then runs from sys.modules
    import ast
    import datetime
    import fnmatch
    import hashlib
    import io   # avversario-11-1 (K6): os.fdopen (unpinned, :1310) imports io lazily on 3.14; load it here
    import json
    import marshal   # R24-3 (K-082): the learned pass's items cross the child's pipe as marshal data (built in)
    import re
    import select   # R24-3 (K-082): the parent waits for the child's items up to the deadline
    import stat
    import time
    import types
    import unicodedata
    import warnings   # R24-1 (K-088, vm12-2): a SyntaxWarning of ast.parse would import it on 3.13+ after this block
    try:
        import fcntl
    except ImportError:   # not POSIX: no lock (declared, as before)
        fcntl = None
    try:
        import pwd
    except ImportError:   # not POSIX: no owner folder (fail closed, as before)
        pwd = None
    for _e in ("utf-32-be", "utf-32-le", "utf-16-be", "utf-16-le"):   # R24-1 (K-088): _unbom's codecs, looked up
        bytes(4).decode(_e)   # here, never on a lane's data (an empty input is decoded without a lookup)
finally:
    sys.path[:] = _HOST_PATH
    _uncache_all(_ENG, _HOST_ENG, _OWN)   # R22-1 (arbitro14-1)

FORMAT = "swarmer-checks/1"
# R2-FMT (FORMATS_2 §5 finding 4): every class is ASCII; `\d` alone admits Arabic-Indic and fullwidth digits
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,39}", re.ASCII)
FROM = re.compile(r"(?:U-[0-9a-f]{12}|R-[0-9a-f]{12}|N-[0-9a-f]{12}|ecc:[A-Za-z0-9._/-]{1,160}|"
                  r"lesson:[A-Za-z0-9._/-]{1,160})@[0-9a-f]{64}(?:;[A-Za-z0-9.+-]{1,32})?", re.ASCII)  # F-A9: ;LICENCE
# R2-MF5: `Z` and a fraction of a second are accepted (GNU and BSD `date`, Python's isoformat, JavaScript's toISOString)
ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,9})?(?:[+-][0-9]{2}:[0-9]{2}|Z)",
                 re.ASCII)
SCOPES = ("lane", "project")
MAXARG = 128
MAXFIELD = 131072          # R2-FMT (AMENDMENT_2 correction 1): a TSV field is capped below csv's field limit
MAXREAD = 4 << 20          # bytes read per file; larger files are read up to this cap and reported as truncated
# R2-MF3 (formalista-1): the state folder and the crossroads store in every language; the gate sets them from the
# engine's STATE_DIRS and paths.all_names, so a new language needs no change here
STATES = (".swarmer", ".sciame")
STORES = ("crossroads", "incroci")
PRUNE = (b".git",) + tuple(os.fsencode(x) for x in STATES)   # R-PRUNE: the git store and the swarm's own record
NA = "\x00n/a"             # F-T13: the 'does not apply' mark is not a path (a path has no NUL)
TRUNC = "\x00truncated"    # F-A6: appended to a path whose file is longer than MAXREAD
PLIM = "\x00ParseLimit"    # dbg13-2 (A7): appended to a path whose parse hit ParseLimit; the lane's other files go on
# F-A5: the stdlib of the declared range 3.10-3.14 is their intersection, whatever interpreter runs the check
# 5.5 (X-8..X-10, row fidelity): the three known misses of c-stdlib / c-no-network, named where their condition holds
# in a lane, never counted as fires: K-111 a non-stdlib import served by a .py of the same folder (the exemption),
# K-112 a sourceless .pyc outside __pycache__ (the rows read **/*.py only), K-114 a subfolder pruned for its
# non-empty TASK.md that is not an enumerated lane (nothing in it is read).
MISS = {"K-111": "\x00K-111", "K-112": "\x00K-112", "K-114": "\x00K-114"}
MISSES = tuple(MISS.values())
PRUNED: dict = {}         # 5.5 (K-114): lane (bytes) -> the relative folders _own1 pruned for a TASK.md


def _fire(x: str) -> bool:
    """A fire: a path, not the n/a mark and not a declared miss (5.5)."""
    return x != NA and not x.endswith(MISSES)


_NOT_IN_ALL = frozenset(['_android_support', '_apple_support', '_ast_unparse', '_bootsubprocess', '_colorize', '_compression', '_crypt', '_hmac', '_interpchannels', '_interpqueues', '_interpreters', '_ios_support', '_msi', '_opcode_metadata', '_py_warnings', '_pydatetime', '_pylong', '_pyrepl', '_remote_debugging', '_sha2', '_sha256', '_sha512', '_suggestions', '_sysconfig', '_tokenize', '_types', '_typing', '_wmi', '_zstd', 'aifc', 'annotationlib', 'asynchat', 'asyncore', 'audioop', 'binhex', 'cgi', 'cgitb', 'chunk', 'compression', 'crypt', 'distutils', 'imghdr', 'imp', 'lib2to3', 'mailcap', 'msilib', 'nis', 'nntplib', 'ossaudiodev', 'pipes', 'smtpd', 'sndhdr', 'spwd', 'sunau', 'telnetlib', 'tomllib', 'uu', 'xdrlib'])  # union - intersection of 3.10, 3.11, 3.13, 3.14 (3.12 not installed)
STDLIB = frozenset(sys.stdlib_module_names) - _NOT_IN_ALL
NET = {"urllib", "http", "socket", "requests", "ftplib", "smtplib", "httpx", "urllib3", "aiohttp", "websocket", "ssl"}

# The closed pattern table: a row names a pattern, never carries one.
PATTERNS = {
    "iso-seconds-offset": re.compile(rb"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,9})?"
                                     rb"(?:[+-][0-9]{2}:[0-9]{2}|Z)"),   # R2-MF5: `Z` and fractions
    "decides-line": re.compile(rb"(?m)^decides: (?:yes|no)\b"),
    "secret-token": re.compile(rb"-----BEGIN [A-Z ]{0,20}PRIVATE KEY-----|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{36}|"
                               rb"sk-ant-[A-Za-z0-9_-]{20,}|github_pat_[A-Za-z0-9_]{22,}|ASIA[0-9A-Z]{16}|"
                               rb"sk-proj-[A-Za-z0-9_-]{20,}"),
    "net-import": re.compile(rb"(?m)^[ \t]*(?:import|from)[ \t]+(?:urllib|http|socket|requests|ftplib|smtplib)\b"),
    "canary": re.compile(rb"\b(?:swarmer-canary|sciame-canarino)-[0-9a-f]{8,}\b"),
}
# kind -> (arity check of arg1, arg2), each a predicate on the string
def _glob(s): return 0 < len(s) <= MAXARG and s.count("*") <= 8 and "\x00" not in s and not s.startswith("/") and ".." not in s.split("/")
def _globs(s): return all(_glob(x) for x in s.split("|"))
def _names(s): return all(re.fullmatch(r"[A-Za-z0-9._-]{1,64}", x, re.ASCII) for x in s.split("|"))
def _lit(s): return 0 < len(s) <= MAXARG
def _none(s): return s == "-"
KINDS = {
    "name-encoding": (lambda s: s == "utf-8", _none),
    "pattern-required": (lambda s: s in PATTERNS, _globs),
    "pattern-forbidden": (lambda s: s in PATTERNS, _globs),
    "literal-required": (_globs, _lit),
    "literal-forbidden": (_globs, _lit),
    "invocation-flag": (lambda s: s in ("python3",), lambda s: re.fullmatch(r"[A-Za-z]{1,4}", s, re.ASCII) is not None),
    "token-confined": (lambda s: s == "canary", _names),
    "names-allowed": (_globs, _names),
    "glob-present": (_globs, _none),
    "glob-absent": (_globs, _none),
    "byte-cap": (_globs, lambda s: re.fullmatch(r"[0-9]{1,10}", s, re.ASCII) is not None and 0 < int(s) <= 1 << 30),
    "fingerprint-protected": (_globs, _none),
    "stdlib-imports-only": (_globs, _none),
    "time-order": (_names, _names),
}


class Refused(ValueError):
    pass


# R2-MF5/AT-049-3 (f4 sentinel-K1): the refused code points are a frozen table, not the interpreter's unicodedata, so
# the verdict on a field is the same on 3.10-3.14 (U+1FAE8 is Cn under Unicode 13-14 and So under 15-16). Refused: C0,
# DEL and C1; the Default_Ignorable ranges of FORMATS_2 A.2 (bidi, zero widths, variation selectors, tags); U+2028/9;
# surrogates; private use; noncharacters.
_BAD = ((0x00, 0x1F), (0x7F, 0x9F), (0xAD, 0xAD), (0x34F, 0x34F), (0x61C, 0x61C), (0x115F, 0x1160), (0x17B4, 0x17B5),
        (0x180B, 0x180F), (0x200B, 0x200F), (0x2028, 0x202E), (0x2060, 0x206F), (0x3164, 0x3164), (0xD800, 0xF8FF),
        (0xFDD0, 0xFDEF), (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF), (0xFFA0, 0xFFA0), (0xFFF0, 0xFFFB), (0x1BCA0, 0x1BCA3),
        (0x1D173, 0x1D17A), (0xE0000, 0xE0FFF), (0xF0000, 0x10FFFF),
        # the other Cf code points of Unicode 16 (prepended marks, Egyptian format controls)
        (0x600, 0x605), (0x6DD, 0x6DD), (0x70F, 0x70F), (0x890, 0x891), (0x8E2, 0x8E2), (0x110BD, 0x110BD),
        (0x110CD, 0x110CD), (0x13430, 0x1345F))


def _bad_cp(o: int) -> bool:
    return (o & 0xFFFE) == 0xFFFE or any(a <= o <= b for a, b in _BAD)


def _clean(s: str) -> bool:
    """Printable text only, by the frozen table _BAD (R2): no control, format (bidi), surrogate, private-use or
    noncharacter code point, whatever the interpreter's Unicode version."""
    return not any(_bad_cp(ord(ch)) for ch in s)


FIELDS = ("id", "kind", "scope", "a1", "a2", "from", "since")


def _row(line: str, ids: set) -> tuple[dict | None, str | None]:
    """One row, or the name of the first field that refuses it (R2-MF5: a bad field refuses only its own row)."""
    f = line.split("\t")
    if len(f) != 7:
        return None, "fields"
    for name, x in zip(FIELDS, f):
        if not _clean(x):
            return None, name
    rid, kind, scope, a1, a2, frm, since = f
    if not ID.fullmatch(rid):
        return None, "id"
    if rid in ids:
        return None, "id"
    if kind not in KINDS:
        return None, "kind"
    if scope not in SCOPES:
        return None, "scope"
    if not KINDS[kind][0](a1):
        return None, "a1"
    if not KINDS[kind][1](a2):
        return None, "a2"
    if not FROM.fullmatch(frm):
        return None, "from"
    if not _iso(since):   # R3-o2 (N10): a real calendar time, not only the ISO shape
        return None, "since"
    return ({"id": rid, "kind": kind, "scope": scope, "a1": a1, "a2": a2, "from": frm, "since": since,
             "sha256": hashlib.sha256(line.encode()).hexdigest()}, None)


def parse(data: bytes, refused: list | None = None) -> list[dict]:
    """The rows of a CHECKS.tsv.
    The file is refused whole (R2-FMT: FORMATS_2 A.3 and AMENDMENT_2 correction 1) when it is not UTF-8, opens with a
    BOM, or holds a CR or a NUL anywhere, or a field over MAXFIELD characters or opening with `"`.
    A row with a bad field: with `refused` given (the gate, `run`), only that row is refused and (line, field) is
    appended to `refused`; without it (cert, baseline, the tests) the whole file is refused, naming the line and the
    field, never the field's bytes."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Refused("rows: not UTF-8")
    if text.startswith("﻿"):
        raise Refused("rows: BOM found")
    if "\r" in text:
        raise Refused("rows: CR found")
    if "\x00" in text:
        raise Refused("rows: NUL found")
    rows, ids = [], set()
    for n, line in enumerate(text.split("\n"), 1):
        if line == "":
            continue
        for name, x in zip(FIELDS, line.split("\t")):
            if len(x) > MAXFIELD or x.startswith('"'):
                raise Refused(f"rows: line {n} refused (field {name})")
        r, bad = _row(line, ids)
        if bad is not None:
            if refused is None:
                raise Refused(f"rows: line {n} refused (field {bad})")
            refused.append((n, bad))
            continue
        ids.add(r["id"])
        rows.append(r)
    return rows


def set_names(states=None, stores=None) -> None:
    """R2-MF3: the gate passes the engine's own tables (STATE_DIRS, paths.all_names of the store)."""
    global STATES, STORES, PRUNE
    STATES = tuple(states or STATES)
    STORES = tuple(stores or STORES)
    PRUNE = (b".git",) + tuple(os.fsencode(x) for x in STATES)


def state_dir(root: str) -> str | None:
    """R2-MF3: the project's state folder under root, in whichever language it exists; two of them refuse (as
    paths.find_project_file does); none gives None."""
    found = [x for x in STATES if os.path.isdir(os.path.join(root, x))]
    if len(found) > 1:
        raise Refused("state: both " + " and ".join(found) + " exist")
    return os.path.join(root, found[0]) if found else None


def store_dir(state: str | None) -> str | None:
    """The crossroads store inside the state folder, in whichever language it exists (two refuse)."""
    if state is None:
        return None
    found = [x for x in STORES if os.path.isdir(os.path.join(state, x))]
    if len(found) > 1:
        raise Refused("store: both " + " and ".join(found) + " exist")
    return os.path.join(state, found[0]) if found else None


def base_path(root: str) -> str | None:
    """R2-MF3: the fingerprint baseline, <state>/checks/CHECKS_BASE.json (the gate reads it from here)."""
    st = state_dir(root)
    return os.path.join(st, "checks", "CHECKS_BASE.json") if st else None


def _loc_glob(g: str, root: str | None) -> str:
    """R2-MF3: a project glob names the state folder and the store by their canonical names (`.swarmer/`,
    `.swarmer/crossroads/`); they are localized to the folders that exist under root, as conv.name does for TASK.md."""
    if root is None or not g.startswith(STATES[0] + "/"):
        return g
    st = state_dir(root)
    if st is None:
        return g
    rest = g[len(STATES[0]) + 1:]
    head = os.path.basename(st)
    if rest.split("/")[0] == STORES[0]:
        sd = store_dir(st)
        if sd is not None:
            rest = os.path.basename(sd) + rest[len(STORES[0]):]
    return head + "/" + rest


def _from_path(frm: str, root: str) -> str | None:
    """F-T15 and R2-MF3: lesson:P -> <state>/P; U-/R-/N- -> <state>/<store>/records/ID.md; ecc:P -> ROOT/sources/ECC/P.
    The state folder and the store are found in every language."""
    ref = frm.split(";")[0].rsplit("@", 1)[0]
    if ref.startswith("ecc:"):
        return os.path.join(root, "sources", "ECC", ref[4:])
    st = state_dir(root)
    if st is None:
        return None
    if ref.startswith("lesson:"):
        return os.path.join(st, ref[7:])
    sd = store_dir(st)
    return os.path.join(sd, "records", ref + ".md") if sd else None


def resolves(frm: str, root: str) -> bool:
    sha = frm.split(";")[0].rsplit("@", 1)[1]
    try:
        p = _from_path(frm, root)
    except Refused:
        return False
    return p is not None and os.path.isfile(p) and _hash(os.fsencode(p)) == sha


def _esc1(p: str) -> str:
    out = []
    for ch in p:
        out.append(ch if (" " < ch < "\x7f" and ch not in "\\`") else
                   (f"\\u{ord(ch):04x}" if ord(ch) <= 0xFFFF else f"\\U{ord(ch):08x}"))
    return "".join(out)


def _esc(p: str) -> str:
    """A relative path, escaped to printable ASCII, so a file name cannot carry an instruction or a bidi trick.
    R26-3 (vm13-2, K-093): a PLIM or TRUNC suffix (a path never holds a NUL) is split off first and escaped apart; only
    the path before it is cut, to 160 characters less the escaped suffix, so the suffix always reaches the reader."""
    m = next((x for x in (PLIM, TRUNC) + MISSES if p.endswith(x)), "")
    t = _esc1(m)
    s = _esc1(p[:len(p) - len(m)])
    room = 160 - len(t)
    return (s if len(s) <= room else s[:room - 10] + "...\\cut") + t


def _raise(e):
    raise e


class Truncated(Exception):
    """R2-MF6: the gate's time budget ran out inside a row."""


DEADLINE = None   # R2-MF6: time.monotonic() past which a walk or a read stops (None: unbounded)


def _tick():
    if DEADLINE is not None and time.monotonic() > DEADLINE:
        raise Truncated()


def _iwalk(tb: bytes):
    """F-N5: os.walk without recursion; F-N1: an unreadable folder raises (os.walk would skip it silently)."""
    stack = [tb]
    while stack:
        _tick()
        d = stack.pop()
        try:
            ents = list(os.scandir(d))
        except OSError as e:
            _raise(e)
        dirs = sorted(x.name for x in ents if x.is_dir(follow_symlinks=False))
        files = sorted(x.name for x in ents if not x.is_dir(follow_symlinks=False))
        COUNT["scandir"] += 1
        yield d, dirs, files
        stack.extend(os.path.join(d, x) for x in reversed(dirs))


def _globsel(row: dict) -> str:
    return row["a2"] if row["kind"] in ("pattern-required", "pattern-forbidden") else row["a1"]


def _prune(row: dict, root: str | None = None) -> tuple:
    """R-PRUNE (post hoc, 20:16, after R-P1 failed on 3 constraint rows): a project row prunes PRUNE, except a folder
    that one of its globs names explicitly (`.swarmer/crossroads/records/*`, `.git/index`).
    R2-MF3: PRUNE holds the state folder in every language, and the globs are localized first."""
    if row["scope"] != "project":
        return ()
    globs = [_loc_glob(g, root) for g in _globsel(row).split("|")]
    return tuple(x for x in PRUNE if not any(g.startswith(x.decode() + "/") for g in globs))


def _walk(top: str, prune: tuple = ()):
    """Regular files and names under top, never following symlinks; yields (relpath_str, abspath_bytes, is_file).
    R-P1: inside run_rows the listing of a folder is made once and shared by every row (CACHE)."""
    key = ("walk", top, prune)
    if CACHE is not None and key in CACHE:
        yield from CACHE[key]
        return
    got = list(_walk1(top, prune))
    if CACHE is not None:
        CACHE[key] = got
    yield from got


def _rel(p: bytes, tbs: bytes) -> str:
    """R6-6 (AT-049-5 amended, the 8 s lesson budget): the path below the walk's top by its prefix, which equals
    os.path.relpath here (p is always os.path.join of the top and the names below it) at a tenth of the cost."""
    return _nfc(p[len(tbs):].decode("utf-8", "surrogateescape"))


HARDLINKS: set = set()   # R10-2 (arbitro-1, V2 HA-3): regular files skipped for a link count > 1, since run_rows began


def _regular(p: bytes) -> bool:
    """R6-6: one lstat, the same answer as isfile and not islink and st_nlink == 1.
    R10-2 (HA-3): a hard-linked file is still skipped (its bytes may live outside the lane), and is noted in HARDLINKS,
    so the run and the gate print one «checks: skipped (hard link)» line."""
    try:
        st = os.lstat(p)
    except OSError:   # as os.path.isfile: a name that vanished or cannot be stat'ed is not a regular file
        return False
    if stat.S_ISREG(st.st_mode) and st.st_nlink > 1:
        HARDLINKS.add(p)
        return False
    return stat.S_ISREG(st.st_mode) and st.st_nlink == 1


def _walk1(top: str, prune: tuple):
    tb = os.fsencode(top)
    tbs = os.path.join(tb, b"")
    for d, dirs, files in _iwalk(tb):
        if prune and d == tb:
            dirs[:] = [x for x in dirs if os.fsencode(x) not in prune]
        dirs.sort()
        fs = set(files)   # D-arch-2 (post hoc, 20:19): `name in files` on a list made a large folder quadratic
        for name in sorted(dirs + files):
            p = os.path.join(d, name)
            yield _rel(p, tbs), p, (name in fs and _regular(p))


def _nfc(rel: str) -> str:
    """R2-MF5 (Q7): one Unicode form for a name, so an NFD name (HFS+) and its NFC twin (Linux) give one finding.
    A name that is not UTF-8 keeps its surrogate escapes (normalization leaves them as they are)."""
    return unicodedata.normalize("NFC", rel)


def _lowext(rel: str) -> str:
    """R10-2 (HA-2): the path with its last extension in lower case (the rest kept)."""
    i = rel.rfind(".")
    return rel if i <= rel.rfind("/") else rel[:i] + rel[i:].lower()


def _match(rel: str, globs: str) -> bool:
    """A glob matches the whole relative path (`*` also crosses `/`); a leading `**/` means at any depth."""
    for g in globs.split("|"):
        if g.startswith("**/"):
            if fnmatch.fnmatchcase(rel, g[3:]) or fnmatch.fnmatchcase(rel, "*/" + g[3:]):
                return True
        elif fnmatch.fnmatchcase(rel, g):
            return True
    return False


LANES: set = set()        # F-T14: the lane folders (bytes, absolute) of the caller's enumeration; set by replay/gate


def _own(lane: str):
    """The lane's own files: the walk prunes a subfolder only if it is another enumerated lane (LANES).
    R-P1: listed once per lane inside run_rows."""
    key = ("own", lane)
    if CACHE is not None and key in CACHE:
        yield from CACHE[key]
        return
    got = list(_own1(lane))
    if CACHE is not None:
        CACHE[key] = got
    yield from got


def _own1(lane: str):
    tb = os.fsencode(lane)
    tbs = os.path.join(tb, b"")
    pr = PRUNED.setdefault(os.path.abspath(tb), [])
    del pr[:]
    for d, dirs, files in _iwalk(tb):
        keep = []
        for x in dirs:
            if os.path.abspath(os.path.join(d, x)) in LANES:
                continue
            if os.path.isfile(os.path.join(d, x, b"TASK.md")) and os.path.getsize(os.path.join(d, x, b"TASK.md")) > 0:
                pr.append(_rel(os.path.join(d, x), tbs))   # 5.5 (K-114): pruned, so named as a declared miss
                continue
            keep.append(x)
        dirs[:] = keep
        for name in sorted(files):
            p = os.path.join(d, name)
            if _regular(p):
                yield _rel(p, tbs), p, True


def _single(p: bytes) -> bool:
    return os.lstat(p).st_nlink == 1


CACHE = None              # R-P1: (kind, path) -> listing, and path -> bytes, for one lane; None outside run_rows
CACHE_BYTES = 64 << 20    # R-P1: the bytes kept per lane; past it a file is read again (memory stays bounded)
COUNT = {"scandir": 0, "open": 0}


def _read(p: bytes, raw: bool = False) -> bytes:
    # R36-1 (avversario-20-1, dbg20-1): the bytes on disk are cached; `raw` gives them as they are, else _unbom's text (R2-MF5)
    if CACHE is not None and ("read", p) in CACHE:
        data = CACHE[("read", p)]
    else:
        _tick()
        COUNT["open"] += 1
        with open(p, "rb") as fh:
            data = fh.read(MAXREAD)
        if CACHE is not None and CACHE.get("bytes", 0) + len(data) <= CACHE_BYTES:
            CACHE[("read", p)] = data
            CACHE["bytes"] = CACHE.get("bytes", 0) + len(data)
    return data if raw else _unbom(data)


_BOMS = ((b"\x00\x00\xfe\xff", "utf-32-be"), (b"\xff\xfe\x00\x00", "utf-32-le"), (b"\xef\xbb\xbf", "utf-8"),
         (b"\xfe\xff", "utf-16-be"), (b"\xff\xfe", "utf-16-le"))


def _unbom(data: bytes) -> bytes:
    """R2-MF5 (Q5): a file that opens with a BOM is matched as its UTF-8 text (a UTF-16 file hid secrets and
    canaries). Undecodable units become U+FFFD. Without a BOM the bytes are matched as they are: UTF-16 without a
    BOM stays unseen (declared limit)."""
    for bom, enc in _BOMS:
        if data.startswith(bom):
            return data[len(bom):].decode(enc, "replace").encode("utf-8")
    return data


def _big(p: bytes) -> bool:
    return os.path.getsize(p) > MAXREAD


def _hash(p: bytes) -> str:
    """F-A6: the sha256 of the whole file, streamed."""
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            _tick()   # R22-3 (K-082): a file is hashed whole, past MAXREAD; one tick per MiB
            h.update(b)
    return h.hexdigest()


INVOC = re.compile(r"`([^`\n]{1,400})`|^(?:\$ |    |\t)(.{1,400})$", re.M)   # R11-5 (N47 c): tab
SEP = {"&&", "||", ";", "|", "$(", "(", "`", "env", "time", "timeout", "sudo", "nohup", "exec", "nice", "command"}
# R12-2 (K-048, V2 HB-3): a reserved word opens a command position (if/then/do/elif/while/until/else, !, {); a
# wrapper is one by its base name (/usr/bin/env), and its options and their arguments are skipped (sudo -u bob)
KW = {"if", "then", "do", "elif", "while", "until", "else", "!", "{", "&"}   # & : a background list (HB-3 post hoc)
WRAP = {"env", "time", "timeout", "sudo", "nohup", "exec", "nice", "command", "xargs"}
WRAPARG = {"-u", "-g", "-U", "-C", "-h", "-p", "-r", "-t", "-D", "-s", "-k", "-n", "-S", "-I", "-P", "-d", "-L", "-E",
           "-a", "--signal", "--kill-after", "--user", "--group", "--unset", "--chdir", "--adjustment"}
HEREDOC = re.compile(r"(?<!<)<<(?!<)(-?)[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\2", re.ASCII)


def _cmdpos(toks: list, i: int) -> bool:
    """R12-2 (K-048): token i is in command position. The rule before R12-2 (line start, after SEP, an assignment or
    a digit) is kept as it was, so this only adds positions: walking back over options, assignments, digits and a
    wrapper option's argument, it reaches a separator, a reserved word or a wrapper."""
    if i == 0 or toks[i - 1] in SEP or "=" in toks[i - 1] or toks[i - 1].isdigit():
        return True
    j = i - 1
    while j >= 0:
        t = toks[j]
        if t in SEP or t in KW or t.rsplit("/", 1)[-1] in WRAP:
            return True
        if t.startswith("-") or "=" in t or t.isdigit():
            j -= 1
            continue
        if j >= 1 and toks[j - 1] in WRAPARG:
            j -= 2
            continue
        return False
    return False


def _join(lines: list) -> list:
    """R12-2 (K-048, HB-5): a line ending in an odd run of backslashes continues on the next one (the shell's
    line continuation); the joined line takes the place of the first, the others become empty."""
    out, acc, k = [], None, 0
    for x in lines:
        if acc is not None:
            acc, k = acc + " " + x, k + 1
        else:
            acc, k = x, 0
        if (len(acc) - len(acc.rstrip("\\"))) % 2 == 1:
            acc = acc[:-1]
            continue
        out.append(acc)
        out.extend([""] * k)
        acc = None
    if acc is not None:
        out.append(acc)
        out.extend([""] * k)
    return out


def _sh_text(text: str) -> str:
    """F-A4: every line of a shell script is a command line (indented, so INVOC sees it). R12-2 (K-048): continued
    lines are joined (HB-5), and a here-document's body is data, not commands, so its lines are blank (HB-4): from
    the line holding an unquoted <<WORD or <<-WORD (not <<<) to the line that is WORD (tabs stripped for <<-)."""
    out, end, strip = [], None, False
    for x in _join(text.split("\n")):
        if end is not None:
            if (x.lstrip("\t") if strip else x) == end:
                end = None
            out.append("")
            continue
        out.append("    " + x)
        if "<<" in x:
            spans = [q.span() for q in QUOTED.finditer(x)]
            for m in HEREDOC.finditer(x):
                if not any(a <= m.start() < b for a, b in spans):
                    end, strip = m.group(3), m.group(1) == "-"
                    break
    return "\n".join(out)
QUOTED = re.compile(r"'[^'\n]*'|\"(?:[^\"\\\n]|\\.)*\"")   # R8-3 (K-009): a single- or double-quoted string literal
# R10-2 (arbitro-1, V2 HA-6): in Markdown an apostrophe after a letter or a digit is an elision (l'agente), not a quote;
# a shell script keeps the shell's reading (QUOTED)
QUOTED_MD = re.compile(r"(?<!\w)'[^'\n]*'(?!\w)|\"(?:[^\"\\\n]|\\.)*\"")
ARGOPT = {"X", "W", "Q"}     # F-A4: options of python3 that take the next token as their argument
# R2-MF5 (Q6): the names a Python interpreter is called by: python3, python3.N, python, py (the Windows launcher),
# each with an optional .exe; `py -3` is a launcher option, so it counts as an option without the row's flag
PROGS = {"python3": r"(?:python3(?:\.[0-9]{1,2})?|python|py)(?:\.exe)?"}   # case-sensitive: re.I fired on prose «(Python < 3.11)» (dbg t43, 05:09, post hoc)


def _unfence(text: str) -> str:
    """F-A4: a fenced block's lines are command lines (indented, so INVOC sees them).
    R10-2 (arbitro-1, V2 HA-4): a fence opens with ``` or ~~~ (CommonMark) and closes on a fence of the same character,
    so a ~~~ line inside a ``` block is a line of the block. R10-4 (T40): a text with no fence is returned as it is,
    which is the text the loop would build."""
    if "```" not in text and "~~~" not in text:
        return text
    out, fence = [], None
    for line in text.split("\n"):
        s = line.lstrip()
        c = s[:1]
        n = len(s) - len(s.lstrip(c)) if c in ("`", "~") else 0   # R11-4 (N47): the fence's run length
        # R12-2 (K-048, V2 HB-1/HB-2, CommonMark 4.5): a backtick opener whose info string holds a backtick is an
        # inline span, and a line indented 4 or more columns (a tab is 4) is indented code, not a fence
        ind = sum(4 if ch == "\t" else 1 for ch in line[:len(line) - len(s)])
        if n >= 3 and fence is None and (ind >= 4 or (c == "`" and "`" in s[n:])):
            n = 0
        if n >= 3 and fence is None:
            fence = (c, n)
            out.append("")
            continue
        if fence is not None and n >= 3 and c == fence[0] and n >= fence[1] and s[n:].strip() == "":
            fence = None
            out.append("")
            continue
        out.append("    " + line if fence else line)
    return "\n".join(_join(out))   # R12-2 (K-048, HB-5): a continued line in a block is one command


def _invocations(text: str, prog: str, sh: bool = False):
    """Documented command lines: backtick spans and indented or `$ ` lines. Yields the option tokens of each call.
    R10-2: `sh` (a shell script) reads quotes as the shell does; otherwise as Markdown (QUOTED_MD).
    R10-4 (T40): for python3 only the lines holding "py" are searched. A match of INVOC never crosses a line end (no
    alternative matches "\n") and `^`/`$` are line anchors, so the matches are those of the whole text that hold "py"."""
    prx = re.compile(r"(?:.*[/\\])?" + PROGS.get(prog, re.escape(prog)), re.ASCII)   # dbg-F5 (T40): compiled once, not per token
    quoted = QUOTED if sh else QUOTED_MD
    t = _unfence(text)
    ms = (m for ln in t.split("\n") if "py" in ln for m in INVOC.finditer(ln)) if prog == "python3" else INVOC.finditer(t)
    for m in ms:
        if prog == "python3" and "py" not in m.group(0):   # R3-o1 (T40): every name of PROGS holds "py"; no span, no token
            continue
        # F-T42: a separator needs no space around it (`a.py;python3 b.py`)
        # R8-3 (K-009, AMENDMENT_6): a `python3 …` only inside a string literal is not an invocation; a quoted
        # string is one word, so `python3 "my x.py"` still calls a script; a double-quoted `$(…)` still runs
        span = quoted.sub(lambda q: q.group(0) if q.group(0).startswith('"') and ("$(" in q.group(0) or "`" in q.group(0)) else "Q",
                          m.group(1) or m.group(2) or "")
        toks = re.findall(r"&&|\|\||\$\(|[;|(`&]|[^\s;|()&'\"`]+", span)   # dbg5-F3: a backtick runs a command; R12-2: & too
        for i, t in enumerate(toks):
            if (prog != "python3" or "py" in t) and prx.fullmatch(t) and _cmdpos(toks, i):   # R12-2 (K-048, HB-3)
                rest = toks[i + 1:]
                if not rest:
                    continue                     # a bare mention is not an invocation
                opts, target, skip = [], None, False
                for r in rest:
                    if skip:
                        skip = False
                        continue
                    if r.startswith("-") and not r.startswith("--") and len(r) > 1:
                        opts.append(r[1:])
                        if r[1:] in ARGOPT:
                            skip = True
                            continue
                        if r[1:][-1:] in ("c", "m"):
                            target = r
                            break
                    else:
                        target = r
                        break
                # post hoc (17:51, after the registered replay): a call names a script or -c/-m; `python3 >= 3.8`
                # is a version, not a call
                # F-T42/T43: a long option (--version, --help) runs no code; F-A4: a script without .py, or stdin
                if target and ((target.startswith("-") and not target.startswith("--")) or target.startswith("<")
                               or re.fullmatch(r"(?!-)[\w./${}-]*[A-Za-z_][\w./${}-]*", target)):
                    yield opts


# ---- R10-3 (T23, AMENDMENT_7): the names of a lane's files, never guessed ----
# The engine's own table of the convening's file names (compat.CONVENE_FILES and CONVENE_PATTERNS of 40848fb), copied:
# r10own.py tests that it equals the engine's. A convening's dialect is its manifest's name (compat.convene_dialect).
CONVENE_FILES_IT = {
    "MANIFEST.json": "MANIFESTO.json", "CONTRACT.md": "CONTRATTO.md", "TASK.md": "TASK.md",
    "DELIVERABLE.md": "CONSEGNA.md", "SNAPSHOT.json": "FOTO.json", "SEALS.jsonl": "SIGILLI.jsonl",
    "EARLY_CLOSURE.json": "CHIUSURA_ANTICIPATA.json", "MAP.json": "MAPPA.json", "CONSOLIDATION.md": "CONSOLIDAMENTO.md",
    "01-translation": "01-traduzione", "CARDS.md": "SCHEDE.md", "02-signatures": "02-firme", "README.md": "LEGGIMI.md",
    "03-triage": "03-triage", "TRIAGE.md": "TRIAGE.md", "04-tournament": "04-torneo", "TOURNAMENT.md": "TORNEO.md",
    "05-selection": "05-selezione", "SELECTION.md": "SELEZIONE.md", "SOLUTION.md": "SOLUZIONE.md",
    "VERIFICATION.md": "VERIFICA.md", "MEASUREMENT_PLAN.md": "PIANO_MISURE.md", "ATTACK.md": "ATTACCO.md",
    "PREDICTIONS.md": "PREVISIONI.md", "COUNTERCHECKS.md": "CONTROPROVE.md", "DEFECTS.md": "DIFETTI.md",
    "MEASUREMENTS.md": "MISURE.md", "VERDICT.md": "VERDETTO.md", "CLOSURE.md": "CHIUSURA.md",
    "HYPOTHESIS_CARD.md": "SCHEDA_IPOTESI.md",
    "00-sentinel": "00-sentinella", "SENTINEL.md": "SENTINELLA.md", "HIDDEN_ASSUMPTIONS.md": "ASSUNZIONI_NASCOSTE.md",
    "REVISION.md": "REVISIONE.md", "work": "lavoro", "status.md": "stato.md",
    "CONTRADICTIONS.jsonl": "CONTRADDIZIONI.jsonl",
}
CONVENE_PATTERNS_IT = [
    (r"agent-(\d+)", "agent-{0}", r"agente-(\d+)", "agente-{0}"),
    (r"\.(.+)\.lanes", ".{0}.lanes", r"\.(.+)\.corsie", ".{0}.corsie"),
    (r"AMENDMENT_(A?\d+)\.md", "AMENDMENT_{0}.md", r"EMENDAMENTO_(A?\d+)\.md", "EMENDAMENTO_{0}.md"),
]
MANIFESTS = {"en": "MANIFEST.json", "it": "MANIFESTO.json"}


def _it1(x: str) -> str:
    if x in CONVENE_FILES_IT:
        return CONVENE_FILES_IT[x]
    for crx, _ct, _irx, itp in CONVENE_PATTERNS_IT:
        m = re.fullmatch(crx, x)
        if m:
            return itp.format(*m.groups())
    return x


NAMES = {"en": lambda x: x, "it": lambda x: "/".join(_it1(c) for c in x.split("/"))}   # as compat.localize_path
NAMED_A2 = ("pattern-required", "pattern-forbidden", "token-confined", "names-allowed", "time-order")
LAYOUT = "layout"   # R10-3: replay's mode: a lane's names by its convening, canonical when it has none (as before)


def _row_names(row: dict) -> list:
    xs = (row["a1"].split("|") if row["kind"] == "time-order" else []) + \
         (row["a2"].split("|") if row["kind"] in NAMED_A2 else [])
    return [x.split("/")[-1] for x in xs]


def _named(row: dict) -> bool:
    """R10-3: the row names a file whose name differs by language, so its verdict depends on the names."""
    return any(NAMES["it"](x) != x for x in _row_names(row))


def lane_language(lane: str) -> str | None:
    """R10-3: the dialect of the convening a lane belongs to, by the engine's layout: <conv>/<f1|f2|f5|f5_n>/<lane> or
    <conv>/<f3|f4|f4_n>/<H-nnn>/<lane>, the convening holding exactly one manifest (MANIFEST.json or MANIFESTO.json).
    None when the folder is not a lane of a convening."""
    a = os.path.abspath(lane)
    p1, p2 = os.path.dirname(a), os.path.dirname(os.path.dirname(a))
    cands = []
    ph1, ph2 = os.path.basename(p1), os.path.basename(p2)
    if ph1 in ("f1", "f2", "f5") or (ROUND.fullmatch(ph1) and ph1.startswith("f5_") and int(ph1[3:]) >= 2):
        cands.append(os.path.dirname(p1))
    if re.fullmatch(r"H-[0-9]{3}", ph1, re.ASCII) and (ph2 in ("f3", "f4") or (
            ROUND.fullmatch(ph2) and ph2.startswith("f4_") and int(ph2[3:]) >= 2)):
        cands.append(os.path.dirname(p2))
    for c in cands:
        got = [l for l, m in MANIFESTS.items() if os.path.isfile(os.path.join(c, m))]
        if len(got) == 1:
            return got[0]
    return None


def language(root: str | None) -> str | None:
    """R10-3 (AMENDMENT_7): the swarm's language from <root>/swarmer/LANGUAGE (a known code, or None)."""
    if root is None:
        return None
    try:
        with open(os.path.join(root, "swarmer", "LANGUAGE"), "rb") as fh:
            v = fh.read(17)
            if len(v) > 16:   # R11-7 (N52)
                return None
            v = v.decode("ascii").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return v if v in NAMES else None


def _names_for(row: dict, lane: str, root: str | None, strict: bool = True):
    """R10-3 (T23): the name function of a row called without one. A row that names no localized file needs none.
    Otherwise: the lane's convening's dialect, then <root>/swarmer/LANGUAGE; with neither, the canonical names,
    unless the lane holds a file named in another language's form of one of the row's names: then a strict call
    refuses (the caller names --name), and replay's (LAYOUT) keeps the canonical names, as before."""
    if not _named(row):
        return NAMES["en"]
    key = ("lang", lane, root)
    if CACHE is not None and key in CACHE:
        lang = CACHE[key]
    else:
        lang = lane_language(lane) or language(root)
        if CACHE is not None:
            CACHE[key] = lang
    if lang is None:
        # No language is known. A file named in a dialect's form of a name the row uses (PREVISIONI.md for
        # PREDICTIONS.md) would get the canonical verdict in the wrong language: a strict call refuses. With no such
        # file, each name the row uses is canonical where it exists (a dialect's lane never holds a name the engine
        # localizes, compat.localize_path), and where neither form exists the canonical and the dialect's names give
        # the same verdict (r10own.py t23_equal tests it per kind), so the canonical names are not a guess.
        xs = _row_names(row)
        other = {NAMES["it"](x) for x in xs} - set(xs)
        files = _own(lane) if row["scope"] == "lane" else _walk(root or lane, _prune(row, root or lane))
        if strict and any(rel.split("/")[-1] in other for rel, _p, isf in files if isf):
            raise Refused("names: not given (--name), and the lane has files named in another language")
        return NAMES["en"]
    return NAMES[lang]


def check(row: dict, lane: str, root: str | None = None, base: dict | None = None, name=None) -> list[str]:
    """The relative paths (or '.') where the row fires. Empty: silent. [NA] : the row does not apply.
    R10-3 (T23): `name` maps a canonical file name to the lane's; None (not given) takes it from the lane's
    convening or <root>/swarmer/LANGUAGE, and refuses when neither says (a verdict is never given in another
    language's names); LAYOUT is replay's mode."""
    if name is None or name == LAYOUT:
        name = _names_for(row, lane, root, strict=name is None)
    k = row["kind"]
    a1 = "|".join(name(x) for x in row["a1"].split("|")) if k in ("time-order",) else row["a1"]
    a2 = "|".join(name(x) for x in row["a2"].split("|")) if k in ("pattern-required", "pattern-forbidden", "token-confined", "names-allowed", "time-order") else row["a2"]
    top = lane if row["scope"] == "lane" else (root or lane)
    prune = _prune(row, top)
    if row["scope"] == "project":   # R2-MF3: `.swarmer/…` and `.swarmer/crossroads/…` name the folders that exist
        if k in ("pattern-required", "pattern-forbidden"):
            a2 = "|".join(_loc_glob(g, top) for g in a2.split("|"))
        elif k not in ("name-encoding", "invocation-flag", "token-confined", "time-order"):
            a1 = "|".join(_loc_glob(g, top) for g in a1.split("|"))
    fired: list[str] = []
    if k == "name-encoding":
        for rel, p, _ in _walk(top, prune):
            try:
                os.path.basename(p).decode("utf-8")
            except UnicodeDecodeError:
                fired.append(rel)
        return fired
    if k == "token-confined":
        task = os.path.join(lane, name("TASK.md"))
        if not os.path.isfile(task):
            return [NA]
        toks = set(PATTERNS["canary"].findall(_read(os.fsencode(task))))
        if not toks:
            return [NA]
        allowed = set(a2.split("|"))
        for rel, p, isf in _own(lane):
            if rel.split("/")[-1] not in allowed and (lambda b: any(t in b for t in toks))(_read(p)):
                fired.append(rel)
        return fired
    if k == "time-order":
        def first(name):
            for rel, p, isf in _own(lane):
                if rel == name:
                    t = [x for x in ISO.findall(_read(p).decode("utf-8", "replace")) if _iso(x)]   # R3-o2
                    return min(t, key=_ts) if t else None
            return None
        ta, tb = first(a1), first(a2)
        if ta is None or tb is None:
            return [NA]
        return [a1] if _ts(ta) > _ts(tb) else []
    if k in ("glob-present", "glob-absent"):
        hits = [rel for rel, p, _ in _walk(top, prune) if _match(rel, a1)]
        if k == "glob-absent":
            return hits
        return [] if hits else ["."]
    if k == "fingerprint-protected":
        if base is None or row["id"] not in base:
            return [NA]
        now = {rel: _hash(p) for rel, p, isf in _walk(top, prune) if isf and _match(rel, a1)}
        old = base[row["id"]]
        # R2-MF8 (A10, T10c): the records store is append-only, so a new record is not a violation; a changed or
        # removed record, and a new file anywhere else, still fire
        rec = _records_prefix(top)
        return sorted(r for r in set(now) | set(old) if now.get(r) != old.get(r)
                      and not (r not in old and rec is not None and r.startswith(rec)))
    any_file = False
    miss: dict = {}   # 5.5 (X-8..X-10): K# -> the first path where its condition holds, for the two import rows
    files = _own(top) if row["scope"] == "lane" else _walk(top, prune)
    imp = k == "stdlib-imports-only" or (k == "pattern-forbidden" and a1 == "net-import")
    if imp and row["scope"] == "lane":
        files = list(files)
        for rel, p, isf in files:
            if isf and rel.endswith(".pyc") and "__pycache__" not in rel.split("/") and "K-112" not in miss:
                miss["K-112"] = rel + MISS["K-112"]
        pr = PRUNED.get(os.path.abspath(os.fsencode(top))) or []
        if pr:
            miss["K-114"] = pr[0] + MISS["K-114"]
    sel = {"pattern-required": a2, "pattern-forbidden": a2, "invocation-flag": "**/*.md|**/*.sh"}.get(k, a1)
    for rel, p, isf in files:
        _tick()   # P10-6 (b): a cached listing and cached bytes reach no other tick (copies of a row on one lane)
        # R10-2 (arbitro-1, V2 HA-2): the r3 selector matches the extension in any case (NOTES.MD, run.Sh)
        if not isf or not _match(_lowext(rel) if k == "invocation-flag" else rel, sel):
            continue
        if k == "names-allowed":
            if rel.split("/")[-1] not in set(a2.split("|")):
                fired.append(rel)
            continue
        any_file = True
        raw = _read(p, True)   # R36-1 (dbg20-1): the two import rows read the bytes on disk, never _unbom's text
        data = _unbom(raw)
        if k != "byte-cap" and _big(p):
            fired.append(rel + TRUNC)
            continue
        if k == "pattern-required" and not PATTERNS[a1].search(data):
            fired.append(rel)
        elif k == "pattern-forbidden" and (PATTERNS[a1].search(data) or (a1 == "net-import" and rel.endswith(".py")
                                           and set(_impf(raw, rel, fired)) & NET)):
            fired.append(rel)
        elif k == "literal-required" and a2.encode() not in data:
            fired.append(rel)
        elif k == "literal-forbidden" and a2.encode() in data:
            fired.append(rel)
        elif k == "byte-cap" and os.path.getsize(p) > int(a2):
            fired.append(rel)
        elif k == "invocation-flag":
            if a1 == "python3" and b"py" not in data:   # R6-6: every name of PROGS holds "py" (R3-o1): no call here
                continue
            text = data.decode("utf-8", "replace")
            sh = _lowext(rel).endswith(".sh")
            if sh:   # F-A4: every line of a shell script is a command line; R12-2: heredocs and continuations
                text = _sh_text(text)
            for opts in _invocations(text, a1, sh):
                if not any(set(a2) <= set(o) for o in opts):
                    fired.append(rel)
                    break
        elif k == "stdlib-imports-only":
            local = {os.fsdecode(x)[:-3] for x in os.listdir(os.path.dirname(p)) if os.fsdecode(x).endswith(".py")}
            for mod in _impf(raw, rel, fired):
                if mod not in STDLIB and mod not in local and mod != "__future__":
                    fired.append(rel)
                    break
                if mod not in STDLIB and mod in local and mod != "__future__" and not miss.get("K-111"):
                    miss["K-111"] = rel + MISS["K-111"]   # 5.5 (K-111): the same-folder exemption hid it
    if k == "pattern-required" and not any_file:
        return [NA]
    return fired + [miss[x] for x in sorted(miss)]


def _records_prefix(root: str) -> str | None:
    """`<state>/<store>/records/`, relative to root, in the language that exists (R2-MF8)."""
    try:
        sd = store_dir(state_dir(root))
    except Refused:
        return None
    return None if sd is None else os.path.relpath(os.path.join(sd, "records"), root).replace(os.sep, "/") + "/"


def _impf(data: bytes, rel: str, fired: list) -> list[str]:
    """dbg13-2 (A7): _imports for one file of check(); a ParseLimit fires that file (rel + PLIM) and gives no import."""
    try:
        return _imports(data)
    except ParseLimit as e:
        fired.append(rel + PLIM)
        if e.args[:1] == ("CODEC",):   # R32-1 (Fix A): the refusal's reason, printed once per file by `run`
            CODEC_WHY[rel] = e.args[1]
        return []


CODEC_WHY = {}   # R32-1: relative path -> the reason its codec refused it (Fix A); filled by _impf, sent by a child pass


def _imports(data: bytes) -> list[str]:
    """F-T17: the top modules a .py imports: import, from, __import__("m") and importlib.import_module("m")."""
    if CACHE is not None:   # dbg3-F6 (T40): two rows (c-stdlib, c-no-network) parse the same file; one parse per lane
        k = ("imports", data)
        if k not in CACHE:
            try:
                CACHE[k] = _imports1(data)
            except ParseLimit as e:   # R24-2: the second row gets the same ParseLimit without a second parse
                CACHE[k] = e
        if isinstance(CACHE[k], ParseLimit):
            raise ParseLimit(*CACHE[k].args)
        return list(CACHE[k])
    return _imports1(data)


PARSE_RATE = 256 << 10   # R22-3 (K-082): bytes per second that ast.parse is taken to reach at least; the slowest measured
                         # shape is 0.38 MB/s (3.10, «a;» repeated), dense code 0.4-1.2 MB/s, plain code 1.2-2.7 MB/s


PARSE_CAP = 256 << 10   # dbg12-2 (A4): 3.12 and 3.14 parse f-strings in time growing with the bytes after each one
                        # (quadratic); under a deadline, or in a gate pass's child, a larger file is not parsed:
                        # R28-2 (vm14-2, K-098) it fires as `<path>\x00ParseLimit` in both forms
CAPPED = False   # R28-2 (vm14-2, K-098): True only in a gate pass's child (_pass), which has no deadline of its own


class ParseLimit(ValueError):
    """R24-2 (K-089, AMENDMENT_17 2 (a)): ast.parse gave up on a file (MemoryError «Parser stack overflowed», or
    RecursionError). R25-2 (dbg13-2, A7): check() catches it per file (_impf): that file fires as `<path>\x00ParseLimit`
    (the refusal named, fail-closed for the two import rows), and the lane's other files are still checked."""


_DYN = re.compile(r"__import__|import_module")
_GAP = re.compile(r"(?:\s|\\\r?\n|#[^\r\n]*)*")   # whitespace, line continuations and comments between two tokens
_LIT = re.compile(r"""(?:'([^'\\\r\n]*)'|"([^"\\\r\n]*)")""")   # one plain one-line string, no escape
_PFX = re.compile(r"[A-Za-z]{1,2}(?=['\"])")
DYN_WIN = 256   # R30-1: each scan of _dyn1 looks at most this many characters ahead, so the reading stays linear in the text
# R31-1 (avversario-17-1, dbg17-1, K-103): an identifier run of the fallback text: ASCII word characters and every non-ASCII
# character (a Pc like U+FF3F `＿`, an Mn or Mc is an identifier character but no `\w`); each run is matched once (linear)
_RUN = re.compile("[0-9A-Za-z_\x80-\U0010ffff]+")
_COOKIE = re.compile(rb"^[ \t\f]*#.*?coding[:=][ \t]*([-\w.]+)")   # PEP 263, as CPython reads it on line 1 or 2
_UTF8 = (b"utf-8", b"utf_8", b"utf8", b"u8", b"utf", b"cp65001")


# R32-1 (Fix A, AMENDMENT_22, K-103 vm17-1/vm17-2, K-104): the closed allowlist of ASCII-transparent single-byte codecs.
# A cookie name is compared after lower-casing and collapsing every run of other characters than [0-9a-z] into one `_`
# (no codec lookup, K-088). Each codec here maps every byte 0x00-0x7f to that ASCII character and every byte 0x80-0xff
# to at most one character, so an ASCII run of the true text is the same run in the fallback text, and each non-ASCII
# byte is one non-ASCII char there (R31-1's wildcard). Every other cookie fails closed for c-stdlib and c-no-network.
_SAFE = frozenset([b"latin_1", b"latin1", b"latin", b"l1", b"iso_8859_1", b"iso8859_1", b"8859", b"cp819", b"ibm819",
                   b"iso_ir_100", b"csisolatin1", b"cp1252", b"windows_1252", b"koi8_r", b"koi8_u"]
                  + [b"iso%s8859_%d" % (s, n) for s in (b"", b"_") for n in (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 16)])
_LATIN1_PFX = (b"latin-1-", b"iso-8859-1-", b"iso-latin-1-")   # CPython's tokenizer reads these as iso-8859-1
_LINES = re.compile(rb"([^\r\n]*)(?:\r\n|\r|\n)?([^\r\n]*)")   # dbg18-1: lines 1 and 2, no copy of the tail


def _cookie(data: bytes) -> bytes | None:
    """R32-1: the PEP 263 cookie as CPython's tokenizer finds it (lines 1-2, by regex, no codec lookup), or None.
    Line 2 is read only when line 1 holds nothing but blanks (space, tab, form feed) before a `#` or its end.
    R33-1 (dbg18-1): a line ends at CR LF, a bare CR or LF, as in CPython's tokenizer; only lines 1-2 are matched (no copy)."""
    for line in _LINES.match(data).groups():   # dbg18-1: a line ends at CR LF, CR or LF, as CPython's tokenizer reads it
        m = _COOKIE.match(line)
        if m:
            return m.group(1)
        if line.lstrip(b" \t\f")[:1] not in (b"", b"#"):
            return None   # CPython stops looking after a line holding anything but a comment
    return None


def _utf8name(n: bytes) -> bool:
    n = n.lower()
    return n in _UTF8 or n.replace(b"_", b"-").startswith(b"utf-8-")


# R32-1/R34-1: the latin-1 names of Fix A's allowlist, for _allowed (reporting only: _codec_why, _fallback). R35-1
# (AMENDMENT_24) withdrew the allowlist from c-stdlib and c-no-network, and with it R34-1's fixed tables.
_LATIN1 = frozenset([b"latin_1", b"latin1", b"latin", b"l1", b"iso_8859_1", b"iso8859_1", b"8859", b"cp819", b"ibm819",
                     b"iso_ir_100", b"csisolatin1"])


def _allowed(n: bytes) -> str | None:
    """R34-1: the canonical codec of a cookie name on Fix A's allowlist (R32-1's rule, no codec lookup), or None."""
    low = n.lower()
    if low.replace(b"_", b"-").startswith(_LATIN1_PFX):
        return "latin_1"   # CPython's tokenizer reads these as iso-8859-1
    k = re.sub(rb"[^0-9a-z]+", b"_", low).strip(b"_")
    if k not in _SAFE:
        return None
    if k in _LATIN1:
        return "latin_1"
    if k in (b"cp1252", b"windows_1252"):
        return "cp1252"
    if k in (b"koi8_r", b"koi8_u"):
        return k.decode("ascii")
    return "iso8859_" + k.rsplit(b"_", 1)[1].decode("ascii")


# R35-1 (AMENDMENT_24, U-8aa449791afb; K-109 vm19-1, K-110 sentinel-22-1): the cookie key on lines 1-2, read anywhere in
# the line, whether or not a given CPython would honour it there (no runtime's cookie search is mirrored). The name after it
# is read as CPython's tokenizer reads one: spaces and tabs, then [-A-Za-z0-9_.] (`\w` of a bytes pattern is ASCII).
_KEY = re.compile(rb"coding[:=]")
_KEYNAME = re.compile(rb"coding[:=][ \t]*([-\w.]*)")
_UTF8_SPELLINGS = (b"utf-8", b"utf8", b"utf-8-sig")   # lower-cased, `_` read as `-`: each one is UTF-8 on every CPython
COOKIE_LINE = 1000   # bytes: a line 1 or 2 holding the key is read whole by every reader of the domain (pieces: 8 191 B)


def _text(data: bytes) -> str:
    """R35-1 (AMENDMENT_24): the one text that c-stdlib and c-no-network read, or ParseLimit("CODEC", why): that file
    fires `<path>\\x00ParseLimit` for both rows and `run` prints why. R36-1 (dbg20-4): `data` is the file's bytes on disk
    (check() passes `_read(p, True)`, never `_unbom`'s text), and the text is their strict UTF-8 decode after one leading
    UTF-8 BOM; no other codec is read. A UTF-16 or UTF-32 BOM file is therefore always refused: `00 00 FE FF` and
    `FF FE 00 00` hold NUL, and the bytes FE and FF never occur in UTF-8 («undecodable»).
    - Any NUL byte: «NUL» (R34-1, vm18-1).
    - Each `coding:` or `coding=` on line 1 or 2 (a line ends at CR LF, CR or LF), anywhere in the line: the name after
      it, read as CPython reads one, must be a UTF-8 spelling (utf-8, utf8 or utf-8-sig, in any case, `_` for `-`), else
      «codec <name>». Fix A's allowlist is withdrawn for these two rows (K-109, K-110).
    - When line 1 or 2 holds the key, each of the two lines must be at most COOKIE_LINE bytes, else «COOKIE»: CPython
      3.8 and 3.9 read a file in 8 191-byte pieces, so on a longer line they can miss a cookie, cut its name, or lose the
      line after a cookie they honour (K-110); under the bound every reader of the domain reads both lines whole.
    - Bytes that are no strict UTF-8, with or without a UTF-8 BOM: «undecodable» (S2). This is stricter than CPython,
      which takes such bytes inside a comment in import mode on 3.8-3.13 (f4_19 V2 HD4) and, after a BOM, in file mode too."""
    if b"\0" in data:
        raise ParseLimit("CODEC", "NUL")
    d = data[3:] if data[:3] == b"\xef\xbb\xbf" else data
    lines = _LINES.match(d).groups()
    if _KEY.search(lines[0]) or _KEY.search(lines[1]):
        for line in lines:
            for m in _KEYNAME.finditer(line):
                n = m.group(1)
                if n and n.lower().replace(b"_", b"-") not in _UTF8_SPELLINGS:
                    raise ParseLimit("CODEC", "codec " + n[:64].decode("ascii"))   # the name pattern is ASCII
        if len(lines[0]) > COOKIE_LINE or len(lines[1]) > COOKIE_LINE:
            raise ParseLimit("CODEC", "COOKIE")
    try:
        return d.decode("utf-8")
    except UnicodeDecodeError:
        raise ParseLimit("CODEC", "undecodable") from None


def _codec_why(data: bytes, parsed: bool) -> str | None:
    """R32-1 (Fix A): why the two import rows refuse this file, or None. `data` is the file without its UTF-8 BOM.
    A cookie naming a codec neither UTF-8 nor on _SAFE: «codec <name>» (escape codecs, utf-7, every multibyte codec,
    every other codec), whether ast.parse took the text (K-104) or not (K-103). When ast.parse refused the text
    (parsed False), bytes that are no strict UTF-8 without an allowlisted cookie: «undecodable»."""
    n = _cookie(data)
    if n is not None and not _utf8name(n):
        if _allowed(n):   # R34-1: the same allowlist rule as _text, in one place
            return None
        return "codec " + n[:64].decode("ascii")   # the cookie regex takes ASCII only; GRAMMAR caps the name at 64
    if parsed:
        return None
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return "undecodable"
    return None


def _exact(data: bytes) -> bool:
    """R31-1: True when the fallback text is the file's own text: the bytes are UTF-8 and no cookie names another codec.
    Read without any codec lookup (R24-1, K-088): the cookie by regex on lines 1-2, the bytes by a strict UTF-8 decode."""
    n = _cookie(data)
    if n is not None and not _utf8name(n):
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def _folds(run: str, exact: bool) -> bool:
    """R31-1 (avversario-17-1, dbg17-1): True when the run can be `__import__` or `import_module` for CPython, which
    NFKC-folds identifiers (PEP 3131), so `__impºrt__` and `__ｉmport__` are `__import__`.
    exact (the text is the file's own): each non-ASCII char is its NFKC form, and a char whose form is not ASCII makes
    the run neither name (NFKC of a string is ASCII only when each char's own form is: no composite is ASCII).
    Not exact (another codec, undecodable bytes): each maximal run of non-ASCII chars stands for one or more chars of
    the true text, and the one char after it may be that true char's ASCII trail byte (Shift_JIS, Big5, GBK, GB18030,
    CP949): it is dropped, the wildcard covers it. Over-reads: extra candidates, read as calls (fail closed).
    Linear: the pattern stops growing past 13 chars, the longer name's length."""
    pat, n, i, k = [], 0, 0, len(run)
    while i < k and n <= 13:
        c = run[i]
        if c.isascii():
            pat.append(re.escape(c)); n += 1; i += 1
        elif exact:
            f = unicodedata.normalize("NFKC", c)
            if not f.isascii():
                return False
            pat.append(re.escape(f)); n += len(f); i += 1
        else:
            while i < k and not run[i].isascii():
                i += 1
            i += 1   # the ASCII trail byte a multibyte char may end with
            pat.append(".+"); n += 1
    if n > 13:
        return False
    p = "".join(pat)
    return any(re.fullmatch(p, t, re.S) for t in ("__import__", "import_module"))


def _gap(text: str, i: int) -> int:
    """R30-1: the end of the whitespace, line continuations and comments at i; a gap of DYN_WIN or more is ParseLimit."""
    j = _GAP.match(text, i, i + DYN_WIN).end()
    if j == i + DYN_WIN and j < len(text):
        raise ParseLimit("DYNAMIC")
    return j


def _dyn1(text: str, exact: bool = True) -> list[str]:
    """R30-1 (K-103, vm16-1): the regex fallback's reading of `__import__("m")` and `<x>.import_module("m")`, for a file
    ast.parse refused (a Latin-1 cookie file whose identifier became U+FFFD, a grammar newer than this interpreter).
    A name `__import__` or `import_module` (not part of a longer name) followed by `(` is a call. Its first argument,
    after whitespace, line continuations and comments: a one-line str literal (prefix none, r or u; no backslash, not
    triple-quoted) followed by `,` or `)` gives the value up to its first dot, as the AST reading does. A first argument
    that is no str constant (none, a name or keyword argument, a number, `*`, a list, a dict, bytes, an f- or t-string)
    gives nothing, as in the AST reading. Anything else (a parenthesized or concatenated literal, an escape, a triple
    quote, a character no expression starts with, a gap or a literal of DYN_WIN characters or more) raises
    ParseLimit("DYNAMIC"): that file fires `<path>\\x00ParseLimit` for the two import rows only (_impf), fail closed.
    It reads more than the AST does: also `builtins.__import__("m")`, `x.__import__("m")` and a bare
    `import_module("m")`, and a call written inside a string or a comment; those are extra fires, fail closed.
    R31-1 (avversario-17-1, dbg17-1): a non-ASCII identifier run that _folds to either name is one more candidate (exact:
    the text is the file's own, _exact); each candidate end is read once, in text order."""
    ends = {m.end() for m in _DYN.finditer(text)
            if not ((m.start() and ("a" + text[m.start() - 1]).isidentifier())
                    or (m.end() < len(text) and ("a" + text[m.end()]).isidentifier()))}   # not part of a longer name
    if not text.isascii():   # R31-1: the NFKC and undecodable forms (an ASCII text holds none)
        ends.update(m.end() for m in _RUN.finditer(text) if not m.group().isascii() and _folds(m.group(), exact))
    out = []
    for b in sorted(ends):
        i = _gap(text, b)
        if text[i:i + 1] != "(":
            continue   # not a call: the AST reading does not count it either
        i = _gap(text, i + 1)
        c = text[i:i + 1]
        p = _PFX.match(text, i)
        if p:
            if p.group().lower() not in ("r", "u"):
                if p.group().lower() in ("b", "rb", "br", "f", "rf", "fr", "t", "rt", "tr"):
                    continue   # bytes, f-string or t-string: not a str constant
                raise ParseLimit("DYNAMIC")
            i = p.end()
            c = text[i:i + 1]
        if c in "'\"" and c:
            s = _LIT.match(text, i, i + DYN_WIN)
            j = _gap(text, s.end()) if s else i
            if s and text[j:j + 1] in (",", ")") and text[s.start():s.start() + 3] not in ("'''", '"""'):
                out.append((s.group(1) if s.group(1) is not None else s.group(2)).split(".")[0])
                continue
            raise ParseLimit("DYNAMIC")
        if c == "" or c in ")*[{.-+~" or c.isdigit() or c.isidentifier():
            continue   # no argument, or a first argument that is no str constant
        raise ParseLimit("DYNAMIC")
    return out


_G = rb"(?:[ \t\f]|\\(?:\r\n|\r|\n))"   # R31-2 (dbg17-2): a blank, a form feed or a line continuation in a statement
_ID = rb"[A-Za-z_\x80-\xff][\w\x80-\xff]*"   # R31-2: one name, non-ASCII bytes allowed
_MN = _ID + rb"(?:" + _G + rb"*\." + _G + rb"*" + _ID + rb")*"   # a dotted module name, blanks around a dot allowed
_AS = rb"(?:" + _G + rb"+as" + _G + rb"+" + _ID + rb")?"
# a line start (or a bare CR) takes blanks only, so no two tries rescan one run of continuations (linear); `;` or `:` takes _G
_STMT = re.compile(rb"(?:^[ \t\f]*|(?<=\r)[ \t\f]*|[;:]" + _G + rb"*)(?:import" + _G + rb"+(" + _MN + _AS + rb"(?:" + _G + rb"*," + _G
                   + rb"*" + _MN + _AS + rb")*)|from" + _G + rb"+(" + _MN + rb")" + _G + rb"+import)", re.M)
_COMMA = re.compile(_G + rb"*," + _G + rb"*")
_HEAD = re.compile(_ID)


def _modname(b: bytes, exact: bool) -> str:
    """R31-2 (dbg17-2): the top name of an import statement in the fallback. ASCII: itself. Non-ASCII in the file's own
    text (exact): its NFKC form, as CPython and the AST reading give it. Non-ASCII in a text that is not the file's own
    (another codec, undecodable bytes): the true name is not known: ParseLimit("DYNAMIC"), fail closed (_impf)."""
    if b.isascii():
        return b.decode()
    if not exact:
        raise ParseLimit("DYNAMIC")
    return unicodedata.normalize("NFKC", b.decode("utf-8"))


def _imports1(data: bytes) -> list[str]:
    # R22-3 (K-082, vm11-1): one ast.parse has no _tick inside it, and a file up to MAXREAD takes up to ≈ 2.8 s. Under a
    # deadline, a parse that would end past it at PARSE_RATE is not started: the pass is truncated there, and the
    # findings so far are kept, as at any other tick. Without a deadline nothing changes. R24-3: a gate's passes run
    # in a child process with no deadline of its own (_pass), so the rate rule binds only the in-process fallback.
    # R28-2 (vm14-2, K-098): PARSE_CAP binds under a deadline and in a gate pass's child (CAPPED): a larger file is never
    # given to ast.parse; it fires as `<path>\x00ParseLimit` (_impf) and its siblings are still checked, in both forms.
    if (DEADLINE is not None or CAPPED) and len(data) > PARSE_CAP:
        raise ParseLimit("PARSE_CAP")
    if DEADLINE is not None and time.monotonic() + len(data) / PARSE_RATE > DEADLINE:
        raise Truncated()
    # R24-1 (K-088, vm12-1/vm12-2): the parser gets text, never bytes, so a PEP 263 cookie (idna, base64, euc_jp, ...)
    # never makes it look up a codec, which imports a module through the host's sys.path, where an engine folder may
    # stand. R35-1 (AMENDMENT_24): the text is _text's (NUL refused; strict UTF-8 under no cookie key or a UTF-8 one on
    # lines 1-2 of at most COOKIE_LINE bytes, else refused with its reason). Warnings (SyntaxWarning, DeprecationWarning)
    # are ignored, so none is formatted (linecache) or shown.
    text = _text(data)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(text)
    except (MemoryError, RecursionError) as e:   # R24-2 (K-089, vm12-3)
        raise ParseLimit(type(e).__name__) from None
    except (SyntaxError, ValueError):
        # R34-1 (AMENDMENT_23): the regex reading (_fallback) never decides c-stdlib nor c-no-network: a text this
        # interpreter cannot parse (a grammar newer than it, or none) fails both rows closed, with its reason
        raise ParseLimit("CODEC", "GRAMMAR") from None
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out += [a.name.split(".")[0] for a in n.names]
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            out.append(n.module.split(".")[0])
        elif (isinstance(n, ast.Call) and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)
              and ((isinstance(n.func, ast.Name) and n.func.id == "__import__")
                   or (isinstance(n.func, ast.Attribute) and n.func.attr == "import_module"))):
            out.append(n.args[0].value.split(".")[0])
    return out


def _fallback(data: bytes) -> list[str]:
    """R34-1: the regex reading of a file ast.parse refused (dbg12-4, R30-1, R31-1, R31-2, R32-1), kept for reporting
    only (the lab scans r34/t_scan34.py and r35/t_scan35.py): no row calls it, so it never makes c-stdlib or c-no-network
    pass (AMENDMENT_23).
    It may raise ParseLimit("DYNAMIC") or ParseLimit("CODEC", why) as before."""
    d = data[3:] if data[:3] == b"\xef\xbb\xbf" else data
    why = _codec_why(d, False)
    if why:
        raise ParseLimit("CODEC", why)
    exact = _exact(d)
    return [_modname(_HEAD.match(x).group(), exact) for m in _STMT.finditer(d)
            for x in _COMMA.split(m.group(1) or m.group(2))] + _dyn1(d.decode("utf-8", "replace"), exact)


_ISO_PARTS = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]{1,9}))?"
                        r"(?:([+-])([0-9]{2}):([0-9]{2})|Z)", re.ASCII)


def _iso(s) -> bool:
    """R3-o2 (N10): ISO with an offset and a real calendar time (no 02-30, no second 60)."""
    if not isinstance(s, str) or not ISO.fullmatch(s):
        return False
    try:
        _ts(s)
    except ValueError:
        return False
    return True


def _ts(s: str) -> float:
    """R2-MF5 (AT-038-4, Q4): the time of an ISO string with seconds and an offset or `Z`, a fraction allowed, the same
    on 3.10-3.14 (3.10's fromisoformat refuses `Z` and fractions of other than 3 or 6 digits)."""
    m = _ISO_PARTS.fullmatch(s)
    if not m:
        raise ValueError(f"not an ISO time with an offset: {s[:40]!r}")
    y, mo, d, h, mi, se, fr, sg, oh, om = m.groups()
    off = 0 if sg is None else (1 if sg == "+" else -1) * (int(oh) * 3600 + int(om) * 60)
    t = datetime.datetime(int(y), int(mo), int(d), int(h), int(mi), int(se),
                          tzinfo=datetime.timezone(datetime.timedelta(seconds=off)))
    return t.timestamp() + (int(fr) / 10 ** len(fr) if fr else 0.0)


def finding(row: dict, rel: str) -> str:
    """The one line a fire prints: id, kind, the row's sha12 and an escaped relative path. Never an argument.
    R2-MF5: the path is NFC-normalized before it is escaped."""
    return f"check {row['id']} ({row['kind']}, {row['sha256'][:12]}) fired: {_esc(_nfc(rel))}"


def miss_line(row: dict, rel: str) -> str:
    """5.5 (X-8..X-10): a declared miss of the row: its K# and the escaped path where the condition holds."""
    m = next(x for x in MISSES if rel.endswith(x))
    return f"check {row['id']} ({row['kind']}, {row['sha256'][:12]}) declared miss: {m[1:]} {_esc(_nfc(rel[:-len(m)]))}"


def withheld(row: dict, why: str) -> str:
    """R2-MF4: a row that does not run names itself and a reason from a closed set, never an argument."""
    return f"check {row['id']} ({row['kind']}, {row['sha256'][:12]}) withheld: {why}"


WHY = ("from does not resolve", "record superseded", "record absent", "stale")
# R26-2 (vm13-1, K-092, HA13-4): why a pass's child did not deliver it (one line each, after the items):
# Signal / Exit, it ended before the deadline without its end mark (a crash, never «budget spent»); Reaped, its status
# was taken by the host (an inherited SIGCHLD SIG_IGN, a host reaper); NotForked, os.pipe or os.fork failed
# (RLIMIT_NPROC, a pids limit, ENOMEM, EMFILE) and the pass ran in this process under its deadline (_pass1).
CHILD_WHY = ("Signal", "Exit", "Reaped", "NotForked")
CHILD: list = []   # this run's reasons, in order; cleared by run_rows
GRAMMAR = re.compile(r"check [a-z0-9][a-z0-9-]{0,39} \([a-z-]+, [0-9a-f]{12}\) (?:fired: [!-~]{1,160}|error: [A-Za-z]{1,40}"
                     r"|withheld: (?:" + "|".join(map(re.escape, WHY)) + r")"
                     r"|declared miss: K-11[124] [!-~]{1,160})"   # 5.5 (X-8..X-10)
                     r"|checks: rows not read|checks: rows not certified"   # 5.5 (H-049 §6 proposals 5 and 1)
                     r"|checks: not logged \([A-Za-z]{1,40}\)"   # 5.5 (K-117, f4_22 D1 (a))
                     r"|checks: (?:rows not read|not run) \([A-Za-z]{1,40}\)"
                     r"|checks: line [0-9]{1,9} refused \(field (?:" + "|".join(FIELDS + ("fields",)) + r")\)"
                     r"|checks: truncated \([0-9]{1,9} of [0-9]{1,9}\)"
                     r"|checks: state: both [.A-Za-z0-9_-]{1,64} and [.A-Za-z0-9_-]{1,64} exist"   # dbg3-F5
                     r"|checks: skipped \(hard link\)|checks: names not given \(--name\)"   # R10-2, R10-3
                     r"|checks: code cache off \([A-Za-z]{1,40}\)"   # R12-3 (K-049)
                     r"|checks: child \((?:" + "|".join(CHILD_WHY) + r")\)"   # R26-2 (vm13-1, K-092)
                     r"|checks: refused [!-~]{1,160} \(ParseLimit: (?:codec [-A-Za-z0-9_.]{1,64}|undecodable|NUL|GRAMMAR|COOKIE)\)",   # R32-1
                     re.ASCII)   # R34-1: NUL and GRAMMAR; R35-1: COOKIE
HARDLINK_LINE = "checks: skipped (hard link)"   # R10-2 (arbitro-1, HA-3): once per run or gate, never a path
NAMES_LINE = "checks: names not given (--name)"   # R10-3 (T23): once per run, when a row refused for its names
# R-GRAMMAR: fired: +N matches the first form; R2: withheld, refused rows and truncation are the new forms


def baseline(rows: list[dict], root: str) -> dict:
    out = {}
    for r in rows:
        if r["kind"] != "fingerprint-protected":
            continue
        a1 = "|".join(_loc_glob(g, root) for g in r["a1"].split("|"))   # R2-MF3
        out[r["id"]] = {rel: _hash(p) for rel, p, isf in _walk(root, _prune(r, root)) if isf and _match(rel, a1)}
    return out


BUDGET = 2.0   # R2-MF6 (M7, AT-049-5): seconds of wall time for the ECC rows of one gate
LEARNED_BUDGET = 15.0   # R4-2 (K-006), R6-6 (AMENDMENT_5, AT-049-5 amended): learned rows run first, under their own bound;
                       # R24-4 (AMENDMENT_17, T-LB): 1.1 × the median of 3 unbounded learned passes on f4_13/H-035
                       # (13.288, 13.304, 13.447 s at load1 3.2-3.3), rounded up to a second (was 8 s)
LOG_BUDGET = 1.0   # R4-2 (K-006, V2 row 6): the fire log's verify, append and seal, under _tick
LOCK_WAIT = 30.0   # R6-2 (K-023, vm-6): the longest wait for the log's lock; LOG_BUDGET starts after the lock is held
ECC_CAP, CAP = 5, 20   # R6-5 (proposal C, E3-7 A2): finding lines per row and gate: ECC rows 5, the others 20 (P3-14)


def _learned(r: dict) -> bool:
    """R4-2: a learned row (a lesson, a record, a constraint) is one whose `from` is not ECC's."""
    return not r["from"].startswith("ecc:")


def run_rows(rows: list[dict], lanes: list[str], root: str | None = None, base: dict | None = None, name=None,
             budget: float | None = None, withhold: dict | None = None, learned_budget: float | None = None):
    """R-P1: (row, lane or None, paths or the exception). Lane rows go lane by lane, sharing one listing and one read
    per file (CACHE, cleared after each lane); a project row runs once, on the root (F-T16).
    R2-MF4: a row in `withhold` ({id: reason}) does not run; it gives one (row, None, ("withheld", reason)) item.
    R2-MF6: with `budget`, the run stops when the time is spent, inside a row too, and the last item is
    (None, None, ("truncated", done, total)); the findings made so far are kept.
    R4-2 (K-006): with `learned_budget`, the learned rows run first under that bound, then the ECC rows under `budget`,
    each pass with its own deadline and its own «truncated» item. Without it the order and the output are unchanged."""
    withhold = withhold or {}
    HARDLINKS.clear()   # R10-2: the hard links of this run only
    CHILD.clear()   # R26-2: the child reasons of this run only
    CODEC_WHY.clear()   # R32-1: the codec refusals of this run only
    out = [(r, None, ("withheld", withhold[r["id"]])) for r in rows if r["id"] in withhold]
    run = [r for r in rows if r["id"] not in withhold]
    if learned_budget is None:
        _pass(run, lanes, root, base, name, budget, out)
    else:
        _pass([r for r in run if _learned(r)], lanes, root, base, name, learned_budget, out)
        _pass([r for r in run if not _learned(r)], lanes, root, base, name, budget, out)
    return out


KILL = 9   # R24-3: SIGKILL on Linux, the declared domain (the signal module is not imported: it imports enum)


class _Wire:
    """R24-3: the child's side of the pipe. Each item of _pass1 goes to the parent at once, as a length and a marshal
    of plain data: the row's index, the lane's index (-1: none), the paths or the exception's class name and text
    (main's «names:» test reads it), and the hard links met since the last item."""

    def __init__(self, fd, run, lanes):
        self.fd, self.ix, self.lx, self.sent = fd, {id(r): i for i, r in enumerate(run)}, {d: i for i, d in enumerate(lanes)}, set()
        self.why = set()   # R32-1: the CODEC_WHY entries already sent

    def send(self, obj):
        b = marshal.dumps(obj)
        b = len(b).to_bytes(8, "big") + b
        while b:
            b = b[os.write(self.fd, b):]

    def append(self, item):
        r, d, fs = item
        if isinstance(fs, BaseException):
            fs = ("E", type(fs).__name__, next(c.__name__ for c in (MemoryError, RecursionError, OSError, ValueError)
                                               if isinstance(fs, c)), str(fs)[:300])
        elif isinstance(fs, tuple):
            fs = ("T",) + tuple(fs)
        else:
            fs = ("L", list(fs))
        new = HARDLINKS - self.sent
        self.sent |= new
        wy = sorted(set(CODEC_WHY.items()) - self.why)   # R32-1: the codec refusals met since the last item
        self.why |= set(wy)
        self.send((self.ix[id(r)], -1 if d is None else self.lx[d], fs, sorted(new), wy))


def _exc(name: str, base: str, text: str) -> BaseException:
    """R24-3: an exception of the class the child named (OSError, FileNotFoundError, Refused, ...) with its text,
    rebuilt in the parent: the gate prints `type(e).__name__`, main also reads the text of a Refused."""
    b = {"MemoryError": MemoryError, "RecursionError": RecursionError, "OSError": OSError}.get(base, ValueError)
    todo = [b]
    while todo:
        c = todo.pop()
        if c.__name__ == name:
            try:
                return c(text)
            except TypeError:   # a class with other arguments (UnicodeDecodeError): its name and text are kept
                break
        todo += c.__subclasses__()
    return type(name, (b,), {})(text)


def _pass(run, lanes, root, base, name, budget, out):
    """R24-3 (K-082, AMENDMENT_17 2 (a): P-2 (a)): with a budget, the pass runs in a child process (os.fork) with no
    deadline of its own, which sends each item to this process as soon as it is made; at the deadline the child is
    killed (SIGKILL) and «truncated (done of total)» counts the items received. A parse, a walk or a hash of any
    shape and size therefore ends at the deadline, plus the kill and the wait. A child that ends early by a crash
    (a signal, an uncaught error) is also «truncated» at the items it sent: the gate never crashes with it. Without
    a budget, or without os.fork, the pass runs here, as before (_pass1).
    R26-2 (vm13-1, K-092): when os.pipe or os.fork raises OSError (RLIMIT_NPROC, a pids limit, ENOMEM, EMFILE), the
    fds made are closed and the pass runs here under what is left of its deadline (_pass1), with CHILD «NotForked».
    The child's status is kept: a waitpid that finds no child (ChildProcessError: an inherited SIGCHLD SIG_IGN, a host
    reaper) is not an error. A child that ends before the deadline without its end mark adds CHILD «Signal» or «Exit»
    («Reaped» when its status was taken), so a crash is never read as «budget spent» (HA13-4)."""
    if budget is None or not run or not hasattr(os, "fork"):
        return _pass1(run, lanes, root, base, name, budget, out)
    total = len([r for r in run if r["scope"] == "lane"]) * len(lanes) + len([r for r in run if r["scope"] == "project"])
    end = time.monotonic() + budget
    fds = []
    try:
        rfd, wfd = os.pipe()
        fds = [rfd, wfd]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")   # 3.12+: a DeprecationWarning when the host has threads
            pid = os.fork()
    except OSError:
        for f in fds:
            os.close(f)
        CHILD.append("NotForked")
        return _pass1(run, lanes, root, base, name, max(0.0, end - time.monotonic()), out)
    if pid == 0:   # the child: never returns, never flushes the parent's buffers, never runs atexit
        rc = 1
        try:
            os.close(rfd)
            global CAPPED
            CAPPED = True   # R28-2 (vm14-2, K-098): the child has no deadline, so PARSE_CAP binds by this flag
            w = _Wire(wfd, run, lanes)
            _pass1(run, lanes, root, base, name, None, w)
            w.send(("Z",))
            rc = 0
        except BaseException:
            pass
        finally:
            os._exit(rc)
    os.close(wfd)
    buf, done, fin, eof, st = bytearray(), 0, False, False, None
    pl = select.poll()   # dbg13-1 (A12): select.select refuses an fd >= FD_SETSIZE (1024)
    pl.register(rfd, select.POLLIN)
    try:
        while not fin:
            left = end - time.monotonic()
            if left <= 0 or not pl.poll(left * 1000):
                break
            chunk = os.read(rfd, 1 << 16)
            if not chunk:
                eof = True   # the child closed its end before its end mark: it died (R26-2)
                break
            buf += chunk
            while len(buf) >= 8 and len(buf) >= 8 + int.from_bytes(buf[:8], "big"):
                n = int.from_bytes(buf[:8], "big")
                item = marshal.loads(bytes(buf[8:8 + n]))
                del buf[:8 + n]
                if item == ("Z",):
                    fin = True
                    break
                i, j, fs, hl, wy = item
                HARDLINKS.update(hl)
                CODEC_WHY.update(wy)
                if fs[0] == "E":
                    fs = _exc(fs[1], fs[2], fs[3])
                elif fs[0] == "T":
                    fs = tuple(fs[1:])
                else:
                    fs = fs[1]
                out.append((run[i], None if j < 0 else lanes[j], fs))
                done += 1
    finally:
        try:
            q = (0, 0)   # dbg14-1: after EOF the child is exiting or gone: wait for it up to the deadline, never kill a free pid
            while eof and not q[0]:
                q = os.waitpid(pid, os.WNOHANG)
                if q[0] or time.monotonic() >= end:
                    break
                time.sleep(0.001)
            if not fin and not q[0]:
                try:
                    os.kill(pid, KILL)
                except OSError:
                    pass
            st = q[1] if q[0] else os.waitpid(pid, 0)[1]
        except ChildProcessError:   # R26-2: reaped by the host (SIGCHLD SIG_IGN, a reaper); nothing left to wait for
            st = None
        finally:
            os.close(rfd)
    if not fin and done < total:   # dbg17-3 (K-105): every item came in, only the end mark was late: the pass is whole
        out.append((None, None, ("truncated", done, total)))
    if not fin:
        if eof:
            CHILD.append("Reaped" if st is None else "Signal" if os.WIFSIGNALED(st) else "Exit")


def _pass1(run, lanes, root, base, name, budget, out):
    global CACHE, DEADLINE
    if not run:
        return
    lrows = [r for r in run if r["scope"] == "lane"]
    prows = [r for r in run if r["scope"] == "project"]
    total, done = len(lrows) * len(lanes) + len(prows), 0
    DEADLINE = None if budget is None else time.monotonic() + budget
    try:
        for d in lanes:
            CACHE = {}
            try:
                for r in lrows:
                    try:
                        out.append((r, d, check(r, d, root, base, name)))
                    except (OSError, ValueError, RecursionError) as e:
                        out.append((r, d, e))
                    done += 1
            finally:
                CACHE = None
        for r in prows:
            try:
                out.append((r, None, check(r, root, root, base, name)))
            except (OSError, ValueError, RecursionError) as e:
                out.append((r, None, e))
            done += 1
    except Truncated:
        out.append((None, None, ("truncated", done, total)))
    finally:
        DEADLINE = None


MIN_CONVENINGS = 3   # R2-MF1 (formalista-3, K-049-5): the after-set must span at least 3 convenings


def admissible(res: dict, k: int, m: int = MIN_CONVENINGS) -> tuple[bool, str]:
    """R-A1 (P-avv-1): a row is admissible only on k or more passed lanes after its `since`, with 0 fires there.
    R2-MF1: and only when `since` is bound to a seal of `from` (res["since"]["bound"]), and the after-set's lanes come
    from at least m convenings."""
    a = res["after"]
    sb = res.get("since", {"bound": True})
    if not sb.get("bound"):
        return False, "since unbound (from not sealed in SEALS.jsonl)"
    if a["n"] < k:
        return False, f"after.n {a['n']} < k {k}"
    nc = len(a.get("convenings", ()))
    if "convenings" in a and nc < m:
        return False, f"after.convenings {nc} < {m}"
    if a["fired"]:
        return False, f"after.fired {len(a['fired'])}"
    return True, f"after.n {a['n']} >= k {k}, {nc} convenings, 0 fired"


# ---- replay over the lab: passed lanes, split at each row's `since` ----
DEPTH = {"f1": 3, "f2": 3, "f3": 4, "f4": 4, "f5": 3}
TIMES: dict = {}   # F-A8: "<convening>/<GATE file>" -> the time frozen at registration
SEALS_NAMES = ("SEALS.jsonl", "SIGILLI.jsonl")
TIME_KEYS = ("time", "ora")


def _state_rel(p: str, state: str) -> str | None:
    """R4-3 (V2 D4, verifica-meccanizzata-2): a path relative to the state folder. A path under the current state
    folder is taken through realpath; any other one (a project moved, cloned, opened in CI) by the part after its
    last state-folder component, so a seal row written at another place still names the same file."""
    rs, rp = os.path.realpath(state), os.path.realpath(p)
    if rp.startswith(rs + os.sep):
        return os.path.relpath(rp, rs).replace(os.sep, "/")
    parts = p.replace("\\", "/").split("/")
    for i in range(len(parts) - 1, -1, -1):
        if parts[i] in STATES:
            return "/".join(parts[i + 1:]) or None
    return None


def seal_time(frm: str, lab: str) -> str | None:
    """R2-MF1 (K-049-1): the earliest time at which the file named by `from` was sealed with the sha256 of `from`, over
    the SEALS.jsonl (SIGILLI.jsonl) of every convening of the lab; None when no seal matches (the row then has no bound
    `since` and is not admissible). The path is matched by its realpath, so the lab can be reached by any route."""
    root = os.path.dirname(os.path.abspath(lab))
    try:
        p = _from_path(frm, root)
    except Refused:
        return None
    if p is None:
        return None
    want, sha, best = _state_rel(p, lab), frm.split(";")[0].rsplit("@", 1)[1], None   # R4-3
    if want is None:
        return None
    for conv in sorted(os.listdir(lab)):
        for sn in SEALS_NAMES:
            sp = os.path.join(lab, conv, sn)
            if not os.path.isfile(sp):
                continue
            with open(sp, "rb") as fh:
                for line in fh.read().decode("utf-8", "replace").split("\n"):
                    try:
                        s = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(s, dict) or s.get("sha256") != sha or not isinstance(s.get("file"), str):
                        continue
                    t = next((s[k] for k in TIME_KEYS if isinstance(s.get(k), str)), None)
                    if t is None or not _iso(t) or _state_rel(s["file"], lab) != want:   # R4-3
                        continue
                    if best is None or _ts(t) < _ts(best):
                        best = t
    return best


# R10-1 (K-042, V2 HA-1): the rounds after the first, as the engine names them (convene.py ROUND_RE, split_label):
# f4_<n>/<H#> of a branch and f5_<n> of a closure, n >= 2 in ASCII digits; each gated by GATE_f4_<n>_<H#>.json or
# GATE_f5_<n>.json, at the depth of its first round
ROUND = re.compile(r"(f[45])_([1-9][0-9]*)", re.ASCII)


def _phases(c: str) -> list:
    """R10-1: (phase folder, depth) of a convening: f1-f5, then each round folder after the first, in the engine's order
    (f4, f4_2, f4_3 …, f5, f5_2 …)."""
    rounds = []
    try:
        names = os.listdir(c)
    except OSError:
        names = []
    for n in names:
        m = ROUND.fullmatch(n)
        if m and int(m.group(2)) >= 2 and os.path.isdir(os.path.join(c, n)):
            rounds.append((m.group(1), int(m.group(2)), n))
    out = []
    for ph, dep in DEPTH.items():
        out.append((ph, dep))
        out += [(n, dep) for p_, _k, n in sorted(rounds) if p_ == ph]
    return out


def passed_lanes(lab: str, exclude: tuple = ()):
    """(convening, lane folder, phase gate name, seal time) for every lane whose phase gate file exists.
    R10-1 (K-042): the lanes of the repair rounds f4_<n>/<H#> and the closures f5_<n> count too, each under its own
    round's gate file."""
    for conv in sorted(os.listdir(lab)):
        c = os.path.join(lab, conv)
        if not conv.startswith("2") or conv in exclude or not os.path.isdir(c):
            continue
        for ph, dep in _phases(c):
            top = os.path.join(c, ph)
            if not os.path.isdir(top):
                continue
            for d, dirs, files in os.walk(top, followlinks=False):
                rel = os.path.relpath(d, c).split(os.sep)
                if len(rel) + 1 >= dep:
                    dirs[:] = []
                dirs.sort()
                if "TASK.md" not in files or len(rel) + 1 != dep:
                    continue
                gname = f"GATE_{ph}.json" if dep == 3 else f"GATE_{ph}_{rel[1]}.json"   # R10-1: f5_<n> as f5
                g = os.path.join(c, gname)
                if os.path.isfile(g):
                    with open(g, encoding="utf-8") as fh:
                        g_ = json.load(fh)
                        t_ = g_["time"] if "time" in g_ else g_["ora"]
                        # F-A8: a frozen lane list (the CHECKCERT's lab list) fixes the time; a re-gate cannot move it
                        yield conv, d, gname, TIMES.get(f"{conv}/{gname}", t_)


def replay(rows: list[dict], lab: str, exclude: tuple = (), k: int | None = None, bind: bool = True) -> dict:
    """R2-MF1: with `bind`, each row's effective `since` is the later of its own and the seal time of its `from`; a
    row whose `from` has no seal keeps its own `since` for the split but is marked unbound (not admissible).
    The after-set counts its convenings."""
    lanes = list(passed_lanes(lab, exclude))
    LANES.update(os.path.abspath(os.fsencode(d)) for _c, d, _g, _t in lanes)
    out = {"lanes": len(lanes), "rows": {}}
    lrows = [r for r in rows if r["scope"] == "lane"]
    eff = {}
    for r in lrows:
        st = seal_time(r["from"], lab) if bind else None
        e = r["since"] if st is None or _ts(st) <= _ts(r["since"]) else st
        eff[r["id"]] = e
        out["rows"][r["id"]] = {"after": {"n": 0, "fired": [], "na": 0, "convenings": []},
                                "before": {"n": 0, "fired": [], "na": 0, "convenings": []},
                                "since": {"row": r["since"], "sealed": st, "effective": e, "bound": (st is not None) or not bind}}
    tl = {d: (c, t) for c, d, _g, t in lanes}
    for r, d, f in run_rows(lrows, [d for _c, d, _g, _t in lanes], name=LAYOUT):   # R10-3: each lane's own names
        if isinstance(f, BaseException):
            raise f
        c, t = tl[d]
        side = out["rows"][r["id"]]["after" if _ts(t) > _ts(eff[r["id"]]) else "before"]
        f = [x for x in f if not x.endswith(MISSES)]   # 5.5: a declared miss is not a fire
        if f == [NA]:
            side["na"] += 1
            continue
        side["n"] += 1
        if c not in side["convenings"]:
            side["convenings"].append(c)
        if f:
            side["fired"].append(os.path.relpath(d, lab) + " :: " + ",".join(_esc(x) for x in f[:3]))
    if k is not None:
        for rid, res in out["rows"].items():
            res["admissible"], res["why"] = admissible(res, k)
    return out


# ---- R2-MF2: the certificate, the lifecycle of the record, the rests_on set (R2-MF7) ----
CERT_FORMAT = "swarmer-checkcert/1"
OWNER_CHANNEL = None   # R2-MF2 (U-b96c56db6828): an owner record that crossroads' owner store does not vouch for fails closed
# R12-4 (K-047, AMENDMENT_8): OWNER_CHANNEL stays None, a harness hook only; owner_channel() reads the U-2 channel of
# crossroads 1.1 (owner.py, installed beside the engine) and gives a record id only for a record that passed through it
U2_PATHS = ("../../extensions/crossroads/engine/owner.py",)   # 5.5: from engine/ecc_core/;   # R13-5 (U3): the shipped place only; no engine/u2/ fallback
# R18-1 (AMENDMENT_11, U-2 (b)): U-2 is refused in this release; owner.py keeps its refusal branch only, so the
# fixture hooks of its acceptance path (U2_TRUSTED_UID, U2_HOST, U2_CHAIN_FROM) are gone and no harness can open it
U2_OWNER_BASE = "/var/lib/swarmer"   # R16-1 (K-060 (b)): the root-owned parent of every owner/ (= owner.OWNER_BASE)
U2_OWNER_DIR = None   # None = <U2_OWNER_BASE>/<this user>/owner; a harness hook only (a fixture folder)
U2_LOAD_ERROR = None   # R16-5 (verifica-8e): why owner.py did not load, said in the certificate
_U2_MOD = []   # R16-5 (P8-28): owner.py is loaded once per process


def _owner_dir() -> str | None:
    """R16-1 (K-060 (b)): the one owner folder of this user, outside every store and under a root-owned parent, so an
    agent can neither rename nor delete it (owner.owner_dir, computed here too so lifecycle needs no load)."""
    if U2_OWNER_DIR is not None:
        return U2_OWNER_DIR
    try:
        if pwd is None:   # R20-1: imported at the top, with the engine folders off sys.path
            raise ImportError("pwd")
        u = pwd.getpwuid(os.getuid()).pw_name
    except (KeyError, ImportError):
        return None
    return os.path.join(U2_OWNER_BASE, u, "owner") if re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", u, re.ASCII) else None


# R20-1 (K-071, AMENDMENT_15): the run-time allow-list of owner.py's folder, H-035's ENGINE_MANIFEST ported. It is in
# this file, so it cannot be edited without editing checks.py, the trust root (K71-SELF (1)). One row per name:
# (name, bytes, sha256); bytes None = by name only: a regular file of crossroads that checks.py never loads.
ENGINE_MANIFEST = (("owner.py", 6278, "7274189d06d20fd1ba10cc395e1ea17634c9eb762ded29a8846b1dc5301a75a8"),
                   ("crossroads.py", None, None), ("backtrack.py", None, None), ("hunksha.py", None, None))
OWNER_MAX = 1 << 20


def unpinned(p: str) -> tuple:
    """R20-1 (K-071): (hits, bytes). hits = every entry of owner.py's folder that ENGINE_MANIFEST does not list as it is:
    an extra file or folder (a __pycache__, a .pyc, a stdlib-named sibling, an extension module), any link (never
    followed), a non-regular file, a folder reached through a link, and owner.py itself when its size or sha256
    differs. bytes = owner.py's bytes as hashed, only when hits is empty: the bytes checked are the bytes run."""
    d = os.path.dirname(p)
    want = {n: (b, h) for n, b, h in ENGINE_MANIFEST}
    if _rp(d) != os.path.abspath(d):   # a link on the way to the folder
        return [d], None
    try:
        names = sorted(os.listdir(d))
    except OSError:
        return [d], None
    hits = []
    for n in names:
        q = os.path.join(d, n)
        try:
            st = os.lstat(q)
        except OSError:
            hits.append(q)
            continue
        if n not in want or not stat.S_ISREG(st.st_mode):
            hits.append(q)
    if hits:
        return hits, None
    try:
        fd = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    except OSError:
        return [p], None
    with os.fdopen(fd, "rb") as fh:
        st = os.fstat(fh.fileno())
        b = fh.read(OWNER_MAX + 1) if stat.S_ISREG(st.st_mode) else None
    size, sha = want[os.path.basename(p)]
    if b is None or len(b) != size or hashlib.sha256(b).hexdigest() != sha:
        return [p], None
    return [], b


def _refusing(hits: list):
    """R20-1: the stand-in for owner.py when its folder is not exactly the pinned list: verify refuses every record,
    and says why (the first entry and the remedy), so the certificate names the cause."""
    m = types.ModuleType("swarmer_u2_refused")
    m.REFUSED = (f"engine-unpinned: {len(hits)} entr{'y' if len(hits) == 1 else 'ies'} of owner.py's folder that "
                 f"checks.py's ENGINE_MANIFEST does not list as they are ({hits[0]}): owner records fail closed; "
                 "remove the extra entries (rm -r), or reinstall swarmer from its pin")[:400]
    m.verified_bytes = lambda store, record, **_h: ({"ok": False, "why": m.REFUSED}, None)
    m.verify = lambda store, record, **_h: m.verified_bytes(store, record)[0]
    return m


def _u2():
    """R12-4: crossroads 1.1's owner module, from the engine's own folder (its trust: never a path from the
    environment, which an agent sets); None when it is absent or does not load (fail closed).
    R20-1 (K-071, AMENDMENT_15): the refusal rests only on owner.py's bytes. The folder is checked against
    ENGINE_MANIFEST, and owner.py is compiled from the very bytes hashed (no import system, so no __pycache__ is ever
    read), and run with both engine folders off sys.path; a folder that is not the pinned list gives _refusing."""
    global U2_LOAD_ERROR
    here = _ENG
    key = tuple(U2_PATHS)
    for k, m in _U2_MOD:
        if k == key:
            return m
    mod, U2_LOAD_ERROR = None, "owner.py is absent"
    for rel in U2_PATHS:
        p = os.path.normpath(os.path.join(here, rel))
        if not os.path.lexists(p):
            continue
        hits, b = unpinned(p)
        if hits:
            mod = _refusing(hits)
            U2_LOAD_ERROR = mod.REFUSED
            break
        saved = list(sys.path)
        try:
            code = compile(b, p, "exec", dont_inherit=True)
            m = types.ModuleType("swarmer_u2_owner")
            m.__file__ = p
            sys.path[:] = _off_all(saved, _ENG, _HOST_ENG, os.path.dirname(p))
            exec(code, m.__dict__)
            mod, U2_LOAD_ERROR = m, None
        except Exception as e:   # R16-5 (verifica-8e): fail closed, and say why
            mod, U2_LOAD_ERROR = None, f"owner.py does not load: {type(e).__name__}: {e}"[:300]
        finally:
            sys.path[:] = saved
            _uncache_all(_ENG, _HOST_ENG, os.path.dirname(p))   # R22-1 (arbitro14-1)
        break
    _U2_MOD.append((key, mod))
    return mod


def owner_channel(state: str, record) -> str | None:
    """R12-4 (K-047): the record id when `record` is a user record that passed through the U-2 channel (its
    root-owned copy, crossroads 1.1 owner.verify), else None; OWNER_CHANNEL, when a harness sets it, wins."""
    if OWNER_CHANNEL is not None:
        return OWNER_CHANNEL
    if not isinstance(record, str) or not re.fullmatch(r"U-[0-9a-f]{12}", record, re.ASCII):
        return None
    try:
        sd = store_dir(state) if state else None
    except Exception:
        return None
    return record if owner_bytes(state, record) is not None else None


def owner_bytes(state: str, record) -> bytes | None:
    """dbg7-F1 (U4): the bytes of the root copy that verify compared, so a caller checks lines on them and never on
    a second read of records/<id>.md, which the agent can swap between the two reads; None when not attested."""
    if not isinstance(record, str) or not re.fullmatch(r"U-[0-9a-f]{12}", record, re.ASCII):
        return None
    try:
        sd = store_dir(state) if state else None
    except Exception:
        return None
    mod = _u2() if sd is not None else None
    if mod is not None and U2_OWNER_DIR is not None and hasattr(mod, "OWNER_DIR"):
        mod.OWNER_DIR = U2_OWNER_DIR   # 5.6 (S6.2, tester-F2): INTERFACES §6's one hook; owner.py's OWNER_DIR follows it
    try:
        v, b = mod.verified_bytes(sd, record) if mod is not None else (None, None)   # R18-1: no hooks
    except Exception:
        return None
    b = b if isinstance(v, dict) and v.get("ok") is True else None
    return b if isinstance(b, bytes) else None
def _approved_copy(rid: str) -> bytes | None:
    """K-001 (S6.3, U-dca9c57ef775): the bytes of owner/records/<rid>.md only when owner.py's store reader vouches for
    them (the same bytes approved.jsonl names); None otherwise, so an unapproved copy in the store demotes nothing."""
    if not re.fullmatch(r"U-[0-9a-f]{12}", rid, re.ASCII):
        return None
    mod = _u2()
    if mod is None:
        return None
    if U2_OWNER_DIR is not None and hasattr(mod, "OWNER_DIR"):
        mod.OWNER_DIR = U2_OWNER_DIR
    try:
        v, b = mod.verified_bytes("", rid)
    except Exception:
        return None
    return b if isinstance(v, dict) and v.get("ok") is True and isinstance(b, bytes) else None


SUPERSEDE_KEYS = ("SUPERSEDES", "SOSTITUISCE")


def jdump(o) -> str:
    """FORMATS_2 A.1: sorted keys, no ASCII escaping, compact, NaN and ±inf refused at write time."""
    return json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"


def lifecycle(frm: str, root: str) -> str:
    """The record's lifecycle as `crossroads show` reads it, or stricter (sentinel K1, P-avv-3), never the codes of
    `check`: 'absent', 'superseded' (another record names it in SUPERSEDES/SOSTITUISCE) or 'live'. A lesson: or ecc:
    `from` has no record: 'not-a-record'. 'unreadable' when a folder or copy cannot be read (dbg9-F4).
    R20-2 (K-072, HA10-2): it is not crossroads' parse_record, and it differs only in the safe direction: it says
    'superseded' where crossroads keeps the record live, never the other way. The declared cases (D1-D8): D1 any
    SUPERSEDES line counts, crossroads reads only the first; D2 the key may be followed by a tab (any whitespace),
    crossroads needs a space (two spaces read the same in both); D3 a BOM before the first line is skipped, crossroads reads that line's key with
    the BOM (and flags «CR or BOM»); D4 SOSTITUISCE counts, crossroads' records know SUPERSEDES only; D5 a record whose
    name is not the sha256 of its bytes, or not a record id, counts, crossroads quarantines it (INTEGRITY); D6 a
    record that is not UTF-8 is read with replacement, crossroads reads none of it; D7 a value word «none» is no id in
    either; D8 the approved copies in the owner store's records/ (INTERFACES §6, where `owner approve` writes them;
    5.6, S6.2) count too (dbg8-F1), crossroads does not read them; only those the store reader vouches for (S6.3 K-001). CR before LF (CRLF) reads the same in both."""
    ref = frm.split(";")[0].rsplit("@", 1)[0]
    if ref.startswith(("lesson:", "ecc:")):
        return "not-a-record"
    try:
        p = _from_path(frm, root)
    except Refused:
        return "absent"
    if p is None or not os.path.isfile(p):
        return "absent"
    rec = os.path.dirname(p)
    own = _owner_dir() or ""   # dbg8-F1 (W1) + R16-1 (K-060 (b)): the root copies, in the root-owned owner folder
    own = os.path.join(own, "records") if own else ""   # 5.6 (S6.2, L4 K5): owner approve writes owner/records/<id>.md
    try:   # dbg9-F4 (A7): a folder or copy it cannot read admits nothing, and the other rows still run
        for q in [os.path.join(rec, n) for n in sorted(os.listdir(rec))] + \
                ([os.path.join(own, n) for n in sorted(os.listdir(own))] if os.path.isdir(own) else []):
            n = os.path.basename(q)
            if n == os.path.basename(p) or not n.endswith(".md") or not os.path.isfile(q):
                continue
            if own and os.path.dirname(q) == own:   # 5.6 (S6.3, U-dca9c57ef775, K-001): only what the store reader approves
                ab = _approved_copy(n[:-3])            # counts, read from its vouched bytes (approved.jsonl's sha256)
                if ab is None:
                    continue
                t = ab.decode("utf-8", "replace")
            else:
                with open(q, "rb") as fh:
                    t = fh.read().decode("utf-8", "replace")
            for line in (t[1:] if t.startswith("\ufeff") else t).split("\n"):   # R20-2 D3: a BOM demotes too
                w = line.split()
                if len(w) >= 2 and w[0] in SUPERSEDE_KEYS and ref in w[1:]:
                    return "superseded"
    except OSError:
        return "unreadable"
    return "live"


REQ = (re.compile(rb"require\(\s*['\"](\.{1,2}/[^'\"\n]{1,200})['\"]\s*\)"),
       re.compile(rb"\bfrom\s+['\"](\.{1,2}/[^'\"\n]{1,200})['\"]"),
       re.compile(rb"\bimport\(\s*['\"](\.{1,2}/[^'\"\n]{1,200})['\"]\s*\)"),
       re.compile(rb"^\s*import\s+['\"](\.{1,2}/[^'\"\n]{1,200})['\"]", re.M))
SCRIPT_REF = re.compile(r"scripts/[A-Za-z0-9_./-]{1,200}\.(?:js|cjs|mjs|py|sh)", re.ASCII)


def _resolve_mod(base_file: str, spec: str, ecc: str) -> str | None:
    q = os.path.normpath(os.path.join(os.path.dirname(base_file), spec))
    if not (q + os.sep).startswith(os.path.realpath(ecc) + os.sep) and not q.startswith(os.path.abspath(ecc) + os.sep):
        return None   # outside the ECC tree: not followed
    for cand in (q, q + ".js", q + ".cjs", q + ".mjs", q + ".json", os.path.join(q, "index.js")):
        if os.path.isfile(cand) and not os.path.islink(cand):
            return cand
    return None


def requires(entry: str, ecc: str) -> set:
    """R2-MF7 (A9, T09): the transitive set of relative modules a script requires, read as text (the code is never
    run), inside the ECC tree only. Bare package names (node_modules) are outside the set (declared)."""
    seen, stack = set(), [entry]
    while stack:
        f = stack.pop()
        if f in seen or not os.path.isfile(f):
            continue
        seen.add(f)
        if not f.endswith((".js", ".cjs", ".mjs")):
            continue
        with open(f, "rb") as fh:
            data = fh.read(MAXREAD)
        for rx in REQ:
            for m in rx.finditer(data):
                q = _resolve_mod(f, m.group(1).decode("utf-8", "replace"), ecc)
                if q:
                    stack.append(q)
    return seen


def _hook_entries(hj, hid: str) -> list:
    """The smallest JSON objects of hooks.json whose strings name the hook id (the avversario's T09 rule)."""
    hits = []

    def strs(o, acc):
        if isinstance(o, dict):
            for v in o.values():
                strs(v, acc)
        elif isinstance(o, list):
            for v in o:
                strs(v, acc)
        elif isinstance(o, str):
            acc.append(o)

    def find(o):
        if isinstance(o, dict):
            acc = []
            strs(o, acc)
            if any(hid in s for s in acc):
                if not any([find(v) for v in o.values() if isinstance(v, (dict, list))]):
                    hits.append(o)
                return True
            return False
        if isinstance(o, list):
            return any([find(v) for v in o])
        return False
    find(hj)
    return hits


def rests_on(row: dict, ecc: str, hooks: list) -> dict:
    """R2-MF7: {key: sha256} of everything the row's meaning rests on: the `from` file, each hooks.json entry of the
    row's hooks (canonical JSON, keyed `hooks/hooks.json#<hook>/<i>`), every script those entries name and every module
    those scripts require, transitively. A missing file is recorded as null."""
    out = {}
    ref = row["from"].split(";")[0].rsplit("@", 1)[0]
    files = set()
    if ref.startswith("ecc:"):
        files.add(os.path.join(ecc, ref[4:]))
    hp = os.path.join(ecc, "hooks", "hooks.json")
    hfs = hook_files(ecc) if hooks else {}
    for hid in hooks:
        found = False
        for rel, hj in hfs.items():   # R4-5 (K-007): hooks.json first, then every other hook file, in name order
            for i, e in enumerate(_hook_entries(hj, hid)):
                found = True
                out[f"{rel}#{hid}/{i}"] = hashlib.sha256(jdump(e).encode()).hexdigest()
                acc = []
                for v in (e.values() if isinstance(e, dict) else []):
                    if isinstance(v, str):
                        acc += SCRIPT_REF.findall(v)
                files.update(os.path.join(ecc, s) for s in acc)
        if not found and os.path.isfile(hp):   # dbg-F4: an id nested in a dispatcher keys the whole hooks.json
            out["hooks/hooks.json"] = _hash(os.fsencode(hp))
    for f in sorted(files):
        for g in sorted(requires(f, ecc)) or [f]:
            rel = os.path.relpath(g, ecc).replace(os.sep, "/")
            out[rel] = _hash(os.fsencode(g)) if os.path.isfile(g) else None
    return dict(sorted(out.items()))


def hook_files(ecc: str) -> dict:
    """R4-5 (K-007): {relative path: parsed JSON} of every regular .json file under ECC's hooks/ (hooks/hooks.json
    first, the others in name order), read as text and never run. A file that does not parse is keyed whole."""
    out, top = {}, os.path.join(ecc, "hooks")
    names = []
    for d, ds, fs in os.walk(top):
        ds.sort()
        names += [os.path.join(d, f) for f in fs if f.endswith(".json") and not os.path.islink(os.path.join(d, f))]
    for f in sorted(names, key=lambda x: (os.path.relpath(x, ecc) != "hooks/hooks.json", x)):
        try:
            with open(f, "rb") as fh:
                out[os.path.relpath(f, ecc).replace(os.sep, "/")] = json.loads(_unbom(fh.read(MAXREAD)).decode("utf-8"))
        except (OSError, ValueError):
            continue
    return out


def mapcheck(map_path: str, ecc: str) -> dict:
    """R4-5 (K-007, criterion 10): for every hook id of E17_MAP.tsv, whatever its fidelity, the keys that track it: its
    entries in any hook file, or the scripts under scripts/hooks/ that name it as text. An id with no key is untracked."""
    ids = []
    with open(map_path, "rb") as fh:
        for line in fh.read().decode("utf-8").split("\n")[1:]:
            f = line.split("\t")
            if len(f) >= 3 and f[1] not in ids:
                ids.append(f[1])
    hfs = hook_files(ecc)
    scripts = {}
    sd = os.path.join(ecc, "scripts", "hooks")
    for d, ds, fs in os.walk(sd):
        ds.sort()
        for x in sorted(fs):
            q = os.path.join(d, x)
            if x.endswith((".js", ".cjs", ".mjs", ".py", ".sh")) and os.path.isfile(q) and not os.path.islink(q):
                with open(q, "rb") as fh:
                    scripts[os.path.relpath(q, ecc).replace(os.sep, "/")] = fh.read(MAXREAD).decode("utf-8", "replace")
    out = {}
    for hid in ids:
        keys = [f"{rel}#{hid}/{i}" for rel, hj in hfs.items() for i, _e in enumerate(_hook_entries(hj, hid))]
        keys += [f"{rel}#text" for rel, t in scripts.items() if re.search(r"['\"`]" + re.escape(hid) + r"['\"`]", t)]
        out[hid] = keys
    return {"ids": len(ids), "untracked": sorted(h for h, k in out.items() if not k), "where": out}


def stale(cert: dict, ecc: str) -> list[str]:
    """R2-MF7: the keys of rests_on whose sha256 changed or whose file vanished; non-empty means STALE."""
    old = cert.get("rests_on") or {}
    hooks = cert.get("hooks") or []
    now = rests_on(cert["row"], ecc, hooks)
    return sorted(k for k in set(old) | set(now) if old.get(k) != now.get(k))


def hooks_of(row_id: str, map_path: str | None) -> list:
    """The hook ids mapped to a row in E17_MAP.tsv (exact or proxy)."""
    if not map_path:
        return []
    out = []
    with open(map_path, "rb") as fh:
        for line in fh.read().decode("utf-8").split("\n")[1:]:
            f = line.split("\t")
            if len(f) >= 4 and f[3] == row_id and f[2] in ("exact", "proxy"):
                out.append(f[1])
    return sorted(out)


def cert(rows: list[dict], lab: str, out_dir: str, conv: str, created: str, k: int = 10, root: str | None = None,
         ecc: str | None = None, map_path: str | None = None) -> list[str]:
    """R2-MF2 (K-049-2, AT-049-7): one CHECKCERT.json per lane row, at OUT/<conv>@<created>/checks/<id>/, holding the
    row, the replay split at the bound `since`, the frozen lane list (F-A8), the lifecycle of the record, the rests_on
    set and the admission. `admitted` is true only when the row is admissible, its record is live, and an owner
    channel vouches for it (owner_bytes; OWNER_CHANNEL is None but in a harness), else false (fail closed)."""
    if not conv or not re.fullmatch(r"[0-9]{8}-[0-9]{4}-[a-z0-9-]{1,80}", conv, re.ASCII):
        raise Refused("cert: convening name refused")
    if not _iso(created):   # R3-o2
        raise Refused("cert: created is not an ISO time")
    root = root or os.path.dirname(os.path.abspath(lab))
    res = replay(rows, lab, (), k)
    lanes = sorted((c, os.path.relpath(d, lab).replace(os.sep, "/"), t) for c, d, _g, t in passed_lanes(lab))
    written = []
    for r in rows:
        if r["scope"] != "lane":
            continue
        rr = res["rows"][r["id"]]
        life = lifecycle(r["from"], root)
        hooks = hooks_of(r["id"], map_path)
        why = rr["why"]
        if life in ("superseded", "absent"):
            why = f"record {life}"
        ok = rr["admissible"] and life in ("live", "not-a-record")
        try:   # R12-4 (K-047): the row's record through the U-2 channel; a state refusal admits nothing
            ch, nwhy = OWNER_CHANNEL, None
            if ok and OWNER_CHANNEL is None:   # dbg7-F2 + R13-2: the attested bytes the row cites, naming this row
                ref, _, fsha = r["from"].split(";")[0].rpartition("@")
                ob = owner_bytes(state_dir(root), ref)
                if ob is None:
                    m2 = _u2()   # R18-1: say that U-2 is refused in this release, when owner.py says so
                    nwhy = (getattr(m2, "REFUSED", None) or "the row's record has no owner copy (it did not pass "
                            "through U-2)") if m2 is not None else f"U-2 is not available ({U2_LOAD_ERROR})"
                elif hashlib.sha256(ob).hexdigest() != fsha:
                    nwhy = "the row cites other bytes than the record's owner copy"
                elif not _names(ob, ADMIT_KEY, r["id"]):
                    nwhy = f"the owner record does not name this row («{ADMIT_KEY} {r['id']}», crossroads decide --admits)"
                else:
                    ch = ref
        except Refused:
            ch, nwhy = OWNER_CHANNEL, None
        c = {"format": CERT_FORMAT, "convening": conv, "created": created, "k": k, "min_convenings": MIN_CONVENINGS,
             "row": r, "since": rr["since"], "after": rr["after"], "before": rr["before"], "lanes": lanes,
             "lifecycle": life, "hooks": hooks, "rests_on": rests_on(r, ecc, hooks) if ecc else None,
             "admissible": ok, "why": why,
             "admitted": bool(ok and ch is not None),
             "admitted_why": ("owner record " + str(ch)) if ch is not None else nwhy if nwhy is not None
             else "not admissible" if not ok else "owner records fail closed: no owner record (U-b96c56db6828)"}
        d = os.path.join(out_dir, f"{conv}@{created}", "checks", r["id"])
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "CHECKCERT.json")
        data = jdump(c)
        with open(p + ".tmp", "w", encoding="utf-8") as fh:
            fh.write(data)
        os.replace(p + ".tmp", p)
        written.append(p)
    return written


# ---- R2-MF8 (K-049-12): the fire log, one chained JSON line per gate, sealed by the gate ----
LOG_FORMAT = "swarmer-checkfires/1"


def _last_hash(path: str) -> str:
    if not os.path.isfile(path):
        return "0" * 64
    with open(path, "rb") as fh:
        return _last_line_hash(fh.read(), None)


def _last_line_hash(data: bytes, end: int | None) -> str:
    """R6-3: the sha256 of the last non-empty line of data[:end] (blank lines skipped), without splitting the file."""
    e = len(data) if end is None else end
    while e > 0 and data[e - 1:e] == b"\n":
        e -= 1
    if e == 0:
        return "0" * 64
    return hashlib.sha256(data[data.rfind(b"\n", 0, e) + 1:e]).hexdigest()


def _blanks(data: bytes, end: int) -> int:
    """R6-1 (K-023, vm-4): the empty segments among the complete lines of data[:end]."""
    n = 1 if end > 0 and data[:1] == b"\n" else 0
    p = data.find(b"\n\n", 0, end)
    while p != -1:
        _tick()
        n += 1
        p = data.find(b"\n\n", p + 1, end)
    return n


def _prefix_ok(data: bytes, got: list) -> tuple:
    """R6-3 (K-025, proposal B, AMENDMENT_5 trusts SEALS.jsonl): every seal row (sha, here, bytes) checked against
    data[:bytes] by one incremental sha256 fed in 1 MiB chunks (each chunk ticks), no line parsed. Returns
    (longest sealed byte length, rows here that are not a prefix, foreign rows that are not a prefix, the hasher and
    the byte offset it has consumed, so the new seal row continues it instead of hashing the file again)."""
    want = {}
    for sha, here, nb in got:
        want.setdefault(nb if isinstance(nb, int) and not isinstance(nb, bool) else -1, []).append((sha, here))
    h, pos, best, bad_here, bad_foreign = hashlib.sha256(), 0, 0, 0, 0
    for nb in sorted(want):
        ok_len = 0 <= nb <= len(data) and (nb == 0 or data[nb - 1:nb] == b"\n")
        if ok_len:
            while pos < nb:
                _tick()
                q = min(nb, pos + (1 << 20))
                h.update(data[pos:q])
                pos = q
            dig = h.hexdigest()
        for sha, here in want[nb]:
            if ok_len and sha == dig:
                best = max(best, nb)
            elif here:
                bad_here += 1
            else:
                bad_foreign += 1
    return best, bad_here, bad_foreign, h, pos


def seal_files(state: str) -> tuple:
    """R3-o3: every convening's seal file under the state folder (SEALS.jsonl, SIGILLI.jsonl)."""
    out = []
    for conv in sorted(os.listdir(state)) if os.path.isdir(state) else []:
        _tick()
        for sn in SEALS_NAMES:
            sp = os.path.join(state, conv, sn)
            if os.path.isfile(sp):
                out.append(sp)
    return tuple(out)


def _seal_row(path: str, when: str) -> dict:
    with open(path, "rb") as fh:
        data = fh.read()
    return {"time": when, "file": os.path.realpath(path), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


class _Lock:
    """R4-1 (V2 D5, verifica-meccanizzata-3): an exclusive fcntl lock on the log file itself (opened for append, so
    nothing is written by the lock) around verify, append and seal. Where fcntl does not exist (not POSIX) there is no
    lock: declared, not tested."""

    def __init__(self, path: str):
        self.p, self.fh = path, None

    def __enter__(self):
        if fcntl is None:   # R20-1: imported at the top, with the engine folders off sys.path
            return self
        os.makedirs(os.path.dirname(self.p) or ".", exist_ok=True)
        self.fh = open(self.p, "a")
        end = time.monotonic() + LOCK_WAIT   # R6-2 (K-023, V2 D4): a bounded wait, outside LOG_BUDGET
        while True:
            try:
                fcntl.flock(self.fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except BlockingIOError:
                if time.monotonic() > end:
                    self.fh.close()
                    self.fh = None
                    raise Refused("fires: log busy") from None
                time.sleep(0.02)

    def __exit__(self, *a):
        if self.fh is not None:
            fcntl.flock(self.fh.fileno(), fcntl.LOCK_UN)
            self.fh.close()


def log_fires(*a, **k) -> dict:
    """dbg12-3 (A5): _log_fires1, then DEADLINE is None again, so a direct caller's next read is not bounded by it."""
    global DEADLINE
    try:
        return _log_fires1(*a, **k)
    finally:
        DEADLINE = None


def _log_fires1(path: str, convening: str, phase: str, items: list, when: str, anchor: str | None = None,
                seal_to: str | None = None, seal_row=None, budget: float | None = None, seal_dialect=None,
                not_run: str | None = None) -> dict:
    """Appends one line: {format, convening, phase, time, prev (sha256 of the previous line), fires {row id:
    {sha12, n}}, ran [row ids], withheld [row ids], truncated}. Returns the line's object.
    R3-o3 (N8, dbg-F2): with `anchor` (the state folder), an existing log is first verified; a log that fails is never
    extended (Refused, the caller warns).
    R4-1 (K-001): the verification is probation's: the chain, and every seal row of the log in any convening must be
    the sha256 of a prefix of it. No time is compared, so same-second seals and clock steps do not matter, and an
    unsealed tail (a crash between append and seal) is extended and sealed by the next gate. With `seal_to`, the seal
    row (`seal_row(path)`, or the canonical one) is appended in the same locked step, after an fsync of the log.
    R6-2 (K-023): with `budget`, DEADLINE is set once the lock is held, so a wait for a concurrent gate does not spend it.
    R6-3 (K-025, proposal B): the anchored verification checks every seal row against the file's bytes and parses
    only the lines after the longest sealed prefix (the tail); the sealed prefix is trusted to its seal rows
    (AMENDMENT_5). `probation` still verifies every line when it counts. The seal row's sha256 is computed from the
    verified bytes and the new line, in ticked chunks (`seal_dialect` maps the canonical row to the convening's
    language); a `seal_row(path)` callable (rounds 2-3) is still honoured, untimed."""
    global DEADLINE
    with _Lock(path):
        if budget is not None:
            DEADLINE = time.monotonic() + budget
        prev, base, torn, blank, data, hp = None, None, 0, 0, None, None
        if os.path.isfile(path):
            with open(path, "rb") as fh:
                data = fh.read()
            if data and not data.endswith(b"\n"):
                if anchor is None:
                    raise Refused("fires: torn last line")
                # dbg3-F3 (N15): a torn tail was never sealed (a seal row follows a complete line), so it is cut
                # back to the last full line, after that part verifies; the new line records the bytes cut
                cut = data.rfind(b"\n") + 1
                torn, data = len(data) - cut, data[:cut]
            if anchor is not None:
                prev, base, blank, hp = _verify_tail(path, data, seal_files(anchor))
                if torn:
                    os.truncate(path, len(data))
        fires, ran, wh, tr = {}, set(), set(), None
        for r, d, fs in items:
            if r is None:   # R4-2: one item per pass that ran out; their counts add up
                tr = list(fs[1:]) if tr is None else [tr[0] + fs[1], tr[1] + fs[2]]
                continue
            if isinstance(fs, tuple):
                wh.add(r["id"])
                continue
            ran.add(r["id"])
            if isinstance(fs, BaseException):
                continue
            n = len([x for x in fs if _fire(x)])   # 5.5: declared misses are not fires
            if n:
                e = fires.setdefault(r["id"], {"sha12": r["sha256"][:12], "n": 0})
                e["n"] += n
        o = {"format": LOG_FORMAT, "convening": convening, "phase": phase, "time": when,
             "prev": prev if prev is not None else _last_hash(path),
             "fires": fires, "ran": sorted(ran), "withheld": sorted(wh), "truncated": tr}
        if not_run is not None:   # 5.5 (proposal 5): the checks of this gate did not run, and why
            o["not_run"] = not_run
        if base is not None:   # dbg3-F1 (N13): the sealed count this gate verified; lines after it are never counted
            o["base"] = base
        if torn:
            o["torn"] = torn
        if blank:   # R6-1 (K-023): the empty lines skipped in the verified log, visible in the new line
            o["blank"] = blank
        _tick()
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        if anchor is not None:
            _no_eol(os.path.dirname(path) or ".")
        new = jdump(o).encode("utf-8")
        if seal_to is not None and seal_row is None and data is not None:
            h, pos = hp if hp is not None else (hashlib.sha256(), 0)
            for buf in (data[pos:], new):
                for q in range(0, len(buf), 1 << 20):
                    _tick()
                    h.update(buf[q:q + (1 << 20)])
            row = {"time": when, "file": os.path.realpath(path), "sha256": h.hexdigest(), "bytes": len(data) + len(new)}
            row = seal_dialect(row) if seal_dialect is not None else row
        _tick()
        with open(path, "ab") as fh:
            fh.write(new)
            fh.flush()
            os.fsync(fh.fileno())
        if seal_to is not None:
            if seal_row is not None:
                row = seal_row(path)
            elif data is None:
                row = _seal_row(path, when)
                row = seal_dialect(row) if seal_dialect is not None else row
            with open(seal_to, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
    return o


GITATTRIBUTES = "*.jsonl -text\n"   # R8-2 (K-037, vm-8): git never converts the line ends of the sealed log


def _no_eol(folder: str) -> None:
    """R8-2 (K-037, vm-8): `<state>/checks/.gitattributes` (written once, never overwritten) keeps git core.autocrlf
    from turning the log's LF into CRLF in a committed state, which would refuse it with no edit by anyone. A failure
    to write it is not a failure of the gate: a CRLF log is still refused, and the refusal names it (`_crlf`)."""
    try:
        with open(os.path.join(folder, ".gitattributes"), "x", encoding="utf-8") as fh:
            fh.write(GITATTRIBUTES)
    except OSError:
        pass


def _verify_tail(path: str, data: bytes, seals: tuple) -> tuple:
    """R6-3: (head, sealed count, blank lines) of an anchored log: every seal row naming this file must be a prefix
    (by its `bytes` and sha256), a foreign non-prefix row is ignored (dbg3-F2), and the tail after the longest sealed
    prefix is verified line by line, chained to the prefix's last line."""
    got = log_seals(path, seals, with_bytes=True)
    B, bad_here, _, h, pos = _prefix_ok(data, got)
    if bad_here:   # a row of this file that is not a prefix by its length: the full verification decides (round 3's)
        p = probation(path, seals, data=data, anchored=True)
        return p["head"], p["sealed"], p.get("blank", 0), None
    blank = _blanks(data, len(data))
    sealed = data.count(b"\n", 0, B) - _blanks(data, B)
    prev = _last_line_hash(data, B)
    i = sealed
    for seg in data[B:].split(b"\n")[:-1]:
        _tick()
        if not seg:
            continue
        i += 1
        if seg.endswith(b"\r"):   # dbg5-F2 (N31, AMENDMENT_6 D2): a CRLF tail line is never extended nor sealed
            raise Refused(f"fires: line {i} unreadable" + _crlf(data))
        try:
            o = json.loads(seg.decode("utf-8"))
        except ValueError:
            raise Refused(f"fires: line {i} unreadable" + _crlf(data)) from None
        if not isinstance(o, dict) or o.get("format") != LOG_FORMAT or o.get("prev") != prev:
            raise Refused(f"fires: line {i} breaks the chain" + (f" (line {i - 1} or {i} altered)" if i > 1 else "")
                          + _crlf(data))
        prev = hashlib.sha256(seg).hexdigest()
    return prev, sealed, blank, (h, pos)


def log_seals(path: str, seals: tuple, with_bytes: bool = False) -> list:
    """R4-1, R4-3: the sha256 of every seal row that names the log, in every given seal file (file order), the path
    compared relative to the state folder. Lines without the log's file name are not parsed (V2 row 6, R7).
    R10-5 (R3-N15, AMENDMENT_7): a row written by `recover` retires the rows it lists (the ones a cut inside sealed
    bytes made longer than the log) when the user record it names authorizes that very cut (`_authorized`); a retired
    row is left out here, for the gate and probation alike. The retiring row is an ordinary row of its own: it must
    still be a prefix of the log, so nothing it did not seal becomes trusted."""
    state = os.path.dirname(os.path.dirname(os.path.abspath(path)))
    want, key, rows, retired = _state_rel(path, state), os.path.basename(path).encode(), [], set()
    for sp in seals:
        _tick()
        with open(sp, "rb") as fh:
            for ln in fh.read().split(b"\n"):
                if key not in ln:
                    continue
                try:
                    o = json.loads(ln.decode("utf-8", "replace"))
                except ValueError:
                    continue
                if isinstance(o, dict) and isinstance(o.get("file"), str) and _state_rel(o["file"], state) == want:
                    here = os.path.realpath(o["file"]) == os.path.realpath(path)
                    nb = o.get("bytes", o.get("byte"))   # R6-3: the canonical key, or the Italian dialect's
                    rows.append((o.get("sha256"), here, nb))
                    if "retires" in o and _authorized(state, o):
                        retired.update(o["retires"])
    return [(sha, here, nb) if with_bytes else (sha, here) for sha, here, nb in rows if sha not in retired]


ADMIT_KEY = "ADMITS"   # R14-3 (K-057): crossroads 1.1's key, written by `decide --admits`: «ADMITS <row id> …» (was «admits:»)
RECOVERY_KEY = "RECOVERY"   # R14-3 (K-057): written by `decide --recovery`: «RECOVERY <sha256 of the cut log> …» (was «recovery:»)


def _names(b: bytes, key: str, want: str) -> bool:
    """R14-3: the record's line «KEY w1 w2 …» (column 0, one space, crossroads' record format) holds `want`."""
    vs = [v for k, _, v in (ln.partition(" ") for ln in b.decode("utf-8", "replace").split("\n")) if k == key]
    ws = vs[0].split(" ") if len(vs) == 1 else []   # dbg8-F3 (W3): crossroads validate's form, else nothing
    return bool(ws) and all(ws) and ws == sorted(set(ws)) and want in ws
SHA = re.compile(r"[0-9a-f]{64}", re.ASCII)


def _record_file(state: str, record) -> str | None:
    """R10-5: <state>/<store>/records/<U-…>.md, for a user record id only (U- and 12 hex digits)."""
    if not isinstance(record, str) or not re.fullmatch(r"U-[0-9a-f]{12}", record, re.ASCII):
        return None
    try:
        sd = store_dir(state)
    except Refused:
        return None
    return None if sd is None else os.path.join(sd, "records", record + ".md")


def _authorized(state: str, o: dict) -> bool:
    """R10-5: a retiring row counts only when its `retires` is a list of sha256, its `cut` a sha256, and its `record`
    a live user record (not superseded) holding the line «RECOVERY <cut>» (R14-3). Anything else retires nothing (fail closed)."""
    rt, cut, rec = o.get("retires"), o.get("cut"), o.get("record")
    if not (isinstance(rt, list) and rt and all(isinstance(x, str) and SHA.fullmatch(x) for x in rt)
            and isinstance(cut, str) and SHA.fullmatch(cut)):
        return False
    p = _record_file(state, rec)
    if p is None or not os.path.isfile(p):
        return False
    b = owner_bytes(state, rec) if OWNER_CHANNEL is None else None   # dbg7-F1 (U4): one read, the root copy's bytes
    if b is None:
        if OWNER_CHANNEL is None:
            return False
        try:   # the harness hook (tests only): the record as it is
            with open(p, "rb") as fh:
                b = fh.read(1 << 20)
        except OSError:
            return False
    lines = b.decode("utf-8", "replace").split("\n")
    if not _names(b, RECOVERY_KEY, cut):   # R14-3 (K-057): crossroads decide --recovery
        return False
    if not any(ln.strip() == "KIND user" for ln in lines):   # R11-1, R12-4 (K-047)
        return False
    return lifecycle(f"{rec}@{'0' * 64}", os.path.dirname(state)) == "live"


def recover(path: str, seals: tuple, record: str, seal_to: str, when: str) -> dict:
    """R10-5 (R3-N15, AMENDMENT_7): a fire log cut inside sealed bytes (a crash inside a write, a bad copy) stays
    refused by the gate; this command rebuilds it from its longest sealed prefix, and only when a user record
    authorizes that exact cut (the line «RECOVERY <sha256 of the log as it is now>», so one record cannot be reused
    on another cut). It refuses any other damage: a seal row of this file that is no longer than the log must still
    be a prefix of it (bytes changed is not a cut). It writes, under the log's lock: one seal row to `seal_to`
    naming the sealed prefix (its sha256 and bytes, which an earlier gate sealed), the rows it retires, the record
    and the cut; then it truncates the log to that prefix. The lines after the prefix are dropped, never re-sealed."""
    if not _iso(when):
        raise Refused("recover: time is not an ISO time")
    state = os.path.dirname(os.path.dirname(os.path.abspath(path)))
    with _Lock(path):
        with open(path, "rb") as fh:
            data = fh.read()
        got = log_seals(path, seals, with_bytes=True)
        here = [(sha, nb) for sha, h, nb in got if h]
        longer = [(sha, nb) for sha, nb in here if isinstance(nb, int) and not isinstance(nb, bool) and nb > len(data)]
        if not longer:
            raise Refused("recover: no seal row of this log is longer than it (not a cut)")
        B, _bh, _bf, _h, _pos = _prefix_ok(data, [(sha, True, nb) for sha, nb in here if (sha, nb) not in longer])
        if _bh:
            raise Refused("recover: a seal row no longer than the log is not a prefix of it (bytes changed)")
        cut = hashlib.sha256(data).hexdigest()
        o = {"retires": sorted({sha for sha, _nb in longer if isinstance(sha, str)}), "cut": cut, "record": record}
        if not _authorized(state, o):
            raise Refused(f"recover: record {record if isinstance(record, str) and record.isascii() else '?'} does not "
                          f"authorize this cut (it needs the line «{RECOVERY_KEY} {cut}»)")
        if os.path.realpath(seal_to) not in {os.path.realpath(x) for x in seals}:   # R11-2 (N42)
            raise Refused("recover: --seal-to is not a seal file of this state")
        for sp_ in seals:   # R11-3 (N41): a record a retiring row already names authorizes nothing more
            with open(sp_, "rb") as fh:
                for ln in fh.read().split(b"\n"):
                    try:
                        q = json.loads(ln.decode("utf-8", "replace")) if b'"record"' in ln else None
                    except ValueError:
                        q = None
                    if isinstance(q, dict) and "retires" in q and q.get("record") == record:
                        raise Refused("recover: record already used")
        kept = data[:B]
        sp = os.path.basename(seal_to)
        tk, bk = ("ora", "byte") if sp == SEALS_NAMES[1] else ("time", "bytes")
        row = {tk: when, "file": os.path.realpath(path), "sha256": hashlib.sha256(kept).hexdigest(), bk: B, **o}
        with open(seal_to, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.truncate(path, B)
    return {"kept_bytes": B, "dropped_bytes": len(data) - B, "kept_lines": kept.count(b"\n") - _blanks(kept, len(kept)),
            "retired": len(o["retires"]), "cut": cut, "record": record}


def probation(path: str, seals: tuple = (), data: bytes | None = None, anchored: bool | None = None) -> dict:
    """The chain verified line by line (a broken link refuses the log), then per row: gates run, gates fired,
    fires, convenings run.
    R4-1 (K-001, replaces dbg-F2's «latest seal by time»): with seals, every seal row of the log must be the sha256 of
    one of its line-boundary prefixes, or the log was rewritten («fires: head not sealed»: the sealed head is gone).
    The counts then cover only the longest sealed prefix; the lines after it are reported as `unsealed`.
    `anchored` (default: seals given) asks for that mode even when there is no seal file (then 0 lines are sealed)."""
    anchored = bool(seals) if anchored is None else anchored
    if data is None:
        with open(path, "rb") as fh:
            data = fh.read()
    prev, out = "0" * 64, {}
    # R6-1 (K-023, vm-4): the prefixes are hashed over the raw segments, so a stray empty line after the last sealed
    # byte (`echo >>`) keeps every boundary's hash equal to the file's bytes; empty lines are skipped and counted as
    # `blank`. R7-3 (dbg4 D3): a blank or a CRLF inside the sealed bytes changes them and refuses, with the lines named
    segs = data.split(b"\n")
    lines, objs, errs, blank = [], [], {}, 0   # R8-1: errs = {line: why}, in line order
    h, pref = hashlib.sha256(), {hashlib.sha256(b"").hexdigest(): 0}
    for k, line in enumerate(segs):
        _tick()
        complete = k < len(segs) - 1
        if not line:
            if complete:
                blank += 1
                h.update(b"\n")
                pref[h.hexdigest()] = len(lines)
            continue
        lines.append(line)
        i = len(lines)
        # dbg3-F4 (A2): a line that does not decode refuses the log, as a broken link does. R8-1 (K-036, vm-7):
        # the first such line is kept, not raised here: inside the sealed prefix the gate trusts the bytes to their
        # seal rows (`_verify_tail`, AMENDMENT_5), so there it is `malformed`, not counted, and never refuses
        try:
            o = json.loads(line.decode("utf-8"))
        except ValueError:
            o, errs[i] = None, f"fires: line {i} unreadable"
        if o is not None and (not isinstance(o, dict) or o.get("format") != LOG_FORMAT or o.get("prev") != prev):
            o, errs[i] = None, f"fires: line {i} breaks the chain" + (f" (line {i - 1} or {i} altered)" if i > 1 else "")
        objs.append(o)
        prev = hashlib.sha256(line).hexdigest()
        if complete:
            h.update(line + b"\n")
            pref[h.hexdigest()] = i
    n = len(lines)
    if anchored:
        got = log_seals(path, seals)
        # dbg3-F2 (N14): a row naming this very file must be a prefix; a row written at another place (moved,
        # cloned, or another project's) counts when it is a prefix and is otherwise only reported as foreign
        if any(x not in pref for x, here in got if here):
            if errs:   # round 4's order: a broken line is named before an unsealed head
                raise Refused(next(iter(errs.values())) + _crlf(data))
            raise Refused("fires: head not sealed" + _changed_lines(data, log_seals(path, seals, with_bytes=True), pref)
                          + _crlf(data))
        foreign = sum(1 for x, here in got if not here and x not in pref)
        n = max((pref[x] for x, here in got if x in pref), default=0)
    late = [j for j in errs if j > n or not anchored]
    if late:   # a broken line the gate parses (the tail, or every line unanchored) refuses, as `_verify_tail` does
        raise Refused(errs[late[0]] + _crlf(data))
    for j in range(n + 1, len(lines) + 1):   # dbg5-F2: a CRLF tail line refuses, as in `_verify_tail`
        if lines[j - 1].endswith(b"\r"):
            raise Refused(f"fires: line {j} unreadable" + _crlf(data))
    skip = set()   # dbg3-F1 (N13): lines that a later sealed line's base left out (unsealed when it was written)
    del objs[n:]
    # R6-4 (K-024, B7): a gate's base is the sealed count it verified, which never goes back; a line whose base is
    # below an earlier line's is not a gate's line: it is not counted and its base orphans nothing (`backward`)
    # R8-1 (K-036, vm-7): a sealed line that is broken or of the wrong shape (`_line_ok`) was written by no gate: it is
    # `malformed`, not counted, its base orphans nothing, and it never refuses, so probation accepts what the gate extends
    back, top, bad = set(), 0, set()
    for j, o in enumerate(objs, 1):
        _tick()
        if o is None or not _line_ok(o):
            bad.add(j)
            continue
        b = o.get("base")
        if b is None:
            continue
        # R7-1 (dbg4-F1, N24/N24b): a base out of range or not an int is no gate's line either: it joins `back`
        # and never refuses, so probation agrees with `_verify_tail` and a log the gate extends is never locked out
        if not isinstance(b, int) or isinstance(b, bool) or not 0 <= b < j or b < top:
            back.add(j)
        else:
            top = b
    for j in range(n, 0, -1):
        _tick()
        if j in skip or j in back or j in bad or objs[j - 1].get("base") is None:
            continue
        skip.update(range(objs[j - 1]["base"] + 1, j))
    orphaned, malformed = len(skip - back), len(bad - skip)
    if malformed and not anchored:   # R5-o1, unanchored as before: no seal trusts these bytes, so a counted one refuses
        raise Refused(f"fires: line {min(bad - skip)} unreadable")
    skip |= back | bad
    for i, o in enumerate(objs, 1):
        _tick()
        if i in skip:
            continue
        for rid in o["ran"]:
            e = out.setdefault(rid, {"gates": 0, "fired_gates": 0, "fires": 0, "convenings": []})
            e["gates"] += 1
            if o["convening"] not in e["convenings"]:
                e["convenings"].append(o["convening"])
            if rid in o["fires"]:
                e["fired_gates"] += 1
                e["fires"] += o["fires"][rid]["n"]
    res = {"lines": len(lines), "head": prev, "rows": out}
    if blank:
        res["blank"] = blank
    if anchored:
        res["sealed"], res["unsealed"] = n, len(lines) - n
        res["orphaned"], res["foreign"] = orphaned, foreign
        if back:
            res["backward"] = len(back)
        if malformed:
            res["malformed"] = malformed
    return res


def _changed_lines(data: bytes, got: list, pref: dict) -> str:
    """R7-2 (dbg4 D3, N22): the lines a refused head names. The shortest seal row of this file that is not a prefix
    ends at byte L; the longest row below it that is a prefix covers lines 1..m. Some byte between them changed, so the
    lines m+1..k are named, k the last line that starts before L: the log there or that row was changed (a forged row
    is named the same way). A row longer than the log says so. A row with no usable `bytes` names nothing."""
    bad = [nb for sha, here, nb in got if here and sha not in pref and isinstance(nb, int) and not isinstance(nb, bool)
           and nb > 0]
    if not bad:
        return ""
    if min(bad) > len(data):
        return " (a seal row is longer than the log)"
    end = min(bad)
    m = max((pref[sha] for sha, here, nb in got if sha in pref and isinstance(nb, int) and not isinstance(nb, bool)
             and nb < end), default=0)
    k = max(m + 1, sum(1 for seg in data[:end].split(b"\n") if seg))
    return f" (a seal row disagrees with line {m + 1})" if k == m + 1 else \
        f" (a seal row disagrees with lines {m + 1}-{k})"


def _crlf(data: bytes) -> str:
    """R8-2 (K-037, vm-8, AMENDMENT_6 D2): a refused log with CRLF line ends stays refused, and the refusal names
    the likely cause (a copy made with git core.autocrlf; the gate writes `checks/.gitattributes` against it)."""
    return "; CRLF line ends: a git core.autocrlf copy?" if b"\r\n" in data else ""


def _line_ok(o) -> bool:
    """R5-o1: the shape `probation` counts: ran a list of str, convening a str, fires {str: {"n": int >= 0}}."""
    ran, fires = o.get("ran"), o.get("fires")
    return (isinstance(o.get("convening"), str) and isinstance(ran, list) and all(isinstance(r, str) for r in ran)
            and isinstance(fires, dict)
            and all(isinstance(v, dict) and type(v.get("n")) is int and v["n"] >= 0 for v in fires.values()))


# ---- 5.5 (L3b, INTERFACES §2): the gate's entry point, H-049 §6 proposals 1 and 5, K-117, K-050 ----
CERT_MAX = 1 << 20   # bytes of one CHECKCERT.json read at the gate
JSON_DEPTH = 64      # 5.5 (K-050): the deepest nesting a certificate may hold
JSON_DIGITS = 4300   # 5.5 (K-050): the longest run of digits (the int limit of 3.11+, applied on every Python)
_DIGITS = re.compile(r"[0-9]{%d}" % (JSON_DIGITS + 1), re.ASCII)
_STRS = re.compile(r'"(?:[^"\\]|\\.)*"', re.S)


def safe_loads(text: str, cap: int = CERT_MAX):
    """5.5 (K-050, X-4): json.loads behind a length cap, a digit-run cap and a nesting cap, all checked in linear time
    before the parser runs, so a nesting or a digit bomb is a ValueError within the time of one scan."""
    if len(text) > cap:
        raise ValueError(f"JSON over {cap} characters")
    if _DIGITS.search(text):
        raise ValueError(f"JSON number over {JSON_DIGITS} digits")
    bare = _STRS.sub("", text)
    if bare.count("[") + bare.count("{") > JSON_DEPTH:
        d = 0
        for ch in bare:
            if ch in "[{":
                d += 1
                if d > JSON_DEPTH:
                    raise ValueError(f"JSON nested deeper than {JSON_DEPTH}")
            elif ch in "]}":
                d -= 1
    return json.loads(text)


def _cert_ok(state, folder: str, row: dict, root: str) -> bool:
    """5.5, H-049 §6 proposal 1 (U-c3ccc34f3134): the row holds a valid certificate. One is a CHECKCERT.json that `cert`
    wrote with OUT = the rows file's folder (<folder>/<conv>@<created>/checks/<id>/CHECKCERT.json), a regular file
    reached without a link, whose row is this row (its sha256 too), admissible and admitted, whose record is still
    live or not a record, and whose admission the owner channel attests again at this gate: the record the row cites
    has an owner copy with the cited bytes that names «ADMITS <id>» (OWNER_CHANNEL, a harness hook, stands for it).
    A certificate an agent writes cannot pass the last test: owner copies come only through U-2. Anything else: False."""
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return False
    for n in names:
        if "@" not in n:
            continue
        p = os.path.join(folder, n, "checks", row["id"], "CHECKCERT.json")
        try:
            if _rp(p) != os.path.abspath(p):
                continue
            fd = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
            with os.fdopen(fd, "rb") as fh:
                if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
                    continue
                c = safe_loads(fh.read(CERT_MAX + 1).decode("utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):
            continue
        if not (isinstance(c, dict) and c.get("format") == CERT_FORMAT and c.get("row") == row
                and c.get("admissible") is True and c.get("admitted") is True
                and f"{c.get('convening')}@{c.get('created')}" == n):
            continue
        if lifecycle(row["from"], root) not in ("live", "not-a-record"):
            continue
        if OWNER_CHANNEL is not None:
            return True
        ref, _, fsha = row["from"].split(";")[0].rpartition("@")
        ob = owner_bytes(state, ref)
        if ob is not None and hashlib.sha256(ob).hexdigest() == fsha and _names(ob, ADMIT_KEY, row["id"]):
            return True
    return False


def certified(rows: list, rows_path: str, root: str) -> bool:
    """5.5 (proposal 1): every row of the file holds a valid certificate (an empty file holds no row to run)."""
    folder = os.path.dirname(os.path.abspath(rows_path))
    st = state_dir(root)
    return all(_cert_ok(st, folder, r, root) for r in rows)


def run(conv, label: str, lvl: int, rows: str, commit=None) -> tuple:
    """INTERFACES §2 (5.5): (warnings, logged). The check rows of the file `rows` over the lane folders of the gate
    `label`; every warning satisfies GRAMMAR.fullmatch. `conv` is convene's Convening: the engine is the module that
    defined it (sys.modules, never an import, so no cycle and no second copy). `lvl` is the gate's rules (unused by the
    rows: a gate of any rules runs them alike; kept for the interface).
    Without `commit` this is a pure read: nothing is logged (logged False). With `commit`, a callable taking the warnings
    and returning True only when the gate file was written (approved, not --verify), the log step follows: one chained
    line in <state>/checks/FIRES.jsonl, sealed in the convening's SEALS.jsonl. Proposal 5: `rows == ""` warns
    «checks: rows not read» and the log line says the checks did not run (logged True). Proposal 1: rows without a valid
    certificate are not run: [«checks: rows not certified»], logged False. K-117: a failed log step prints one GRAMMAR
    line «checks: not logged (<Word>)», leaves the log as it was, and gives logged False."""
    E = sys.modules[type(conv).__module__]
    w, items, not_run, cert = _warnings(E, conv, label, rows)
    if commit is None or not commit(w):
        return w, False
    if not cert or (not items and not_run is None):
        return w, False
    return w, _log(E, conv, label, items, not_run)


def _warnings(E, conv, label: str, rows: str) -> tuple:
    """D-arch-3: whatever fails inside, the gate gets one warning line, never another output or exit code."""
    try:
        return _warnings1(E, conv, label, rows)
    except Exception as e:   # R5-o2 (R2-N9, dbg3-F5): two state folders are named, in GRAMMAR's form
        return ([f"checks: not run ({type(e).__name__})"] + (
            ["checks: " + str(e)] if type(e).__name__ == "Refused" and str(e).startswith("state: both ") else []),
            [], None, False)


def _warnings1(E, conv, label: str, rows_path: str) -> tuple:
    """5.3 (H-049) as gate531.patch's _check_warnings1, ported: (warnings, items, not_run, certified). A row is data in
    a closed vocabulary; a finding names the row id, its kind, its sha12 and an escaped path. The state folder and the
    store come from STATE_DIRS and paths.all_names (MF3); a row whose `from` does not resolve, or whose record is
    superseded or absent, is withheld with one line (MF4); the rows share a time budget (MF6)."""
    if rows_path == "":   # 5.5, proposal 5
        return ["checks: rows not read"], [], "rows not read", True
    set_names(E.STATE_DIRS, E.S.all_names(E.BASE, "crossroads"))
    refused: list = []
    try:
        with open(rows_path, "rb") as fh:
            data = fh.read(MAXREAD + 1)
        if len(data) > MAXREAD:
            raise Refused("rows: too long")
        rows = parse(data, refused)
    except (OSError, ValueError) as e:   # F-A7: one warning, never the gate's exit code; 5.5: logged as not run
        return [f"checks: rows not read ({type(e).__name__})"], [], "rows not read", True
    root = str(E.root_dir())
    if refused or not certified(rows, rows_path, root):   # 5.5, proposal 1: nothing of the file runs
        return ["checks: rows not certified"], [], None, False
    out: list = []
    task = conv.name("TASK.md")
    cap = lambda r: ECC_CAP if r["from"].startswith("ecc:") else CAP   # R6-5 (proposal C): ECC rows 5 lines, others 20
    bp = base_path(root)   # F-A10, R2-MF3: <state>/checks/CHECKS_BASE.json in the language that exists
    base = None
    if bp and os.path.isfile(bp):
        with open(bp, encoding="utf-8") as fh:
            base = safe_loads(fh.read(), MAXREAD)
    lanes = []
    for top in E.phase_folders(conv, label):
        lanes += [top] if (top / task).is_file() else sorted({p.parent for p in top.glob("*/" + task)} |
                                                            {p.parent for p in top.glob("*/*/" + task)})
    LANES.update(os.path.abspath(os.fsencode(str(d))) for d in lanes)
    wh = {}
    for r in rows:   # R2-MF4 (d6): the gate always verifies `from`, row by row
        if not resolves(r["from"], root):
            wh[r["id"]] = "from does not resolve"
        elif lifecycle(r["from"], root) in ("superseded", "absent"):
            wh[r["id"]] = "record " + lifecycle(r["from"], root)
    n: dict = {}
    seen: set = set()
    items = run_rows(rows, [str(d) for d in lanes], root, base, conv.name, budget=BUDGET, withhold=wh,
                     learned_budget=LEARNED_BUDGET)   # R4-2 (K-006): learned rows first, under their own bound
    for r, d, fs in items:
        if r is None:
            out.append(f"checks: truncated ({fs[1]} of {fs[2]})")
            continue
        if isinstance(fs, tuple):
            out.append(withheld(r, fs[1]))
            continue
        if isinstance(fs, BaseException):   # F-T12, F-N1: one line, the exit code stays
            out.append(f"check {r['id']} ({r['kind']}, {r['sha256'][:12]}) error: {type(fs).__name__}")
            continue
        for rel in fs:
            if rel == NA:
                continue
            shown = rel if d is None else f"{E.Path(os.path.relpath(d, conv.folder)).as_posix()}/{rel}"
            if rel.endswith(MISSES):   # 5.5 (X-8..X-10): once per row and K# in a gate, never a fire
                key = (r["id"], rel[rel.rindex("\x00"):])
                if key not in seen:
                    seen.add(key)
                    out.append(miss_line(r, shown))
                continue
            named = rel.endswith((PLIM, TRUNC))   # R28-1 (vm14-1, K-097): a named refusal, printed outside the cap
            if not named:
                n[r["id"]] = n.get(r["id"], 0) + 1
            if named or n[r["id"]] <= cap(r):   # F-A3: at most 20 lines per row (R6-5: 5 for an ECC row)
                out.append(finding(r, shown))
    for r in rows:
        if n.get(r["id"], 0) > cap(r):
            out.append(f"check {r['id']} ({r['kind']}, {r['sha256'][:12]}) fired: +{n[r['id']] - cap(r)}")
    if HARDLINKS:   # R10-2 (arbitro-1, V2 HA-3): one line, never a path
        out.append(HARDLINK_LINE)
    for why in CHILD:   # R26-2 (vm13-1, K-092, HA13-4): a pass child that did not deliver names why
        out.append(f"checks: child ({why})")
    off = getattr(E, "_CACHE_OFF", None)
    if off:   # R12-3 (K-049, must-fix 3): T40 (a) holds only with the cache; say when it is off
        out.append(f"checks: code cache off ({off[0]})")
    return out, items, None, True


def _log(E, conv, label: str, items: list, not_run) -> bool:
    """R2-MF8 (K-049-12, AT-049-7): an approved gate appends one chained line to <state>/checks/FIRES.jsonl and seals
    the log in the convening's SEALS.jsonl. 5.5 (K-117, D1 (a)): a failure prints one GRAMMAR line, «checks: not logged
    (<Word>)», and logs nothing: bytes this step appended to the log are cut back.
    6.0 (B4c, O9-6): the log's chain is anchored by the seal rows of the convenings inside the state folder (seal_files),
    so a convening that lies elsewhere logs no fire: one line «checks: not logged (Outside)», 0 bytes written."""
    global DEADLINE
    st = state_dir(str(E.root_dir()))
    if st is None or os.path.realpath(conv.folder.parent) != os.path.realpath(st):
        print(E.T("gate_warning", text="checks: not logged (Outside)"))
        return False
    p = os.path.join(st, "checks", "FIRES.jsonl")
    try:
        before = os.lstat(p).st_size if os.path.isfile(p) else None
    except OSError:
        before = None
    try:
        # R4-1 (K-001): verify, append and seal are one step under one lock; R6-2: the budget starts once it is held
        log_fires(p, conv.folder.name, label, items, E.now(), anchor=st, budget=LOG_BUDGET,
                  seal_to=str(conv.file("SEALS.jsonl")), not_run=not_run,
                  seal_dialect=lambda row: E.C.to_dialect(row, E.C.CONVENE_KEYS["seal"], conv.lang))
        return True
    except Exception as e:
        try:   # K-117: nothing of this step stays in the log
            if before is None and os.path.isfile(p) and not os.path.islink(p):
                os.unlink(p)
            elif before is not None and os.path.isfile(p) and os.lstat(p).st_size > before:
                os.truncate(p, before)
        except OSError:
            pass
        w = re.sub(r"[^A-Za-z]", "", type(e).__name__)[:40] or "Error"
        print(E.T("gate_warning", text=f"checks: not logged ({w})"))
        return False
    finally:
        DEADLINE = None


def _arg(argv, flag, default=None):
    return argv[argv.index(flag) + 1] if flag in argv else default


def main(argv: list[str]) -> int:
    if len(argv) >= 3 and argv[0] == "run":
        refused = []
        rows = parse(open(argv[1], "rb").read(), refused)
        for n, f in refused:
            print(f"checks: line {n} refused (field {f})")
        root = _arg(argv, "--root")
        wh = {}
        if root:   # dbg-F1 (N9): two state folders refuse the run, as the gate's base_path does
            try:
                state_dir(root)
            except Refused as e:   # dbg3-F5 (R2-N9): the line names both folders, in a GRAMMAR form
                print("checks: not run (Refused)")
                if str(e).startswith("state: both "):
                    print("checks: " + str(e))
                return 0
        if root and "--verify-from" in argv:   # R2-MF4: row by row, one line each; the other rows run, exit 0
            for r in rows:
                if not resolves(r["from"], root):
                    wh[r["id"]] = "from does not resolve"
                elif lifecycle(r["from"], root) in ("superseded", "absent"):
                    wh[r["id"]] = "record " + lifecycle(r["from"], root)
        base = json.load(open(argv[argv.index("--base") + 1])) if "--base" in argv else None
        budget = float(_arg(argv, "--budget")) if "--budget" in argv else None
        LANES.add(os.path.abspath(os.fsencode(argv[2])))
        nm = dict(x.split("=", 1) for i, x in enumerate(argv) if i and argv[i - 1] == "--name")   # dbg-F3
        # R10-3 (T23): without --name the names come from the lane's convening or --root's swarmer/LANGUAGE; a row
        # that names a localized file and has neither refuses, and one line names --name
        names, refused_names = (lambda x: nm.get(x, x)) if nm else None, False
        for r, d, fs in run_rows(rows, [argv[2]], root or argv[2], base, names,
                                 budget=budget, withhold=wh):
            if r is None:
                print(f"checks: truncated ({fs[1]} of {fs[2]})")
            elif isinstance(fs, tuple):
                print(withheld(r, fs[1]))
            elif isinstance(fs, BaseException):
                print(f"check {r['id']} ({r['kind']}, {r['sha256'][:12]}) error: {type(fs).__name__}")
                refused_names |= isinstance(fs, Refused) and str(fs).startswith("names:")
            else:
                for rel in fs:
                    if rel.endswith(MISSES):
                        print(miss_line(r, rel))
                    elif rel != NA:
                        print(finding(r, rel))
        for rel in sorted(CODEC_WHY):   # R32-1 (Fix A): each file the codec rule refused, once, with its reason
            print(f"checks: refused {_esc(rel)} (ParseLimit: {CODEC_WHY[rel]})")   # the reason is ASCII (_codec_why)
        if refused_names:
            print(NAMES_LINE)
        if HARDLINKS:   # R10-2 (HA-3)
            print(HARDLINK_LINE)
        for why in CHILD:   # R26-2 (vm13-1, HA13-4): a child that did not deliver its pass names why
            print(f"checks: child ({why})")
        return 2 if refused_names else 0   # R11-9: a refusal is not a success
    if len(argv) >= 3 and argv[0] == "replay":
        rows = parse(open(argv[1], "rb").read())
        ex = tuple(argv[i + 1] for i, a in enumerate(argv) if a == "--exclude")
        if "--times" in argv:
            TIMES.update(json.load(open(argv[argv.index("--times") + 1], encoding="utf-8")))
        res = replay(rows, argv[2], ex, int(argv[argv.index("--k") + 1]) if "--k" in argv else None,
                     bind="--unbound" not in argv)
        print(json.dumps(res, sort_keys=True, ensure_ascii=False, indent=1))
        return 0
    if len(argv) == 4 and argv[0] == "baseline":
        rows = parse(open(argv[1], "rb").read())
        with open(argv[3], "w", encoding="utf-8") as fh:
            fh.write(jdump(baseline(rows, argv[2])))
        return 0
    if len(argv) >= 4 and argv[0] == "cert":
        rows = parse(open(argv[1], "rb").read())
        for p in cert(rows, argv[2], argv[3], _arg(argv, "--conv"), _arg(argv, "--created"), int(_arg(argv, "--k", 10)),
                      _arg(argv, "--root"), _arg(argv, "--ecc"), _arg(argv, "--map")):
            print(p)
        return 0
    if len(argv) == 3 and argv[0] == "stale":
        c = json.load(open(argv[1], encoding="utf-8"))
        ch = stale(c, argv[2])
        print(("STALE " + ",".join(_esc(x) for x in ch)) if ch else "current")
        return 0
    if len(argv) == 3 and argv[0] == "mapcheck":   # R4-5
        print(json.dumps(mapcheck(argv[1], argv[2]), sort_keys=True, indent=1))
        return 0
    if len(argv) >= 2 and argv[0] == "recover":   # R10-5
        sl = tuple(x for i, x in enumerate(argv) if i and argv[i - 1] == "--seals")
        try:
            print(json.dumps(recover(argv[1], sl, _arg(argv, "--record"), _arg(argv, "--seal-to"), _arg(argv, "--time")),
                             sort_keys=True, indent=1))
        except Refused as e:
            print(f"checks: {e}", file=sys.stderr)
            return 1
        return 0
    if len(argv) >= 2 and argv[0] == "probation":
        sl = tuple(x for i, x in enumerate(argv) if i and argv[i - 1] == "--seals")
        print(json.dumps(probation(argv[1], sl), sort_keys=True, indent=1))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
