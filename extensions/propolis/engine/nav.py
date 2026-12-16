#!/usr/bin/env python3
"""propolis nav: the one navigation engine of propolis 1.0 (stdlib only, Python >= 3.10): an index over the unchanged bytes.

Origin (propolis-p1-merge, slice L-engine): B1 d7ba4a84's propolis_nav.py (e202681b...) as the base, with B2 7d325540's
folds: the deny list with its ASCII fold, plus the five api-key patterns (U-b81acd029907); safe_read (O_NOFOLLOW + fstat)
as the only read path of a file under the root; N19, N23 (own_store), DBG-1/2, the --root/--state refusal under ctx (D-5),
the purge marker (D-4) and the read-log `trunc` (N14). B1's x4 (NFC terms) and its I1 functions are kept.
P1.1 (propolis-p1-fixes, slice engine): E1 denied dot-files listed (name and size only) without git; A3 every <state> folder walked;
A4 the store name follows the state; A5 a frozen fold table; A7 `UNPARSABLE py3.N`; X1 the query path heals a store of
another interpreter; K-008 GIT-REFUSED; HA-3 --realized utf-8-sig; K-009 a named exit; P4 nav.sweep_max_files, denied memo.
P1.3 (propolis-p1-verify f4_3): K-005 the hard-link name search covers the outermost work tree; K-006 one batched name walk
per refresh pass and per serve batch (link_pass).

The index is a LOCATOR: every row it prints is an addr that resolves to exact bytes (L-id by reference).
  guarantee  - at serve time the bytes of every file a row points to are hashed (sha256) and compared with the sha256
               recorded at extraction; a mismatch re-extracts and re-ranks; rows are cut from that same buffer;
  latency    - git gives the PATH SET only (ls-files -c -o --exclude-standard, minus gitlinks and symlinks); our own stat
               key (size, mtime_ns, ctime_ns, inode, racy guard) picks the files to re-hash;
  sweep      - a small corpus (nav.sweep_max_bytes) is fully hashed on every query;
  audit      - the incremental digest equals a cold build's digest (exit 4 otherwise); x/ is garbage-collected.
Formats: SF/2 (SHARED_FORMATS §1-§7, §11 + NOTE_1 + SF2-2..SF2-10). Addr: repo:<P>@<H12>, repo:<P>#L<a>-<b>@<H12>,
sym:<P>#<Q>[~k]@<H12>, H12 = sha256(file)[:12]; P, Q canonical pct; the git-blob form of the old ctx rows is refused (2 LEGACY-ADDR).

usage: nav.py --root R --state S [--files LIST] [--sweep auto|on|off] [--policy ctx-policy/3 JSON]
         [--state-rule note1|frozen | --corpus note1|sf1] [--lang en|it] [--role ID] [--anchor A]
         build [--cold] | refresh | check | audit | find Q [-k N] | map PATH | show ADDR | why [ADDR] --realized TSV [--check]
S is the <state> folder (paths.state_dir: .swarmer/ or .sciame/); the store is S/propolis/ or, Italian, S/propoli/
(paths.find_project_file: the name that exists), with index/ (files.tsv, x/, postings.tsv, postings.delta, JOIN_STAMP) and log/.
Corpus under <state>/ (SF/2 = NOTE_1): the propolis store and the derived view/, log/, stage/ of every extension store are
dropped under every localized name, nothing else (--state-rule frozen = --corpus sf1: SF/1 §1, all of it).
Exit codes (§5): 0 ok, 1 negative, 2 usage/addr/outside the corpus (UNPARSABLE: a sym addr this interpreter cannot parse),
3 denied, 4 the tool's own state (audit, store), 5 stale (show of an outdated addr, check, why --check), 6 tool missing
(GIT-REFUSED: a .git exists and git refuses it), 7 internal (one line, never a traceback).
`why` runs the repository's configured git filters (cat-file --filters): run it only on repositories you trust.
"""
import argparse, ast, contextlib, errno, fnmatch, hashlib, json, math, os, re, shutil, stat as S, subprocess, sys, tempfile, time
import unicodedata
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mdblocks import sections  # noqa: E402

XVER = "pnav-x4"                                   # SF2-2: x/ key = sha256(pnav-x4 TAB class TAB sha256); x4: NFC terms (M5)
PVER = "pnav-p4"                                   # the postings files (index/postings.tsv + postings.delta), disposable
NAV = {"sweep_max_bytes": 4 * 2 ** 20, "sweep_max_files": 4096, "racy_ns": 2_000_000_000, "k": 10, "child_parse_bytes": 1_000_000,
       "child_parse_s": 20, "delta_min": 64, "delta_pct": 5, "rename_pct": 50, "serve_loops": 3, "max_file_bytes": 2 ** 20, "state_rule": "note1"}
# the deny floor (refuse beats serve): B2's 16 names (P-J2) + the five api-key patterns of U-b81acd029907. Matched on the
# last path segment with an ASCII case fold on both sides (N19: .ENV, ID_RSA, CLAUDE_API_KEY.TXT). A policy may add
# patterns to nav.deny; it can never remove one of these
DENY_FLOOR = (".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "id_dsa*", "id_ecdsa*", "id_ed25519*",
              ".netrc", ".npmrc", ".pypirc", ".git-credentials", "credentials", "secrets.*",
              "*api_key*", "*apikey*", "*_key.txt", "*token*", "*secret*")
NAV["deny"] = list(DENY_FLOOR)
CAPS = {"l0": 224, "l1": 1200, "page": 7276, "addr": 100, "kind": 16, "state": 16}
# localized names (COORDINATOR_NOTE_2 §2, SF2 item 7): swarmer paths.all_names, read from the swarm folder's i18n JSON
# (data only, never its code), joined with the names shipped by swarmer 5.2 and crossroads 1.0
BUILTIN_NAMES = {".swarmer": [".swarmer", ".sciame"], "swarmer": ["swarmer", "sciame"], "propolis": ["propolis", "propoli"],
                 "crossroads": ["crossroads", "incroci"]}
STATE_NAMES = tuple(BUILTIN_NAMES[".swarmer"])
DERIVED = ("view", "log", "stage")                           # an extension store's derived, git-ignored folders
STATE_RULES = ("note1", "frozen")                            # SF/2 corpus under <state>/: NOTE_1 (default), SF/1 §1
KEEP = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._+,=:")
HEX12 = re.compile(r"[0-9a-f]{12}")
HEX64 = re.compile(r"[0-9a-f]{64}")
LEGACY = re.compile(r"[^:\s]+:[0-9]+-[0-9]+@[0-9a-f]{12}", re.ASCII)
HANDLE = re.compile(r"^(?:repo|sym):\S* …→([0-9a-f]{12})$")
CODE_KINDS = ("def", "class", "function")
GITIGNORE_BODY = b"*\n"
HASH_ONLY = {"x": XVER, "lines": 0, "note": "HASH-ONLY", "spans": []}


class NavExit(Exception):
    """a §5 outcome. Two spellings: NavExit(code, name, msg) (B2) and the subclasses below with a message (B1);
    `.code`, `.name` and `.msg` are set either way"""
    code, name = 2, "USAGE"

    def __init__(self, *a):
        if len(a) == 3 and isinstance(a[0], int):
            self.code, self.name, self.msg = a[0], a[1], a[2]
        else:
            self.msg = a[0] if a else ""
        super().__init__(self.msg)

    def line(self):
        """the one stderr line: OUTSIDE-CORPUS says nothing about the path"""
        if self.name == "OUTSIDE-CORPUS": return "OUTSIDE-CORPUS"
        m = str(self.msg or "")
        return m if m.startswith(self.name) else f"{self.name} {m}".strip()


NavError = NavExit


class AddrError(NavError):
    pass


class Noncanonical(AddrError):
    name = "NONCANONICAL"


class Legacy(AddrError):
    name = "LEGACY-ADDR"


class Outside(AddrError):
    name = "OUTSIDE-CORPUS"


class Denied(NavError):
    code, name = 3, "DENIED"


class Integrity(NavError):
    code, name = 4, "INTEGRITY"


class Stale(NavError):
    code, name = 5, "STALE"


class Unreadable(AddrError):
    name = "UNREADABLE"


class ToolMissing(NavError):
    code, name = 6, "TOOL-MISSING"


# ---------------------------------------------------------------- escaping (§4) and byte cuts (§7)
_ESC_NEED = re.compile("[\\\\\x00-\x1f\x7f-\x9f\u2028\u2029]")


def tsv_esc(s):
    """tsv_esc/2: backslash, TAB, LF, CR; other C0 and DEL as \\xHH; C1, U+2028, U+2029 as \\uHHHH"""
    if not _ESC_NEED.search(s): return s                     # nothing to escape (latency only)
    out = []
    for ch in s:
        o = ord(ch)
        if ch == "\\": out.append("\\\\")
        elif ch == "\t": out.append("\\t")
        elif ch == "\n": out.append("\\n")
        elif ch == "\r": out.append("\\r")
        elif o < 0x20 or o == 0x7F: out.append("\\x%02x" % o)
        elif 0x80 <= o <= 0x9F or o in (0x2028, 0x2029): out.append("\\u%04x" % o)
        else: out.append(ch)
    return "".join(out)


_UNESC = {"t": "\t", "n": "\n", "r": "\r"}


def tsv_unesc(s):
    def one(m):
        g = m.group(1)
        if g[0] == "x" and len(g) == 3: return chr(int(g[1:], 16))
        if g[0] == "u" and len(g) == 5: return chr(int(g[1:], 16))
        return _UNESC.get(g, g)
    return re.sub(r"\\(x[0-9a-f]{2}|u[0-9a-f]{4}|.)", one, s)


def enc(s): return s.encode("utf-8", "surrogateescape")


def cut_utf8(b, n):
    """the longest prefix of the bytes b with at most n bytes that ends on a UTF-8 character boundary"""
    if len(b) <= n: return b
    i = n
    while i > 0 and (b[i] & 0xC0) == 0x80: i -= 1
    return b[:i]


def cut_esc(s, room):
    """tsv_esc/2 of s, cut to at most room bytes without splitting an escape or a character"""
    out, used = [], 0
    for ch in s:
        e = tsv_esc(ch); n = len(enc(e))
        if used + n > room: break
        out.append(e); used += n
    return "".join(out)


# ---------------------------------------------------------------- addr grammar (§2)
def pct_seg(seg):
    raw, out, i = enc(seg), [], 0
    while i < len(raw):
        c = raw[i]
        if c < 0x80:
            out.append(chr(c) if c in KEEP else "%%%02X" % c); i += 1; continue
        n = 2 if c >> 5 == 6 else 3 if c >> 4 == 14 else 4 if c >> 3 == 30 else 0
        try: ch = raw[i:i + n].decode("utf-8") if n and i + n <= len(raw) else None
        except UnicodeDecodeError: ch = None
        if ch and unicodedata.ucd_3_2_0.category(ch)[0] not in "CZ" and ch != "\xad": out.append(ch); i += n
        else: out.append("%%%02X" % c); i += 1
    return "".join(out)


def pct(path): return "/".join(pct_seg(s) for s in path.split("/"))


def unpct(s):
    b, i = bytearray(), 0
    while i < len(s):
        if s[i] == "%":
            if not re.match(r"%[0-9A-F]{2}", s[i:i + 3]): raise Noncanonical("NONCANONICAL bad escape")
            b.append(int(s[i + 1:i + 3], 16)); i += 3
        else:
            b += enc(s[i]); i += 1
    return b.decode("utf-8", "surrogateescape")


def canon_path(p):
    """the unpct path of an encoded path P, or Noncanonical (empty, absolute, ., .., NUL, non-minimal escape)"""
    if not p or p.startswith("/"): raise Noncanonical("NONCANONICAL empty or absolute path")
    segs_ = []
    for seg in p.split("/"):
        u = unpct(seg)
        if u in ("", ".", "..") or "\x00" in u or "/" in u: raise Noncanonical("NONCANONICAL path segment")
        if pct_seg(u) != seg: raise Noncanonical("NONCANONICAL escape is not minimal")
        segs_.append(u)
    return "/".join(segs_)


def fmt_addr(path, sha, a=None, b=None, qual=None, k=1):
    if qual is not None: core = f"sym:{pct(path)}#{pct_seg(qual)}" + (f"~{k}" if k > 1 else "")
    elif a is not None: core = f"repo:{pct(path)}#L{a}-{b}"
    else: core = f"repo:{pct(path)}"
    return f"{core}@{sha[:12]}"


def parse_addr(s):
    """-> {kind, path, a, b, qual, k, sha12[, h]}; an AddrError subclass on anything else (exit 2, never a traceback)"""
    if not isinstance(s, str) or not s or len(enc(s)) > 4096: raise AddrError("USAGE empty or oversized addr")
    mh = HANDLE.fullmatch(s)
    if mh: return {"kind": "handle", "path": None, "a": None, "b": None, "qual": None, "k": 1, "sha12": None, "h": mh.group(1)}
    if LEGACY.fullmatch(s) and not s.startswith(("repo:", "sym:")):
        raise Legacy("LEGACY-ADDR: the old row form names a git blob; re-run find for a repo:…#L… addr")
    core, at, tail = s.rpartition("@")
    if not at or not HEX12.fullmatch(tail): raise AddrError("USAGE addr without @sha12 (12 lowercase hex)")
    if core.startswith("repo:"):
        path, h, loc = core[5:].partition("#")
        path = canon_path(path)
        if not h: return {"kind": "repo", "path": path, "a": None, "b": None, "qual": None, "k": 1, "sha12": tail}
        m = re.fullmatch(r"L([1-9][0-9]{0,17})-([1-9][0-9]{0,17})", loc)
        if not m or int(m.group(1)) > int(m.group(2)): raise AddrError("USAGE bad line locator")
        return {"kind": "repo-lines", "path": path, "a": int(m.group(1)), "b": int(m.group(2)), "qual": None, "k": 1,
                "sha12": tail}
    if core.startswith("sym:"):
        path, h, q = core[4:].partition("#")
        if not h or not q: raise AddrError("USAGE sym addr needs path#qualname")
        q, tl, k = q.partition("~")
        if tl and (not re.fullmatch(r"[1-9][0-9]{0,8}", k) or k == "1"): raise Noncanonical("NONCANONICAL ~k must be k >= 2")
        qu = unpct(q)
        if not qu or pct_seg(qu) != q: raise Noncanonical("NONCANONICAL qualname")
        return {"kind": "sym", "path": canon_path(path), "a": None, "b": None, "qual": qu, "k": int(k) if tl else 1,
                "sha12": tail}
    raise AddrError("USAGE unknown addr kind")


def segs(raw):
    """LF segments with their terminators: b''.join(segs(raw)) == raw; an empty file has 0 lines"""
    if not raw: return []
    parts = raw.split(b"\n")
    out = [p + b"\n" for p in parts[:-1]]
    if parts[-1]: out.append(parts[-1])
    return out


def nlines(raw): return raw.count(b"\n") + (1 if raw and not raw.endswith(b"\n") else 0)


