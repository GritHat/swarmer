"""swarmer-ecc: DISPOSITIONS.tsv (SELECTION Appendix A.3), generated; only data/CROSSWALK.tsv is written by hand.

Sources: gap-3 Appendix A (61 rows), gap-5 Appendix A + UNITS.tsv (41), gap-6 UNITS.tsv (24), the crosswalk (48), the
never-adopt list (12, gap-3 §5) and one row per entry of the pin's MANIFEST.tsv (+ hook commands and MCP servers).
The path and precedence of the bridge are derived by one written rule (route_rule), never typed per row.
"""
from __future__ import annotations
import re
from pathlib import Path
import ecc_util as U

HEADER = ["item", "source", "source_sha256", "ecc_pin", "component", "disposition", "original_disposition", "class",
          "default", "path", "precedence", "ecc_absent", "ecc_partial", "ecc_other_version", "test",
          "fallback_no_propolis", "owner", "evidence"]
COMPONENTS = {"core-5.3", "crossroads", "propolis", "swarmer-ecc", "portfolio", "adapter", "rejected"}
DISPOSITIONS = {"native", "adapter", "bridge", "rejected"}
CLASSES = {"L", "U", "E", "X?"}
GAP3_COMP = {"CORE": "core-5.3", "CORE+": "core-5.3", "XR": "crossroads", "PR": "propolis", "ECC": "swarmer-ecc",
             "PF": "portfolio", "AD": "adapter", "RJ": "rejected", "none": "core-5.3", "—": "rejected"}
# criterion 9: copied from f1/c8a1a14fc669 Appendix A (fallbacks of the 14 PR rows)
FALLBACK = {
    "A08": "gap-4 protocol.py as a convening script; admission by an owner U record; rollback by --supersedes",
    "E23": "gap-4 protocol.py arms; admission by an owner U record", "A05": "local cards (generate.py:12) by U record",
    "A04": "off; a sealed LESSON line only as a named input path@sha256 behind the seal check",
    "E20": "off; lessons only as sealed named inputs", "E02": "ecc find in swarmer-ecc and crossroads show",
    "E09": "ecc find in swarmer-ecc and crossroads show", "E14": "packs as E02; no path selection without B3",
    "A03": "emitted by swarmer-ecc and portfolio themselves", "E21": "crossroads show, brief and derive",
    "E31": "crossroads views", "E22": "none: status.md (PREAMBLE:57)", "A10": "none: the core coordinator text",
    "A09": "none: gap-4's script as is"}
BOTH_KINDS = {"agent", "command", "legacy-shim", "skill", "rule", "context"}
STATE_TEXT = {
    "native": ("native", "native", "native"),
    "both": ("native only", "native; ecc where its module is installed",
             "native; ecc once the rows are regenerated from that version's MANIFEST, else native only"),
    "ecc": ("unavailable: shown with the official install command", "ecc if its module is installed, else unavailable (shown)",
            "ecc after regeneration and the compatibility rerun, else unavailable (shown)")}


class Research:
    """f4_18 (AMENDMENT_26): one research report as the extension ships it (data/research/*.lines.tsv): the text holds
    the lines the ledger reads, at their line numbers in the source file, every other line empty; sha256 is the source
    file's own (data/RESEARCH_PROVENANCE.tsv), so the rows, their `gap-3.md:N` evidence and their source_sha256 are the
    ones the full file gives."""

    def __init__(self, text: str, sha256: str):
        self.text = text; self.sha256 = sha256


def shipped_research(data) -> tuple:
    """(gap-3, gap-5, gap-5 units, gap-6 units) from the extension's own data folder: the two reports as Research, the
    two UNITS.tsv as the paths of their byte copies. A provenance row that is missing or names another form raises
    ValueError (the run-time allow-list pins the bytes of every file read here)."""
    data = Path(data); prov = {r["source"]: r for r in U.read_tsv(data / "RESEARCH_PROVENANCE.tsv")}
    out = []
    for src, form in (("f1/gap-3.md", "lines"), ("f1/gap-5.md", "lines"), ("f1/gap-5/UNITS.tsv", "copy"),
                      ("f1/gap-6/UNITS.tsv", "copy")):
        r = prov.get(src)
        if r is None or r["form"] != form:
            raise ValueError(f"RESEARCH_PROVENANCE.tsv: no {form} row for {src}")
        if form == "copy":
            out.append(data / r["shipped"]); continue
        lines = {}
        for x in U.read_tsv(data / r["shipped"]):
            lines[int(x["line"])] = x["text"]
        out.append(Research("\n".join(lines.get(n, "") for n in range(1, max(lines) + 1)), r["source_sha256"]))
    return tuple(out)


def _text_sha(src) -> tuple:
    """The text and the sha256 of a research report: a file (--research DIR) or the shipped Research."""
    if isinstance(src, Research):
        return src.text, src.sha256
    return Path(src).read_text(encoding="utf-8"), U.sha256_file(src)


def parse_md_table_rows(text: str, idre: str) -> list[tuple[int, list[str]]]:
    out = []
    for n, line in enumerate(text.split("\n"), 1):
        if re.match(rf"^\| ({idre}) \|", line):
            out.append((n, [c.strip() for c in line.strip().strip("|").split(" | ")]))
    return out


def map_component(txt: str) -> str:
    tok = re.split(r"[ ,/(+]", txt.strip())[0]
    return GAP3_COMP.get(tok, "core-5.3")


