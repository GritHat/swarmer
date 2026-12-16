#!/usr/bin/env python3
"""certchoose.py: the propolis 1.0 L-id chooser (PLAN_R4 §1), cut from B3 edcb8fef (certchoose 8ba98b3d), stdlib only,
Python 3.10+.

Deterministic choice of one rung per part under a byte budget, with only the rungs L2 > L0 > id shipped:
  units     bytes, tokens, bill-eq per model from the sealed price table (price_x40, inlined below and checked by
            its sha256); bpt, C and o keyed by (target, model, lang), a missing key -> UNCALIBRATED: the plan falls
            back to the bytes objective;
  model     the runtime --model, a non-default price row; policy.models[target] is display only;
  gate      ordered states FAIL > UNDERPOWERED > PASS/FAIL, Bonferroni z for K forms, K from the qset's sealed bytes
            (absent -> 5), one look per sealed qset; z² is rounded up, so the gate is conservative; the qset family
            is taken over the qset's canonical form (LF, NFC on Unicode 3.2.0, one trailing LF);
  fold      the duplicate-part key: NFC on Unicode 3.2.0, then a frozen case-fold table, equal on every interpreter;
  choose2   the chooser core + cache state (a part whose L2 sits in a written shared prefix is pinned at L2, and its
            bytes are counted). Pure: no I/O, no clock, no model.
Not shipped in 1.0 (P3): the rungs bij, L1 and V, certificates, views, the (spend) U anchor and its spend check, the
serve check. Anything that asks for them is refused with exit 3 (refuse beats serve; a stated exit beats a silent
walk): a certificate in an item, a view, --require-v, and the options --certs --records --state --swarm --xr --root
--views. No V row is ever emitted.
Exit codes: 0 OK, 1 OVERFLOW/FAIL, 2 usage, 3 gate/refused rung, 4 integrity, 5 stale, 6 tool missing, 7 internal.
CLI: python3 -I -B certchoose.py -h
"""
import hashlib, heapq, importlib.util, json, math, re, sys, unicodedata
from fractions import Fraction
from pathlib import Path

EXIT_OK, EXIT_NEG, EXIT_USAGE, EXIT_GATE, EXIT_INTEGRITY, EXIT_STALE, EXIT_TOOL_MISSING, EXIT_INTERNAL = range(8)
KINDS = ("doc", "record", "code-file", "code-sym", "xr-decision", "other")
TARGETS = ("claude", "codex", "antigravity", "gemini", "agents")       # swarmer engine/generate.py TARGETS keys
READERS = ("program", "exact", "navigate")
RUNGS = ("L2", "bij", "V", "L1", "L0", "id")                          # fidelity L2 > bij > V > L1 > L0 > id (item format)
SHIPPED = ("L2", "L0", "id")                                          # the rungs propolis 1.0 may choose
REMOVED = ("bij", "V", "L1")                                          # refused with exit 3 until P3
VIEW_KEYS = ("schema", "part", "part_sha256", "members", "view_sha256", "bytes")
HEX64 = re.compile(r"[0-9a-f]{64}")
MEMBER = re.compile(r"T:[A-Za-z0-9_.-]+@[0-9a-f]{12}")
HERE = Path(__file__).resolve().parent
PRICES_SHA256 = "e8ab1b96c283e0c327e325661b6310e66a00a1c6816890e31b679b19bbfaf80c"   # the sealed PRICES.json
# the sealed PRICES.json, byte for byte (954 B, LF): inlined so that the chooser needs no data file beside it
PRICES_BYTES = (
    '{"models":{"claude-fable-5-1":{"input":40,"output":200,"read":1,"usd_per_mtok_milli":10000,"write_1h":80,"write_5m":50},'
    '"claude-fable-5-2":{"input":40,"output":200,"read":1,"usd_per_mtok_milli":8000,"write_1h":80,"write_5m":50},'
    '"claude-mythos-5-1":{"input":40,"output":200,"read":1,"usd_per_mtok_milli":10000,"write_1h":80,"write_5m":50},'
    '"claude-mythos-5-2":{"input":40,"output":200,"read":1,"usd_per_mtok_milli":8000,"write_1h":80,"write_5m":50},'
    '"claude-opus-5-5":{"input":40,"output":200,"read":2,"usd_per_mtok_milli":4000,"write_1h":80,"write_5m":50},'
    '"claude-sonnet-5-5":{"input":40,"output":200,"read":2,"usd_per_mtok_milli":2000,"write_1h":80,"write_5m":50},'
    '"default":{"input":40,"output":200,"read":4,"usd_per_mtok_milli":null,"write_1h":80,"write_5m":50}},'
    '"schema":"propolis-prices/1","source":"claude-api skill shared/prompt-caching.md l.144 and models table, local copy '
    'cached 2026-11-03, not live","unit":"x40 of the model\'s base input price"}\n').encode("ascii")
# the part class of a path: frozen here, never the caller's kind alone
CODE_EXT = (".py", ".pyi", ".sh", ".bash", ".js", ".mjs", ".ts", ".tsx", ".c", ".h", ".cc", ".cpp", ".hpp", ".go", ".rs",
            ".java", ".kt", ".rb", ".php", ".pl", ".lua", ".swift", ".cs", ".scala", ".sql")
PROSE_EXT = (".md", ".txt", ".rst", ".adoc")


class CtxError(Exception):
    def __init__(self, code, msg):
        super().__init__(msg); self.code = code