def line_bytes(raw, a, b):
    s = segs(raw)
    if not (1 <= a <= b <= len(s)): raise AddrError(f"USAGE lines {a}-{b} outside 1-{len(s)}")
    return b"".join(s[a - 1:b])


# ---------------------------------------------------------------- extraction (content-addressed by sha256)
ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")
_UCD = unicodedata.ucd_3_2_0
# A5 (H-001 must-fix 4, K-001): the case fold is a FROZEN table, never the interpreter's str.lower/casefold (their Unicode
# version differs between 3.10 and 3.14). Runs (lo, hi, step, delta): every code point lo, lo+step, ..., hi maps to cp+delta.
# Built from the Unicode 3.2.0 letters (ucd_3_2_0 category L*) whose casefold, else lower, is one code point also assigned in
# 3.2.0; ASCII is ASCII_LOWER's. 692 pairs, 110 runs; generated equal on 3.10.22, 3.11.18, 3.13.18 and 3.14.4
# (pairs sha256 861606d2b4344514...). Applied after NFC (ucd_3_2_0), word by word.
FOLD_RUNS = (
              (0xB5, 0xB5, 0, 775), (0xC0, 0xD6, 1, 32), (0xD8, 0xDE, 1, 32), (0x100, 0x12E, 2, 1), (0x132, 0x136, 2, 1),
              (0x139, 0x147, 2, 1), (0x14A, 0x176, 2, 1), (0x178, 0x178, 0, -121), (0x179, 0x17D, 2, 1), (0x17F, 0x17F, 0,
              -268), (0x181, 0x181, 0, 210), (0x182, 0x184, 2, 1), (0x186, 0x186, 0, 206), (0x187, 0x187, 0, 1), (0x189, 0x18A,
              1, 205), (0x18B, 0x18B, 0, 1), (0x18E, 0x18E, 0, 79), (0x18F, 0x18F, 0, 202), (0x190, 0x190, 0, 203), (0x191,
              0x191, 0, 1), (0x193, 0x193, 0, 205), (0x194, 0x194, 0, 207), (0x196, 0x196, 0, 211), (0x197, 0x197, 0, 209),
              (0x198, 0x198, 0, 1), (0x19C, 0x19C, 0, 211), (0x19D, 0x19D, 0, 213), (0x19F, 0x19F, 0, 214), (0x1A0, 0x1A4, 2,
              1), (0x1A6, 0x1A6, 0, 218), (0x1A7, 0x1A7, 0, 1), (0x1A9, 0x1A9, 0, 218), (0x1AC, 0x1AC, 0, 1), (0x1AE, 0x1AE, 0,
              218), (0x1AF, 0x1AF, 0, 1), (0x1B1, 0x1B2, 1, 217), (0x1B3, 0x1B5, 2, 1), (0x1B7, 0x1B7, 0, 219), (0x1B8, 0x1BC,
              4, 1), (0x1C4, 0x1C4, 0, 2), (0x1C5, 0x1C5, 0, 1), (0x1C7, 0x1C7, 0, 2), (0x1C8, 0x1C8, 0, 1), (0x1CA, 0x1CA, 0,
              2), (0x1CB, 0x1DB, 2, 1), (0x1DE, 0x1EE, 2, 1), (0x1F1, 0x1F1, 0, 2), (0x1F2, 0x1F4, 2, 1), (0x1F6, 0x1F6, 0,
              -97), (0x1F7, 0x1F7, 0, -56), (0x1F8, 0x21E, 2, 1), (0x220, 0x220, 0, -130), (0x222, 0x232, 2, 1), (0x386, 0x386,
              0, 38), (0x388, 0x38A, 1, 37), (0x38C, 0x38C, 0, 64), (0x38E, 0x38F, 1, 63), (0x391, 0x3A1, 1, 32), (0x3A3, 0x3AB,
              1, 32), (0x3C2, 0x3C2, 0, 1), (0x3D0, 0x3D0, 0, -30), (0x3D1, 0x3D1, 0, -25), (0x3D5, 0x3D5, 0, -15), (0x3D6,
              0x3D6, 0, -22), (0x3D8, 0x3EE, 2, 1), (0x3F0, 0x3F0, 0, -54), (0x3F1, 0x3F1, 0, -48), (0x3F4, 0x3F4, 0, -60),
              (0x3F5, 0x3F5, 0, -64), (0x400, 0x40F, 1, 80), (0x410, 0x42F, 1, 32), (0x460, 0x480, 2, 1), (0x48A, 0x4BE, 2, 1),
              (0x4C1, 0x4CD, 2, 1), (0x4D0, 0x4F4, 2, 1), (0x4F8, 0x500, 8, 1), (0x502, 0x50E, 2, 1), (0x531, 0x556, 1, 48),
              (0x1E00, 0x1E94, 2, 1), (0x1E9B, 0x1E9B, 0, -58), (0x1EA0, 0x1EF8, 2, 1), (0x1F08, 0x1F0F, 1, -8), (0x1F18,
              0x1F1D, 1, -8), (0x1F28, 0x1F2F, 1, -8), (0x1F38, 0x1F3F, 1, -8), (0x1F48, 0x1F4D, 1, -8), (0x1F59, 0x1F5F, 2,
              -8), (0x1F68, 0x1F6F, 1, -8), (0x1F88, 0x1F8F, 1, -8), (0x1F98, 0x1F9F, 1, -8), (0x1FA8, 0x1FAF, 1, -8), (0x1FB8,
              0x1FB9, 1, -8), (0x1FBA, 0x1FBB, 1, -74), (0x1FBC, 0x1FBC, 0, -9), (0x1FBE, 0x1FBE, 0, -7173), (0x1FC8, 0x1FCB, 1,
              -86), (0x1FCC, 0x1FCC, 0, -9), (0x1FD8, 0x1FD9, 1, -8), (0x1FDA, 0x1FDB, 1, -100), (0x1FE8, 0x1FE9, 1, -8),
              (0x1FEA, 0x1FEB, 1, -112), (0x1FEC, 0x1FEC, 0, -7), (0x1FF8, 0x1FF9, 1, -128), (0x1FFA, 0x1FFB, 1, -126), (0x1FFC,
              0x1FFC, 0, -9), (0x2126, 0x2126, 0, -7517), (0x212A, 0x212A, 0, -8383), (0x212B, 0x212B, 0, -8262), (0xFF21,
              0xFF3A, 1, 32), (0x10400, 0x10425, 1, 40))
FOLD = {}
for _lo, _hi, _st, _d in FOLD_RUNS:
    for _c in range(_lo, _hi + 1, _st or 1): FOLD[_c] = _c + _d
FOLD.update({ord(a): ord(b) for a, b in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")})


def _uword(t):
    """split a token holding non-ASCII characters: a non-ASCII character is part of a word iff its Unicode 3.2.0
    category is L*, M* or N* (SF2-2 case (a): per-code-point ucd_3_2_0.category lookups only, no normalization)"""
    out, cur = [], []
    for ch in t:
        if ch < "\x80" or _UCD.category(ch)[0] in "LMN": cur.append(ch)
        elif cur: out.append("".join(cur)); cur = []
    if cur: out.append("".join(cur))
    return out


def terms(s):
    """ASCII camelCase split, ASCII lowercase; non-ASCII letters, marks and digits of Unicode 3.2.0 stay in their word
    (V5b); nothing reads the interpreter's Unicode database, so the extractor classes stay bare (SF2-2 case (a)).
    M5: each non-ASCII word is NFC-normalized after the split, so it holds only code points assigned in 3.2.0: a whole-line
    ucd_3_2_0.normalize reorders marks by the interpreter's own combining classes for later code points (REVISION D-r2-1).
    A5: then folded by the frozen FOLD table (CITTÀ = città on every interpreter)"""
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s, flags=re.ASCII).translate(ASCII_LOWER)
    out = []
    for t in re.split(r"[^0-9a-z\u0080-\U0010ffff]+", s, flags=re.ASCII):
        if t.isascii(): out.append(t)
        else: out.extend(_UCD.normalize("NFC", w).translate(FOLD) for w in _uword(t))     # A5: NFC, then the frozen fold
    return [t for t in out if len(t) > 1]


def tf_lines(lines, a, b, holes):
    tf = {}
    for i in range(a, b + 1):
        if any(h0 <= i <= h1 for h0, h1 in holes): continue
        for t in terms(lines[i - 1]): tf[t] = tf.get(t, 0) + 1
    return tf


def py_symbols(data):
    """[(a, b, kind, qualname, sig, doc)] in document order; a lone CR makes ast and LF numbering differ: refused"""
    if re.search(rb"\r(?!\n)", data): raise ValueError("lone CR: ast and LF numbering differ")
    tree = ast.parse(data)
    out = []

    def walk(node, pre):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                q = pre + ch.name
                a = min([ch.lineno] + [d.lineno for d in ch.decorator_list])
                kind = "class" if isinstance(ch, ast.ClassDef) else "def"
                sig = ""
                if kind == "def":
                    try: sig = f"{ch.name}({ast.unparse(ch.args)})"
                    except Exception: sig = ch.name
                doc = (ast.get_docstring(ch) or "").split("\n")[0]
                out.append((a, ch.end_lineno, kind, q, sig, doc))
                walk(ch, q + ".")
            else:
                walk(ch, pre)
    walk(tree, "")
    return out


PARSER = "py%d.%d" % sys.version_info[:2]
UNPARSABLE = "UNPARSABLE " + PARSER                          # A7: the bytes decode, this interpreter's grammar refuses them


def py_symbols_guarded(data):
    """B5: in process up to child_parse_bytes, else in a python3 -I -B child with a time limit. A7: a SyntaxError (the
    grammar of this interpreter, e.g. PEP 695 under 3.10) -> `UNPARSABLE py3.N`; any other failure -> UNDECODABLE"""
    try:
        if len(data) <= NAV["child_parse_bytes"]:
            return py_symbols(data), None
        code = ("import sys,json;sys.path.insert(0,%r);import nav as P\n"
                "try: r=P.py_symbols(sys.stdin.buffer.read())\nexcept SyntaxError: sys.exit(3)\n"
                "print(json.dumps(r))") % str(Path(__file__).resolve().parent)
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code], input=data, capture_output=True, timeout=NAV["child_parse_s"])
        if r.returncode == 3: return [], UNPARSABLE
        if r.returncode: return [], "UNDECODABLE"
        return [tuple(x) for x in json.loads(r.stdout)], None
    except SyntaxError:
        return [], UNPARSABLE
    except (ValueError, RecursionError, MemoryError, subprocess.TimeoutExpired, OverflowError):
        return [], "UNDECODABLE"


SH_FN = re.compile(r"^\s*(?:function\s+)?([A-Za-z_][A-Za-z0-9_:.-]*)\s*\(\)\s*(?:\{\s*)?$", re.ASCII)
SH_END = re.compile(r"^\}\s*$", re.ASCII)


COOKIE = re.compile(rb"^[ \t\f]*#.*?coding[:=][ \t]*([-\w.]+)", re.ASCII)


def decode_text(data):
    """V5a: UTF-8; else the PEP 263 cookie of line 1 or 2; else latin-1. Only a codec that keeps every LF byte as one
    LF is used, so line numbers, bytes and addrs never change (they are read from the raw bytes); NUL -> None"""
    if b"\0" in data: return None
    try: return data.decode("utf-8")
    except UnicodeDecodeError: pass
    names = []
    for l in data.split(b"\n", 2)[:2]:
        m = COOKIE.match(l)
        if m: names.append(m.group(1).decode("ascii")); break
    for name in names + ["latin-1"]:
        try:
            text = data.decode(name)
            if text.count("\n") == data.count(b"\n") and "\n".encode(name) == b"\n": return text
        except (LookupError, UnicodeError, ValueError): continue
    return None


def extract(path, data):
    n = nlines(data)
    text = decode_text(data)
    if text is None: return {"x": XVER, "lines": n, "note": "UNDECODABLE", "spans": []}
    lines = text.split("\n")
    ext = os.path.splitext(path)[1]
    syms, note = [], ""
    if ext == ".py":
        syms, note = py_symbols_guarded(data); note = note or ""
    elif ext == ".md":
        sec = sections(text)
        if sec is None: note = "DIALECT-UNSURE"
        else: syms = [(a, min(b, n), "section", t or f"h{lev}@L{a}", "#" * lev, "") for a, b, lev, t in sec if a <= n]
    elif ext == ".sh":
        starts = [(i + 1, m.group(1)) for i, l in enumerate(lines[:n]) if (m := SH_FN.match(l))]
        for j, (a, nm) in enumerate(starts):
            lim = starts[j + 1][0] - 1 if j + 1 < len(starts) else n
            b = next((x for x in range(a, lim + 1) if SH_END.match(lines[x - 1])), lim)
            syms.append((a, b, "function", nm, nm + "()", ""))
    spans, seen = [], {}
    holes = [(a, b) for a, b, *_ in syms] if ext != ".md" else []
    for a, b, kind, q, sig, doc in syms:
        kids = [(x[0], x[1]) for x in syms if (x[0], x[1]) != (a, b) and a <= x[0] and x[1] <= b] if ext == ".py" else []
        k = 1
        if kind in CODE_KINDS: seen[q] = seen.get(q, 0) + 1; k = seen[q]          # ~k: k-th occurrence, document order
        spans.append({"a": a, "b": b, "kind": kind, "name": q, "k": k, "sig": sig, "doc": doc,
                      "tf": tf_lines(lines, a, b, kids)})
    if n == 0: spans = []
    elif ext == ".md" and spans:
        if spans[0]["a"] > 1:
            spans.insert(0, {"a": 1, "b": spans[0]["a"] - 1, "kind": "module", "name": "<preamble>", "k": 1, "sig": "",
                             "doc": "", "tf": tf_lines(lines, 1, spans[0]["a"] - 1, [])})
    else:
        spans.insert(0, {"a": 1, "b": n, "kind": "module", "name": "<module>", "k": 1, "sig": "", "doc": "",
                         "tf": tf_lines(lines, 1, n, holes)})
    return {"x": XVER, "lines": n, "note": note, "spans": spans}


# ---------------------------------------------------------------- corpus and containment (§3)
def git(top, *a, check=True, env=None):
    e = dict(os.environ, GIT_OPTIONAL_LOCKS="0", **(env or {}))
    try:
        return subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", str(top), *a], capture_output=True,
                              check=check, env=e).stdout
    except FileNotFoundError:
        raise ToolMissing("TOOL-MISSING git")


