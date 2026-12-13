"""swarmer-ecc: a strict TOML reader for the D7 audit, the same on every interpreter (architetto f4_9).

f4_8 VERDICT §6.1 (K-062) and §6.3 (arbitro-7, E29p): on python3.10 the audit had no TOML parser, so a regex path read
the keys, and every round found one more text where it read fewer keys than tomllib (3.11+) or passed an invalid file.
This reader replaces that path on every interpreter. It accepts a subset of TOML 1.0 and refuses everything else with
TomlError (the audit's «unparsable», a finding):
- key/value lines, `[table]` headers, comments; bare, basic and literal keys, dotted;
- the four string kinds (escapes \\b \\t \\n \\f \\r \\" \\\\ \\uXXXX \\UXXXXXXXX, the line-ending backslash),
  decimal, hex, octal and binary integers, finite floats, booleans, arrays, inline tables;
- refused although TOML allows them (over-reporting, the safe side): `[[array of tables]]`, dates and times, inf and
  nan, a header through a table that dotted keys made, a dotted key through a table that a header made, nesting deeper
  than DEPTH.
Soundness (what it accepts tomllib accepts, with the same value) is what makes the outcome the same on 3.10 and 3.11+;
it is tested against tomllib by tests/t_r14.py (exhaustive short texts and random ones), and where tomllib exists the
audit also compares the two and fails closed on any difference.
"""
from __future__ import annotations
import re

DEPTH = 64


class TomlError(ValueError):
    pass


_BARE = re.compile(r"[A-Za-z0-9_-]+")
_WS = re.compile(r"[ \t]*")
_WSNL = re.compile(r"(?:[ \t\n]|#[^\x00-\x08\x0a-\x1f\x7f]*)*")      # space, newlines and comments (in arrays)
_COMMENT = re.compile(r"#[^\x00-\x08\x0a-\x1f\x7f]*")
_BASIC = re.compile(r'(?:[^"\\\x00-\x08\x0a-\x1f\x7f]|\\(?:[btnfr"\\]|u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8}))*"')
_LITERAL = re.compile(r"[^'\x00-\x08\x0a-\x1f\x7f]*'")
_ML_BASIC_RUN = re.compile(r'(?:[^"\\\x00-\x08\x0b-\x1f\x7f]|\\(?:[btnfr"\\]|u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8})|'
                           r'\\[ \t]*\n[ \t\n]*|"(?!""))*')
_ML_LITERAL_RUN = re.compile(r"(?:[^'\x00-\x08\x0b-\x1f\x7f]|'(?!''))*")
_ESC = re.compile(r'\\(?:([btnfr"\\])|u([0-9A-Fa-f]{4})|U([0-9A-Fa-f]{8})|[ \t]*\n[ \t\n]*)')
_ESC1 = {"b": "\b", "t": "\t", "n": "\n", "f": "\f", "r": "\r", '"': '"', "\\": "\\"}
_DEC = r"(?:0|[1-9](?:_?[0-9])*)"
_NUM = re.compile(r"0x[0-9A-Fa-f](?:_?[0-9A-Fa-f])*|0o[0-7](?:_?[0-7])*|0b[01](?:_?[01])*|"
                  r"[+-]?" + _DEC + r"(?:\.[0-9](?:_?[0-9])*)?(?:[eE][+-]?[0-9](?:_?[0-9])*)?")
_QQ, _QS = re.compile('"+'), re.compile("'+")
_END = re.compile(r"[ \t]*(?:#[^\x00-\x08\x0a-\x1f\x7f]*)?(?:\n|\Z)")


def _unesc(body: str, pos: int) -> str:
    def one(m):
        if m.group(1):
            return _ESC1[m.group(1)]
        h = m.group(2) or m.group(3)
        if h is None:
            return ""       # the line-ending backslash: the break and the space after it are dropped
        c = int(h, 16)
        if c > 0x10FFFF or 0xD800 <= c <= 0xDFFF:
            raise TomlError(f"escape \\u{h} is not a Unicode scalar value (at {pos})")
        return chr(c)
    return _ESC.sub(one, body)