def map_class(txt: str, comp: str) -> str:
    t = txt.strip()
    if comp == "rejected" or t in ("—", "-", ""):
        return "L"
    if re.match(r"^(text sha-equal; )?U|^relay O-cand|^O-cand|^U ", t) or t.startswith("U") or "; U" in t[:20]:
        return "U"
    if t.startswith("X?"):
        return "X?"
    return "L"


def route_rule(disposition: str, kind: str = "", rel: str = "") -> tuple[str, str]:
    """The bridge's path and precedence. Rejected and native-only forms: native. An ECC-only form (bridge, adapter):
    ecc. A native form of an ECC entry point the user can call in an installed ECC (agent, command, skill, rule,
    context) or a family whose relation is EQ/EXT to one: both, native first."""
    if disposition in ("bridge", "adapter"):
        return "ecc", "none"
    if disposition == "native" and (kind in BOTH_KINDS or kind == "family-entrypoint"):
        return "both", "native-first"
    return "native", "none"


# f4_19 (AMENDMENT_29 item 8, U-c2f25e855aea, B23-LLM in data/MERGE_DECISIONS.tsv): ECC's src/llm (24 files at 4adeee67)
# is kept through swarmer's provider layer, which is not built in swarmer-ecc 1.0: an adapter, class X?, off; before,
# the E34 rule rejected it and `route` said «rejected natively»
PROVIDER_LAYER = "src/llm/"
PROVIDER_LAYER_WHY = ("kept through swarmer's provider layer (B23-LLM, U-c2f25e855aea), not built in swarmer-ecc 1.0; "
                      "off until then")


def row(item, source, ssha, pin, comp, disp, orig, cls, path, prec, test, fb, owner, ev):
    a, p, o = STATE_TEXT[path]
    return {"item": item, "source": source, "source_sha256": ssha, "ecc_pin": pin, "component": comp,
            "disposition": disp, "original_disposition": orig, "class": cls,
            "default": "on" if cls == "L" and disp == "native" else "off", "path": path, "precedence": prec,
            "ecc_absent": a, "ecc_partial": p, "ecc_other_version": o, "test": test, "fallback_no_propolis": fb,
            "owner": owner, "evidence": ev}


ENTRY_FAMILIES = {"E01", "E02", "E03", "E06", "E08", "E09", "E10", "E13", "E14", "E15"}


def anchor_of(base: str, na_anchor: dict):
    """f4_2 D8 (2): a never-adopt anchor is a MANIFEST path or a folder (a trailing «/»)."""
    if base in na_anchor:
        return na_anchor[base]
    return next((r for a, r in na_anchor.items() if a.endswith("/") and base.startswith(a)), None)


COMMANDS_DIR = re.compile(r"(?:^|.*/)commands/((?:[A-Za-z0-9._-]+/)*[A-Za-z0-9._-]+)\.md")   # f4_4 K-029: subfolders too
DOCS_COPY = re.compile(r"docs/[^/]+/commands/")


def entry_name(item: str):
    """f4_2 D8 (1): the ECC item name of an entry in any commands folder (commands/, .opencode/commands/,
    pi/core/commands/, …). r2 (N12, D9): a docs/<lang>/commands/ copy inherits too, so that no translated text of an
    E07 or code-running command is on by default; to undo, restore «and not DOCS_COPY.match(item)»."""
    m = COMMANDS_DIR.fullmatch(item)
    return m.group(1).replace("/", ":") if m else None     # f4_4 K-029: commands/sub/x.md is «sub:x», as the harness namespaces it


# f4_3 K-014 (criterion 10, V2 §2.1): the two written rules of data/ENTRY_FAMILY.tsv live here, in the engine, and run
# at every pin (`ecc ledger`), so that a new E07 or code-running command at another pin comes out off and is named.
E07_NAMES = re.compile(r"pr|prp-.*|epic-.*|token-card|astra-review|hookify.*|loop-start|instinct-import", re.ASCII)
FENCE = re.compile(r"```[^\n]*\n(.*?)```", re.S)
TILDE = re.compile(r"~~~[^\n]*\n(.*?)(?:~~~|\Z)", re.S)
INDENTED = re.compile(r"(?:\A|\n[ \t]*\n)((?:(?:[ ]{4}|\t)[^\n]*(?:\n|\Z))+)")
BANG = re.compile(r"(?:^|[ \t])!`([^`]+)`", re.M)    # f4_4 K-029 (V2 Q4b): a newline inside, as the harness allows
BANG_FENCE = re.compile(r"(?:```|~~~)[ \t]*!")   # f4_4 K-029 (V2 Q4a): a ```! fence, run by the harness
# f4_5 K-035 (AMENDMENT_6 H-035 D1, the user's «1. (a)»): a fence tagged as shell fails closed, whatever tool names its
# code runs (go, cargo, make, gradlew included). The tag is the first word of the info string, any case, after an
# optional «{.» or «language-»; the fence line may be indented or quoted (over-reporting is the safe side).
SHELL_TAGS = {"sh", "bash", "zsh", "shell", "console", "terminal", "shell-session", "shellsession", "sh-session",
              "bash-session", "zsh-session", "ksh", "mksh", "fish", "csh", "tcsh", "dash", "ash", "nu", "nushell", "xonsh",
              "elvish", "pwsh", "powershell", "posh", "ps", "ps1", "psm1", "pwsh-session", "ps1con", "cmd", "bat",
              "batch", "dos", "doscon", "bats", "shellscript", "shell-script"}