_DENY = {"pats": None, "re": None, "key": None, "memo": {}}
# U-7b483b9e6d3d: a corpus path with st_nlink > 1 whose (st_dev, st_ino) is a denied file's is denied too (lstat only).
# paths: the corpus paths so denied, set by corpus(); memo: (base, deny list) -> {((dev, ino), nlink, ctime_ns): denied?}
# (link_denied), base = _link_base(top), the folder the name search walks
_ALIAS = {"paths": frozenset(), "memo": {}, "cand": {}, "pass": None, "own": set()}
# own (f4_3 REVISION X1): the realpaths of the writable stores' x/ folders, which a refresh writes into while it reads
# f4_3 K-006 (U-f62506e11aca): cand: top -> ({(dev, ino): (nlink, ctime_ns)} of the corpus files with st_nlink > 1, their
# lstat by path), set by corpus(); pass: the open link_pass (one refresh pass or one serve batch), else None
_BASE = {}                                                    # _link_base: (realpath top, .git entry, GIT_DIR/WORK_TREE) -> base
DENIED_MSG = "DENIED this path is listed by name and size only (policy nav.deny)"


def denied_name(p):
    """fnmatchcase of the base name against DENY_FLOOR + nav.deny, both folded to ASCII lower case (N19): one compiled
    alternation of fnmatch.translate (the same language as fnmatchcase). P4: the answer per base name is memoized for
    the current pattern list (the list object and its length are checked on every call; a change recompiles)"""
    dl = NAV["deny"]
    if _DENY["key"] != (id(dl), len(dl)) or _DENY["re"] is None:
        pats = list(dict.fromkeys(list(DENY_FLOOR) + list(dl)))
        if _DENY["pats"] != pats:
            _DENY.update(pats=pats, re=re.compile("|".join(f"(?:{fnmatch.translate(x.translate(ASCII_LOWER))})" for x in pats) or "(?!)"))
        _DENY["key"] = (id(dl), len(dl)); _DENY["memo"] = {}
    b = p.rsplit("/", 1)[-1]
    r = _DENY["memo"].get(b)
    if r is None:
        r = _DENY["memo"][b] = _DENY["re"].match(b.translate(ASCII_LOWER)) is not None
    return r


def denied(p):
    """a denied name (denied_name), or a corpus path that is a hard link of a denied file (U-7b483b9e6d3d, set by corpus)"""
    return p in _ALIAS["paths"] or denied_name(p)


def _link_base(top):
    """f4_2 K-002: the folder the hard-link name search walks = git's own work-tree top of top when git has one (asked
    once per top, .git entry and GIT_DIR/GIT_WORK_TREE per process: core.worktree, a bare repo with GIT_WORK_TREE and a
    .git file all count, REVISION A2), else the folder of the first .git at or above top (dot_git_at, git's ceiling rule,
    REVISION A3; also when git refuses it), else top. Only a top that contains top is taken: a wider base only finds more
    names, never fewer, so it can refuse more, never serve more. git is asked only when a .git is found or GIT_DIR or
    GIT_WORK_TREE is set, and only when a file has st_nlink > 1. f4_3 K-005 (U-122670e59170): «the project» of a nested
    repository or a submodule is its outermost work tree, so the base then climbs past every enclosing .git at or below
    the ceiling (dot_git_at above=True): the folder of the outermost one"""
    t = os.path.realpath(top)
    g = dot_git_at(t)
    ev = (os.environ.get("GIT_DIR"), os.environ.get("GIT_WORK_TREE"))
    k = (t, g, ev)
    if k not in _BASE:
        b = os.path.dirname(g) if g else t
        if g or any(ev):
            try:
                w = os.path.realpath(os.fsdecode(git(t, "rev-parse", "--show-toplevel").rstrip(b"\n")))
                if w and t.startswith(w.rstrip(os.sep) + os.sep) and len(w) < len(b): b = w    # the wider of the two
            except (subprocess.CalledProcessError, ToolMissing, OSError):
                pass
        while (o := dot_git_at(b, above=True)) is not None: b = os.path.dirname(o)   # K-005: the outermost work tree
        _BASE[k] = b
    return _BASE[k]


def link_denied(top, targets, known=None, seed=None):
    """U-7b483b9e6d3d, fail closed (f4 A1) and bounded (f4 A2). targets = {(dev, ino): (nlink, ctime_ns)} of regular
    files with st_nlink > 1 -> the set of those denied. The names are searched under _link_base(top) (the git top of
    top, f4_2 K-002). A target is denied if one of its names there is a denied name, or if fewer than nlink of its names
    were found and the search met a folder or a denied name it could not list or lstat (unknown is refused, never served).
    known = {relpath under top: lstat} the corpus walk already made: its names cost no I/O. Only the targets still open
    after them start a breadth-first walk of names (no open of a file; .git and symlinked folders not entered; an lstat
    only for a denied name or a d_ino equal to a target's), which stops once every target is resolved. A target whose
    missing names are outside the base (complete walk) is served, and not memoized (REVISION A1): the limits bullet. Memoized per base, deny list and
    (dev, ino, nlink, ctime_ns) (f4_2 K-003): a link, an unlink or a rename of any of the file's names changes its ctime
    (and a link its nlink), so the file is searched again. f4_3 K-006: inside a link_pass of the same top, the first walk
    also takes every corpus file with st_nlink > 1 still unresolved (one batched walk per pass), and «served» for names
    outside the base is kept until the pass ends (never in memo). A known name counts only if its lstat has the target's
    (nlink, ctime_ns), so a name renamed since that lstat is not counted. seed (corpus only): receives the «served-outside»
    results, which the passes of the same top in the same command start from. f4_3 REVISION X1: a served-outside answer
    holds the (ino, mtime_ns, ctime_ns) of every folder its complete walk listed and is used only while _fp_ok holds"""
    ps = _ALIAS["pass"]
    if ps is not None and ps["top"] != os.fspath(top): ps = None
    res = ps["res"] if ps is not None else (seed if seed is not None else {})
    if ps is not None and "base" in ps: base, pre = ps["base"], ps["pre"]       # f4_3 REVISION X4: once per pass
    else:
        base = _link_base(top)
        pre = os.path.relpath(os.path.realpath(top), base).replace(os.sep, "/")
        pre = "" if pre == "." else pre + "/"
        if ps is not None: ps["base"], ps["pre"] = base, pre
    k = (base, tuple(NAV["deny"]))
    memo = _ALIAS["memo"].setdefault(k, {})
    key = {t: (t, n, c) for t, (n, c) in targets.items()}
    ok = {}
    def held(kk):                                            # f4_3 REVISION X1: a served-outside answer, re-checked now
        f = res.get(kk)
        if f is None: return False
        if id(f) not in ok: ok[id(f)] = _fp_ok(f)
        if not ok[id(f)]: del res[kk]
        return ok[id(f)]
    todo = {t: n for t, (n, c) in targets.items() if key[t] not in memo and not held(key[t])}
    if todo:
        kn = dict(known or {})
        if ps is not None:                                   # K-006: the pass's other candidates join this one walk
            for t, (n, c) in ps["cand"].items():
                if t not in key and (t, n, c) not in memo and not held((t, n, c)): key[t] = (t, n, c); todo[t] = n
            for rel, s in ps["known"].items(): kn.setdefault(rel, s)
        names = {t: set() for t in todo}; bad = set(); hole = False; inos = {t[1] for t in todo}
        def see(rel, s, k=False):
            t = (s.st_dev, s.st_ino)
            if S.S_ISREG(s.st_mode) and t in names and (not k or key[t] == (t, s.st_nlink, s.st_ctime_ns)):
                names[t].add(rel)
                if denied_name(rel): bad.add(t)
        def still(): return any(t not in bad and len(names[t]) < n for t, n in todo.items())
        for rel, s in kn.items(): see(pre + rel, s, True)
        q = [""] if still() else []; fp = []; own = _ALIAS["own"]
        denied_name("x"); dm = _DENY["memo"]                # X4: the per-name memo, read inline (same answers)
        while q and still():
            d = q.pop(0); dp = os.path.join(base, d) if d else base
            try:
                ds = os.lstat(dp)                            # f4_3 REVISION X1: the folder's fingerprint, before listing it
                o = dp in own; fp.append((dp, ds.st_ino, ds.st_nlink if o else ds.st_ctime_ns, o))
                with os.scandir(dp) as it: es = list(it)
            except OSError: hole = True; continue
            for e in es:
                try:
                    if e.is_dir(follow_symlinks=False):
                        if e.name != ".git": q.append(f"{d}/{e.name}" if d else e.name)
                        continue
                    nm = e.name; r = dm.get(nm)
                    if not (e.inode() in inos or (denied_name(nm) if r is None else r)): continue
                    rel = f"{d}/{e.name}" if d else e.name
                    see(rel, os.lstat(os.path.join(base, rel)))
                except OSError: hole = True
        out = {}
        for t, n in todo.items():
            out[t] = t in bad or (hole and len(names[t]) < n)
            # REVISION A1: «served» is memoized only when all nlink names were seen under the base (a folder move keeps
            # the base names); a file served because its missing names are outside is searched again at every call
            if out[t] or len(names[t]) >= n: memo[key[t]] = out[t]
            else: res[key[t]] = fp                           # K-006: served-outside, valid while fp holds (_fp_ok)
    else: out = {}
    return {t for t in targets if (memo[key[t]] if key[t] in memo else False if key[t] in res else out[t])}


def _fp_ok(fp):
    """f4_3 REVISION X1: True iff every folder of a complete name walk still has the (ino, ctime_ns) it had when it was
    listed. A name added, removed or renamed in a folder (a folder moved in, a link made) changes that folder's ctime
    (which, unlike mtime, no utime can set back), so a served-outside answer is reused only while no folder of the base changed: one lstat
    per folder instead of a walk of every name. A store's own x/ folder (_ALIAS own), which the refresh writes into, is
    compared by (ino, nlink) only: a folder moved into it raises its nlink (ext4, xfs; not btrfs, whose folders keep
    nlink 1), and a file renamed or linked into it changes that file's own ctime or nlink (the target's key)"""
    ls = os.lstat
    try:
        for dp, i, c, o in fp:
            s = ls(dp)
            if s.st_ino != i or (s.st_nlink if o else s.st_ctime_ns) != c or not S.S_ISDIR(s.st_mode): return False
    except OSError: return False
    return True


@contextlib.contextmanager
def link_pass(top):
    """f4_3 K-006: one refresh pass or one serve batch: link_denied makes at most one batched name walk for the corpus's
    files with st_nlink > 1 (corpus's cand), plus one per file whose (nlink, ctime_ns) changed during the pass. The first
    pass after corpus() (the refresh of the same command) starts from corpus's own walk (res0): corpus + refresh = one walk.
    f4_3 REVISION X1/X4: res0 is shared by every pass of the command, and each lookup of a served-outside answer first
    re-checks the walked folders (_fp_ok, one lstat per folder): a folder moved into the base forces a new walk. The base
    (_link_base) and top's place in it are computed once per pass, at its first link_denied (X4: not once per open)"""
    prev = _ALIAS["pass"]
    c = _ALIAS["cand"].get(os.fspath(top), {})
    _ALIAS["pass"] = {"top": os.fspath(top), "cand": c.get("cand", {}), "known": c.get("known", {}), "res": c.setdefault("res0", {})}
    try: yield
    finally: _ALIAS["pass"] = prev


def arg_denied(top, a):
    """U-9e921942969d: a file named on the command line (--files, --policy, --realized) is refused with 3 before any open
    if its name or the name it resolves to is denied, or if it is a hard link (st_nlink > 1) of a denied file under the
    git top of top (f4_2 K-002: _link_base), or of a file whose names could not all be searched"""
    if not a: return
    for b in (os.path.basename(a.rstrip("/")), os.path.basename(os.path.realpath(a))):
        if b and denied_name(b): raise Denied(DENIED_MSG)
    try: s = os.stat(a)
    except (OSError, ValueError): return
    if S.S_ISREG(s.st_mode) and s.st_nlink > 1 and link_denied(top, {(s.st_dev, s.st_ino): (s.st_nlink, s.st_ctime_ns)}):
        raise Denied(DENIED_MSG)


FILES_HEAD = "# propolis files; fields: path, sha256, size, mtime_ns, ctime_ns, ino, seen_ns\n"


def _read_marker(f, n):
    """at most n bytes of a regular file opened without following a link (O_NOFOLLOW + fstat), else None: the store
    markers and the swarm's i18n names only (data compared or parsed as names, never served, never indexed)"""
    try: fd = os.open(f, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError: return None
    try:
        if not S.S_ISREG(os.fstat(fd).st_mode): return None
        return os.read(fd, n)
    except OSError: return None
    finally: os.close(fd)


def own_store(d, cache=None):
    """N23 (B2): a propolis store = SF §1 AND D-10: <d>/.gitignore a regular file whose bytes are exactly `*\\n`, and
    index/files.tsv a regular file starting with FILES_HEAD. Neither alone: a vendor folder may have a `*` .gitignore
    (D-10), and a user folder may hold a copied files.tsv (N23)"""
    cache = {} if cache is None else cache
    d = Path(d)
    if ("own", d) not in cache:
        ok = not os.path.islink(d / "index") and _read_marker(d / ".gitignore", 3) == GITIGNORE_BODY
        if ok: ok = _read_marker(d / "index" / "files.tsv", len(FILES_HEAD)) == FILES_HEAD.encode()
        cache[("own", d)] = ok
    return cache[("own", d)]


def _open_safe(top, rel):
    """D-1 (B2 F1): the one read path of a file under the root. Every parent is opened with O_NOFOLLOW|O_DIRECTORY from
    the root's fd, the file with O_NOFOLLOW|O_NONBLOCK, then fstat S_ISREG: the bytes read are those of a regular file
    under the root, never through a link. -> fd; 2 OUTSIDE-CORPUS (link, not regular, gone) or 2 UNREADABLE (SF2-4)"""
    fd = os.open(str(top), os.O_RDONLY | os.O_DIRECTORY)
    try:
        parts = rel.split("/")
        if not rel or not _BAD_SEG.isdisjoint(parts): raise Outside("OUTSIDE-CORPUS")
        if denied(rel): raise Denied(DENIED_MSG)
        for seg in parts[:-1]:
            n = os.open(seg, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd); os.close(fd); fd = n
        n = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd); os.close(fd); fd = n
        fs = os.fstat(fd)
        if not S.S_ISREG(fs.st_mode): raise Outside("OUTSIDE-CORPUS")
        # U-7b483b9e6d3d after the walk (a link made since): the inode of a denied file is refused before any read
        if fs.st_nlink > 1 and link_denied(top, {(fs.st_dev, fs.st_ino): (fs.st_nlink, fs.st_ctime_ns)}): raise Denied(DENIED_MSG)
        return fd
    except NavExit:
        os.close(fd); raise
    except OSError as e:
        os.close(fd)
        if e.errno in (errno.EACCES, errno.EPERM): raise Unreadable(f"UNREADABLE {pct(rel)}: permission denied") from None
        raise Outside("OUTSIDE-CORPUS") from None


def safe_read(top, rel):
    """the bytes of top/rel through _open_safe (the only read path; tests may wrap this name)"""
    fd = _open_safe(top, rel)
    try:
        out = []
        while (b := os.read(fd, 1 << 20)): out.append(b)
        return b"".join(out)
    except OSError as e:
        raise Unreadable(f"UNREADABLE read error {e.errno}") from None
    finally:
        os.close(fd)


