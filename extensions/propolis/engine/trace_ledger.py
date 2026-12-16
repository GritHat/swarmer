"""propolis trace: the parity ledger (H-004 reformulated, criterion 1, 2, 9).

SOURCES are DERIVED, not sealed by hand: every id the source text states anywhere (tables AND prose) by its id
pattern, then checked against the count the source itself states. TRACE has one row per source id:
  id  source  criterion  mechanism  component  class  stage  default  cert  test  state_or_reason
class ∈ {L-id, L-rec, O, U, -}; stage ∈ {P0, P1, adapter, opt-in, oos, impossible, carried}; default ∈ {on, off}.
lint refuses: a dropped id, an unknown id, an empty test-and-reason, an unknown class, a U row that is active
(not opt-in/adapter/oos/impossible), an O or L-rec row on by default (no certificate), a derived count below the
stated count."""
import hashlib, json, re, sys
from pathlib import Path

# D-14 (N11), P1.0: the sources are arguments only; the shipped tree holds no path of the lab or of any machine
SOURCES = ("gap3", "gap1", "slice14", "plan", "closure", "acceptance", "contract")
FILES = {}


def set_sources(given):
    """given: {name: path} for the seven SOURCES -> None, or the list of what is missing (a name or a file)"""
    FILES.clear()
    miss = [f"--{k}" for k in SOURCES if not (given or {}).get(k)]
    if miss:
        return miss
    FILES.update({k: Path(given[k]) for k in SOURCES})
    bad = [str(p) for p in FILES.values() if not p.is_file()]
    return bad or None


COLS = ["id", "source", "criterion", "mechanism", "component", "class", "stage", "default", "cert", "test", "state"]
CLASSES = {"L-id", "L-rec", "O", "U", "-"}
STAGES = {"P0", "P1", "adapter", "opt-in", "oos", "impossible", "carried"}


def sec(t, start, end=None):
    t = t.split(start, 1)[1]
    return t.split(end, 1)[0] if end else t


def table(t, idrx):
    out = {}
    for l in t.split("\n"):
        m = re.match(r"^\|\s*(" + idrx + r")\s*\|(.*)\|\s*$", l)
        if m and m.group(1) not in out:
            out[m.group(1)] = [c.strip() for c in m.group(2).split("|")]
    return out


def klass(s):
    s = s.strip()
    for pat, k in ((r"^L-id", "L-id"), (r"^L-rec", "L-rec"), (r"^L/U|^U\b|^U ", "U"), (r"^L\b", "L-id"),
                   (r"^(external )?O", "O"), (r"^-+$|^—$", "-")):
        if re.match(pat, s):
            return k
    return "U" if "U" in s.split()[:1] else "-"


def stage_of(mech, comp, dep, k):
    low = " ".join((mech, comp, dep)).lower()
    if re.search(r"impossible|^none$", mech.lower()) or (mech.strip() in ("—", "none", "") and comp.strip() in ("none", "—")):
        return "impossible"
    if "adapter" in low and "api" in low or "adapters" in comp.lower():
        return "adapter"
    if k == "U":
        return "opt-in"
    if re.search(r"5\.3|\bs[123]\b|card|pipeline|convene|core", low) and "core (none)" not in low and "core (exists)" not in low:
        return "P1"
    return "P0"