# debugger f4_5 F10 (B01, B02): the fence line may also sit in a list item («- », «* », «+ », «1. », «1) », nested, with
# quotes), and a «{…}» attribute block is read class by class («{#id .bash}», «{.python .bash}»); a tag is shell when it,
# or it without trailing digits («bash2»), is in SHELL_TAGS.
SHELL_FENCE = re.compile(r"^(?:[ \t>]|[-*+][ \t]|\d{1,9}[.)][ \t])*(?:`{3,}|~{3,})[ \t]*(?:\{([^}\n]*)\}|(?:language-)?([A-Za-z0-9_+.-]+))", re.M)


def shell_fence(t: str):
    """f4_5 K-035: the first shell tag of a fence line in t, or None."""
    for m in SHELL_FENCE.finditer(t):
        tags = re.findall(r"(?:^|[ \t])\.?([A-Za-z0-9_+-][A-Za-z0-9_+.-]*)", m.group(1)) if m.group(1) is not None else [m.group(2)]
        for tag in tags:
            tag = tag.lower().rstrip(".")
            if tag in SHELL_TAGS or tag.rstrip("0123456789") in SHELL_TAGS - {""}:
                return tag
    return None
ALLOWED = re.compile(r"(?im)^allowed[-_]?tools\s*:([^\n]*(?:\n(?:[ \t]+|-)[^\n]*)*)")   # a YAML list on the next lines too
CODE = re.compile(r"(^|[\s;&|(`$])(node|npx|npm|pnpm|bunx|bun|uvx|deno|python3?|bash|sh|claude\s+-p"
                  r"|git\s+(push|commit|clone|pull)|gh\s+pr|curl|docker)\b", re.M)


def code_blocks(t: str) -> list:
    """debugger f4_3 D1 (K14 2-5): the code forms a command can carry: ``` and ~~~ fences, indented blocks, and the
    harness's `!`…`` inline commands (which Claude Code runs before the model sees the text)."""
    return FENCE.findall(t) + TILDE.findall(t) + _line_fences(t) + INDENTED.findall(t) + BANG.findall(t)


def _line_fences(t: str) -> list:
    """debugger f4_4 F8 (P9): fences read by line, as Markdown pairs them (FENCE pairs ``` by order, so a stray ``` in
    prose or a ````markdown wrapper shifts the pairing and hides the next block); added to FENCE, so only more is seen.
    A fence-like line nested in a block (```bash inside ```text) is not read as code: its label invokes nothing."""
    out, cur, ch, n = [], None, "", 0
    for line in t.splitlines():
        m = re.match(r" {0,3}(`{3,}|~{3,})", line)
        if cur is None:
            if m:
                cur, ch, n = [], m.group(1)[0], len(m.group(1))
        elif m and m.group(1)[0] == ch and len(m.group(1)) >= n and not line.strip().strip(ch):
            out.append("\n".join(cur)); cur = None
        elif not m:
            cur.append(line)
    if cur is not None:
        out.append("\n".join(cur))
    return out


# architetto f4_3 R3 F1b (DEFECTS D1 «same class, not fixed»): an inline !`…` is run by the harness before the model
# reads the file, so it is never-adopt-10 whatever the runner (no word list). Part (b), a shell-tagged fence whatever its
# contents, was measured and not adopted then (25 commands at 4adeee67, past that round's sealed bound); f4_5 adopts it
# (K-035, AMENDMENT_6 D1: SHELL_FENCE above, rule «fence sh»).


def bash_rights(t: str) -> bool:
    """debugger f4_3 D1 (K14 5, census skill-create): a front matter whose allowed-tools grants Bash, bare or Bash(…)."""
    fm = t[3:t.find("\n---", 3)] if t.startswith("---") and t.find("\n---", 3) > 0 else ""
    return any(re.search(r"\bBash\b", m) for m in ALLOWED.findall(fm))


EF_HEAD = ["name", "family", "never_adopt", "rule", "evidence"]