class _Doc:
    def __init__(self, s: str):
        self.s, self.root = s, {}
        self.kind = {(): "header"}      # path -> header | implicit | ("dotted", section) | value
        self.section = 0

    def err(self, pos, what):
        raise TomlError(f"{what} at offset {pos}")

    # ---- keys ---------------------------------------------------------------------------------------------------------
    def key(self, p):
        s, segs = self.s, []
        while True:
            p = _WS.match(s, p).end()
            if s.startswith('"', p):
                m = _BASIC.match(s, p + 1)
                if not m:
                    self.err(p, "bad basic key")
                segs.append(_unesc(s[p + 1:m.end() - 1], p)); p = m.end()
            elif s.startswith("'", p):
                m = _LITERAL.match(s, p + 1)
                if not m:
                    self.err(p, "bad literal key")
                segs.append(s[p + 1:m.end() - 1]); p = m.end()
            else:
                m = _BARE.match(s, p)
                if not m:
                    self.err(p, "no key")
                segs.append(m.group()); p = m.end()
            if len(segs) > DEPTH:       # debugger f4_9 T9-REC/A1: a key bound, as for the values
                self.err(p, f"key of more than {DEPTH} segments")
            q = _WS.match(s, p).end()
            if not s.startswith(".", q):
                return segs, q
            p = q + 1

    # ---- values -------------------------------------------------------------------------------------------------------
    def value(self, p, depth):
        if depth > DEPTH:
            self.err(p, f"nested deeper than {DEPTH}")
        s = self.s
        if s.startswith('"""', p):
            p += 3
            if s.startswith("\n", p):
                p += 1
            m = _ML_BASIC_RUN.match(s, p)
            body, q = s[p:m.end()], m.end()
            if not s.startswith('"""', q):
                self.err(q, "unterminated multi-line string")
            n = _QQ.match(s, q).end() - q       # the closing run: 3, or 4/5 with one or two quotes kept
            if n > 5:
                self.err(q, "too many quotes")
            return _unesc(body, p) + '"' * (n - 3), q + n
        if s.startswith("'''", p):
            p += 3
            if s.startswith("\n", p):
                p += 1
            m = _ML_LITERAL_RUN.match(s, p)
            body, q = s[p:m.end()], m.end()
            if not s.startswith("'''", q):
                self.err(q, "unterminated multi-line literal")
            n = _QS.match(s, q).end() - q
            if n > 5:
                self.err(q, "too many quotes")
            return body + "'" * (n - 3), q + n
        if s.startswith('"', p):
            m = _BASIC.match(s, p + 1)
            if not m:
                self.err(p, "bad basic string")
            return _unesc(s[p + 1:m.end() - 1], p), m.end()
        if s.startswith("'", p):
            m = _LITERAL.match(s, p + 1)
            if not m:
                self.err(p, "bad literal string")
            return s[p + 1:m.end() - 1], m.end()
        if s.startswith("true", p):
            return True, p + 4
        if s.startswith("false", p):
            return False, p + 5
        if s.startswith("[", p):
            out, p = [], p + 1
            while True:
                p = _WSNL.match(s, p).end()
                if s.startswith("]", p):
                    return out, p + 1
                v, p = self.value(p, depth + 1); out.append(v)
                p = _WSNL.match(s, p).end()
                if s.startswith(",", p):
                    p += 1
                elif s.startswith("]", p):
                    return out, p + 1
                else:
                    self.err(p, "bad array")
        if s.startswith("{", p):
            t, made, p = {}, set(), _WS.match(s, p + 1).end()
            if s.startswith("}", p):
                return t, p + 1
            while True:
                segs, p = self.key(p)
                if not s.startswith("=", p):
                    self.err(p, "no = in inline table")
                v, p = self.value(_WS.match(s, p + 1).end(), depth + len(segs))     # debugger f4_9: depth of the tree
                node = t
                for i, k in enumerate(segs[:-1]):
                    if k not in node:
                        node[k] = {}; made.add(tuple(segs[:i + 1]))
                    elif tuple(segs[:i + 1]) not in made:
                        self.err(p, "inline key redefined")
                    node = node[k]
                if segs[-1] in node:
                    self.err(p, "duplicate inline key")
                node[segs[-1]] = v
                p = _WS.match(s, p).end()
                if s.startswith("}", p):
                    return t, p + 1
                if not s.startswith(",", p):
                    self.err(p, "bad inline table")
                p = _WS.match(s, p + 1).end()
        m = _NUM.match(s, p)
        if m and m.end() > p:
            x = m.group().replace("_", "")
            if x[:2] in ("0x", "0o", "0b"):
                return int(x[2:], {"x": 16, "o": 8, "b": 2}[x[1]]), m.end()
            if any(c in x for c in ".eE"):
                return float(x), m.end()
            return int(x), m.end()
        self.err(p, "no value")

    # ---- the table tree -----------------------------------------------------------------------------------------------
    def table(self, path, p):
        if len(path) > DEPTH:
            self.err(p, f"header of more than {DEPTH} segments")
        node = self.root
        for i in range(1, len(path) + 1):
            k, sub = path[:i], path[i - 1]
            kind = self.kind.get(k)
            if kind is None:
                node[sub] = {}; self.kind[k] = "implicit" if i < len(path) else "header"
            elif i < len(path):
                if kind not in ("header", "implicit"):
                    self.err(p, "header through a table that is not a header's")
            elif kind == "implicit":
                self.kind[k] = "header"
            else:
                self.err(p, "table defined twice")
            node = node[sub]
        self.section += 1
        return node

    def assign(self, cur, segs, v, p):
        if len(cur) + len(segs) > DEPTH:
            self.err(p, f"key path of more than {DEPTH} segments")
        node = self.cur_node
        for i, k in enumerate(segs[:-1]):
            path = cur + tuple(segs[:i + 1])
            kind = self.kind.get(path)
            if kind is None:
                node[k] = {}; self.kind[path] = ("dotted", self.section)
            elif kind != ("dotted", self.section):
                self.err(p, "dotted key through a table it did not make")
            node = node[k]
        path = cur + tuple(segs)
        if path in self.kind:
            self.err(p, "key defined twice")
        node[segs[-1]] = v; self.kind[path] = "value"

    def parse(self):
        s, p, cur = self.s, 0, ()
        self.cur_node = self.root
        while True:
            p = _WS.match(s, p).end()
            if p >= len(s):
                return self.root
            if s.startswith("\n", p):
                p += 1; continue
            if s.startswith("#", p):
                p = _COMMENT.match(s, p).end()
            elif s.startswith("[", p):
                if s.startswith("[[", p):
                    self.err(p, "arrays of tables are not read (over-reported)")
                segs, p = self.key(p + 1)
                if not s.startswith("]", p):
                    self.err(p, "bad header")
                p += 1; cur = tuple(segs); self.cur_node = self.table(cur, p)
            else:
                segs, p = self.key(p)
                if not s.startswith("=", p):
                    self.err(p, "no = after a key")
                v, p = self.value(_WS.match(s, p + 1).end(), 1)
                self.assign(cur, segs, v, p)
            m = _END.match(s, p)
            if not m:
                self.err(p, "text after a value")
            p = m.end()


def loads(s: str) -> dict:
    """The document as tomllib.loads gives it, or TomlError for a text outside the subset (invalid TOML included);
    the error's `partial` is what was read before the refusal (the audit lists its keys beside «unparsable»)."""
    s = s.replace("\r\n", "\n")
    d = _Doc(s)
    try:
        if "\r" in s:
            raise TomlError("a bare CR")
        return d.parse()
    except (TomlError, ValueError, RecursionError) as e:
        x = TomlError(str(e)[:200]); x.partial = d.root
        raise x from None