def _read_fd_capped(fd, cap):
    """(data or None, sha256 hex, fstat): data None above cap bytes (the rest streamed into the hash)"""
    st_ = os.fstat(fd); hh = hashlib.sha256(); buf = []; n = 0
    while (b := os.read(fd, 1 << 20)):
        hh.update(b); n += len(b)
        if buf is not None:
            buf.append(b)
            if n > cap: buf = None
    return (b"".join(buf) if buf is not None else None), hh.hexdigest(), st_


def denied_id(rel, size):
    """H-001 (U-9e921942969d): a denied path's files.tsv id = sha256("DENIED\0" + path + "\0" + size), from the name and
    the lstat size alone; it is not a content hash and its bytes are never opened, by any path"""
    return hashlib.sha256(b"DENIED\0" + enc(rel) + b"\0" + str(int(size)).encode()).hexdigest()


def stream_sha(top, rel):
    """the hash-only rows over max_file_bytes, streamed through the same O_NOFOLLOW read path (never a denied path)"""
    fd = _open_safe(top, rel); h = hashlib.sha256()
    try:
        while (b := os.read(fd, 1 << 20)): h.update(b)
    except OSError as e:
        raise Unreadable(f"UNREADABLE read error {e.errno}") from None
    finally:
        os.close(fd)
    return h.hexdigest()


SWARM = {"dir": None}                                          # the swarm folder from ctx (propolis.py), else <top>/swarmer
STORE_NAME = {"name": None}                                    # B2's hook: the store name chosen by find_project_file


def swarm_dir(top):
    if SWARM.get("dir"):
        d = Path(SWARM["dir"])
        if d.is_dir() and not d.is_symlink(): return d
    for n in BUILTIN_NAMES["swarmer"]:
        d = Path(top) / n
        if d.is_dir() and not d.is_symlink(): return d
    return None


def all_names(swarm, canonical):
    """paths.all_names: the canonical name first, then every localized name the swarm's i18n JSON gives it"""
    out = [canonical] + BUILTIN_NAMES.get(canonical, [])
    if swarm is not None:
        sw = Path(swarm)
        for f in sorted(sw.glob("extensions/*/i18n/*.json")) + sorted(sw.glob("i18n/*.json")):
            try: v = json.loads(_read_marker(f, 1 << 20) or b"{}").get("files", {}).get(canonical)
            except (OSError, ValueError, AttributeError): continue
            for x in (v if isinstance(v, list) else [v]):
                if isinstance(x, str) and x and "/" not in x and x not in (".", ".."): out.append(x)
    return list(dict.fromkeys(out))


LANGS = {".swarmer": "en", ".sciame": "it"}


def state_lang(state, swarm=None):
    """A4 (H-001 must-fix 3): the store's language when none is given: the state's name (.swarmer en, .sciame it, or the
    swarm i18n file whose files[".swarmer"] names it), else <swarm>/LANGUAGE, else en"""
    name = Path(state).name
    if name in LANGS: return LANGS[name]
    sw = Path(swarm) if swarm else None
    if sw is not None:
        for f in sorted(sw.glob("i18n/*.json")):
            try: v = json.loads(_read_marker(f, 1 << 20) or b"{}").get("files", {}).get(".swarmer")
            except (ValueError, AttributeError): continue
            if f.stem in ("en", "it") and (v == name or isinstance(v, list) and name in v): return f.stem
        tok = (_read_marker(sw / "LANGUAGE", 64) or b"").decode("ascii", "replace").split()
        if tok and tok[0] in ("en", "it"): return tok[0]
    return "en"


def find_store(state, swarm, lang="en"):
    """paths.find_project_file(<state>, "propolis", lang, swarm): the name that exists, else the language's (it: propoli)"""
    names = all_names(swarm, "propolis")
    found = [n for n in names if (Path(state) / n).exists() or (Path(state) / n).is_symlink()]
    if len(found) > 1: raise AddrError(f"USAGE both {found[0]} and {found[1]} exist under --state")
    if found: return Path(state) / found[0]
    return Path(state) / ("propoli" if lang == "it" and "propoli" in names else "propolis")


def drop_prefixes(top, rule, store_rel=None, state_rel=None):
    """the relative prefixes the corpus drops under <state>/ (NOTE_1 under every name, or the frozen SF/1 §1 rule)"""
    sw = swarm_dir(top)
    base = state_rel.rpartition("/")[0] + "/" if state_rel and "/" in state_rel else ""
    states = list(dict.fromkeys(all_names(sw, ".swarmer") + ([base + n for n in all_names(sw, ".swarmer")] if base else [])))
    if state_rel and state_rel not in states: states.append(state_rel)    # R1: a nested <state> of any name
    if rule == "frozen":
        pre = list(states)
    else:
        exts = ["crossroads"] + sorted(d.name for d in (sw / "extensions").iterdir() if d.is_dir()) \
            if sw is not None and (sw / "extensions").is_dir() else ["crossroads"]
        pre = [f"{s}/{n}" for s in states for n in all_names(sw, "propolis")]
        pre += [f"{s}/{n}/{d}" for s in states for e in dict.fromkeys(exts) for n in all_names(sw, e) for d in DERIVED]
    if store_rel: pre.append(store_rel)
    return tuple(dict.fromkeys(pre))


_BAD_SEG = frozenset(("", ".", ".."))
_LSTAT = {}


def admissible(top, p, cache, drop=()):
    """§3 rules 1-3 on a listed relative path p; cache holds the per-directory answers"""
    if not p or p.startswith("/") or "\x00" in p: return False
    parts = p.split("/")
    if not _BAD_SEG.isdisjoint(parts): return False
    if parts[0] == ".git" or ".git" in parts[:-1]: return False
    if drop:
        dp = cache.get("drop") or cache.setdefault("drop", tuple(x + "/" for x in drop))
        if p in drop or p.startswith(dp): return False
    t = cache.get("top") or cache.setdefault("top", os.fspath(top))
    par = p.rpartition("/")[0]
    ok = cache.get(("par", par))
    if ok is None:
        d, ok = "", True
        for x in parts[:-1]:                                # no symlinked parent, no propolis-ignored folder
            d = d + "/" + x if d else x
            key = ("dir", d)
            if key not in cache:
                try: cache[key] = S.S_ISDIR(os.lstat(os.path.join(t, d)).st_mode) and not own_store(Path(t) / d, cache)
                except OSError: cache[key] = False
            if not cache[key]: ok = False; break
        cache[("par", par)] = ok
    if not ok: return False
    try: ls = os.lstat(os.path.join(t, p))
    except OSError: return False
    if not S.S_ISREG(ls.st_mode): return False
    if "lst" in cache: cache["lst"][p] = ls                  # a regular file: os.stat would give the same (latency only)
    return True


def dot_git_at(root, above=False):
    """K-008: the first <dir>/.git entry at or above root that git itself would look at (GIT_CEILING_DIRECTORIES stops the
    climb before a ceiling, as in git), else None. above (f4_3 K-005): start at root's parent, as git would climb from root"""
    ceil = set(); empty = False                              # REVISION A3: git's rule (setup.c canonicalize_ceiling_entry):
    for x in os.environ.get("GIT_CEILING_DIRECTORIES", "").split(os.pathsep):  # relative entries dropped, entries after
        if not x: empty = True                               # an empty entry kept as written (normalized), not resolved
        elif os.path.isabs(x): ceil.add(os.path.normpath(x) if empty else os.path.realpath(x))
    d = os.path.realpath(root)
    if above:
        up = os.path.dirname(d)
        if up == d or up in ceil: return None
        d = up
    while True:
        if os.path.lexists(os.path.join(d, ".git")): return os.path.join(d, ".git")
        up = os.path.dirname(d)
        if up == d or up in ceil: return None
        d = up


def git_refused(root, err=b""):
    """K-008 (H-023 must-fix 2, HA-1): `.git` exists and git refuses it (dubious ownership, an unknown extension, a broken
    .git): exit 6 GIT-REFUSED with git's first stderr line. Never a silent walk that ignores .gitignore"""
    line = (err or b"").decode("utf-8", "replace").strip().split("\n")[0][:200]
    return NavExit(6, "GIT-REFUSED", f"GIT-REFUSED {line or 'git rev-parse failed'} (a .git exists: no walk)")


def corpus(root, files_list=None, state=None, rule="note1", store=None, drop_state=None):
    """(top, prefix, [relpath]): the path set only, never content; top = git top level (or the root without git).
    drop_state is the round-1 harness name: "all" = the frozen rule, anything else = NOTE_1"""
    if drop_state is not None: rule = "frozen" if drop_state == "all" else "note1"
    root = Path(root).resolve()
    top, prefix, ps = root, "", None
    if not files_list:
        try:
            top = Path(os.fsdecode(git(root, "rev-parse", "--show-toplevel").rstrip(b"\n")))
            prefix = os.fsdecode(git(root, "rev-parse", "--show-prefix").rstrip(b"\n"))
            links = set()
            for r in git(top, "ls-files", "-s", "-z").split(b"\0"):
                if r.startswith((b"160000 ", b"120000 ")): links.add(os.fsdecode(r.split(b"\t", 1)[1]))
            raw = git(top, "ls-files", "-c", "-o", "--exclude-standard", "-z", "--", prefix or ".").split(b"\0")
            ps = {os.fsdecode(r) for r in raw if r} - links
        except subprocess.CalledProcessError as e:
            if dot_git_at(root): raise git_refused(root, e.stderr) from None
            top, prefix, ps = root, "", None
        except ToolMissing:
            if dot_git_at(root): raise ToolMissing("TOOL-MISSING git (a .git exists: no walk)") from None
            top, prefix, ps = root, "", None
    if files_list:
        ps = {p.removesuffix("\r").removeprefix("./") for p in Path(files_list).read_text(encoding="utf-8",
              errors="surrogateescape").split("\n") if p.removesuffix("\r")}
        ps = drop_ignored(root, ps)
    if ps is None:                                          # no git: a walk without dot-entries and symlinks
        ps = set(); ign = gi_names(root)
        # NOTE_1 (B2, X2): a <state> folder at the root is walked under note1 (its own dot-entries stay skipped)
        # A3 (H-001 must-fix 2): every folder named as a <state> (any depth, and --state's own path), as git lists it. E1 (P-J2): a dot-file whose
        # name is denied (.git-credentials, .env) is listed, so that it gets its name-and-size row and show/map give 3
        sn = set(all_names(swarm_dir(root), ".swarmer")) if rule != "frozen" else set()
        srel = None
        if rule != "frozen" and state is not None:
            sp = Path(state).resolve()
            if sp.parent == root: sn.add(sp.name)
            try: srel = os.path.relpath(sp, root)
            except ValueError: srel = None
            if srel and (srel == "." or srel.startswith("..")): srel = None
        sroot = str(root)
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if (not d.startswith(".") or d in sn            # a <state> name at any depth, as git lists it
                                       or (srel is not None and os.path.relpath(os.path.join(dp, d), sroot) == srel))
                     and d not in ign and not os.path.islink(os.path.join(dp, d))]
            ps |= {os.path.relpath(os.path.join(dp, f), root).replace(os.sep, "/") for f in fn
                   if (not f.startswith(".") or denied(f)) and f not in ign}
    def rel(x):
        if x is None: return None
        try: r = os.path.relpath(Path(x).resolve(), top).replace(os.sep, "/")
        except ValueError: return None
        return None if r == "." or r.startswith("..") else r
    drop = drop_prefixes(top, rule, rel(store), rel(state))
    cache = {"lst": {}}
    _ALIAS["paths"] = frozenset()
    out = [p for p in ps if admissible(top, p, cache, drop)]
    lst = cache["lst"]                                       # U-7b483b9e6d3d: a hard link of a denied file is denied
    multi = [p for p in out if p in lst and lst[p].st_nlink > 1 and S.S_ISREG(lst[p].st_mode) and not denied_name(p)]
    _ALIAS["cand"] = {}
    if multi:                                                # f4 A1/A2: fail closed, and the corpus's own names first
        cand = {(lst[p].st_dev, lst[p].st_ino): (lst[p].st_nlink, lst[p].st_ctime_ns) for p in multi}
        res0 = {}
        bad = link_denied(top, cand, lst, seed=res0)
        _ALIAS["paths"] = frozenset(p for p in multi if (lst[p].st_dev, lst[p].st_ino) in bad)
        _ALIAS["cand"] = {os.fspath(top): {"cand": cand, "res0": res0,
                                           "known": {p: s for p, s in lst.items() if s.st_nlink > 1 and S.S_ISREG(s.st_mode)}}}   # K-006: the passes of this command
    _LSTAT[os.fspath(top)] = lst                             # read once by the next refresh of this top (latency only)
    return top, prefix, sorted(out, key=enc)


def gi_names(root):
    """swarmer engine/swarmer.py ignored(): the simple names of <root>/.gitignore (a negation -> USAGE)"""
    if not os.path.lexists(Path(root) / ".gitignore"): return set()
    try: body = safe_read(root, ".gitignore")              # the one read path: a linked .gitignore is refused, not followed
    except NavExit: raise AddrError("USAGE <root>/.gitignore is not a regular file under the root") from None
    ls = [r.rstrip() for r in body.decode("utf-8", "surrogateescape").splitlines()
          if r.strip() and not r.startswith(("#", " ", "\t"))]
    if any(r.startswith("!") for r in ls): raise AddrError("USAGE .gitignore has a negation and there is no git")
    return {r.rstrip("/") for r in ls if not any(c in r.rstrip("/") for c in "/*?[\\")}


def drop_ignored(root, ps):
    try:
        r0 = subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", str(root), "rev-parse", "--is-inside-work-tree"],
                            capture_output=True, env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"))
        inside = r0.stdout.strip() == b"true"
        if r0.returncode and dot_git_at(root): raise git_refused(root, r0.stderr)      # K-008, the --files path too
    except FileNotFoundError:
        if dot_git_at(root): raise ToolMissing("TOOL-MISSING git (a .git exists: no walk)") from None
        inside = False
    if inside:
        r = subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", str(root), "check-ignore", "-z", "--stdin"],
                           input=b"".join(enc(p) + b"\0" for p in ps), capture_output=True)
        if r.returncode not in (0, 1): raise ToolMissing("TOOL-MISSING git check-ignore failed")
        return ps - {os.fsdecode(x) for x in r.stdout.split(b"\0") if x}
    ign = gi_names(root)
    return {p for p in ps if not any(c in ign for c in p.split("/"))}


def skey(st): return (st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino)


def hash_stream(top, rel):
    """B1's name, now the safe path (stream_sha)"""
    return stream_sha(top, rel)


# ---------------------------------------------------------------- the store (§1, §6)


def exclass(path, size):
    if size > NAV["max_file_bytes"]: return "hash-only"
    e = os.path.splitext(path)[1]
    return "py%d.%d" % sys.version_info[:2] if e == ".py" else "md" if e == ".md" else "sh" if e == ".sh" else "text"