def derive_entry_family(manifest_rows, read) -> list[dict]:
    """ENTRY_FAMILY rows of one pin: E07 by name (gap-3.md:354), never-adopt #10 by rule CODE (a fenced block that
    invokes an interpreter, a package runner, a shell, `claude -p`, git push/commit/clone/pull, `gh pr`, curl or
    docker). `read(path)` gives the pin's bytes, checked here against MANIFEST's sha256."""
    rows = []
    for r in manifest_rows:
        p = r["path"]
        if not re.fullmatch(r"commands/(?:[A-Za-z0-9._-]+/)*[A-Za-z0-9._-]+\.md", p):     # f4_4 K-029: subfolders
            continue
        b = read(p)
        if U.sha256_bytes(b) != r["sha256"]:
            raise ValueError(f"{p}: not the pin's bytes")
        stem = p[len("commands/"):-3].replace("/", ":")
        t = b.decode("utf-8-sig", "replace")       # f4_4 K-029 (V2 Q5a): front matter after a UTF-8 BOM
        if E07_NAMES.fullmatch(stem):
            rows.append({"name": stem, "family": "E07", "never_adopt": "4" if stem == "instinct-import" else "",
                         "rule": "E07 names", "evidence": f"gap-3.md:354; {p}"})
        elif any(CODE.search(x) for x in code_blocks(t)):
            rows.append({"name": stem, "family": "never-adopt-10", "never_adopt": "",
                         "rule": "CODE", "evidence": f"gap-3.md:300 (#10); {p}"})
        elif BANG.search(t):     # architetto F1b (a): any inline !`…`, fail closed
            rows.append({"name": stem, "family": "never-adopt-10", "never_adopt": "",
                         "rule": "inline !`", "evidence": f"gap-3.md:300 (#10); {p}"})
        elif BANG_FENCE.search(t):     # f4_4 K-029: a ```! fence whatever its contents, fail closed
            rows.append({"name": stem, "family": "never-adopt-10", "never_adopt": "",
                         "rule": "fence !", "evidence": f"gap-3.md:300 (#10); {p}"})
        elif bash_rights(t):     # debugger D1: Bash rights, fail closed
            rows.append({"name": stem, "family": "never-adopt-10", "never_adopt": "",
                         "rule": "allowed-tools Bash", "evidence": f"gap-3.md:300 (#10); {p}"})
        elif shell_fence(t):     # f4_5 K-035 (AMENDMENT_6 D1): a shell-tagged fence whatever its code, fail closed (last, so
            # the 47 older rows keep their rule)
            rows.append({"name": stem, "family": "never-adopt-10", "never_adopt": "",
                         "rule": "fence sh", "evidence": f"gap-3.md:300 (#10); {p}"})
    rows.sort(key=lambda x: x["name"].encode())
    return rows


def family_union(shipped, derived):
    """(the rows build and check apply, the findings): the union, and ENTRY-FAMILY-NEW for each derived name the
    shipped table lacks (the table then needs its update; meanwhile the derived row applies, so the entry is off)."""
    by = {r["name"]: r for r in shipped or []}
    new = [r for r in derived or [] if r["name"] not in by]
    for r in new:
        by[r["name"]] = r
    return [by[k] for k in sorted(by, key=str.encode)], [f"ENTRY-FAMILY-NEW {r['name']} ({r['rule']}; {r['evidence']})" for r in new]