def derive():
    """SOURCES: (source, id) from the whole texts, plus each source's stated count and where it is stated."""
    rd = lambda k: FILES[k].read_text(encoding="utf-8")
    g3 = rd("gap3"); g1 = rd("gap1")
    plan = rd("plan"); clo = rd("closure")
    acc = rd("acceptance"); s14 = rd("slice14")
    con = rd("contract")
    src = {}
    src["gap3"] = sorted(table(sec(g3, "## Appendix A."), r"\d+"), key=int)
    ids = set(re.findall(r"\bG(\d+)([a-z]?)\b", g1))
    fam_with_items = {n for n, l in ids if l}
    src["gap1"] = sorted({f"G{n}{l}" for n, l in ids if l} | {f"G{n}" for n, l in ids if not l and n not in fam_with_items},
                         key=lambda x: (int(re.match(r"G(\d+)", x).group(1)), x))
    src["plan"] = list(table(sec(plan, "## Appendix A."), r"[FN]\d+"))
    src["closure"] = sorted(set(re.findall(r"\b(F-(?:0[1-9]|10))\b", clo)))
    src["acc"] = list(table(acc, r"A\d+|A-reg|B\d+|B-reg|J\d+")) + sorted(set(re.findall(r"\b(K-(?:0[89]|1[0-2]))\b", acc)))
    src["slice14"] = sorted(set(re.findall(r"^\| *(R\d\d) ", s14, re.M)))
    src["user"] = sorted(set(re.findall(r"\b(U-[0-9a-f]{12})\b", con)))
    ext = (Path(__file__).resolve().parent.parent / "docs" / "en" / "PROPOLIS.md").read_text(encoding="utf-8")
    src["ext"] = sorted(set(re.findall(r"<!-- push:([a-z0-9-]+) -->", ext)))
    stated = {
        "gap3": (62, "gap-3 §2 unified catalog, Appendix A rows 1..62"),
        "gap1": (int(re.search(r"\((G1-G11), (\d+) items\)", g1).group(2)), "gap-1 l.2 «G1-G11, 24 items»"),
        "plan": (87, "PLAN «87-row function matrix» (contract criterion 1)"),
        "closure": (10, "CLOSURE F-01..F-10"),
        "acc": (10 + 14 + 7 + 5, "ACCEPTANCE A1-A9+A-reg, B1-B13+B-reg, J1-J7, K-08..K-12"),
        "slice14": (70, "slice 14 Appendix R01-R70"),
        "user": (4, "CONTRACT Inputs: 4 user decisions"),
        "ext": (2, "the pushes the extension itself ships (PROPOLIS.md push markers): coordinator block, brief line"),
    }
    return src, stated, {"g3": g3, "g1": g1, "plan": plan, "acc": acc, "s14": s14}


F_MAP = {  # slice 14 R42-R48 verdicts applied to F-01..F-10 (G-9)
    "F-01": ("VALID (R42)", "chooser core (B3)", "selftest G3-G6' byte-identical with O certificates frozen before choose"),
    "F-02": ("VALID, reclassified (R43): L on input; model reader needs an O cert except identity serving", "views bij rung", "A1 fresh-process decode + gap-4 O protocol"),
    "F-03": ("VALID (R44)", "LF byte-offset table", "B-reg L1/L2"),
    "F-04": ("VALID (R44): cost basis of output measurement", "measure", "recount of the 2 765 rows"),
    "F-05": ("VALID (R44): 2.38 B/token, bounds in bytes", "measure units (B3)", "readers.json re-measure"),
    "F-06": ("CHANGED (R45): L on content, U on output until K-10", "guard S2 (P1)", "N17/N19 + K-10 (class 5)"),
    "F-07": ("VALID (R46)", "hooks S1-S3 (P1, 5.3 key)", "p1 regression: absent key byte-identical (T-P1)"),
    "F-08": ("VALID (R46)", "edges (B1)", "B-reg"),
    "F-09": ("CHANGED (R47): class column + O test per row", "trace ledger", "trace --lint + mutants (this file)"),
    "F-10": ("CHANGED (R48): evals/ log, class output, key output_cert", "PROPOLIS_FORMATS", "check_shared.py + deviation list"),
}
USER = {"U-ba502923a762": "separate optional extension → extension.json, extensions --add propolis",
        "U-b6462a8183f6": "near-lossless measured on output → class column + gap-4 certificate gate (B3)",
        "U-2b1f6ffb8c2c": "at-source records where validated → pcodec registry (G-6)",
        "U-cb0474257454": "navigation kept current → find/show/check (B1 owns freshness)"}