def xkey(path, sha, size): return hashlib.sha256(f"{XVER}\t{exclass(path, size)}\t{sha}".encode()).hexdigest()


def index_dir(state, swarm=None, lang="en"): return find_store(state, swarm, lang) / "index"


def ensure_store(state, swarm=None, lang="en"):
    """<state>/<propolis|propoli>/ with its own .gitignore «*» (the folder ignores itself; the user's .gitignore is never
    edited) -> (store, writable). A store that cannot be written is served read-only (V4): no index, log or x/ write"""
    if Path(state).exists() and not Path(state).is_dir(): raise AddrError("USAGE --state is not a folder")
    store = find_store(state, swarm, lang)
    try:
        _mk_store(store)
        return store, os.access(store / "index", os.W_OK) and os.access(store / "index" / "x", os.W_OK)
    except OSError:
        return store, False                                    # read-only <state> or store: an in-memory index (V4)


def _mk_store(store):
    (store / "index" / "x").mkdir(parents=True, exist_ok=True)
    (store / "log").mkdir(exist_ok=True)
    g = store / ".gitignore"
    if not g.exists(): write_excl(g, GITIGNORE_BODY)
    return store


def write_replace(path, data):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix="." + path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try: os.unlink(tmp)
        except FileNotFoundError: pass
        raise


def write_excl(path, data):
    """content-addressed / O_EXCL: temp, then link; an existing file must hold the same bytes (else 4)"""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix="." + path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
        try: os.link(tmp, path)
        except FileExistsError:
            if path.read_bytes() != data: raise Integrity("INTEGRITY a content-addressed file differs from its key")
        except OSError: os.replace(tmp, path); tmp = None
    finally:
        if tmp:
            try: os.unlink(tmp)
            except FileNotFoundError: pass


class Lock:
    """fcntl.flock on index/.lock; msvcrt where fcntl is missing; else none (the store is disposable)"""
    def __init__(self, d, writable=True): self.p = Path(d) / ".lock"; self.f = None; self.w = writable

    def __enter__(self):
        try: self.f = open(self.p, "a+b") if self.w else open(self.p, "rb")
        except OSError:
            if self.w: raise
            return self                                           # read-only store without a lock file: no lock
        try:
            import fcntl; fcntl.flock(self.f.fileno(), fcntl.LOCK_EX if self.w else fcntl.LOCK_SH)
        except ImportError:
            try:
                import msvcrt; msvcrt.locking(self.f.fileno(), msvcrt.LK_LOCK, 1)
            except (ImportError, OSError): pass
        return self

    def __exit__(self, *a):
        if self.f: self.f.close()


