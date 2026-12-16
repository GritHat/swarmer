#!/usr/bin/env python3
"""navlink.py: the chooser's read-only link to B1's navigation engine, through the interface SHARED_FORMATS freezes
(§1 index/files.tsv, §4 tsv_esc/2, §11 log/reads.jsonl). Wait-free reuse: it reads the engine's files and never
writes them; it does not import the engine. Stdlib only, Python 3.10+.

  current_sha(files, path)     the file's sha256 at the last refresh (the chooser's `fresh` map is built from it,
                               after B1's serve-time sha check: a part whose bytes changed is not fresh, so no V)
  signals(files, log, path)    size, reads, churn for plan_part (0 tokens: the tool's own log)
  signals_all(files, log, ...)  the same for many paths in one pass over the log (T5: L visits, not P x L)
In propolis 1.0 (L2/L0/id only) B3's view_ok, the serve-time re-hash of a V record, is not shipped: it returns in P3
with the V rung.
"""
import json, re, unicodedata
from pathlib import Path

FILES_HEADER = "# propolis files; fields: path, sha256, size, mtime_ns, ctime_ns, ino, seen_ns"


def tsv_esc(s):
    out = []
    for ch in s:
        o = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch in "\t\n\r":
            out.append({"\t": "\\t", "\n": "\\n", "\r": "\\r"}[ch])
        elif o < 0x20 or o == 0x7f:
            out.append("\\x%02x" % o)
        elif 0x80 <= o <= 0x9f or o in (0x2028, 0x2029):
            out.append("\\u%04x" % o)
        else:
            out.append(ch)
    return "".join(out)


def tsv_unesc(s):
    def one(m):
        g = m.group(1)
        if g[0] in "xu" and len(g) > 1:
            return chr(int(g[1:], 16))
        return {"t": "\t", "n": "\n", "r": "\r"}.get(g, g)
    return re.sub(r"\\(x[0-9a-f]{2}|u[0-9a-f]{4}|.)", one, s)


def read_files(path):
    """files.tsv -> {path: (sha256, size)}; the header must be the frozen one."""
    lines = Path(path).read_text(encoding="utf-8", errors="surrogateescape").split("\n")
    if not lines or lines[0] != FILES_HEADER:
        raise ValueError("files.tsv header is not the frozen one")
    out = {}
    for ln in lines[1:]:
        if not ln:
            continue
        f = ln.split("\t")
        if len(f) != 7:
            raise ValueError("files.tsv row without 7 fields")
        if not re.fullmatch(r"[0-9]+", f[2]) or not re.fullmatch(r"[0-9a-f]{64}", f[1]):
            raise ValueError("files.tsv row: size must be ASCII digits, sha256 64 hex")
        out[tsv_unesc(f[0])] = (f[1], int(f[2]))
    return out


def read_log(path):
    """reads.jsonl -> records; a final line without LF is a torn write and is dropped (SHARED §6)."""
    p = Path(path)
    if not p.exists():
        return []
    raw = p.read_bytes()
    body = raw[:raw.rfind(b"\n") + 1]
    return [json.loads(x) for x in body.decode("utf-8", "surrogateescape").split("\n") if x]


def _path_of(addr):
    m = re.match(r"^(?:repo|sym):([^#@]+)", addr or "")
    return m.group(1) if m else None


def current_sha(files, path):
    row = files.get(path)
    return row[0] if row else None


def log_index(log):
    """One pass over the read log: {decoded path: [reads, set of file sha256]} for served requests (exit an int 0)
    whose addr decodes strictly (SHARED §2, pct/2); each distinct addr is decoded once."""
    out, memo = {}, {}
    for r in log:
        if not (isinstance(r, dict) and type(r.get("exit")) is int and r["exit"] == 0):
            continue
        a = r.get("addr")
        if not isinstance(a, str):
            continue
        if a not in memo:
            raw = _path_of(a)
            memo[a] = _unpct_path(raw) if raw is not None else None
        p = memo[a]
        if p is None:
            continue
        e = out.setdefault(p, [0, set()])
        e[0] += 1
        if r.get("file_sha256"):
            e[1].add(r["file_sha256"])
    return out


def _sig(files, ix, path, part_class, gate_state, has_decisions):
    reads, shas = ix.get(path, (0, ()))
    row = files.get(path)
    return {"part_class": part_class, "size": row[1] if row else 0, "reads": reads,
            "churn": max(0, len(shas) - 1), "gate": gate_state, "has_decisions": bool(has_decisions)}


def signals(files, log, path, part_class, gate_state, has_decisions):
    """reads = served requests (exit 0) on the path; churn = distinct file sha256 seen on them, minus one."""
    return _sig(files, log_index(log), path, part_class, gate_state, has_decisions)


def signals_all(files, log, parts):
    """parts: [(path, part_class, gate_state, has_decisions)] -> {path: signals}, one pass over the log (T5)."""
    ix = log_index(log)
    return {p[0]: _sig(files, ix, *p) for p in parts}


def _unpct_path(p):
    """Strict (SHARED §2): a non-canonical path (bad escape, escaped literal, %2F) -> None, never counted."""
    if re.search(r"%(?![0-9A-F]{2})", p):
        return None
    for seg in p.split("/"):
        try:
            u = _unpct_seg(seg)
        except ValueError:
            return None
        if u in ("", ".", "..") or "/" in u or _pct(u) != seg:
            return None
    b, i = bytearray(), 0
    while i < len(p):
        if p[i] == "%":
            b.append(int(p[i + 1:i + 3], 16)); i += 3
        else:
            b += p[i].encode("utf-8", "surrogateescape"); i += 1
    return bytes(b).decode("utf-8", "surrogateescape")


_LIT = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._+,=:")


def _keep2(ch):
    """pct/2 (SF2-3), the same predicate as certchoose.keep2: Unicode 3.2.0 category not C*/Z*, and not U+00AD."""
    o = ord(ch)
    if o < 0x80:
        return ch in _LIT
    return ch != "\xad" and not 0xD800 <= o <= 0xDFFF and unicodedata.ucd_3_2_0.category(ch)[0] not in "CZ"


def _pct(seg):
    return "".join(ch if _keep2(ch) else "".join("%%%02X" % x for x in ch.encode("utf-8", "surrogateescape"))
                   for ch in seg)


def _unpct_seg(s):
    b, i = bytearray(), 0
    while i < len(s):
        if s[i] == "%":
            b.append(int(s[i + 1:i + 3], 16)); i += 3
        else:
            b += s[i].encode("utf-8", "surrogateescape"); i += 1
    return bytes(b).decode("utf-8", "surrogateescape")