def sha256(b): return hashlib.sha256(b).hexdigest()
def canon(o): return (json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode()
def is_int(v): return isinstance(v, int) and not isinstance(v, bool)
def lf(b): return b.replace(b"\r\n", b"\n")                              # a CRLF checkout keeps its identity


def _nofloat(s):
    raise CtxError(EXIT_USAGE, f"float {s} refused (integers or [num, den] only)")


def _noconst(s):
    raise CtxError(EXIT_USAGE, f"constant {s} refused")


def loads(b):
    """Every JSON the chooser reads: floats and NaN/Infinity refused, malformed or too deep -> exit 2."""
    try:
        return json.loads(b, parse_float=_nofloat, parse_constant=_noconst)
    except (ValueError, RecursionError) as e:
        raise CtxError(EXIT_USAGE, f"not JSON: {type(e).__name__}")


def refused(what):
    """The one refusal of a rung or input that propolis 1.0 does not ship (exit 3)."""
    return CtxError(EXIT_GATE, f"RUNG-OFF {what}: only the rungs L2, L0, id ship in propolis 1.0 (bij, L1, V: P3)")


# ------------------------------------------------------------------ addresses (SHARED §2 with SF2-3 pct/2)
LIT = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._+,=:")
SELF = re.compile(r"(M-[0-9a-f]{12}|C-[0-9a-f]{12}|[UV]-[0-9a-f]{12}|T:[A-Za-z0-9_.-]+@[0-9a-f]{12}"
                  r"|(policy|registry|chooser|qset|prices|manifest)@[0-9a-f]{12})")
LEGACY = re.compile(r"[^:\s]+:\d+-\d+@[0-9a-f]{12}")
_UCD = unicodedata.ucd_3_2_0


def keep2(ch):
    """pct/2 (SF2-3): ASCII from LIT; a non-ASCII character iff its Unicode 3.2.0 category is not C* or Z* and it is
    not U+00AD. The same table on every interpreter (no str.isprintable)."""
    o = ord(ch)
    if o < 0x80:
        return ch in LIT
    return ch != "\xad" and not 0xD800 <= o <= 0xDFFF and _UCD.category(ch)[0] not in "CZ"


def pct(seg):
    return "".join(ch if keep2(ch) else "".join("%%%02X" % x for x in ch.encode("utf-8", "surrogateescape"))
                   for ch in seg)


def unpct(s):
    b, i = bytearray(), 0
    while i < len(s):
        if s[i] == "%":
            h = s[i + 1:i + 3]
            if len(h) != 2 or not re.fullmatch(r"[0-9A-F]{2}", h):
                raise CtxError(EXIT_USAGE, "NONCANONICAL bad escape")
            b.append(int(h, 16)); i += 3
        else:
            b += s[i].encode("utf-8", "surrogateescape"); i += 1
    return bytes(b).decode("utf-8", "surrogateescape")


def _canon_path(p):
    if not p or p.startswith("/"):
        raise CtxError(EXIT_USAGE, "NONCANONICAL path")
    for seg in p.split("/"):
        u = unpct(seg)
        if u in ("", ".", "..") or "\x00" in u or "/" in u or pct(u) != seg:
            raise CtxError(EXIT_USAGE, f"NONCANONICAL segment {seg!r}")


def parse_addr(a):
    """-> (kind, path or id, sha12 or None). CtxError(2) for anything not canonical (SHARED §2, pct/2)."""
    if not isinstance(a, str) or not a or re.search(r"[\s\x00-\x1f\x7f-\x9f\ud800-\udfff]", a):
        raise CtxError(EXIT_USAGE, "bad addr")
    if a.startswith("community:"):
        raise CtxError(EXIT_USAGE, "community ids are display only, never an addr")
    if SELF.fullmatch(a):
        return "self", a, None
    m = re.fullmatch(r"repo:([^#@]+)(?:#L([1-9][0-9]*)-([1-9][0-9]*))?@([0-9a-f]{12})", a)
    if m:
        _canon_path(m.group(1))
        if m.group(2) and int(m.group(2)) > int(m.group(3)):
            raise CtxError(EXIT_USAGE, "line range A > B")
        return ("lines" if m.group(2) else "repo"), m.group(1), m.group(4)
    m = re.fullmatch(r"sym:([^#@]+)#([^#@~]+)(?:~([1-9][0-9]*))?@([0-9a-f]{12})", a)
    if m:
        _canon_path(m.group(1))
        if pct(unpct(m.group(2))) != m.group(2) or m.group(3) == "1":
            raise CtxError(EXIT_USAGE, "NONCANONICAL qualname or ~1")
        return "sym", m.group(1), m.group(4)
    if LEGACY.fullmatch(a):                                          # the grammar first, the legacy test after
        raise CtxError(EXIT_USAGE, "LEGACY-ADDR")
    raise CtxError(EXIT_USAGE, "addr without exactly one canonical @sha12 form")


# The frozen case fold (K-001): the full case folding of every code point assigned in Unicode 3.2.0, as str.casefold
# gives it on Python 3.10 (UCD 13.0.0); the same table was re-derived equal on 3.11, 3.13 and 3.14. A code point outside
# the table (unassigned in 3.2.0, or with no folding) is kept as it is, on every interpreter, so the fold no longer
# follows the interpreter's Unicode version. FOLD_RUNS: «start-end:step:delta» (hex code points, every step-th one maps
# to itself + delta); FOLD_MULTI: «cp:cp.cp…» for a folding to two or three code points.
FOLD_RUNS = (
    "41-5A:1:32 B5-B5:1:775 C0-D6:1:32 D8-DE:1:32 100-12E:2:1 132-136:2:1 139-147:2:1 14A-176:2:1 178-178:1:-121 "
    "179-17D:2:1 17F-17F:1:-268 181-181:1:210 182-184:2:1 186-186:1:206 187-187:1:1 189-18A:1:205 18B-18B:1:1 "
    "18E-18E:1:79 18F-18F:1:202 190-190:1:203 191-191:1:1 193-193:1:205 194-194:1:207 196-196:1:211 197-197:1:209 "
    "198-198:1:1 19C-19C:1:211 19D-19D:1:213 19F-19F:1:214 1A0-1A4:2:1 1A6-1A6:1:218 1A7-1A7:1:1 1A9-1A9:1:218 "
    "1AC-1AC:1:1 1AE-1AE:1:218 1AF-1AF:1:1 1B1-1B2:1:217 1B3-1B5:2:1 1B7-1B7:1:219 1B8-1B8:1:1 1BC-1BC:1:1 "
    "1C4-1C4:1:2 1C5-1C5:1:1 1C7-1C7:1:2 1C8-1C8:1:1 1CA-1CA:1:2 1CB-1DB:2:1 1DE-1EE:2:1 1F1-1F1:1:2 1F2-1F4:2:1 "
    "1F6-1F6:1:-97 1F7-1F7:1:-56 1F8-21E:2:1 220-220:1:-130 222-232:2:1 345-345:1:116 386-386:1:38 388-38A:1:37 "
    "38C-38C:1:64 38E-38F:1:63 391-3A1:1:32 3A3-3AB:1:32 3C2-3C2:1:1 3D0-3D0:1:-30 3D1-3D1:1:-25 3D5-3D5:1:-15 "
    "3D6-3D6:1:-22 3D8-3EE:2:1 3F0-3F0:1:-54 3F1-3F1:1:-48 3F4-3F4:1:-60 3F5-3F5:1:-64 400-40F:1:80 410-42F:1:32 "
    "460-480:2:1 48A-4BE:2:1 4C0-4C0:1:15 4C1-4CD:2:1 4D0-4F4:2:1 4F8-4F8:1:1 500-50E:2:1 531-556:1:48 "
    "10A0-10C5:1:7264 1E00-1E94:2:1 1E9B-1E9B:1:-58 1EA0-1EF8:2:1 1F08-1F0F:1:-8 1F18-1F1D:1:-8 1F28-1F2F:1:-8 "
    "1F38-1F3F:1:-8 1F48-1F4D:1:-8 1F59-1F5F:2:-8 1F68-1F6F:1:-8 1FB8-1FB9:1:-8 1FBA-1FBB:1:-74 1FBE-1FBE:1:-7173 "
    "1FC8-1FCB:1:-86 1FD8-1FD9:1:-8 1FDA-1FDB:1:-100 1FE8-1FE9:1:-8 1FEA-1FEB:1:-112 1FEC-1FEC:1:-7 1FF8-1FF9:1:-128 "
    "1FFA-1FFB:1:-126 2126-2126:1:-7517 212A-212A:1:-8383 212B-212B:1:-8262 2132-2132:1:28 2160-216F:1:16 "
    "2183-2183:1:1 24B6-24CF:1:26 FF21-FF3A:1:32 10400-10425:1:40")
FOLD_MULTI = (
    "DF:73.73 130:69.307 149:2BC.6E 1F0:6A.30C 390:3B9.308.301 3B0:3C5.308.301 587:565.582 1E96:68.331 1E97:74.308 "
    "1E98:77.30A 1E99:79.30A 1E9A:61.2BE 1F50:3C5.313 1F52:3C5.313.300 1F54:3C5.313.301 1F56:3C5.313.342 "
    "1F80:1F00.3B9 1F81:1F01.3B9 1F82:1F02.3B9 1F83:1F03.3B9 1F84:1F04.3B9 1F85:1F05.3B9 1F86:1F06.3B9 1F87:1F07.3B9 "
    "1F88:1F00.3B9 1F89:1F01.3B9 1F8A:1F02.3B9 1F8B:1F03.3B9 1F8C:1F04.3B9 1F8D:1F05.3B9 1F8E:1F06.3B9 1F8F:1F07.3B9 "
    "1F90:1F20.3B9 1F91:1F21.3B9 1F92:1F22.3B9 1F93:1F23.3B9 1F94:1F24.3B9 1F95:1F25.3B9 1F96:1F26.3B9 1F97:1F27.3B9 "
    "1F98:1F20.3B9 1F99:1F21.3B9 1F9A:1F22.3B9 1F9B:1F23.3B9 1F9C:1F24.3B9 1F9D:1F25.3B9 1F9E:1F26.3B9 1F9F:1F27.3B9 "
    "1FA0:1F60.3B9 1FA1:1F61.3B9 1FA2:1F62.3B9 1FA3:1F63.3B9 1FA4:1F64.3B9 1FA5:1F65.3B9 1FA6:1F66.3B9 1FA7:1F67.3B9 "
    "1FA8:1F60.3B9 1FA9:1F61.3B9 1FAA:1F62.3B9 1FAB:1F63.3B9 1FAC:1F64.3B9 1FAD:1F65.3B9 1FAE:1F66.3B9 1FAF:1F67.3B9 "
    "1FB2:1F70.3B9 1FB3:3B1.3B9 1FB4:3AC.3B9 1FB6:3B1.342 1FB7:3B1.342.3B9 1FBC:3B1.3B9 1FC2:1F74.3B9 1FC3:3B7.3B9 "
    "1FC4:3AE.3B9 1FC6:3B7.342 1FC7:3B7.342.3B9 1FCC:3B7.3B9 1FD2:3B9.308.300 1FD3:3B9.308.301 1FD6:3B9.342 "
    "1FD7:3B9.308.342 1FE2:3C5.308.300 1FE3:3C5.308.301 1FE4:3C1.313 1FE6:3C5.342 1FE7:3C5.308.342 1FF2:1F7C.3B9 "
    "1FF3:3C9.3B9 1FF4:3CE.3B9 1FF6:3C9.342 1FF7:3C9.342.3B9 1FFC:3C9.3B9 FB00:66.66 FB01:66.69 FB02:66.6C "
    "FB03:66.66.69 FB04:66.66.6C FB05:73.74 FB06:73.74 FB13:574.576 FB14:574.565 FB15:574.56B FB16:57E.576 "
    "FB17:574.56D")
FOLD_SHA256 = "c9e50477359663d531fa0fc916b0e1235f597b5773ef03decb28b03744520622"   # sha256 of fold_table_bytes(); checked at load


def _fold_parse():
    t = {}
    for run in FOLD_RUNS.split():
        span, step, delta = run.split(":")
        a, b = (int(x, 16) for x in span.split("-"))
        for c in range(a, b + 1, int(step)):
            t[c] = chr(c + int(delta))
    for one in FOLD_MULTI.split():
        c, f = one.split(":")
        t[int(c, 16)] = "".join(chr(int(x, 16)) for x in f.split("."))
    return t


def fold_table_bytes(t):
    """The table's canonical bytes: one «cp<TAB>folded cps» line per entry, hex upper case, sorted by code point."""
    return "".join(f"{c:04X}\t{' '.join(f'{ord(x):04X}' for x in f)}\n" for c, f in sorted(t.items())).encode("ascii")


FOLD = _fold_parse()
if sha256(fold_table_bytes(FOLD)) != FOLD_SHA256:                    # a stated exit, never a silent other table
    sys.stderr.write("certchoose: the inlined fold table is not the frozen one\n"); sys.exit(EXIT_INTEGRITY)


def fold(a):
    """The identity of an addr on a case- or normalization-insensitive file system: NFC on Unicode 3.2.0, then the
    frozen fold table (K-001), the same on every interpreter. Two items with one folded key are one file there, so the
    plan refuses them (exit 2)."""
    return _UCD.normalize("NFC", a).translate(FOLD)


def ext_class(path):
    p = path.lower()
    return "code" if p.endswith(CODE_EXT) else "prose" if p.endswith(PROSE_EXT) else "other"


# ------------------------------------------------------------------ prices, policy ctx-policy/3 (SHARED §8, §10)
def load_prices(path=None):
    """The sealed price table: the inlined bytes, or a file at `path` that must re-hash (LF or CRLF) to the seal."""
    raw = PRICES_BYTES if path is None else Path(path).read_bytes()
    if sha256(raw) != PRICES_SHA256 and sha256(lf(raw)) != PRICES_SHA256:
        raise CtxError(EXIT_INTEGRITY, "INTEGRITY the price table is not the sealed one")
    return {"sha256": PRICES_SHA256, "rows": loads(raw)["models"]}


def display_row(policy, target):
    """The price row a plan without a runtime --model is costed at: policy.models[target], display only (SF2-7)."""
    rows = policy["prices"]["rows"]
    return rows.get(policy["models"].get(target, "default")) or rows["default"]


def display_model(policy, target):
    return policy["models"].get(target, "default")                             # display only (SF2-7)


def runtime_row(policy, target, model):
    """SF2-7: every cost and $ uses the session model's row when --model names one; else the display row."""
    rows = policy["prices"]["rows"]
    return rows[model] if isinstance(model, str) and model in rows else display_row(policy, target)


def default_policy():
    prices = load_prices()
    return {"schema": "ctx-policy/3", "objective": {t: "turns" for t in TARGETS},
            "bpt_milli": {"center": 2380, "ci95": [2300, 2460], "tail_p10": 1500}, "phi": [1, 2],
            "prices": prices, "models": {"claude": "claude-opus-5-5", "codex": "default", "antigravity": "default",
                                         "gemini": "default", "agents": "default"},     # display only (SF2-7)
            # SF2-5: the turn constants per (target, model, lang); C = the cache-read median R, o = 472
            "calib": {"claude|claude-opus-5-5|en": {"bpt_milli": 2380, "C": 102858, "o": 472,
                                                     "source": "calibration/usage.jsonl 2 765 rows: medians"}},
            "roles": {"default": {"n": 90}},                                   # r from residency (rule below)
            "p": {"exact": {"L2": [0, 1], "L1": [3, 10], "L0": [4, 5], "id": [1, 1]},
                  "program": {"L2": [0, 1], "bij": [0, 1], "L1": [1, 1], "L0": [1, 1], "id": [1, 1]},
                  "navigate": {"L2": [0, 1], "L1": [1, 2], "L0": [1, 2], "id": [1, 1]}},
            "reader_class": {"exact": "work", "navigate": "navigate", "program": None},
            "bands": [[0, 1024], [1024, 16384], [16384, 131072], [131072, None]],
            "residency": {"rule": "r-per-agent-median/1", "r": [25, 2]},
            "gate": {"gate_milli": 800, "n_min": 100, "z2_milli": [3842, 5024, 5732, 6239, 6635]},
            "table": {"map_min_bytes": 8192, "memory_min_reads": 2, "churn_num": 1, "churn_den": 2,
                      "part_class": {"doc": "prose", "record": "prose", "code-file": "code", "code-sym": "code",
                                     "xr-decision": "record", "other": "other"}}}


def policy_from_v2(p2):
    """A ctx-policy/2 dict read as /3: display models = claude-opus-5-5 for every target, prices = the sealed table.
    Its x20 opus weights are exactly half the x40 opus row, so every exact ratio, hence every plan, is kept. Its role
    row carries C and o, which take precedence over the calibration keys."""
    p = {k: v for k, v in p2.items() if k not in ("price_x20", "w_o")}
    px = p2.get("price_x20")
    if px and [2 * px[k] for k in ("input", "write_5m", "read", "output")] != [40, 50, 2, 200]:
        raise CtxError(EXIT_USAGE, "a /2 price table that is not the opus weights cannot be read as /3")
    if p2.get("w_o", 5) != 5:
        raise CtxError(EXIT_USAGE, "a /2 w_o other than the opus row's output/input cannot be read as /3")
    d = default_policy()
    p.update(schema="ctx-policy/3", prices=d["prices"], models={t: "claude-opus-5-5" for t in TARGETS}, calib={})
    for k in ("reader_class", "bands", "residency", "gate", "table"):
        p.setdefault(k, d[k])
    return p


def calib_key(target, model, lang):
    return f"{target}|{model}|{lang}"


def turn_consts(policy, row, target, model, lang):
    """(C, o, bpt) for the turn-aware cost, or None (UNCALIBRATED). A role row that names C and o is its own
    calibration; otherwise the (target, model, lang) key of policy.calib (SF2-5)."""
    if "C" in row and "o" in row:
        return row["C"], row["o"], Fraction(policy["bpt_milli"]["center"], 1000)
    k = policy.get("calib", {}).get(calib_key(target, model, lang))
    if k is None:
        return None
    return k["C"], k["o"], Fraction(k["bpt_milli"], 1000)


# ------------------------------------------------------------------ units (SHARED §8), one definition each
def tokens(nb, bpt_milli=2380):
    """Claude tokens at the named bpt (2.38 B/token by default); cl100k counts never become tokens."""
    return Fraction(nb * 1000, bpt_milli)


def bill_eq(u, row):
    """bill-eq of one usage row at model row `row` (price_x40): c5m = creation - c1h when cache_5m is absent."""
    for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens", "cache_1h", "cache_5m"):
        if k in u and not (is_int(u[k]) and u[k] >= 0):
            raise CtxError(EXIT_USAGE, f"usage field {k} must be a non-negative int")
    for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"):
        if k not in u:
            raise CtxError(EXIT_USAGE, f"usage row without {k}")
    c1h = u.get("cache_1h", 0)
    c5m = u["cache_5m"] if "cache_5m" in u else u["cache_creation_input_tokens"] - c1h
    if c5m < 0:
        raise CtxError(EXIT_USAGE, "cache_1h > cache_creation_input_tokens")
    return Fraction(row["input"] * u["input_tokens"] + row["write_5m"] * c5m + row["write_1h"] * c1h
                    + row["read"] * u["cache_read_input_tokens"] + row["output"] * u["output_tokens"], row["input"])


def usd(be, row):
    """A dollar figure names its model row; None for the `default` row (no price)."""
    m = row.get("usd_per_mtok_milli")
    return None if m is None else be * m / 10 ** 9


def call_bill_eq(row, C, o):
    """One call (SF2-5): wr·R + wo·o in base-input units; 7 502.9 at the opus-5-5 row with R 102 858 and o 472."""
    return Fraction(row["read"] * C + row["output"] * o, row["input"])


def residency_r(per_agent_counts):
    """Rule r-per-agent-median/1: median over agents of the per-agent median of later requests ((N-1)/2)."""
    v = sorted(Fraction(n - 1, 2) for n in per_agent_counts)
    k = len(v)
    return v[k // 2] if k % 2 else (v[k // 2 - 1] + v[k // 2]) / 2


def band_of(nbytes, policy):
    for lo, hi in policy["bands"]:
        if nbytes >= lo and (hi is None or nbytes < hi):
            return f"{lo}-{'inf' if hi is None else hi}"
    return None


# ------------------------------------------------------------------ the form gate (SHARED §5 order, §10 gates.tsv)
def _z2(policy, k):
    """Bonferroni z² for k forms, in milli units rounded UP (3.842 against 3.8414588...): the gate is conservative,
    by at most 1 cell in n <= 1000."""
    zs = policy["gate"].get("z2_milli", [3842])
    if not is_int(k) or not 1 <= k <= len(zs):
        raise CtxError(EXIT_USAGE, f"k_forms {k!r} outside 1..{len(zs)}")
    return Fraction(zs[k - 1], 1000)


def wilson_lb_ge(x, n, p0, z2):
    """Exact: Wilson LB >= p0  <=>  x >= n p0 and (x - n p0)^2 >= z^2 n p0 (1 - p0)."""
    d = x - n * p0
    return n > 0 and d >= 0 and d * d >= z2 * n * p0 * (1 - p0)


def wilson_ub_lt(x, n, p0, z2):
    """Exact: Wilson UB < p0  <=>  x < n p0 and (n p0 - x)^2 > z^2 n p0 (1 - p0)."""
    d = n * p0 - x
    return n > 0 and d > 0 and d * d > z2 * n * p0 * (1 - p0)


def gate(x, n, policy, k_forms=1, looks=1):
    """FAIL if the Wilson UB < gate; else UNDERPOWERED if n < n_min; else PASS iff the Wilson LB >= gate.
    z is Bonferroni for k forms; a second look at one sealed qset is refused (exit 2). The ledger path is gate_row,
    whose k is the qset's K (SF2-10); this function is the arithmetic."""
    if not (is_int(x) and is_int(n) and 0 <= x <= n):
        raise CtxError(EXIT_USAGE, "x, n")
    if looks != 1:
        raise CtxError(EXIT_USAGE, "one look per sealed qset: re-seal a new qset (a convening act)")
    g, z2 = policy["gate"], _z2(policy, k_forms)
    p0 = Fraction(g["gate_milli"], 1000)
    if wilson_ub_lt(x, n, p0, z2):
        return "FAIL"
    if n < g["n_min"]:
        return "UNDERPOWERED"
    return "PASS" if wilson_lb_ge(x, n, p0, z2) else "FAIL"


def gate_power(n, p_true, policy, k_forms=1):
    """P(PASS | true hit rate) at n, exact binomial; a report figure (float), never an input of a decision."""
    if n < policy["gate"]["n_min"]:
        return 0.0
    p0, z2 = Fraction(policy["gate"]["gate_milli"], 1000), _z2(policy, k_forms)
    return float(sum(math.comb(n, x) * p_true ** x * (1 - p_true) ** (n - x)
                     for x in range(n + 1) if wilson_lb_ge(x, n, p0, z2)))


def qset_k(qset_bytes, policy):
    """SF2-10: K = the number of forms declared in the qset's sealed bytes («forms»: a list of distinct names in a
    JSON object), absent -> the length of the z² table (5). -> (K, declared forms or None)."""
    kmax = len(policy["gate"]["z2_milli"])
    try:
        o = json.loads(qset_bytes)
    except (ValueError, RecursionError, UnicodeDecodeError):
        return kmax, None
    if not isinstance(o, dict) or "forms" not in o:
        return kmax, None
    f = o["forms"]
    if not isinstance(f, list) or not 1 <= len(f) <= kmax or len(set(f)) != len(f) or not all(
            isinstance(x, str) and x for x in f):
        raise CtxError(EXIT_USAGE, f"qset forms: a list of 1..{kmax} distinct names")
    return len(f), f


def _nfc_all(o):
    if isinstance(o, str):
        return _UCD.normalize("NFC", o)
    if isinstance(o, list):
        return [_nfc_all(x) for x in o]
    if isinstance(o, dict):
        return {_nfc_all(k): _nfc_all(v) for k, v in o.items()}
    return o


def qset_text(qset_bytes):
    """The qset's canonical form (K-002): UTF-8 with a leading BOM dropped, CRLF and lone CR -> LF, NFC on Unicode 3.2.0,
    exactly one trailing LF (none for empty content). -> str, or None if the bytes are not UTF-8."""
    try:
        t = qset_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return None
    t = _UCD.normalize("NFC", t.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")).rstrip("\n")
    return t + "\n" if t else ""


def qset_family(qset_bytes):
    """The qset family id, over the qset's canonical form (qset_text), so that line ends, a BOM, trailing newlines or
    the normalization form do not open a new family: a JSON qset -> sha256 of its canonical JSON without «forms», every
    string NFC'd (whitespace and key order do not count either); any other text (SF's TSV) -> sha256 of the canonical
    text; bytes that are not UTF-8 -> the sha256 of their LF-normalized bytes."""
    t = qset_text(qset_bytes)
    if t is None:
        return sha256(lf(qset_bytes))
    try:
        o = json.loads(t)
    except (ValueError, RecursionError):
        return sha256(t.encode("utf-8"))
    if isinstance(o, dict):
        o = {k: v for k, v in o.items() if k != "forms"}
    return sha256(canon(_nfc_all(o)))


def gate_row(part_class, form, qset_bytes, x, n, ledger_rows, policy, p_power=Fraction(917, 1000)):
    """One registry/gates.tsv row. K comes from the qset's sealed bytes and the caller cannot lower it (SF2-10);
    a row for a form beyond the K-th distinct one on the qset is refused (exit 2); looks are counted per qset and form."""
    q = qset_family(qset_bytes)
    K, declared = qset_k(qset_bytes, policy)
    if declared is not None and form not in declared:
        raise CtxError(EXIT_USAGE, f"form {form!r} is not declared in the sealed qset")
    keys = {q, sha256(qset_bytes)}                     # rows keyed by the bytes' sha256 still count (migration)
    on_q = [r for r in ledger_rows if r[2] in keys]
    if any(r[5] != str(K) for r in on_q if len(r) > 5):
        raise CtxError(EXIT_USAGE, "gates.tsv holds a k_forms other than the qset's K")
    forms = list(dict.fromkeys(r[1] for r in on_q))
    if form not in forms:
        forms.append(form)
    if forms.index(form) >= K:
        raise CtxError(EXIT_USAGE, f"form {form!r} is the {forms.index(form) + 1}th distinct form on a qset with K = {K}")
    looks = 1 + sum(1 for r in on_q if r[1] == form)
    st = gate(x, n, policy, K, looks)
    pw = int(gate_power(n, p_power, policy, K) * 1000)
    return [part_class, form, q, str(x), str(n), str(K), str(looks), st, str(pw)]


# ------------------------------------------------------------------ choose2
ITEM_KEYS = {"addr", "kind", "doi", "seen", "sizes", "l1", "certs"}
ITEM_OPT = {"view", "cached", "untrusted"}


def _check_view(v):
    if not isinstance(v, dict) or set(v) != set(VIEW_KEYS) or v["schema"] != "propolis-view/1":
        raise CtxError(EXIT_USAGE, "bad view record")
    if not (isinstance(v["part_sha256"], str) and HEX64.fullmatch(v["part_sha256"]) and isinstance(v["view_sha256"], str)
            and HEX64.fullmatch(v["view_sha256"]) and is_int(v["bytes"]) and v["bytes"] > 0):
        raise CtxError(EXIT_USAGE, "bad view record fields")
    if not isinstance(v["part"], str) or not isinstance(v["members"], list) or not all(
            isinstance(m, str) and MEMBER.fullmatch(m) for m in v["members"]):
        raise CtxError(EXIT_USAGE, "bad view part or members")


def _check_item(it):
    """Shape first (exit 2), then the 1.0 refusal (exit 3): a certificate for a removed rung, or a view."""
    if not isinstance(it, dict) or set(it) - ITEM_KEYS - ITEM_OPT or not ITEM_KEYS <= set(it):
        raise CtxError(EXIT_USAGE, "bad item keys")
    parse_addr(it["addr"])
    if it["kind"] not in KINDS or not is_int(it["doi"]) or it["doi"] < 0 or not isinstance(it["seen"], bool):
        raise CtxError(EXIT_USAGE, "bad kind/doi/seen")
    if it["l1"] not in ("head", "prefix", "derived", None):
        raise CtxError(EXIT_USAGE, "bad l1")
    s = it["sizes"]
    if not isinstance(s, dict) or not {"L2", "bij", "L1", "L0", "id"} <= set(s) or set(s) - set(RUNGS):
        raise CtxError(EXIT_USAGE, "bad sizes")
    if not is_int(s["L2"]) or s["L2"] < 0:
        raise CtxError(EXIT_USAGE, "bad size L2")
    for k, v in s.items():
        if v is not None and (not is_int(v) or v < 0):
            raise CtxError(EXIT_USAGE, f"bad size {k}")
    c = it["certs"]
    if not isinstance(c, dict) or set(c) - set(REMOVED) or not all(x is None or isinstance(x, str) for x in c.values()):
        raise CtxError(EXIT_USAGE, "bad certs")
    for k in ("cached", "untrusted"):
        if not isinstance(it.get(k, False), bool):
            raise CtxError(EXIT_USAGE, f"bad {k}")
    if "view" in it:
        _check_view(it["view"])
    for r in REMOVED:
        if c.get(r) is not None:
            raise refused(f"{r} certificate on {it['addr']}")
    if "view" in it:
        raise refused(f"V view on {it['addr']}")


def _row(policy, role):
    return (policy["roles"].get(role) if role else None) or policy["roles"]["default"]   # NOTE_1


def _r(policy, row):
    return Fraction(row["r"]) if "r" in row else Fraction(*policy["residency"]["r"])


def ladder(it, reader, policy):
    """The rungs of one item, in fidelity order, each strictly smaller than the last: L2, then L0 and id when the
    reader's p table names them. bij, L1 and V never enter (removed in 1.0)."""
    pr, s = policy["p"][reader], it["sizes"]
    out = [0]
    if it.get("cached"):
        return out                                   # SF2-8: its L2 is in the written shared prefix: pinned, counted
    for k in range(1, len(RUNGS)):
        r = RUNGS[k]
        if r not in SHIPPED or r not in pr or s.get(r) is None or s[r] <= 0:
            continue
        if s[r] < s[RUNGS[out[-1]]]:
            out.append(k)
    return out


def p_of(k, reader, policy):
    return Fraction(0) if k == 0 else Fraction(*policy["p"][reader][RUNGS[k]])


def cost(it, k, reader, px, consts, policy, row):
    """The turn-aware cost, in base-input tokens of the runtime model's row px: s_k w/bpt + p_k (T + s_0 w_f/bpt),
    T = (wr C + wo o) / wi, one call (SF2-5), with wo/wi from the row. An L2 already in a written shared prefix
    pays a read instead of a write; any other rung pays the write."""
    C, o, bpt = consts
    r = _r(policy, row)
    first = px["read"] if (k == 0 and it.get("cached")) else px["write_5m"]
    w = (first + px["read"] * r) / Fraction(px["input"])
    phi = Fraction(*policy["phi"])
    wf = Fraction(px["write_5m"], px["input"]) + px["read"] * r / Fraction(px["input"]) * (1 - phi)
    T = call_bill_eq(px, C, o)
    s = it["sizes"]
    return s[RUNGS[k]] * w / bpt + p_of(k, reader, policy) * (T + s["L2"] * wf / bpt)


def choose2(items, reader, target, budget, policy, role=None, reg=None, serve=None, model=None, lang="en"):
    """Pure. model = the runtime --model (SF2-7). reg and serve are B3's V inputs, kept in the signature for P3: in 1.0
    any value other than None is refused (exit 3). Rows: (addr, rung, bytes, "-", 2 for L2 else 3); views is {}."""
    if reg is not None or serve is not None:
        raise refused("V registry or serve check")
    if reader not in READERS or target not in TARGETS:
        raise CtxError(EXIT_USAGE, "reader/target")
    if not is_int(budget) or budget < 0:
        raise CtxError(EXIT_USAGE, "budget")
    if not isinstance(items, list):
        raise CtxError(EXIT_USAGE, "items must be a list")
    if model is not None and not isinstance(model, str) or not isinstance(lang, str):
        raise CtxError(EXIT_USAGE, "model/lang")
    for it in items:
        _check_item(it)
    enc = lambda a: a.encode("utf-8", "surrogateescape")
    keys = [enc(fold(it["addr"])) for it in items]
    if len(set(keys)) != len(keys):
        raise CtxError(EXIT_USAGE, "duplicate part (one key under NFC + casefold)")
    row = _row(policy, role)
    px = runtime_row(policy, target, model)
    consts = turn_consts(policy, row, target, model if model in policy["prices"]["rows"] else display_model(policy, target),
                         lang)
    objective = policy["objective"][target]
    calibrated = consts is not None
    if objective == "turns" and not calibrated:
        objective = "bytes"                                          # UNCALIBRATED: no economic claim
    its = sorted(items, key=lambda i: enc(i["addr"]))
    lad = [ladder(i, reader, policy) for i in its]
    sz = lambda n, j: its[n]["sizes"][RUNGS[lad[n][j]]]
    if objective == "bytes":
        pos = [0] * len(its)
    else:
        ctab = [[cost(i, k, reader, px, consts, policy, row) for k in lad[n]] for n, i in enumerate(its)]
        pos = [cs.index(min(cs)) for cs in ctab]

    def key(n):
        j = pos[n]
        if j + 1 >= len(lad[n]):
            return None
        saved = sz(n, j) - sz(n, j + 1)
        d = Fraction(0 if its[n]["seen"] else its[n]["doi"]) if objective == "bytes" else ctab[n][j + 1] - ctab[n][j]
        return (d / saved, enc(its[n]["addr"]), n)

    heap = [k for k in (key(n) for n in range(len(its))) if k is not None]
    heapq.heapify(heap)
    total = sum(sz(n, pos[n]) for n in range(len(its)))
    while total > budget and heap:
        _, _, n = heapq.heappop(heap)
        total -= sz(n, pos[n]) - sz(n, pos[n] + 1)
        pos[n] += 1
        k = key(n)
        if k is not None:
            heapq.heappush(heap, k)
    rows = []
    for n, i in enumerate(its):
        r = RUNGS[lad[n][pos[n]]]
        if r not in SHIPPED:                                         # unreachable by ladder(); a stated exit if not
            raise CtxError(EXIT_INTERNAL, f"rung {r} outside the shipped set")
        rows.append((i["addr"], r, sz(n, pos[n]), "-", 2 if r == "L2" else 3))
    rows.sort(key=lambda x: (x[4], enc(x[0])))
    out = {"target": target, "objective": objective, "reader": reader, "budget": budget, "rows": rows,
           "status": "OK" if total <= budget else "OVERFLOW", "total": total, "views": {}}
    if model is not None or not calibrated or lang != "en":
        out.update(model=model, lang=lang, calibrated=calibrated)
    return out


def chooser_sha12(path=None):
    return sha256(lf(Path(path or __file__).read_bytes()))[:12]       # LF-normalized source


def plan_line(plan, policy, policy_sha12, chooser12, index_id, model, lang, role=None):
    """The ledger's provenance: B3's PLAN line with the V fields fixed to their empty values in 1.0 (registry@ the
    sha12 of an empty list, records@ xr@ fresh@ views@ «-»), so the format is unchanged when P3 returns them."""
    return (f"PLAN policy@{policy_sha12} chooser@{chooser12} registry@{sha256(canon([]))[:12]} records@- xr@- "
            f"prices@{policy['prices']['sha256'][:12]} index@{index_id} fresh@- "
            f"views@- model={model or '-'} lang={lang} "
            f"calib={'yes' if plan.get('calibrated', True) else 'UNCALIBRATED'} "
            f"target={plan['target']} objective={plan['objective']} reader={plan['reader']} role={role or '-'} "
            f"budget={plan['budget']}")


def _navlink():
    spec = importlib.util.spec_from_file_location("propolis_navlink", HERE / "navlink.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


# ------------------------------------------------------------------ the per-part structure table
def plan_part(sig, policy):
    """sig: part_class, size, reads, churn, gate, has_decisions (from the read log, files.tsv, gates.tsv, crossroads)."""
    t = policy["table"]
    out = ["records"]
    if sig["gate"] == "PASS":
        out.append("index")
    if sig["part_class"] == "prose" and sig["size"] >= t["map_min_bytes"]:
        out.append("map")
    if sig["has_decisions"] and sig["part_class"] == "code":
        out.append("graph")
    if sig["reads"] >= t["memory_min_reads"] and sig["churn"] * t["churn_den"] <= sig["reads"] * t["churn_num"]:
        out.append("memory")
    out.append("view")
    return out


# ------------------------------------------------------------------ CLI
USAGE = ("usage: certchoose.py gate <x> <n> [qset-file] | choose <items.json> <reader> <target> <budget> "
         "[--model ID] [--lang L] [--index files.tsv] | units <usage.jsonl> [model]")
V_OPTS = ("--certs", "--records", "--state", "--swarm", "--xr", "--root", "--views")   # B3's V inputs: exit 3 in 1.0


def _ascii_int(s):
    if not re.fullmatch(r"[0-9]+", s):
        raise ValueError(s)
    return int(s)


def _choose_cli(argv):
    opts, rest = {}, argv[5:]
    while rest:
        if rest[0] == "--require-v":
            raise CtxError(EXIT_GATE, "UNCERTIFIED --require-v: no V rung ships in propolis 1.0")
        elif rest[0] in V_OPTS:
            raise refused(f"option {rest[0]}")
        elif rest[0] in ("--graph", "--fresh"):
            raise CtxError(EXIT_USAGE, "the (spend) U is read from records/, never from view/graph.jsonl, and fresh "
                                       "comes from the serve check, never from the caller")
        elif rest[0] in ("--index", "--model", "--lang") and len(rest) >= 2 and rest[0][2:] not in opts:
            opts[rest[0][2:]] = rest[1]; rest = rest[2:]
        else:
            raise CtxError(EXIT_USAGE, USAGE)
    try:
        budget = _ascii_int(argv[4])
    except ValueError:
        raise CtxError(EXIT_USAGE, "budget must be an int of bytes")
    items = loads(Path(argv[1]).read_bytes())
    if not isinstance(items, list):
        raise CtxError(EXIT_USAGE, "items must be a list")
    for it in items:
        _check_item(it)
    pol = default_policy()
    model, lang = opts.get("model"), opts.get("lang", "en")
    index_id = "-"
    if "index" in opts:
        ip = Path(opts["index"])
        if ip.name != "files.tsv" or ip.is_symlink():                # only propolis's own index, never another file
            raise CtxError(EXIT_USAGE, "--index names a files.tsv that is not a link")
        try:
            raw = ip.read_bytes()
            _navlink().read_files(ip)
        except (ValueError, UnicodeDecodeError) as e:
            raise CtxError(EXIT_USAGE, f"index: {e}")
        index_id = sha256(raw)[:12]
    p = choose2(items, argv[2], argv[3], budget, pol, None, None, None, model, lang)
    print(plan_line(p, pol, sha256(canon(pol))[:12], chooser_sha12(), index_id, model, lang))
    for row in p["rows"]:
        print("\t".join(str(x) for x in row[:4]))
    print(f"{p['status']} {p['total']}" + ("" if p["status"] == "OK" else f" {p['budget']}"))
    if p.get("calibrated") is False:
        print(f"UNCALIBRATED {calib_key(argv[3], model or display_model(pol, argv[3]), lang)}: objective bytes",
              file=sys.stderr)
    return EXIT_OK if p["status"] == "OK" else EXIT_NEG


def _units_cli(argv):
    pol = default_policy()
    rows_ = pol["prices"]["rows"]
    fixed = (rows_.get(argv[2]) or rows_["default"]) if len(argv) == 3 else None
    row, seen, tot, used = fixed, set(), Fraction(0), set()
    try:
        text = Path(argv[1]).read_bytes().decode("utf-8")
    except UnicodeDecodeError as e:
        raise CtxError(EXIT_USAGE, f"not UTF-8: {e}")
    for line in text.splitlines():
        if line.strip():
            u = loads(line)
            if not isinstance(u, dict) or not isinstance(u.get("msg_id"), str):
                raise CtxError(EXIT_USAGE, "usage row without msg_id")
            if u["msg_id"] not in seen:
                r_ = fixed or rows_.get(u.get("model")) or rows_["default"]   # each row at its own model row
                seen.add(u["msg_id"]); tot += bill_eq(u, r_); used.add(id(r_)); row = r_
    d = usd(tot, row) if len(used) == 1 else None
    print(f"requests={len(seen)} bill_eq={int(tot)} usd_milli={'none' if d is None else int(d * 1000)}")
    return EXIT_OK


def _cli(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__ + "\n" + USAGE); return EXIT_OK
    if argv[0] == "gate" and len(argv) in (3, 4):
        try:
            x, n = _ascii_int(argv[1]), _ascii_int(argv[2])
        except ValueError:
            raise CtxError(EXIT_USAGE, "gate <x> <n> [qset-file]: ASCII integers")
        pol = default_policy()
        if len(argv) == 4:                                               # K from the qset, never from the caller
            try:
                qb = Path(argv[3]).read_bytes()
            except OSError:
                raise CtxError(EXIT_USAGE, "gate <x> <n> [qset-file]: the qset file cannot be read")
            k = qset_k(qb, pol)[0]
        else:
            k = len(pol["gate"]["z2_milli"])                             # no qset: the most conservative K
        st = gate(x, n, pol, k)
        print(st)
        return {"PASS": EXIT_OK, "FAIL": EXIT_NEG, "UNDERPOWERED": EXIT_GATE}[st]
    if argv[0] == "choose" and len(argv) >= 5:
        return _choose_cli(argv)
    if argv[0] == "units" and len(argv) in (2, 3):
        return _units_cli(argv)
    raise CtxError(EXIT_USAGE, USAGE)


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="surrogateescape")      # UTF-8 on every platform
        sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    except (AttributeError, ValueError):
        pass
    try:
        return _cli(argv)
    except CtxError as e:
        print(f"ERROR {e}", file=sys.stderr); return e.code
    except OSError as e:
        print(f"ERROR {type(e).__name__}: {e}", file=sys.stderr); return EXIT_USAGE
    except Exception as e:                                         # SHARED §5: one line, never a traceback
        print(f"INTERNAL {type(e).__name__}: {e}", file=sys.stderr); return EXIT_INTERNAL


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