class State:
    def __init__(self, path, writable=True):
        self.d = Path(path); self.w = writable; self._post = None; self._names = None; self.dirty = False
        if writable: (self.d / "x").mkdir(parents=True, exist_ok=True); _ALIAS["own"].add(os.path.realpath(self.d / "x"))
        self.files = {}                                       # path -> [sha256, size, mtime, ctime, ino, seen_ns]
        self.rebuilt = False
        f = self.d / "files.tsv"
        self.built = f.is_file()                              # N12: check before any build is a stated exit
        if f.is_dir() and not f.is_symlink():
            if writable: shutil.rmtree(f)
            self.rebuilt = True
        if f.is_file():
            try:
                for l in f.read_text(encoding="utf-8", errors="surrogateescape").split("\n"):
                    if not l or l.startswith("#"): continue
                    fs = l.split("\t")
                    if len(fs) != 7 or not HEX64.fullmatch(fs[1]): raise ValueError("row")
                    self.files[tsv_unesc(fs[0]) if "\\" in fs[0] else fs[0]] = [fs[1]] + [int(x) for x in fs[2:]]
            except ValueError:
                self.files, self.rebuilt = {}, True           # disposable: a damaged table is rebuilt, never served
        self._x = {}
        self.dirty = self.rebuilt or not f.is_file()

    def save(self):
        if not self.w: return                                 # read-only store (V4): the state lives in memory
        if not self.dirty: return                             # nothing changed since the load (latency only)
        self.dirty = False
        body = FILES_HEAD + "".join(tsv_esc(p) + "\t" + "\t".join(str(x) for x in v) + "\n"
                                    for p, v in sorted(self.files.items(), key=lambda kv: enc(kv[0])))
        write_replace(self.d / "files.tsv", enc(body))

    def x(self, sha, path=None):
        if path is not None and denied(path): return HASH_ONLY
        key = xkey(path, sha, self.files[path][1]) if path in self.files else sha
        if key not in self._x:
            f = self.d / "x" / f"{key}.json"
            try:
                o = json.loads(f.read_bytes())
                # f3 H-002 A5: an entry names its own key; another file's valid entry under this name is not served
                if not (isinstance(o, dict) and o.get("key") == key): raise ValueError("x/ entry of another key")
                self._x[key] = o
            except (OSError, ValueError):
                try:
                    if self.w: f.unlink()                     # disposable: the next refresh re-extracts it
                except OSError: pass
                if self._names is not None: self._names.discard(f.name)
                if path is not None and self.files.pop(path, None) is not None: self.dirty = True   # re-extracted next run
                raise Integrity("INTEGRITY store damaged (x/ entry missing); re-run")
        return self._x[key]

    def has_x(self, path, sha, size):
        key = xkey(path, sha, size)
        if key in self._x: return True
        if self._names is None:                               # one listing of x/ per process (latency only)
            try: self._names = {e.name for e in os.scandir(self.d / "x") if e.is_file(follow_symlinks=False)}
            except OSError: self._names = set()
        return key + ".json" in self._names

    def put(self, path, data, st, now, sha=None):
        """record path at sha256; data None = hash-only (over nav.max_file_bytes) or denied (sha = denied_id, no bytes)"""
        h = sha or hashlib.sha256(data).hexdigest()
        if not denied(path):
            key = xkey(path, h, st.st_size if data is None else len(data)); cp = self.d / "x" / f"{key}.json"
            if key not in self._x and not cp.is_file():
                x = extract(path, data) if data is not None else dict(HASH_ONLY, lines=0)
                x["key"] = key                                # the entry's own key, checked on every read (State.x)
                if self.w:
                    write_excl(cp, json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode())
                    if self._names is not None: self._names.add(key + ".json")
                else: self._x[key] = x
        self.files[path] = [h, *skey(st), now]; self.dirty = True
        return h

    def digest(self):
        """the audit unit: the path -> sha256 table and every extraction it names; seen_ns is excluded"""
        hs = hashlib.sha256()
        for p, v in sorted(self.files.items(), key=lambda kv: enc(kv[0])):
            hs.update(enc(f"{tsv_esc(p)}\0{v[0]}\n"))
            try: hs.update(b"HASH-ONLY" if denied(p) else (self.d / "x" / f"{xkey(p, v[0], v[1])}.json").read_bytes())
            except OSError:
                k = xkey(p, v[0], v[1])
                if k not in self._x: raise Integrity("INTEGRITY x/ entry missing")
                hs.update(json.dumps(self._x[k], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode())
        return hs.hexdigest()

    def gc_some(self, displaced):
        """R2 (N7): the query path's gc, O(changed files): unlink the x/ entries of the displaced (path, sha, size)
        that no indexed file still names; the full gc runs in build, refresh, check and audit"""
        if not self.w or not displaced: return 0
        by_sha = {}
        for q, v in self.files.items(): by_sha.setdefault(v[0], []).append(q)
        n = 0
        for p, sha, size in displaced:
            if denied(p): continue
            k = xkey(p, sha, size)
            if any(not denied(q) and xkey(q, sha, self.files[q][1]) == k for q in by_sha.get(sha, ())): continue
            try: os.unlink(self.d / "x" / f"{k}.json"); n += 1
            except OSError: pass
            if self._names is not None: self._names.discard(k + ".json")
            self._x.pop(k, None)
        return n

    def gc(self):
        if not self.w: return 0
        keep = {xkey(p, v[0], v[1]) for p, v in self.files.items() if not denied(p)}
        n = 0
        for f in (self.d / "x").glob("*.json"):
            if f.stem not in keep:
                f.unlink(); n += 1
                if self._names is not None: self._names.discard(f.name)
        return n


def read_for_index(top, rel, s):
    """(data or None, sha256): hash-only above nav.max_file_bytes (streamed); both through the one read path"""
    if s.st_size > NAV["max_file_bytes"]: return None, stream_sha(top, rel)
    data = safe_read(top, rel)
    return data, hashlib.sha256(data).hexdigest()


def refresh(top, st, paths, sweep=False, verify_x=True):
    """latency path: hash a file iff its stat key changed or it is inside the racy window (or always, under sweep).
    verify_x: an unchanged file is also re-extracted when its x/ entry is missing (build, refresh, check, audit); the
    query path skips that test and repairs a missing entry when it reads it (State.x: exit 4 once, then re-extracted)"""
    now = time.time_ns(); rehashed = changed = 0; displaced = []
    cur = set(paths)
    for p in list(st.files):
        if p not in cur: displaced.append((p, st.files[p][0], st.files[p][1])); del st.files[p]; changed += 1; st.dirty = True
    t = os.fspath(top); pre = _LSTAT.pop(t, {}); files = st.files; racy = NAV["racy_ns"]
    with link_pass(top):                                     # f4_3 K-006: one batched name walk per refresh pass
        for p in paths:
            try:
                s = pre.pop(p, None) or os.lstat(os.path.join(t, p))   # lstat: a name that became a link is not followed
                if not S.S_ISREG(s.st_mode): raise Outside("OUTSIDE-CORPUS")
            except (OSError, NavExit):
                if (g := st.files.pop(p, None)) is not None: st.dirty = True; displaced.append((p, g[0], g[1]))
                continue
            o = files.get(p)
            if (o and not sweep and o[2] + racy <= o[5] and (o[1], o[2], o[3], o[4]) == skey(s)
                    and (not verify_x or denied(p) or st.has_x(p, o[0], o[1]))
                    and (not denied(p) or o[0] == denied_id(p, o[1]))): continue    # H-001: an M1 content sha is rewritten
            try:
                if denied(p): data, h = None, denied_id(p, s.st_size)       # H-001: lstat only, never opened
                else: data, h = read_for_index(top, p, s)
            except (OSError, NavExit):                              # D-2: unreadable, gone or now a link: no row
                if (g := st.files.pop(p, None)) is not None: st.dirty = True; displaced.append((p, g[0], g[1]))
                continue
            rehashed += 1
            if o and o[0] == h and (denied(p) or st.has_x(p, h, s.st_size)):
                o[1:6] = [*skey(s), now]; st.dirty = True; continue
            if o: displaced.append((p, o[0], o[1]))
            st.put(p, data, s, now, sha=h); changed += 1
    if changed: st.gc() if verify_x else st.gc_some(displaced)
    return {"rehashed": rehashed, "changed": changed}


def heal_x(st):
    """build and X1's repair only (O(index)): load every indexed file's x/ entry; one that is missing, damaged or another key's is dropped
    with its row by State.x, so the next refresh re-extracts it. -> how many were dropped"""
    n = 0
    for p, v in list(st.files.items()):
        if denied(p): continue
        try: st.x(v[0], p)
        except Integrity: n += 1
    return n


def serve_check(top, st, paths):
    """the guarantee: sha256 of the bytes now == the sha256 recorded at extraction, for every file served, read through
    the one O_NOFOLLOW path. -> the list of mismatching paths; st.served receives path -> the exact buffer that passed
    (D-3: spans are counted on the bytes hashed here, never a second read)"""
    bad = []
    now = time.time_ns()
    served = st.__dict__.setdefault("served", {})
    with link_pass(top):                                     # f4_3 K-006: one batched name walk per serve batch
        for p in dict.fromkeys(paths):
            served.pop(p, None)
            try:
                fd = _open_safe(top, p)
                try: data, h, s = _read_fd_capped(fd, NAV["max_file_bytes"])
                finally: os.close(fd)
            except (OSError, NavExit): bad.append(p); st.files.pop(p, None); st.dirty = True; continue
            if h != st.files.get(p, ["-"])[0]:
                bad.append(p); st.put(p, data, s, now, sha=h)
            else:
                served[p] = data
    return bad


# ---------------------------------------------------------------- queries
def all_spans(st):
    out = []
    for p, v in sorted(st.files.items(), key=lambda kv: enc(kv[0])):
        for j, s in enumerate(st.x(v[0], p)["spans"]): out.append((p, v[0], dict(s, j=j)))
    return out


def doc_terms(p, s):
    d = {}
    for t in terms(s["name"]) * 3 + terms(p) + terms(s["sig"]) + terms(s["doc"]): d[t] = d.get(t, 0) + 1
    for t, c in s["tf"].items(): d[t] = d.get(t, 0) + c
    return d


def _eng():
    return f"{PVER}\t{XVER}\t{json.dumps(NAV['deny'])}\t{sys.version_info[:2]}\t{NAV['max_file_bytes']}\n"


def ptag(p, v):
    """what one file contributes to the postings: its sha256 and its extractor class (denied, hash-only, extracted)"""
    return v[0] + ("D" if denied(p) else "B" if v[1] > NAV["max_file_bytes"] else "-")


def post_stamp(st):
    """what the postings are a function of: the engine, the deny list and every (path, sha256, extractor class)"""
    hs = hashlib.sha256(enc(_eng()))
    hs.update(b"\0".join(enc(p) + b"\1" + v[0].encode() + (b"\1D" if denied(p) else b"\1-" if v[1] > NAV["max_file_bytes"] else b"\1")
                         for p, v in sorted(st.files.items(), key=lambda kv: enc(kv[0]))))
    return hs.hexdigest()


def _docs_of(st, items):
    """items: (path, sha) in byte order of path -> (paths, docs, post, tot, n) over their x/ spans, as a scan of x/"""
    paths, pix, docs, post, tot, n = [], {}, [], {}, 0, 0
    for p, sha in items:
        for j, s in enumerate(st.x(sha, p)["spans"]):
            if p not in pix: pix[p] = len(paths); paths.append(p)
            d = doc_terms(p, s); L = sum(d.values()); tot += L
            docs.extend((pix[p], j, L, s["a"]))
            for t, c in d.items(): post.setdefault(t, []).extend((n, c))
            n += 1
    return paths, docs, post, tot, n


def build_postings(st, stamp):
    """paths: the indexed paths in byte order; tags: every file's ptag; docs: flat (path index, span index, length,
    first line) per span, in the order of a scan of x/; post: term -> flat (doc, tf) pairs. No sha256 is served from it:
    a row's sha256 always comes from files.tsv (tags only say which files changed since this file was built)"""
    items = sorted(st.files.items(), key=lambda kv: enc(kv[0]))
    paths, docs, post, tot, n = _docs_of(st, [(p, v[0]) for p, v in items])
    return {"v": PVER, "stamp": stamp, "eng": hashlib.sha256(enc(_eng())).hexdigest(), "N": n, "tot": tot, "paths": paths,
            "tags": [[p, ptag(p, v)] for p, v in items], "docs": docs, "post": post}


POST_FILE = "postings.tsv"
DELTA_FILE = "postings.delta"


def dump_postings(o):
    """the postings file: line 1 the header (v, stamp, eng, N, tot), line 2 the paths, line 3 the docs, line 4 the tags
    (JSON), then one line per term in byte order: term TAB its flat (doc, tf) list. A term never holds TAB or LF (terms())"""
    head = json.dumps({k: o[k] for k in ("v", "stamp", "eng", "N", "tot")}, separators=(",", ":"), sort_keys=True)
    out = [head.encode(), json.dumps(o["paths"], separators=(",", ":")).encode(), json.dumps(o["docs"], separators=(",", ":")).encode(),
           json.dumps(o["tags"], separators=(",", ":"), ensure_ascii=False).encode("utf-8", "surrogateescape")]
    for t in sorted(o["post"], key=enc):
        if "\t" not in t and "\n" not in t: out.append(enc(t) + b"\t" + json.dumps(o["post"][t], separators=(",", ":")).encode())
    return b"\n".join(out) + b"\n"


class _LazyPost:
    """term -> flat list, parsed from the file's bytes only for the query's terms (latency only)"""
    def __init__(self, buf, start): self.b, self.s, self.m = buf, start, {}

    def get(self, t):
        if t not in self.m:
            key = b"\n" + enc(t) + b"\t"; i = self.b.find(key, self.s - 1)
            if i < 0: self.m[t] = None
            else:
                j = self.b.index(b"\n", i + 1); v = json.loads(self.b[i + len(key):j])
                if not (isinstance(v, list) and len(v) % 2 == 0 and all(type(x) is int for x in v)): raise ValueError("postings")
                self.m[t] = v
        return self.m[t]

    def items(self):
        """every (term, list), for the audit's merge only"""
        for l in self.b[self.s:].split(b"\n"):
            if l:
                t, _, v = l.partition(b"\t"); yield t.decode("utf-8", "surrogateescape"), json.loads(v)


def load_postings(buf):
    """-> the base postings object of this engine (any stamp), or None (a foreign, old or damaged file is rebuilt).
    The tags line is parsed only when a delta has to be computed (latency only)"""
    lines = buf.split(b"\n", 4)
    if len(lines) < 5: return None
    h = json.loads(lines[0])
    if not (isinstance(h, dict) and h.get("v") == PVER and h.get("eng") == hashlib.sha256(enc(_eng())).hexdigest()): return None
    paths, docs = json.loads(lines[1]), json.loads(lines[2])
    if not (isinstance(paths, list) and isinstance(docs, list) and type(h.get("N")) is int and len(docs) == 4 * h["N"]
            and all(type(x) is int for x in docs) and type(h.get("tot")) is int and isinstance(h.get("stamp"), str)): return None
    start = sum(len(x) for x in lines[:4]) + 4
    return dict(h, paths=paths, docs=docs, tags_raw=lines[3], post=_LazyPost(buf, start), gone=frozenset(), add=None)


def _tags(o):
    if "tags" not in o:
        t = json.loads(o["tags_raw"].decode("utf-8", "surrogateescape"))
        if not (isinstance(t, list) and all(isinstance(x, list) and len(x) == 2 and all(isinstance(y, str) for y in x) for x in t)):
            raise ValueError("tags")
        o["tags"] = t
    return o["tags"]


def make_delta(st, base, stamp):
    """R2 (N7): the changes since the base, as a delta: gone = base path indices whose file changed or left; add = the
    current x/ spans of the changed or new files. Returns None when the delta would exceed nav.delta_max (then rebuilt)"""
    old = dict(_tags(base))
    cur = {p: ptag(p, v) for p, v in st.files.items()}
    changed = sorted((p for p in set(old) | set(cur) if old.get(p) != cur.get(p)), key=enc)
    if len(changed) > max(NAV["delta_min"], len(cur) * NAV["delta_pct"] // 100): return None
    if any(p not in cur or (cur[p].endswith("D") and not old.get(p, "D").endswith("D")) for p in changed):
        return None                       # D-1/F12c: a file that left or became denied leaves no term in the store
    cs = set(changed)
    gone = sorted(i for i, p in enumerate(base["paths"]) if p in cs)
    gs = set(gone); docs = base["docs"]; dn = dtot = 0
    for i in range(0, len(docs), 4):
        if docs[i] in gs: dn += 1; dtot += docs[i + 2]
    paths, adocs, post, tot, n = _docs_of(st, [(p, st.files[p][0]) for p in changed if p in st.files])
    return {"v": PVER, "base": base["stamp"], "stamp": stamp, "N": base["N"] - dn + n, "tot": base["tot"] - dtot + tot,
            "gone": gone, "paths": paths, "docs": adocs, "post": post, "tags": [[p, cur[p]] for p in changed if p in cur],
            "left": [p for p in changed if p not in cur]}


def load_delta(buf, base, stamp):
    d = json.loads(buf.decode("utf-8", "surrogateescape"))
    if not (isinstance(d, dict) and d.get("v") == PVER and d.get("base") == base["stamp"] and d.get("stamp") == stamp): return None
    if not (type(d.get("N")) is int and type(d.get("tot")) is int and isinstance(d.get("gone"), list) and isinstance(d.get("docs"), list)
            and len(d["docs"]) % 4 == 0 and all(type(x) is int for x in d["docs"] + d["gone"]) and isinstance(d.get("post"), dict)
            and isinstance(d.get("paths"), list)): return None
    return d


def _with_delta(base, d):
    return dict(base, stamp=d["stamp"], N=d["N"], tot=d["tot"], gone=frozenset(d["gone"]), add=d)


def postings(st, rebuild=False):
    """P-2 (V6): the BM25 statistics in index/postings.tsv (the base), plus index/postings.delta (R2, N7): the changes
    since the base. Valid while the delta's stamp equals the state's; else the delta is recomputed from the base (cost of
    the changed files), and the base is rebuilt from x/ when the delta grows past nav.delta_max. Disposable: a damaged or
    foreign file is rebuilt, never trusted"""
    stamp = post_stamp(st)
    if not rebuild and st._post is not None and st._post.get("stamp") == stamp: return st._post
    f, fd = st.d / POST_FILE, st.d / DELTA_FILE
    o = None
    if not rebuild:
        try: base = load_postings(f.read_bytes())
        except (OSError, ValueError): base = None
        if base is not None and base["stamp"] == stamp: o = base
        elif base is not None:
            try: d = load_delta(fd.read_bytes(), base, stamp)
            except (OSError, ValueError): d = None
            if d is None:
                try: d = make_delta(st, base, stamp)
                except (ValueError, TypeError): d = None
                if d is not None and st.w:
                    write_replace(fd, json.dumps(d, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode("utf-8", "surrogateescape"))
            if d is not None: o = _with_delta(base, d)
    if o is None:
        o = build_postings(st, stamp)
        if st.w:
            write_replace(f, dump_postings(o))
            try: fd.unlink()
            except OSError: pass
        o = dict(o, gone=frozenset(), add=None)
    st._post = o
    return o


def merge_postings(o):
    """the audit's view of base + delta as one file, numbered as a rebuild would number it (O(index), audit only)"""
    if o.get("add") is None: return o
    d, gone = o["add"], o["gone"]
    rows = []                                                   # (path, j, L, a, source, old doc id)
    bd = o["docs"]
    for i in range(0, len(bd), 4):
        if bd[i] not in gone: rows.append((o["paths"][bd[i]], bd[i + 1], bd[i + 2], bd[i + 3], 0, i // 4))
    for i in range(0, len(d["docs"]), 4):
        rows.append((d["paths"][d["docs"][i]], d["docs"][i + 1], d["docs"][i + 2], d["docs"][i + 3], 1, i // 4))
    rows.sort(key=lambda r: (enc(r[0]), r[1]))
    new = {(r[4], r[5]): n for n, r in enumerate(rows)}
    paths, pix, docs = [], {}, []
    for p, j, L, a, _, _ in rows:
        if p not in pix: pix[p] = len(paths); paths.append(p)
        docs.extend((pix[p], j, L, a))
    post = {}
    for t, pl in o["post"].items():
        for i, c in zip(pl[0::2], pl[1::2]):
            if (0, i) in new: post.setdefault(t, []).append((new[(0, i)], c))
    for t, pl in d["post"].items():
        for i, c in zip(pl[0::2], pl[1::2]): post.setdefault(t, []).append((new[(1, i)], c))
    post = {t: [x for pr in sorted(v) for x in pr] for t, v in post.items()}
    tags = dict(_tags(o)); [tags.pop(p, None) for p in d["left"]]; tags.update(dict(d["tags"]))
    return {"v": o["v"], "stamp": d["stamp"], "eng": o["eng"], "N": d["N"], "tot": d["tot"], "paths": paths,
            "tags": [[p, tags[p]] for p in sorted(tags, key=enc)], "docs": docs, "post": post}


def rank(st, q, k):
    """BM25 (k1 1.2, b 0.75) over every span; the same scores, sums and order as a scan of all x/ entries. A row is
    taken from the postings only if its path is the state's and its span exists; otherwise the postings are not
    trusted: rebuilt from x/ once, and ranked again (I1 never rests on the postings files)"""
    try: return _rank(st, q, k, postings(st))
    except (_Untrusted, TypeError, KeyError, IndexError, ValueError, AttributeError, ZeroDivisionError):
        return _rank(st, q, k, postings(st, rebuild=True))


class _Untrusted(Exception):
    pass


def _rank(st, q, k, o):
    N, docs, post, paths, gone, d = o["N"], o["docs"], o["post"], o["paths"], o["gone"], o["add"]
    if not N: return []
    avg = o["tot"] / N or 1
    k1, b = 1.2, 0.75; acc = {}
    for t in dict.fromkeys(terms(q)):
        pl = post.get(t) or []
        pl = [(i, c) for i, c in zip(pl[0::2], pl[1::2]) if docs[4 * i] not in gone] if gone else list(zip(pl[0::2], pl[1::2]))
        dl = d["post"].get(t) or [] if d is not None else []
        df = len(pl) + len(dl) // 2                                    # flat: doc, tf, doc, tf, ...
        if not df: continue
        if df > N: raise _Untrusted()                                  # forged or damaged statistics: rebuilt, never ranked
        idf = math.log(1 + (N - df + 0.5) / (df + 0.5))
        for i, c in pl:
            L = docs[4 * i + 2]
            acc[(0, i)] = acc.get((0, i), 0.0) + idf * c * (k1 + 1) / (c + k1 * (1 - b + b * L / avg))
        for i, c in zip(dl[0::2], dl[1::2]):
            L = d["docs"][4 * i + 2]
            acc[(1, i)] = acc.get((1, i), 0.0) + idf * c * (k1 + 1) / (c + k1 * (1 - b + b * L / avg))
    def where(key):
        src, i = key
        return (paths[docs[4 * i]], docs[4 * i + 1], docs[4 * i + 3]) if src == 0 else \
            (d["paths"][d["docs"][4 * i]], d["docs"][4 * i + 1], d["docs"][4 * i + 3])
    try: sc = sorted((-round(v, 6), enc(w[0]), w[2], w[1], key) for key, v in acc.items() if v > 0 for w in (where(key),))
    except (TypeError, IndexError, AttributeError): raise _Untrusted()
    out = []
    for *_, key in sc[:k]:
        try:
            p, j, _a = where(key)
            if p not in st.files: raise _Untrusted()
            sha = st.files[p][0]
            sps = st.x(sha, p)["spans"]
            if not (isinstance(j, int) and 0 <= j < len(sps)): raise _Untrusted()
        except (TypeError, IndexError, KeyError): raise _Untrusted()
        out.append((p, sha, sps[j]))
    return out


def l0_full_addr(p, sha, s):
    if s["kind"] in CODE_KINDS: return fmt_addr(p, sha, qual=s["name"], k=s.get("k", 1))
    return fmt_addr(p, sha, s["a"], s["b"])


def handle_of(full):
    return cut_utf8(enc(full), 80).decode("utf-8", "surrogateescape") + " …→" + hashlib.sha256(enc(full)).hexdigest()[:12]


def l0_row(p, sha, s):
    """§8 L0 row: addr ⇥ kind ⇥ bytes ⇥ state ⇥ title, every field tsv_esc/2, at most caps.l0 bytes with its LF"""
    addr = l0_full_addr(p, sha, s)
    if len(enc(addr)) > CAPS["addr"]: addr = handle_of(addr)
    kind = "code-sym" if s["kind"] in CODE_KINDS else ("doc" if s["kind"] == "section" else "code-file")
    head = f"{tsv_esc(addr)}\t{kind}\t{s['bytes'] if 'bytes' in s else '-'}\tfresh\t"
    room = CAPS["l0"] - len(enc(head)) - 1
    row = head + cut_esc(f"L{s['a']}-{s['b']} {s['name']} {s['sig']}".strip(), max(0, room)) + "\n"
    assert len(enc(row)) <= CAPS["l0"], "L0 row over its byte cap"
    return row


def pages(rows):
    """B8 / J3: every page <= caps.page bytes including its footer"""
    out, cur = [], ""
    for r in rows:
        if cur and len(enc(cur + r)) + 32 > CAPS["page"]: out.append(cur); cur = ""
        cur += r
    out.append(cur)
    return [p + f"page {i}/{len(out)}\n" for i, p in enumerate(out, 1)]


def with_bytes(top, p, s, raw=None):
    """the span's byte count on the buffer the serve check hashed (D-3); never a second read (a hash-only buffer: 0)"""
    raw = b"" if raw is None else raw
    s = dict(s); n = nlines(raw)
    s["bytes"] = len(line_bytes(raw, s["a"], min(s["b"], n))) if n else 0
    return s


def sweep_on(mode, top, paths, st=None):
    """auto: on iff the corpus holds at most nav.sweep_max_bytes and at most nav.sweep_max_files files (P4: a sweep opens
    every file, so its cost follows the file count); sizes from the index where known (latency only)"""
    if mode == "on": return True
    if mode == "off": return False
    if len(paths) > NAV["sweep_max_files"]: return False
    tot = 0; known = st.files if st is not None else {}; pre = _LSTAT.get(os.fspath(top), {})
    for p in paths:
        if p in known: tot += known[p][1]
        elif p in pre: tot += pre[p].st_size
        else:
            try: tot += os.stat(Path(top) / p).st_size
            except OSError: pass
        if tot > NAV["sweep_max_bytes"]: return False
    return True


def find(top, st, paths, q, k, sweep=False):
    """rank on the refreshed index; serve only rows whose file passed the sha256 check; a file that keeps changing is
    dropped and listed in st.unstable (the caller prints `# UNSTABLE <addr>`, exit 0)"""
    refresh(top, st, paths, sweep, verify_x=False)
    st.unstable = []
    try: first = rank(st, q, k)
    except Integrity:                       # X1: x/ entries missing (another interpreter's py3.N key, a damaged store):
        heal_x(st)                          # H-001: every refused entry at once (O(index), on this repair path only)
        refresh(top, st, paths, sweep, verify_x=True); first = None   # re-extract every missing entry now, in this run
    for i in range(NAV["serve_loops"]):
        rows = first if i == 0 and first is not None else rank(st, q, k)
        bad = serve_check(top, st, [p for p, _, _ in rows])
        if not bad: break
    else:
        refresh(top, st, paths, True); rows = rank(st, q, k)
        bad = serve_check(top, st, [p for p, _, _ in rows])
        st.unstable = [fmt_addr(p, st.files[p][0]) if p in st.files else f"repo:{pct(p)}" for p in dict.fromkeys(bad)]
        rows = [r for r in rows if r[0] not in bad]
    st.save()
    bufs = st.__dict__.get("served", {})
    return [(p, sha, with_bytes(top, p, s, bufs[p])) for p, sha, s in rows if p in bufs]


def contained(top, p, paths):
    """§3 at serve: in the current listing, no symlink on the way, realpath under the root"""
    if p not in paths: return False                          # the listing already applied the <state>/ rule
    if not admissible(top, p, {}): return False
    try: return os.path.realpath(top / p).startswith(os.path.realpath(top) + os.sep)
    except OSError: return False


def resolve(top, addr, st=None, paths=None, info=None):
    """-> the exact bytes the addr names; exit 2 outside the corpus (no hash printed), 3 denied, 5 stale"""
    top = Path(top)
    a = parse_addr(addr)
    if a["kind"] == "handle":                                   # a cut long addr: resolved through the index
        if st is None: raise AddrError("USAGE a handle needs the index state")
        for p, v in st.files.items():
            for sp in st.x(v[0], p)["spans"]:
                full = l0_full_addr(p, v[0], sp)
                if hashlib.sha256(enc(full)).hexdigest()[:12] == a["h"] and handle_of(full) == addr:
                    return resolve(top, full, st, paths, info)
        raise Stale("STALE no addr of the index has this handle (index changed); re-run find")
    if paths is None: paths = corpus(top)[2]
    pset = paths if isinstance(paths, set) else set(paths)
    p = a["path"]
    if not contained(top, p, pset):
        if st is not None and p in st.files and not os.path.lexists(top / p):
            raise Stale(f"STALE {addr}: the file is gone; re-run find")
        raise Outside("OUTSIDE-CORPUS")
    if denied(p): raise Denied(DENIED_MSG)
    raw = safe_read(top, p)                                     # the one read path (N1): a swapped-in link is refused
    h = hashlib.sha256(raw).hexdigest()
    if info is not None: info.update(addr=addr, file_sha256=h)
    if h[:12] != a["sha12"]: raise Stale(f"STALE {addr}: bytes changed (now @{h[:12]}); re-run find")
    v = st.files.get(p) if st is not None else None
    if v and v[0][:12] == a["sha12"] and v[0] != h:          # the index holds the full sha256 this sha12 named
        raise Stale(f"STALE {addr}: the full sha256 differs from the indexed one; re-run find")
    if a["kind"] == "repo": return raw
    if a["kind"] == "repo-lines": return line_bytes(raw, a["a"], a["b"])
    x = extract(p, raw)                                         # N5 (B2): spans re-derived from the bytes served, never from x/
    for s in x["spans"]:
        if s["kind"] in CODE_KINDS and s["name"] == a["qual"] and s.get("k", 1) == a["k"]:
            return line_bytes(raw, s["a"], min(s["b"], nlines(raw)))
    if x["note"] == UNPARSABLE:                                 # K-009 (HA-2): the bytes match, this parser cannot read them
        raise NavExit(2, "UNPARSABLE", f"UNPARSABLE {PARSER}: this interpreter cannot parse {pct(p)}; re-run find here "
                                       "(repo: rows) or use the interpreter that made the addr")
    raise AddrError("USAGE no such symbol in these bytes")


# ---------------------------------------------------------------- the decision-symbol join (why)
ATTR_ENV = {"GIT_ATTR_SOURCE": "HEAD"}                          # B4: attributes pinned to the committed tree
COMMIT = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")


def join_stamp(top, realized):
    """B4/B11: what the join reads - HEAD, the committed and the info attributes, the index flags, the realized rows"""
    hs = hashlib.sha256()
    hs.update(git(top, "rev-parse", "-q", "--verify", "HEAD", check=False))
    hs.update(git(top, "rev-parse", "-q", "--verify", "HEAD:.gitattributes", check=False))
    info = top / os.fsdecode(git(top, "rev-parse", "--git-path", "info/attributes").rstrip(b"\n"))
    hs.update(git(top, "config", "-z", "--get-regexp", r"^(filter\.|core\.(autocrlf|eol|attributesfile))", check=False))
    hs.update(info.read_bytes() if info.is_file() else b"-")
    hs.update(hashlib.sha256(git(top, "ls-files", "-v", "-z")).digest())   # flags h/S (B11)
    hs.update(Path(realized).read_bytes() if Path(realized).is_file() else b"-")
    hs.update(json.dumps(NAV["rename_pct"]).encode())
    return hs.hexdigest()


GIT_FLOOR = (2, 41)                                            # --attr-source (RelNotes 2.41.0), GIT_ATTR_SOURCE


def git_floor(top):
    m = re.match(rb"git version (\d+)\.(\d+)", git(top, "version", check=False))
    if not m or (int(m.group(1)), int(m.group(2))) < GIT_FLOOR:
        raise ToolMissing("TOOL-MISSING why needs git >= 2.41 (attributes pinned to HEAD); found "
                          + (m.group(0).decode() if m else "an unknown version"))


def blob_at(top, commit, path):
    """B3: the join side read through --filters (smudge/eol as configured), attributes pinned (B4); never a denied name"""
    if denied(path): raise Denied(DENIED_MSG)
    return git(top, "cat-file", "--filters", "--end-of-options", f"{commit}:{path}", env=ATTR_ENV)


def renamed_to(top, commit, path):
    """B1: follow the path from commit to HEAD through renames (diff-tree -M<policy>%), commit by commit. H-001
    (U-9e921942969d): git scores an inexact rename by reading the deleted and added blobs, so each commit is first listed
    with --no-renames (names only, no blob is read). Only a commit that deletes the followed path takes the -M pass, and
    when its changes name a denied path that pass is limited to the non-denied changed paths (`:(literal)` pathspecs):
    no denied blob enters git's rename queue, and no argv names a denied path. A failed git call raises (the row becomes a
    hole), never a silent «no rename»"""
    revs = [l.split() for l in git(top, "rev-list", "--reverse", "--first-parent", "--parents", "--end-of-options",
                                   f"{commit}..HEAD").decode().splitlines()]
    cur = path
    for r, *par in revs:
        if not COMMIT.match(r): continue
        if not par: continue                                  # DBG-2: a root commit (disjoint history) only adds files
        diff = ["diff-tree", "-r", "-z", "--name-status"]
        ls = git(top, *diff, "--no-renames", "--end-of-options", f"{r}^", r, env=ATTR_ENV).split(b"\0")
        ch = [(ls[i].decode(), os.fsdecode(ls[i + 1])) for i in range(0, len(ls) - 1, 2) if ls[i]]
        if ("D", cur) not in ch: continue                     # -M (no -B, no -C): only a deleted path can be renamed
        spec = ["--", *(f":(literal){q}" for _, q in ch if not denied(q))] if any(denied(q) for _, q in ch) else []
        out = git(top, *diff, f"-M{NAV['rename_pct']}%", "--end-of-options", f"{r}^", r, *spec, env=ATTR_ENV).split(b"\0")
        i = 0
        while i < len(out) - 1:
            st = out[i].decode()
            if not st: i += 1; continue
            if st.startswith("R"):
                a, b = os.fsdecode(out[i + 1]), os.fsdecode(out[i + 2]); i += 3
                if a == cur: cur = b
            else:
                if st == "D" and os.fsdecode(out[i + 1]) == cur: cur = None
                i += 2
        if cur is None: return None
    return cur


def read_realized(realized):
    """HA-3 (H-023 must-fix 3): the --realized file as utf-8-sig (a BOM is dropped); unreadable or not UTF-8 -> 2 USAGE"""
    try: b = Path(realized).read_bytes()
    except OSError as e: raise AddrError(f"USAGE --realized unreadable: {type(e).__name__}") from None
    try: return b.removeprefix(b"\xef\xbb\xbf").decode("utf-8")
    except UnicodeDecodeError as e: raise AddrError(f"USAGE --realized is not UTF-8 (byte {e.start})") from None


def why(top, realized, target_addr=None, paths=None):
    """(rows, holes): rows = decision ⇥ concern ⇥ commit ⇥ addr-at-HEAD-worktree ⇥ state, from crossroads
    realized.tsv rows (decision, concern, commit, path, hunk_sha, header 'a,b c,d'); a row that cannot be read is a hole"""
    rows, holes = [], 0
    tgt = parse_addr(target_addr) if target_addr else None
    if paths is None: paths = set(corpus(top)[2])
    for ln, l in enumerate(read_realized(realized).split("\n"), 1):
        l = l.removesuffix("\r")
        if not l or l.startswith("#"): continue
        f = [tsv_unesc(x) for x in l.split("\t")]
        if len(f) != 6: raise AddrError(f"USAGE --realized line {ln}: {len(f)} fields, 6 expected")   # HA-3
        dec, con, commit, path, hsha, hdr = f
        m = re.fullmatch(r"(\d+)(?:,(\d+))? (\d+)(?:,(\d+))?", hdr)
        if commit == "-": continue
        if (not m or not COMMIT.match(commit) or any(x in ("", ".", "..") for x in path.split("/")) or path.startswith("/")
                or "\x00" in path):                            # f3 A3: a NUL in a path is a hole, not INTERNAL
            holes += 1; continue
        c, d = int(m.group(3)), int(m.group(4) if m.group(4) is not None else 1)
        lo, hi = (c, c + d - 1) if d else (c, c)
        if denied(path):                                      # H-001 (U-9e921942969d): no git child reads a denied blob
            rows.append((dec, con, commit, f"{pct(path)}#-", "gone")); continue
        try: data = blob_at(top, commit, path)
        except subprocess.CalledProcessError: holes += 1; continue
        syms, note = py_symbols_guarded(data) if path.endswith(".py") else ([], "")
        hit = [s for s in syms if s[0] <= hi and lo <= s[1]]
        inner = [s for s in hit if not any(t is not s and s[0] <= t[0] and t[1] <= s[1] for t in hit)]
        try: now = renamed_to(top, commit, path)
        except (subprocess.CalledProcessError, OSError): holes += 1; continue    # H-001: a failed rename walk is a hole
        raw = None
        if now is not None and contained(top, now, paths) and not denied(now):   # B2: a denied name is never read here
            try: raw = safe_read(top, now)                       # the one read path
            except NavExit: raw = None
        if raw is None:
            for s in inner or [None]: rows.append((dec, con, commit, f"{pct(path)}#{pct_seg(s[3]) if s else '-'}", "gone"))
            continue
        sha = hashlib.sha256(raw).hexdigest()
        cur = {}
        for s in (py_symbols_guarded(raw)[0] if now.endswith(".py") else []): cur.setdefault(s[3], 1)
        for s in inner or [None]:
            if s and s[3] in cur: rows.append((dec, con, commit, fmt_addr(now, sha, qual=s[3]), "live"))
            else: rows.append((dec, con, commit, fmt_addr(now, sha), "file-only"))
    if tgt:
        def _hit(s):
            try: x = parse_addr(s)
            except AddrError: return False
            return (x["path"] == tgt["path"] and (x["kind"] == "sym") == (tgt["kind"] == "sym")
                    and (tgt["qual"] is None or x["qual"] == tgt["qual"]))
        rows = [r for r in rows if _hit(r[3])]
    return sorted(set(rows)), holes


# ---------------------------------------------------------------- read log (§11), policy (§10), output
LOG_MAX = 4096


def log_read(store, cmd, addr, file_sha, out, rows, rc, reason, q=None, role=None, anchor=None):
    """one JSON line per navigation call in <store>/log/reads.jsonl (0600). N14 (B2): a record over 4096 B is never
    dropped: a role or anchor over 256 B becomes its sha256, then the addr is dropped, and `trunc` is set"""
    if store is None: return
    role = role if role is not None else (os.environ.get("PROPOLIS_ROLE") or None)
    anchor = anchor if anchor is not None else (os.environ.get("PROPOLIS_ANCHOR") or None)
    rec = {"v": 1, "ts": datetime.now().astimezone().isoformat(timespec="seconds"), "cmd": cmd, "addr": addr,
           "file_sha256": file_sha, "served_bytes": len(out), "served_sha256": hashlib.sha256(out).hexdigest() if out else None,
           "rows": rows, "exit": rc, "reason": reason, "q_sha256": hashlib.sha256(enc(q)).hexdigest() if q is not None else None,
           "role": role, "anchor": anchor}
    def dump(r): return json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8", "surrogateescape") + b"\n"
    line = dump(rec)
    if len(line) > LOG_MAX:
        for k in ("role", "anchor"):
            if isinstance(rec.get(k), str) and len(enc(rec[k])) > 256: rec[k] = "sha256:" + hashlib.sha256(enc(rec[k])).hexdigest()
        rec["trunc"] = True; line = dump(rec)
        if len(line) > LOG_MAX: rec["addr"] = None; line = dump(rec)
    d = store / "log"
    d.mkdir(exist_ok=True)
    fd = os.open(d / "reads.jsonl", os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try: os.write(fd, line)
    finally: os.close(fd)


def load_policy(path):
    """the nav and caps objects of a ctx-policy/3 file (integers only; an unknown nav or caps key -> exit 2)"""
    try: o = json.loads(Path(path).read_bytes())
    except (OSError, ValueError) as e: raise AddrError(f"USAGE policy unreadable: {type(e).__name__}")
    if not isinstance(o, dict): raise AddrError("USAGE policy must be an object")
    top = {"schema", "caps", "gate", "models", "nav", "prices", "residency"}
    if set(o) - top: raise AddrError(f"USAGE unknown policy key {sorted(set(o) - top)[0]}")
    if set(o.get("gate") or {}) - {"gate_milli", "n_min"}: raise AddrError("USAGE unknown policy key gate.*")
    for name in ("nav", "caps", "gate"):
        if name in o and not isinstance(o[name], dict): raise AddrError(f"USAGE policy {name} must be an object")
    if o.get("schema") != "ctx-policy/3": raise AddrError("USAGE policy schema must be ctx-policy/3")
    for name, tgt in (("nav", NAV), ("caps", CAPS)):
        for k, v in (o.get(name) or {}).items():
            if k not in tgt: raise AddrError(f"USAGE unknown policy key {name}.{k}")
            if k == "state_rule":
                if v not in STATE_RULES: raise AddrError(f"USAGE nav.state_rule must be one of {', '.join(STATE_RULES)}")
            elif k == "deny":
                if not (isinstance(v, list) and all(isinstance(x, str) for x in v)): raise AddrError("USAGE nav.deny")
                v = list(dict.fromkeys(list(DENY_FLOOR) + v))  # a policy adds patterns; the floor stays (refuse beats serve)
            elif not (isinstance(v, int) and not isinstance(v, bool)): raise AddrError(f"USAGE {name}.{k} must be an int")
            tgt[k] = v


def emit(b, w=None):
    if w is not None:
        w.write(b)
        with contextlib.suppress(Exception): w.flush()
        return
    try: sys.stdout.buffer.write(b); sys.stdout.buffer.flush()
    except AttributeError: sys.stdout.write(b.decode("utf-8", "surrogateescape"))


# ---------------------------------------------------------------- the store's name and purge (B2 D-4), for the entry
def store_of(state, swarm=None, lang=None):
    """SF/2 §7: <state>/<store>, the name that exists, else the language's (B2's STORE_NAME hook: propoli = it);
    two names present -> 2 USAGE"""
    sw = Path(swarm) if swarm else (Path(SWARM["dir"]) if SWARM.get("dir") else None)
    if lang is None: lang = "it" if STORE_NAME.get("name") == "propoli" else state_lang(state, sw)    # A4
    return find_store(state, sw, lang)


PURGE_KIDS = frozenset((".gitignore", "index", "log", "trace"))


def purge(state, swarm=None, lang=None):
    """D-4 (B2 F6): `extensions --remove propolis` keeps <state>/propolis/ (records are never deleted silently); purge
    removes it only when it bears the store markers: no extension.json, children within {.gitignore, index, log, trace},
    and either own_store (N23) or the bare structure State creates (.gitignore `*`, index/ within {x, .lock, files.tsv,
    JOIN_STAMP, postings.tsv, postings.delta}). -> exit 0 purged (or nothing there), 1 REFUSED"""
    d = store_of(state, swarm, lang)
    if d.is_symlink(): print("REFUSED purge: the store is a symlink", file=sys.stderr); return 1
    if d.is_dir():
        kids = {c.name for c in d.iterdir()}
        idx = d / "index"
        bare = _read_marker(d / ".gitignore", 3) == GITIGNORE_BODY and (
            not os.path.lexists(idx) or (idx.is_dir() and not idx.is_symlink() and {c.name for c in idx.iterdir()}
                                         <= {"x", ".lock", "files.tsv", "JOIN_STAMP", POST_FILE, DELTA_FILE}))
        if os.path.lexists(d / "extension.json") or not (own_store(d) or bare) or not kids <= PURGE_KIDS:
            print("REFUSED purge: not a propolis store", file=sys.stderr); return 1
        shutil.rmtree(d)
    print(f"purged {d.name}/"); return 0


# ---------------------------------------------------------------- CLI
def run(ns, w_out=None):
    root = Path(ns.root).resolve()
    arg_denied(root, ns.policy)                                 # H-001 (U-9e921942969d): 3 before any open of an argument
    if ns.policy: load_policy(ns.policy)
    for a in (ns.files, getattr(ns, "realized", None)): arg_denied(root, a)   # with the policy's own deny patterns
    rule = ns.state_rule or NAV["state_rule"]
    swd = swarm_dir(Path(ns.root).resolve())
    lang = ns.lang or ("it" if STORE_NAME.get("name") == "propoli" else state_lang(ns.state, swd))    # A4
    store, w = ensure_store(ns.state, swd, lang)
    if not w: print("NOTE READONLY-STATE: the store is not writable; index and read log are not written", file=sys.stderr)
    top, prefix, paths = corpus(ns.root, ns.files, state=ns.state, rule=rule, store=store)
    pset = set(paths)
    idx = store / "index"
    with Lock(idx, w):
        st = State(idx, w)
        sweep = sweep_on(ns.sweep, top, paths, st)
        out, rows, reason, addr, fsha = b"", 0, None, None, None
        rc = 0
        try:
            if ns.cmd in ("build", "refresh", "audit") and not w:
                raise Integrity("INTEGRITY the store is read-only: build, refresh and audit write it")
            if ns.cmd == "build":
                if ns.cold:
                    st.files = {}; st._x = {}; st._post = None; st.dirty = True
                    for f in (st.d / "x").glob("*.json"): f.unlink()
                r = refresh(top, st, paths, sweep=ns.cold)
                if heal_x(st): r = refresh(top, st, paths, sweep=ns.cold)   # H-001: re-extract every entry State.x refused
                st.save(); postings(st, rebuild=True)          # A3; build compacts the delta (R2)
                out = (json.dumps({**r, "files": len(st.files)}) + "\n").encode()
            elif ns.cmd == "refresh":
                r = refresh(top, st, paths, sweep); st.save(); out = (json.dumps(r) + "\n").encode()
            elif ns.cmd == "check":
                if not st.built: raise NavExit(2, "USAGE", "NOT-BUILT: no index in this store: run build (index) first")  # N12
                before = {p: v[0] for p, v in st.files.items()}
                refresh(top, st, paths, sweep=True); st.save()
                lines = []
                for p in sorted(set(before) | set(st.files), key=enc):
                    old, new = before.get(p), st.files.get(p, [None])[0]
                    if old != new:
                        lines.append(f"STALE\t{fmt_addr(p, new) if new else fmt_addr(p, old)}\t"
                                     f"{'gone' if not new else 'new' if not old else 'changed'}\n")
                out = enc("".join(lines)); rows = len(lines); rc = 5 if lines else 0; reason = "STALE" if lines else None
            elif ns.cmd == "audit":
                refresh(top, st, paths, sweep); st.save()
                with tempfile.TemporaryDirectory() as t:
                    cold = State(t); refresh(top, cold, paths, sweep=True)
                    same = cold.digest() == st.digest()
                    if same:                                   # P-2: the stored postings equal a rebuild from x/
                        try: buf = (st.d / POST_FILE).read_bytes()
                        except OSError: buf = None
                        stamp = post_stamp(st)
                        if buf is not None and buf.startswith(b"{") and stamp.encode() in buf.split(b"\n", 1)[0]:
                            same = buf == dump_postings(build_postings(st, stamp))
                        elif buf is not None:                  # R2: a delta that claims this state = base + delta merged
                            try: dbuf = (st.d / DELTA_FILE).read_bytes()
                            except OSError: dbuf = None
                            try: claim = dbuf is not None and json.loads(dbuf.decode("utf-8", "surrogateescape")).get("stamp") == stamp
                            except (ValueError, AttributeError): claim = False
                            if claim:                          # a delta that claims this state must equal a rebuild
                                try:
                                    base = load_postings(buf); d = load_delta(dbuf, base, stamp) if base else None
                                    same = d is not None and dump_postings(merge_postings(_with_delta(base, d))) == \
                                        dump_postings(build_postings(st, stamp))
                                except (ValueError, TypeError, KeyError, IndexError, AttributeError): same = False
                n = st.gc() if same else 0
                out = f"AUDIT {'equal' if same else 'DIFFERENT'} gc={n}\n".encode(); rc = 0 if same else 4
            elif ns.cmd == "find":
                k = max(1, min(ns.k, NAV["k"]))
                res = find(top, st, paths, ns.Q, k, sweep)
                body = "".join(pages([l0_row(p, sha, s) for p, sha, s in res])) if res else "-\n"
                body += "".join(f"# UNSTABLE {a}\n" for a in st.unstable)
                out = enc(body); rows = len(res); reason = "UNSTABLE" if st.unstable else None
            elif ns.cmd == "map":
                p = ns.PATH.removeprefix("./")
                if not contained(top, p, pset): raise Outside("OUTSIDE-CORPUS")
                if denied(p): raise Denied(DENIED_MSG)
                os.close(_open_safe(top, p))                    # 2 UNREADABLE / OUTSIDE-CORPUS before any work
                refresh(top, st, paths, sweep)
                if serve_check(top, st, [p]): serve_check(top, st, [p])
                st.save()
                bufs = st.__dict__.get("served", {})
                if p not in bufs:
                    out = enc(f"# UNSTABLE {fmt_addr(p, st.files[p][0]) if p in st.files else 'repo:' + pct(p)}\n")
                    reason = "UNSTABLE"; raise _Done()
                v = st.files[p]; x = st.x(v[0], p); fsha = v[0]; addr = fmt_addr(p, v[0])
                body = f"# {x['note']}: no map rows, read the file (L2)\n" if x["note"] else ""
                rws = [] if x["note"] else [l0_row(p, v[0], with_bytes(top, p, s, bufs[p])) for s in x["spans"]]
                out = enc(body + "".join(pages(rws))); rows = len(rws)
            elif ns.cmd == "show":
                parse_addr(ns.ADDR)
                inf = {}; out = resolve(top, ns.ADDR, st, pset, inf); addr, fsha = inf["addr"], inf["file_sha256"]; rows = 1
            elif ns.cmd == "why":
                git_floor(top)                                  # git missing or < 2.41: 6
                if git(top, "rev-parse", "--is-inside-work-tree", check=False).strip() != b"true":   # DBG-1: not 7
                    raise NavExit(2, "NO-REPOSITORY", "why joins git history: --root is not in a git work tree")
                read_realized(ns.realized)                      # HA-3: unreadable or not UTF-8 -> 2, in both modes
                stamp = join_stamp(top, ns.realized); sp_ = st.d / "JOIN_STAMP"
                if ns.check:
                    old = sp_.read_text().strip() if sp_.is_file() else ""
                    if old != stamp: out = b"STALE join\n"; rc = 5; reason = "STALE"
                else:
                    jr, holes = why(top, ns.realized, ns.ADDR, pset)
                    if w: write_replace(sp_, (stamp + "\n").encode())
                    body = "".join(pages(["\t".join(tsv_esc(x) for x in r) + "\n" for r in jr])) if jr else "-\n"
                    if holes: body += f"# INCOMPLETE holes={holes}\n"
                    out = enc(body); rows = len(jr); reason = "INCOMPLETE" if holes else None
        except _Done:
            pass
        except NavExit as e:
            rc, reason = e.code, e.name
            # the read log never holds a refused or malformed path: only a canonical in-corpus addr (stale, denied)
            addr = ns.ADDR if ns.cmd == "show" and isinstance(e, (Stale, Denied)) and not HANDLE.fullmatch(ns.ADDR) else None
            fsha = None
            print(e.line(), file=sys.stderr)
            # B2 (X4): a stale show says so on stdout, one TSV line; every other refusal prints nothing on stdout
            out = enc(f"STALE\t{tsv_esc(ns.ADDR)}\t{tsv_esc(e.msg)}\n") if ns.cmd == "show" and e.code == 5 else b""
            if w and isinstance(e, Integrity): st.save()       # the dropped path is re-extracted by the next run
        emit(out, w_out)
        if w and ns.cmd in ("find", "map", "show", "check", "why"):
            try: log_read(store, ns.cmd, addr, fsha, out, rows, rc, reason, ns.Q if ns.cmd == "find" else None,
                          role=ns.role, anchor=ns.anchor)
            except OSError as e: print(f"NOTE READ-LOG not written: # LOG-UNWRITABLE {type(e).__name__}", file=sys.stderr)
        return rc


class _Done(Exception):
    pass


class _Usage(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message): raise _Usage(message)


def build_parser():
    ap = _Parser(prog="propolis-nav")
    ap.add_argument("--root", required=True); ap.add_argument("--state", required=True); ap.add_argument("--files")
    ap.add_argument("--sweep", default="auto", choices=("auto", "on", "off")); ap.add_argument("--policy")
    ap.add_argument("--state-rule", choices=STATE_RULES, help="the corpus under <state>/ (default nav.state_rule, note1)")
    ap.add_argument("--corpus", choices=("note1", "sf1"), help="B2's spelling: sf1 = --state-rule frozen")
    ap.add_argument("--lang", choices=("en", "it"), help="the store's name when none exists (it: propoli); default: the "
                    "state's language (A4: .sciame -> propoli)")
    ap.add_argument("--role"); ap.add_argument("--anchor")
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("build"); b.add_argument("--cold", action="store_true")
    sp.add_parser("refresh"); sp.add_parser("check"); sp.add_parser("audit")
    f = sp.add_parser("find"); f.add_argument("Q"); f.add_argument("-k", type=int, default=NAV["k"])
    m = sp.add_parser("map"); m.add_argument("PATH")
    s = sp.add_parser("show"); s.add_argument("ADDR")
    w = sp.add_parser("why", help="runs the repository's configured git filters (cat-file --filters)")
    w.add_argument("ADDR", nargs="?"); w.add_argument("--realized", required=True); w.add_argument("--check", action="store_true")
    for x in (b, f, m, s, w): x.error = ap.error
    for x in sp.choices.values(): x.__class__ = _Parser
    return ap


FLOOR = (3, 10)


def main(argv=None, stdout=None, ctx=None):
    """-> the exit code. argv as on the command line; stdout: a binary writer (default sys.stdout.buffer); ctx: under
    swarmer ({root, state, swarm, lang}), where --root/--state in argv are refused (D-5, exit 2) and taken from ctx"""
    if sys.version_info < FLOOR:
        print("TOOL-MISSING python %d.%d or newer is needed" % FLOOR, file=sys.stderr); return 6
    argv = list(sys.argv[1:] if argv is None else argv)
    if ctx:
        if any(a in ("--root", "--state") or a.startswith(("--root=", "--state=")) for a in argv):
            print("USAGE --root/--state are not accepted inside swarmer: the corpus is the project's", file=sys.stderr)
            return 2
        if not ctx.get("root") or not ctx.get("state"):
            print("USAGE the swarmer context gives no root or state", file=sys.stderr); return 2
        if ctx.get("swarm"): SWARM["dir"] = str(ctx["swarm"])
        argv = ["--root", str(ctx["root"]), "--state", str(ctx["state"])] + \
            (["--lang", "it"] if ctx.get("lang") == "it" and "--lang" not in argv else []) + argv
    try:
        ns = build_parser().parse_args(argv)
    except _Usage as e:
        print(f"USAGE {e}", file=sys.stderr); return 2
    except SystemExit as e:                                      # --help
        return 0 if not e.code else 2
    if ns.corpus == "sf1" and ns.state_rule not in (None, "frozen") or ns.corpus == "note1" and ns.state_rule == "frozen":
        print("USAGE --corpus and --state-rule disagree", file=sys.stderr); return 2
    if ns.corpus: ns.state_rule = "frozen" if ns.corpus == "sf1" else "note1"
    try:
        return run(ns, stdout)
    except NavExit as e:
        print(e.line(), file=sys.stderr); return e.code
    except BrokenPipeError as e:
        with contextlib.suppress(OSError): os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        print(f"INTERNAL BrokenPipeError: {e}", file=sys.stderr); return 7
    except Exception as e:                                       # §5: one line, never a traceback, never exit 1
        print(f"INTERNAL {type(e).__name__}: {str(e)[:200]}", file=sys.stderr); return 7


if __name__ == "__main__":
    sys.exit(main())