def build(gap3_md, gap5_md, gap5_units, gap6_units, crosswalk, never_adopt, manifest_tsv, pin_json, features,
          entry_family=None):
    g3t, g3s = _text_sha(gap3_md)       # f4_18: a file of --research DIR, or the shipped lines (Research)
    g5t, g5s = _text_sha(gap5_md)
    pin = __import__("json").loads(Path(pin_json).read_text(encoding="utf-8"))
    commit = pin["commit"]; msha = pin["manifest_sha256"]
    na = U.read_tsv(never_adopt)
    na_by_g3 = {}
    for r in na:
        na_by_g3.setdefault(r["gap3"], []).append(r)
    na_anchor = {a: r for r in na for a in r["anchors"].split(",")}
    ef = {r["name"]: r for r in entry_family} if entry_family else {}
    rows, fam = [], {}
    for n, c in parse_md_table_rows(g3t, r"E\d\d|A\d\d|C\d\d"):
        gid = c[0]
        if gid.startswith("E"):
            rel, cls_t, native, comp_t, test = c[3], c[5], c[6], c[7], c[9]
        else:
            rel, cls_t, native, comp_t, test = c[2], c[4], c[5], c[6], c[8]
        comp = map_component(comp_t); cls = map_class(cls_t, comp)
        disp = "rejected" if comp == "rejected" else ("adapter" if comp == "adapter" else
                                                      ("bridge" if rel.startswith("MISS") and comp == "swarmer-ecc" and
                                                       ("read-only" in native or "the user installs" in native) else "native"))
        kind = "family-entrypoint" if gid in ENTRY_FAMILIES else ""
        path, prec = route_rule(disp, kind)
        orig = ";".join(f"never-adopt#{r['n']}" for r in na_by_g3.get(gid, [])) or rel
        fb = FALLBACK.get(gid, "") if ("PR" in comp_t or gid in FALLBACK) else "not needed"
        if comp == "propolis" and not fb:
            fb = ""
        fam[gid] = {"comp": comp, "disp": disp, "cls": cls}
        rows.append(row(gid, "gap-3", g3s, "", comp, disp, orig, cls, path, prec, test[:120], fb or "not needed",
                        "user" if disp != "native" or cls != "L" else "arbiter", f"gap-3.md:{n}"))
    # the 12 never-adopt originals of gap-3 §5, each its own row (their native forms are the E/A rows above)
    sec5 = g3t.index("## 5. Never adopt")
    for r in na:
        ln = g3t[:sec5].count("\n") + 1 + next(i for i, l in enumerate(g3t[sec5:].split("\n")) if l.startswith(f"{r['n']}. "))
        rows.append(row(f"never-adopt-{int(r['n']):02d}", "gap-3", g3s, "", "rejected", "rejected", "never-adopt", "L",
                        "native", "none", "the bridge reports it when the user's install brings it", "not needed",
                        "user", f"gap-3.md:{ln}; anchors {r['anchors']}"))
    # gap-5: 41 rows (32 units + 9 test families); home column → component
    home = {c[0]: (n, c) for n, c in parse_md_table_rows(g5t, r"[AB]\d+-[A-Z0-9]+")}
    cw = {r["unit"]: r for r in U.read_tsv(crosswalk)}
    for u in U.read_tsv(gap5_units):
        uid = u["unit"]
        if uid.startswith("T-"):
            g = re.search(r"E\d\d", uid).group(0); link = f"cites {g}"
        else:
            g = cw.get(uid, {}).get("gap3", ""); link = f"crosswalk {g}" if g else "no link"
        n, c = home.get(uid, (0, None))
        comp = map_component(c[6]) if c else fam.get(g, {}).get("comp", "core-5.3")
        f = fam.get(g, {"disp": "native", "cls": "L"})
        disp = "rejected" if comp == "rejected" else ("adapter" if comp == "adapter" else f["disp"] if f["disp"] != "rejected" else "native")
        cls = map_class(c[5], comp) if c else f["cls"]
        path, prec = route_rule(disp)
        rows.append(row(uid, "gap-5", g5s, "", comp, disp, link, cls, path, prec, (c[7] if c else "as family")[:120],
                        FALLBACK.get(g, "not needed") if comp == "propolis" else "not needed",
                        "user" if disp != "native" else "arbiter", f"gap-5.md:{n}" if n else f"gap-5/UNITS.tsv {g}"))
    g6s = U.sha256_file(gap6_units)
    for u in U.read_tsv(gap6_units):
        uid = u["unit"]; cites = re.findall(r"[EAC]\d\d", u["component"])
        g = cites[0] if cites else cw.get(uid, {}).get("gap3", "")
        oos = "OOS" in u["dispositions"] and "MAPPED" not in u["dispositions"] or "out of scope" in u["component"]
        comp = "rejected" if oos else map_component(u["component"].replace("E23/E26", "CORE"))
        f = fam.get(g, {"disp": "native", "cls": "L"})
        disp = "rejected" if comp == "rejected" else ("adapter" if comp == "adapter" else "native")
        path, prec = route_rule(disp)
        rows.append(row(uid, "gap-6", g6s, "", comp, disp, ("out of scope; " if oos else "") + (f"cites {g}" if cites else f"crosswalk {g}"),
                        f["cls"] if disp == "native" else "L", path, prec, "as " + g, "not needed", "arbiter",
                        f"gap-6/UNITS.tsv {uid}"))
    # one row per ECC entry of the pin in use (K8)
    for f in features:
        item = f["item"]; base = item.split("#", 1)[0]; famid = f["family"]
        fr = fam.get(famid, {"comp": "swarmer-ecc", "disp": "native", "cls": "L"})
        nv = anchor_of(base, na_anchor)     # f4_2 D8 (2): the «#» parts of an anchored hook file too
        if base == "mcp-configs/mcp-servers.json" and "#" in item:
            nv = None   # one server: the user's own pinned install through the bridge (N4 table); the file is #7
            disp, comp = "bridge", "swarmer-ecc"
            orig = "as E27; the configuration file as is stays rejected (gap-3 §5 item 7)"
            path, prec = route_rule(disp)
            rows.append(row(item, f"manifest@{commit[:12]}", msha, commit, comp, disp, orig, "L", path, prec,
                            "N4 table: pinned version, integrity, tokens; the user installs", "not needed", "user",
                            f"E27 mcp; runner {f.get('runner')}; pinned {f.get('pinned')}"))
            continue
        en = entry_name(item); er = ef.get(en) if en else None
        if nv:
            disp, comp, orig = "rejected", "rejected", f"never-adopt#{nv['n']}"
        elif er and er["never_adopt"]:      # f4_2 D8 (1): an entry naming a never-adopt item
            disp, comp, orig = "rejected", "rejected", f"never-adopt#{er['never_adopt']}; entry {en} ({er['family']})"
        elif er:                            # f4_2 D8 (1): rejected for the agent path, a bridge for the user, off
            disp, comp, orig = "bridge", "swarmer-ecc", f"as {er['family']}; entry {en}: the user runs it in ECC"
        elif base.startswith(PROVIDER_LAYER):       # f4_19 (AMENDMENT_29 item 8): B23-LLM's ruling, not E34's rejection
            disp, comp, orig = "adapter", "adapter", f"as {famid}; " + PROVIDER_LAYER_WHY
        elif fr["disp"] == "rejected" or famid in ("E12", "E34"):
            disp, comp, orig = "rejected", "rejected", f"as {famid}"
        elif f["executes"] == "y":
            disp, comp, orig = "bridge", "swarmer-ecc", f"as {famid}; runs only inside an installed ECC"
        else:
            disp, comp, orig = (fr["disp"], fr["comp"], f"as {famid}")
        if disp == "native" and comp == "rejected":
            disp = "rejected"
        path, prec = route_rule(disp, f["kind"] if not er else "")
        cls = "L" if disp == "rejected" else "X?" if orig.endswith(PROVIDER_LAYER_WHY) else fr["cls"]
        test = "MANIFEST sha256 at the pin; ledger check" + ("; ENTRY_FAMILY.tsv" if er else "")
        fbk = "E17 check (ecc gate)" if nv and nv["gap3"] == "E17" else None
        r_ = row(item, f"manifest@{commit[:12]}", msha, commit, comp, disp, orig, cls, path, prec, test,
                 fbk or (FALLBACK.get(famid, "not needed") if fr["comp"] == "propolis" else "not needed"),
                 "user" if disp in ("bridge", "adapter") or nv or er else "arbiter",
                 f"{famid} {f['kind']}" + (f"; gap-3 §5 #{nv['n']}" if nv else "") +
                 (f"; gap-3 §5 #{er['never_adopt']}" if er and er["never_adopt"] else ""))
        if er and disp == "bridge":
            r_["default"] = "off"
        rows.append(r_)
    rows.sort(key=lambda r: (r["source"].encode(), r["item"].encode()))
    return rows


