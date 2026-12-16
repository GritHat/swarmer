"""md_blocks(text, dialect="commonmark", lines="lf"): a stdlib block scanner for Markdown, numbered on LF only.

It answers two questions per file, and only these: which lines are inside fenced code, and which lines start a
top-level heading (ATX or setext, outside every container). It models the containers list item, blockquote and HTML
block (CommonMark 0.31 start conditions 1-7). Where its model is not sure (tab indentation in a structural line, a
lone CR, setext under a container, an HTML block inside a container, a list nested in a blockquote or the reverse) it
returns status DIALECT-UNSURE and the caller abstains (no map rows for that file). Lines are text.split("\n"): U+2028,
U+0085 and the like stay inside a line (H-029's must-fix), CR before LF stays at the end of its line.
"""
import re

# SF2-2 case (a): no property beyond ASCII is read (re.ASCII on every pattern, ASCII strip, digit and lower)
WS = " \t\n\r\x0b\x0c"
DIGITS = "0123456789"
ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")

FENCE_OPEN = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$", re.ASCII)
ATX_OPEN = re.compile(r"^ {0,3}(#{1,6})(?=[ \t]|$)", re.ASCII)
REFDEF = re.compile(r"^ {0,3}\[[^\]]+\]:", re.ASCII)


class _Atx:
    """the ATX heading test in linear time (f3 D-4, security review: the old lazy regex was quadratic on long blank runs)"""
    @staticmethod
    def match(s):
        m = ATX_OPEN.match(s)
        if not m: return None
        rest = s[m.end():].rstrip(" \t")
        j = len(rest)
        while j > 0 and rest[j - 1] == "#": j -= 1
        if j == 0: rest = ""                                # only closing hashes
        elif rest[j - 1] in " \t": rest = rest[:j]           # a closing sequence needs a space before it
        return _AtxMatch(m.group(1), rest.strip(" \t"))


class _AtxMatch:
    def __init__(self, hashes, title): self._g = (None, hashes, title)

    def group(self, i): return self._g[i]


ATX = _Atx()
SETEXT = re.compile(r"^ {0,3}(=+|-+)[ \t]*$", re.ASCII)
THEMATIC = re.compile(r"^ {0,3}((?:\*[ \t]*){3,}|(?:-[ \t]*){3,}|(?:_[ \t]*){3,})$", re.ASCII)
LIST = re.compile(r"^( {0,3})([-+*]|\d{1,9}[.)])(?:( {1,4})(?=\S)|[ \t]*$)", re.ASCII)
QUOTE = re.compile(r"^ {0,3}> ?", re.ASCII)
BLOCK_TAGS = set("""address article aside base basefont blockquote body caption center col colgroup dd details dialog dir
div dl dt fieldset figcaption figure footer form frame frameset h1 h2 h3 h4 h5 h6 head header hr html iframe legend li
link main menu menuitem nav noframes ol optgroup option p param search section summary table tbody td tfoot th thead
title tr track ul""".split())
H1 = re.compile(r"^ {0,3}<(script|pre|style|textarea)(?:\s|>|$)", re.I | re.ASCII)
H1_END = re.compile(r"</(script|pre|style|textarea)>", re.I | re.ASCII)
H6 = re.compile(r"^ {0,3}</?([A-Za-z][A-Za-z0-9-]*)(?:\s|/?>|$)", re.ASCII)
ATTR = r"(?:\s+[A-Za-z_:][A-Za-z0-9_.:-]*(?:\s*=\s*(?:[^\s\"'=<>`]+|'[^']*'|\"[^\"]*\"))?)"
H7 = re.compile(r"^ {0,3}(?:<[A-Za-z][A-Za-z0-9-]*" + ATTR + r"*\s*/?>|</[A-Za-z][A-Za-z0-9-]*\s*>)[ \t]*$", re.ASCII)


def _html_start(s, in_para):
    """the CommonMark HTML block type of line s (or 0) and its end test"""
    if H1.match(s): return 1, lambda l: bool(H1_END.search(l))
    if re.match(r"^ {0,3}<!--", s, re.ASCII): return 2, lambda l: "-->" in l
    if re.match(r"^ {0,3}<\?", s, re.ASCII): return 3, lambda l: "?>" in l
    if re.match(r"^ {0,3}<![A-Za-z]", s, re.ASCII): return 4, lambda l: ">" in l
    if re.match(r"^ {0,3}<!\[CDATA\[", s, re.ASCII): return 5, lambda l: "]]>" in l
    m = H6.match(s)
    if m and m.group(1).translate(ASCII_LOWER) in BLOCK_TAGS: return 6, None
    if not in_para and H7.match(s) and not H1.match(s): return 7, None
    return 0, None