def build():
    src, stated, T = derive()
    rows = []
    g3 = table(sec(T["g3"], "## Appendix A."), r"\d+")
    for i in src["gap3"]:
        c = g3[i]   # technique, class, mechanism, component, depends, test
        k = klass(c[1]); st = stage_of(c[2], c[3], c[4], k)
        rows.append([f"gap3:{i}", "gap-3", "1", c[2], c[3], k, st, "off" if k in ("O", "L-rec") or st != "P0" else "on",
                     "gap-4 O protocol (B3)" if k in ("O", "L-rec") else "round trip" if k == "L-id" else "-",
                     c[5] or "-", c[1][:80] if st in ("impossible", "opt-in", "adapter") else "native"])
    g1 = table(sec(T["g1"], "## Appendix A", "## Appendix B"), r"G\d+[a-z]?")
    for i in src["gap1"]:
        if i in g1:
            c = g1[i]   # item, mechanism, evidence, class, component, native
            k = klass(c[3].replace("O-authors", "O").replace("O by guarantee", "O"))
            nat = c[5].lower()
            st = "impossible" if nat.startswith("no") else "adapter" if "adapter" in nat else ("opt-in" if k == "U" else "P0")
            rows.append([f"gap1:{i}", "gap-1", "1", c[1], c[4], k, st, "off", "gap-4 O protocol (B3)" if k in ("O", "L-rec") else "-",
                         f"gap-4 tier for {i}", c[5][:80]])
        else:   # a prose-only id (G11): kept, with the reason
            rows.append([f"gap1:{i}", "gap-1", "1", "-", "-", "-", "oos", "off", "-", "",
                         "stated only in prose (gap-1 §2): not searched beyond the name; reopen with a search slice"])
    pl = table(sec(T["plan"], "## Appendix A."), r"[FN]\d+")
    for i in src["plan"]:
        c = pl[i]   # tool, function, mechanism, test, st
        stc = c[-1].strip().lower()[:1]
        rows.append([f"plan:{i}", "PLAN", "2", c[2], c[0], "L-id", {"n": "P0", "a": "adapter", "i": "impossible"}.get(stc, "carried"),
                     "off", "-", c[3] or "-", f"PLAN st={c[-1]}"])
    for i in src["closure"]:
        v, comp, test = F_MAP[i]
        rows.append([f"closure:{i}", "CLOSURE", "9", "-", comp, "-", "carried", "off", "-", test, v])
    ac = table(T["acc"], r"A\d+|A-reg|B\d+|B-reg|J\d+")
    for i in src["acc"]:
        c = ac.get(i, ["", "class 1-5 question", ""])
        rows.append([f"acc:{i}", "ACCEPTANCE", "9", c[0][:60], "B3" if i.startswith(("A", "K")) else "B1" if i.startswith("B") else "B2",
                     "-", "carried", "off", "-", (c[1] or "rerun on the propolis pin")[:90], "updated, not dropped"])
    s14 = table(T["s14"], r"R\d\d")
    for i in src["slice14"]:
        c = s14[i]   # item, earlier state, verdict, class, what changes
        k = klass(c[3].split("->")[-1].replace("O-candidate", "O").strip()) if c[3] not in ("-", "") else "-"
        rows.append([f"slice14:{i}", "slice 14", "9", c[0][:60], "per verdict", k,
                     "opt-in" if k == "U" else "carried", "off", "gap-4 O protocol (B3)" if k in ("O", "L-rec") else "-",
                     c[4][:80] or "-", c[2]])
    for i in src["user"]:
        rows.append([f"user:{i}", "CONTRACT", "2", USER.get(i, "-"), "propolis", "-", "carried", "off", "-", "T-P0 suite", "kept"])
    EXT = {  # what enabling the extension pushes, with its class and default (f3 D6, §1.2)
        "coordinator-block": ["the coordinator block in the 18 strategy skills (no navigation line: opt-in, PLAN_R4 §2)", "pblock",
                              "-", "P0", "on", "-", "install_neutral (block exact, <= 600 B); O1 observational uptake",
                              "on when the user enables the extension (extensions --add propolis)"],
        "brief-line": ["the find/show line added to briefs (an added clause: L-rec, gap-4 §3.1)", "coordinator block",
                       "L-rec", "opt-in", "off", "gap-4 tier P + T3a (class 5, user's yes)",
                       "the tier P + T3a design of f3 MEASUREMENT_PLAN §3", "added only when a crossroads U record asks for it"],
    }
    for i in src["ext"]:
        m, comp, k, stg, dflt, cert, test, why = EXT[i]
        rows.append([f"ext:{i}", "PROPOLIS.md", "3", m, comp, k, stg, dflt, cert, test, why])
    return src, stated, rows