def merge(rows: list[dict], other: list[dict], decisions: list[dict], pin: str) -> tuple[list[dict], list[dict]]:
    """f4_2 AT-035-9 (K-035-5, K-038-8): one ledger. `other` is a branch's own DISPOSITIONS rows (portfolio's 27);
    `decisions` (data/MERGE_DECISIONS.tsv) rule every shared (source, item) key by naming the row that stands, and
    every non-vocabulary cell is mapped by a written rule, never silently. Returns (rows, log)."""
    by = {(r["source"], r["item"]): r for r in rows}
    dec = {(d["source"], d["item"]): d for d in decisions}
    log = []
    for o in other:
        o = dict(o)
        if o["source"] == "ecc":                       # portfolio names ECC entries `ecc`; A.3 names them by the pin
            o["source"] = f"manifest@{pin[:12]}"
        if o.get("default") not in ("on", "off"):      # «on (recorded); use off», «pilot only», «off until 5.3», …
            log.append({"key": f"{o['source']} {o['item']}", "change": f"default {o.get('default')!r} -> off"})
            o["default"] = "off"
        k = (o["source"], o["item"])
        mine = by.get(k)
        if mine is None:
            o.setdefault("ecc_absent", "native"); o.setdefault("ecc_partial", "native"); o.setdefault("ecc_other_version", "native")
            by[k] = {h: o.get(h, "") for h in HEADER}
            if not by[k]["evidence"]:
                by[k]["evidence"] = "portfolio DISPOSITIONS.portfolio.tsv"
            log.append({"key": f"{k[0]} {k[1]}", "change": "added from portfolio"}); continue
        same = all(mine.get(c) == o.get(c) for c in ("component", "disposition", "class", "default", "path", "precedence"))
        d = dec.get(k)
        if d is None and not same:
            raise ValueError(f"MERGE-UNDECIDED {k[0]} {k[1]}: {mine['component']}/{mine['disposition']} vs "
                             f"{o['component']}/{o['disposition']}")
        stand = d["stands"] if d else "both-equal"
        if stand == "portfolio":
            new = {h: o.get(h, mine.get(h, "")) for h in HEADER}
        elif stand in ("swarmer-ecc", "both-equal"):
            new = dict(mine)
        else:                                           # an explicit ruling: component/disposition/class/default
            comp, disp, cls, dflt, path_, prec_ = stand.split("/")
            new = dict(mine, component=comp, disposition=disp, **{"class": cls, "default": dflt})
            new["path"], new["precedence"] = path_, prec_
            a_, p_, ov = STATE_TEXT[new["path"]]; new.update(ecc_absent=a_, ecc_partial=p_, ecc_other_version=ov)
        if d:
            new["evidence"] = (mine["evidence"] + "; " if mine["evidence"] else "") + f"merge: {d['why']}"
        by[k] = new
        log.append({"key": f"{k[0]} {k[1]}", "change": f"shared key: {stand}"})
    out = sorted(by.values(), key=lambda r: (r["source"].encode(), r["item"].encode()))
    return out, log


def expected_items(gap3_md, gap5_units, gap6_units, features) -> set:
    g3 = {c[0] for _, c in parse_md_table_rows(_text_sha(gap3_md)[0], r"E\d\d|A\d\d|C\d\d")}
    out = {("gap-3", x) for x in g3} | {("gap-3", f"never-adopt-{i:02d}") for i in range(1, 13)}
    out |= {("gap-5", u["unit"]) for u in U.read_tsv(gap5_units)}
    out |= {("gap-6", u["unit"]) for u in U.read_tsv(gap6_units)}
    return out