def md_blocks(text, dialect="commonmark", lines="lf"):
    if dialect != "commonmark" or lines != "lf":
        return {"status": "DIALECT-UNSURE", "reason": f"dialect {dialect} / lines {lines} not modelled",
                "fences": set(), "headings": []}
    L = text.split("\n")
    if re.search(r"\r(?!\n)", text, re.ASCII):
        return {"status": "DIALECT-UNSURE", "reason": "lone CR (CommonMark ends a line there)", "fences": set(), "headings": []}
    fences, heads = set(), []
    fence = None          # (char, length, container key) while inside a fence
    html = None           # (type, end test) while inside an HTML block
    lists = []            # stack of content indents of open list items
    para = False          # the previous line is paragraph text at top level (setext / lazy continuation)
    para_cont = False     # ... or inside a container
    unsure = None
    pstart = 0
    quote_para = False    # the previous line was paragraph text inside a blockquote
    for i, raw in enumerate(L):
        line = raw[:-1] if raw.endswith("\r") else raw
        lead = re.match(r"^[ \t]*", line, re.ASCII).group(0)
        if "\t" in lead and re.match(r"^[ \t]*(`{3}|~{3}|#|>|[-+*] |\d{1,9}[.)]|<)", line, re.ASCII):
            unsure = unsure or f"tab indentation on a structural line {i + 1}"
        q = 0; s = line
        while True:                                           # blockquote markers
            m = QUOTE.match(s)
            if not m: break
            q += 1; s = s[m.end():]
        if q and lists:
            unsure = unsure or f"blockquote inside a list item, line {i + 1}"
        blank = s.strip(WS) == ""
        if not q and quote_para and fence is None and html is None and not blank and not _interrupts(s):
            unsure = unsure or f"lazy blockquote continuation, line {i + 1}"
        if fence is None and html is None: quote_para = False
        if fence is not None:                                 # inside a fence
            fch, flen, fq, findent = fence
            if q < fq or (fq == 0 and lists and not blank and _indent(s) < findent and not q):
                fence = None                                  # the container ended: the fence ends with it
            else:
                fences.add(i)
                body = s[min(findent, _indent(s)):] if findent else s
                m = re.match(r"^ {0,3}(`+|~+)[ \t]*$", body, re.ASCII)
                if m and m.group(1)[0] == fch and len(m.group(1)) >= flen: fence = None
                continue
        if html is not None:
            typ, end = html
            if typ >= 6:
                if blank: html = None; para = para_cont = False; continue
                continue
            if end(s): html = None
            continue
        if blank:
            para = para_cont = False
            continue
        # list containers: pop items this line does not belong to (lazy paragraph lines are kept)
        ind = _indent(s)
        if not q:
            while lists and ind < lists[-1]:
                if para_cont and not _interrupts(s): break
                lists.pop()
        m = LIST.match(s[lists[-1]:] if (lists and not q and ind >= lists[-1]) else s) if not q else None
        base = lists[-1] if (lists and not q and ind >= lists[-1]) else 0
        if m and not q and not (para_cont or para) or (m and not q and m.group(2) in "-+*" and m.group(3)):
            if THEMATIC.match(s[base:]):
                m = None
        if m and not q:
            if para and not lists and (not m.group(3) or (m.group(2)[0] in DIGITS and m.group(2)[:-1] != "1")):
                m = None                                      # an empty item / non-1 ordered item cannot interrupt a paragraph
        if m and not q:
            content = base + len(m.group(0))
            if not m.group(3): content = base + len(m.group(1)) + len(m.group(2)) + 1
            lists.append(content)
            s_in = s[content:] if len(s) > content else ""
            container = True
        else:
            s_in = s[base:] if base else s
            container = bool(q or lists)
        if q and _indent(s) >= 4 or (not q and _indent(s_in) >= 4 and not (para or para_cont)):
            para = para_cont = False                          # indented code: no structure inside
            continue
        if not s_in.strip(WS):
            para = para_cont = False
            continue
        mf = FENCE_OPEN.match(s_in)
        if mf and not (mf.group(2)[0] == "`" and "`" in mf.group(3)):
            fences.add(i)
            fence = (mf.group(2)[0], len(mf.group(2)), q, base + len(mf.group(1)) if lists and not q else 0)
            para = para_cont = False
            continue
        typ, end = _html_start(s_in, para or para_cont)
        if typ:
            if container: unsure = unsure or f"HTML block inside a container, line {i + 1}"
            html = None if (typ <= 5 and end(s_in)) else (typ, end)
            para = para_cont = False
            continue
        ms = SETEXT.match(s_in)
        if ms and (para or para_cont):
            if container or para_cont: unsure = unsure or f"setext underline in a container, line {i + 1}"
            elif REFDEF.match(L[pstart]): unsure = unsure or f"setext under a link reference definition, line {i + 1}"
            else:
                heads.append((pstart, 2 if ms.group(1)[0] == "-" else 1, L[pstart].strip(WS)))
            para = para_cont = False
            continue
        if THEMATIC.match(s_in):
            para = para_cont = False
            continue
        ma = ATX.match(s_in)
        if ma:
            if not container: heads.append((i, len(ma.group(1)), (ma.group(2) or "").strip(WS)))
            para = para_cont = False
            continue
        if q:                                                 # a lazy continuation is not modelled for headings
            para_cont = True; para = False; quote_para = True
        elif container:
            para_cont = True; para = False
        else:
            if not para: pstart = i
            para = True; para_cont = False
    if unsure:
        return {"status": "DIALECT-UNSURE", "reason": unsure, "fences": fences, "headings": heads}
    return {"status": "OK", "reason": "", "fences": fences, "headings": heads}


def _indent(s):
    return len(s) - len(s.lstrip(" "))


def _interrupts(s):
    t = s.lstrip(" ")
    return bool(re.match(r"(`{3}|~{3}|#{1,6}(\s|$)|>|<)", t, re.ASCII)) or bool(THEMATIC.match(s))


def sections(text):
    """[(a, b, level, title)] 1-based LF line ranges of the top-level sections; None when DIALECT-UNSURE."""
    r = md_blocks(text)
    if r["status"] != "OK": return None
    n = len(text.split("\n"))
    hs = r["headings"]
    out = []
    for k, (h, lev, title) in enumerate(hs):
        b = hs[k + 1][0] if k + 1 < len(hs) else n
        out.append((h + 1, b, lev, title))
    return out