def lint(src, stated, rows):
    ids = [f"{k}:{x}" for k, v in src.items() for x in v]
    have = {r[0]: r for r in rows}
    p = [f"dropped {i}" for i in ids if i not in have]
    p += [f"unknown id {i}" for i in have if i not in set(ids)]
    for i, r in have.items():
        d = dict(zip(COLS, r))
        if not d["test"].strip() and not d["state"].strip():
            p.append(f"no test or reason {i}")
        if d["class"] not in CLASSES or d["stage"] not in STAGES:
            p.append(f"bad class/stage {i}: {d['class']}/{d['stage']}")
        if d["class"] == "U" and d["stage"] not in ("opt-in", "adapter", "oos", "impossible", "carried"):
            p.append(f"U active {i}")
        if d["class"] in ("O", "L-rec") and d["default"] == "on":
            p.append(f"uncertified default-on {i}")
    p += [f"count {k}: derived {len(v)} < stated {stated[k][0]} ({stated[k][1]})" for k, v in src.items() if len(v) < stated[k][0]]
    return p


def tsv_esc(s):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import nav
    return nav.tsv_esc(s)


def render(src, rows):
    text = "# propolis trace; fields: " + ", ".join(COLS) + "\n" + "".join("\t".join(tsv_esc(x) for x in r) + "\n" for r in rows)
    srcs = "# propolis trace sources; fields: source, id\n" + "".join(f"{k}\t{tsv_esc(x)}\n" for k, v in src.items() for x in v)
    return text, srcs


def cli(rest, state=None):
    """trace --gap3 F --gap1 F --slice14 F --plan F --closure F --acceptance F --contract F [--out D] [--lint]:
    every source is an argument; without --out nothing is written (state is not used to find any source)"""
    given, out = {}, None
    i = 0
    while i < len(rest):
        o = rest[i]
        if o == "--lint":
            i += 1; continue
        if not o.startswith("--") or i + 1 >= len(rest) or (o[2:] not in SOURCES and o != "--out"):
            print("USAGE trace " + " ".join(f"--{k} FILE" for k in SOURCES) + " [--out DIR] [--lint]", file=sys.stderr)
            return 2
        if o == "--out": out = Path(rest[i + 1])
        else: given[o[2:]] = rest[i + 1]
        i += 2
    miss = set_sources(given)
    if miss:
        print("SOURCES-MISSING " + "; ".join(miss[:3]), file=sys.stderr); return 2
    src, stated, rows = build()
    text, srcs = render(src, rows)
    if out:
        out.mkdir(parents=True, exist_ok=True)
        (out / "TRACE.tsv").write_text(text, encoding="utf-8")
        (out / "SOURCES.tsv").write_text(srcs, encoding="utf-8")
    for k, v in src.items():
        print(f"{k:8} derived {len(v):3} stated {stated[k][0]:3} ({stated[k][1]})")
    pr = lint(src, stated, rows)
    print(f"rows {len(rows)} sha256 {hashlib.sha256(text.encode()).hexdigest()[:16]} problems {len(pr)}")
    for x in pr[:20]:
        print("  " + x)
    return 0 if not pr else 1