def check(rows: list[dict], expected: set, manifest_paths: set, never_adopt: list[dict], crosswalk: list[dict],
          gap3_ids: set, entry_family=None) -> list[str]:
    """The refusals of SELECTION Appendix A.3, plus C-04's (a propolis row with no fallback; a crosswalk row that
    does not resolve) and E35's (an unclassified ECC entry)."""
    f = []
    seen = {}
    for r in rows:
        seen.setdefault((r["source"], r["item"]), []).append(r)
    ecc_sources = {r["source"] for r in rows if r["source"].startswith("manifest@")}
    for k in sorted(expected - set(seen)):
        f.append(f"MISSING-ROW {k[0]} {k[1]}")
    for src in ecc_sources:
        have = {it.split("#", 1)[0] for (s, it) in seen if s == src}
        for p in sorted(manifest_paths - have):
            f.append(f"MISSING-ROW {src} {p}")
    for k, v in sorted(seen.items()):
        if len(v) != 1:
            f.append(f"DUPLICATE {k[0]} {k[1]} x{len(v)}")
    na_items = {}
    for r in never_adopt:
        for a in r["anchors"].split(","):
            na_items[a] = r["n"]
    na_rows = {a: r for r in never_adopt for a in r["anchors"].split(",")}
    fam_rej = {r["item"] for r in rows if r["source"] == "gap-3" and r["disposition"] == "rejected"}
    ef = {r["name"]: r for r in entry_family} if entry_family else {}
    PTR = re.compile(r"(?:[A-Za-z0-9][A-Za-z0-9._-]*(?:/[A-Za-z0-9][A-Za-z0-9._-]*)*|!unparsable)", re.ASCII)
    for r in rows:
        key = f"{r['source']} {r['item']}"
        if r["component"] not in COMPONENTS or r["disposition"] not in DISPOSITIONS or r["class"] not in CLASSES:
            f.append(f"VOCABULARY {key}")
        if r["class"] in ("U", "E", "X?") and r["default"] == "on":
            f.append(f"UNCERTIFIED-ON {key}")
        if r["path"] == "both" and r["precedence"] not in ("native-first", "ecc-first"):
            f.append(f"BOTH-WITHOUT-PRECEDENCE {key}")
        if r["path"] not in ("native", "ecc", "both"):
            f.append(f"VOCABULARY-PATH {key}")
        if r["source"].startswith("manifest@") and r["item"].split("#", 1)[0] not in manifest_paths:
            f.append(f"NOT-IN-MANIFEST {key}")
        if r["source"].startswith("manifest@") and r["evidence"].split(" ", 1)[0] == "":
            f.append(f"UNCLASSIFIED {key}")
        if "never-adopt#" in r["original_disposition"] and (r["disposition"] != "rejected" and r["source"] != "gap-3"):
            f.append(f"NEVER-ADOPT-NOT-REJECTED {key}")
        # f4 C17 (a): the file part of the item («hooks/hooks.json#…» is the hook pack's file)
        if r["source"].startswith("manifest@") and r["item"] in na_items and \
                (r["disposition"] != "rejected" or "§5" not in r["evidence"]):
            f.append(f"NEVER-ADOPT-NOT-REJECTED {key}")
        # a part of a never-adopt file («#…»): rejected, or bridged one by one with the §5 rejection named
        if r["source"].startswith("manifest@") and "#" in r["item"] and r["item"].split("#", 1)[0] in na_items and not \
                (r["disposition"] == "rejected" or r["disposition"] == "bridge" and "§5" in r["original_disposition"]):
            f.append(f"NEVER-ADOPT-NOT-REJECTED {key}")
        # f4 C17 (b): gap-3's own never-adopt rows are rejected, whatever their original disposition says
        if r["source"] == "gap-3" and r["item"].startswith("never-adopt-") and r["disposition"] != "rejected":
            f.append(f"NEVER-ADOPT-NOT-REJECTED {key}")
        if r["source"].startswith("manifest@") and r["default"] == "on":
            # f4_2 D8 (1): an entry on while its family row, a never-adopt anchor or its ENTRY_FAMILY name is rejected
            famid = r["evidence"].split(" ", 1)[0]; base = r["item"].split("#", 1)[0]
            if famid in fam_rej:
                f.append(f"INHERITS-REJECTED {key} (family {famid})")
            if anchor_of(base, na_rows):
                f.append(f"INHERITS-REJECTED {key} (never-adopt anchor)")
            en = entry_name(r["item"])
            if en and en in ef:
                f.append(f"INHERITS-REJECTED {key} (ENTRY_FAMILY {en}: {ef[en]['family']})")
        if r["source"].startswith("manifest@") and "#" in r["item"] and not PTR.fullmatch(r["item"].split("#", 1)[1]):
            f.append(f"POINTER-GRAMMAR {key}")     # FORMATS_2 A.3 [PP]
        if r["default"] not in ("on", "off"):
            f.append(f"VOCABULARY-DEFAULT {key}")
        if not r["evidence"].strip():      # f4 C17 (c): every row names its evidence
            f.append(f"NO-EVIDENCE {key}")
        if r["component"] == "propolis" and not r["fallback_no_propolis"].strip():
            f.append(f"PROPOLIS-WITHOUT-FALLBACK {key}")
    for c in crosswalk:
        if c["gap3"] not in gap3_ids:
            f.append(f"CROSSWALK-DANGLING {c['unit']} {c['gap3']}")
    return f


MCP_ORIG = "as E27; the configuration file as is stays rejected (gap-3 §5 item 7)"


def _ruled(r: dict, dec: dict):
    """arbitro f4_10 K-070: the ruling of data/MERGE_DECISIONS.tsv that a merged row carries, or None. A row carries it
    only when `merge` wrote it: its evidence ends with «merge: <why>» of the decision for its (source, item) key."""
    d = dec.get((r["source"], r["item"]))
    if not d or d["stands"] in ("swarmer-ecc", "both-equal") or not r["evidence"].endswith(f"merge: {d['why']}"):
        return None
    return d["stands"]


def derivation(rows: list[dict], manifest_rows: list[dict], never_adopt: list[dict], entry_family=None,
               decisions=None) -> list[str]:
    """arbitro f4_9 K-069: the original_disposition of every ECC row, re-derived at the pin from the engine's own rules
    and data only (kind_family and executes on the MANIFEST row, the never-adopt anchors, ENTRY_FAMILY), the same
    branches `build` takes for a feature; no research input is needed. A row that differs is LEDGER-DERIVATION, so an
    edited «as E02» is a finding of `check`, not only a refusal of `pack`. Not re-derived (limits): the disposition
    and component columns of a row (they follow gap-3's family table, which needs --research), and the «#» parts of a
    hook file other than the MCP servers (they come from the file's JSON in the clone). arbitro f4_10 K-070: a row that
    `merge` ruled (data/MERGE_DECISIONS.tsv, passed as `decisions`) takes the ruling's disposition and component; a row
    whose ruling is «portfolio» comes from the branch's own file and is not re-derived."""
    import ecc_inventory as I
    man = {r["path"]: r for r in manifest_rows}
    na_anchor = {a: r for r in never_adopt for a in r["anchors"].split(",")}
    ef = {r["name"]: r for r in entry_family} if entry_family else {}
    g3 = {r["item"]: r for r in rows if r["source"] == "gap-3"}    # debugger f4_10 DB-5: the family rows of this ledger
    dec = {(d["source"], d["item"]): d for d in decisions or []}
    f = []
    for r in rows:
        if not r["source"].startswith("manifest@"):
            continue
        ruled = _ruled(r, dec)
        if ruled == "portfolio":
            continue        # K-070 limit: the row is the branch's own (--merge TSV), not derivable at the pin
        dd = None       # debugger f4_10 DB-5: the disposition and component `build` gives this row, where it needs no research
        it = r["item"]; base = it.split("#", 1)[0]; d = r["original_disposition"]
        nv = anchor_of(base, na_anchor)
        if base == "mcp-configs/mcp-servers.json" and "#" in it:
            exp = [MCP_ORIG]; dd = ("bridge", "swarmer-ecc")
        elif base not in man:
            continue        # a NOT-IN-MANIFEST row, which `check` names already
        elif "#" in it and not re.fullmatch(I.HOOK_FILE, base):
            # debugger f4_10 DB-4: only the MCP file and the hook files have «#» parts (ecc_inventory's own rule)
            f.append(f"LEDGER-DERIVATION {r['source']} {it}: a «#» part of {base}, which the engine never splits at the pin")
            continue
        elif nv:
            exp = [f"never-adopt#{nv['n']}"]; dd = ("rejected", "rejected")
        elif "#" in it:
            continue        # a hook command (the file's JSON in the clone)
        else:
            en = entry_name(it); er = ef.get(en) if en else None
            fam = I.kind_family(base, man[base]["mode"])[1]
            fr = g3.get(fam)
            if er and er["never_adopt"]:
                exp = [f"never-adopt#{er['never_adopt']}; entry {en} ({er['family']})"]; dd = ("rejected", "rejected")
            elif er:
                exp = [f"as {er['family']}; entry {en}: the user runs it in ECC"]; dd = ("bridge", "swarmer-ecc")
            elif base.startswith(PROVIDER_LAYER):       # f4_19 item 8: the rule `build` applies
                exp = [f"as {fam}; " + PROVIDER_LAYER_WHY]; dd = ("adapter", "adapter")
            elif fr and (fr["disposition"] == "rejected" or fam in ("E12", "E34")):
                exp = [f"as {fam}"]; dd = ("rejected", "rejected")
            elif I.executes(base, man[base]["mode"]):
                exp = [f"as {fam}; runs only inside an installed ECC"] + ([f"as {fam}"] if r["disposition"] == "rejected" else [])
                dd = ("bridge", "swarmer-ecc") if exp[0] == r["original_disposition"] else None
            else:
                exp = [f"as {fam}"]
                if fr:
                    dd = ("rejected" if fr["disposition"] == "native" and fr["component"] == "rejected" else fr["disposition"],
                          fr["component"])
        if ruled:       # arbitro f4_10 K-070: a merged row's disposition and component are the ruling's, not the pin's
            dd = tuple(ruled.split("/")[1::-1])
        if d not in exp:
            f.append(f"LEDGER-DERIVATION {r['source']} {it}: the ledger says {d[:60]!r}, the engine derives {exp[0][:60]!r} at the pin")
        elif dd and (r["disposition"], r["component"]) != dd:
            f.append(f"LEDGER-DERIVATION {r['source']} {it}: the ledger says {r['disposition']}/{r['component']}, the engine "
                     f"derives {dd[0]}/{dd[1]} at the pin")
    return f


def crosswalk_coverage(gap5_units, gap6_units, crosswalk) -> dict:
    """f4_2 AT-035-9 (G7's count): CROSSWALK.tsv must hold exactly one row per gap-5 functional unit (not the T-
    test families) and per gap-6 unit that cites no gap-3 id; the gap-6 units that cite one need none."""
    cw = U.read_tsv(crosswalk); cnt = {}
    for c in cw:
        cnt[c["unit"]] = cnt.get(c["unit"], 0) + 1
    g5 = [u["unit"] for u in U.read_tsv(gap5_units) if not u["unit"].startswith("T-")]
    g6 = U.read_tsv(gap6_units)
    g6_free = [u["unit"] for u in g6 if not re.findall(r"[EAC]\d\d", u["component"])]
    g6_cited = [u["unit"] for u in g6 if re.findall(r"[EAC]\d\d", u["component"])]
    need = g5 + g6_free
    return {"rows": len(cw), "gap5_units": len(g5), "gap6_units": len(g6), "gap6_without_gap3": len(g6_free),
            "gap6_citing_gap3": len(g6_cited), "expected": len(need),
            "missing": sorted(u for u in need if cnt.get(u, 0) == 0),
            "duplicated": sorted(u for u, n in cnt.items() if n > 1),
            "extra": sorted(u for u in cnt if u not in set(need)),
            "equal": len(cw) == len(need) and all(cnt.get(u, 0) == 1 for u in need)}
