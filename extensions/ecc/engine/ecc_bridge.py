"""swarmer-ecc: the bridge. Reads an installed ECC as data (its install-state, its plugin cache, the harness settings),
names its state, routes every feature by DISPOSITIONS.tsv, and lists the conflicts with swarmer's guarantees.

It never runs ECC's code, never writes outside swarmer's own state, and never disables anything: a conflict is shown
with the choices, and the user's choice is a crossroads U record.
"""
from __future__ import annotations
import json, re
from pathlib import Path
import ecc_util as U

import os

STATE_FILES = (("home", ".claude/ecc/install-state.json"), ("project", ".claude/ecc/install-state.json"))
CACHE_GLOBS = (".claude/plugins/cache/ecc/*/*", ".claude/plugins/cache/everything-claude-code/*/*")
# f4 C22: the other roots ECC's own resolver probes (scripts/lib/resolve-ecc-root.js:76-143), under the claude dir
PLUGIN_DIRS = ("plugins/ecc", "plugins/ecc@ecc", "plugins/marketplaces/ecc", "plugins/everything-claude-code",
               "plugins/everything-claude-code@everything-claude-code", "plugins/marketplaces/everything-claude-code")
PLUGIN_ENV = ("CLAUDE_PLUGIN_ROOT", "ANTIGRAVITY_PLUGIN_ROOT", "GEMINI_PLUGIN_ROOT")
# f4 C05: the install-state of every other target (scripts/lib/install-targets/*.js rootSegments + installStatePathSegments)
OTHER_TARGETS = (("home", ".codex/ecc-install-state.json"), ("home", ".gemini/config/plugins/ecc/ecc-install-state.json"),
                 ("home", ".grok/ecc/install-state.json"), ("home", ".hermes/ecc-install-state.json"),
                 ("home", ".openclaw/ecc-install-state.json"), ("home", ".config/opencode/ecc-install-state.json"),
                 ("home", ".qwen/ecc-install-state.json"), ("project", ".adal/ecc-install-state.json"),
                 ("project", ".agents/ecc-install-state.json"), ("project", ".codebuddy/ecc-install-state.json"),
                 ("project", ".github/ecc-install-state.json"), ("project", ".cursor/ecc-install-state.json"),
                 ("project", ".gemini/ecc-install-state.json"), ("project", ".joycode/ecc-install-state.json"),
                 ("project", ".kimi-code/ecc-install-state.json"), ("project", ".vibe/ecc-install-state.json"),
                 ("project", ".zed/ecc-install-state.json"))
INJECTING = {"SessionStart", "UserPromptSubmit", "PreCompact"}


class Unparsable(Exception):
    pass


def _json(p: Path, strict: bool = False):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError, RecursionError):     # debugger f4_6 D3 (C01's class)
        if strict:
            raise Unparsable(str(p))
        return None


class ConfigDirRefused(ValueError):
    """f4_3 K-011: a CLAUDE_CONFIG_DIR swarmer cannot place: refused by name, never guessed."""


WINPATH = re.compile(r"[A-Za-z]:[\\/]")


def is_wsl(proc_version=None) -> bool:
    """ECC's isWSL (scripts/lib/install-targets/helpers.js:12-24): linux and «microsoft» in /proc/version."""
    if proc_version is None:
        if not os.sys.platform.startswith("linux"):
            return False
        try:
            proc_version = Path("/proc/version").read_text(encoding="utf-8", errors="replace")
        except OSError:
            return False
    return "microsoft" in proc_version.lower()


def claude_dir(home: Path, env=None, proc_version=None) -> Path:
    """f4 C05: CLAUDE_CONFIG_DIR as ECC's installer resolves it (install-targets/claude-home.js:81-96 and
    helpers.js:51-59, read at 4adeee67), else <home>/.claude. f4_3 K-011: the WSL conversion of a Windows-form value
    (a drive letter, a colon and a slash or backslash → /mnt/<drive>/…) is ported; a value that is still not absolute (a relative path,
    or a Windows-form path off WSL) is refused by name: ECC would resolve it against its own working folder, which
    swarmer cannot know, and a snapshot of the wrong folder would restore nothing."""
    raw = ((env if env is not None else os.environ).get("CLAUDE_CONFIG_DIR") or "").strip()
    if not raw:
        return home / ".claude"
    if WINPATH.match(raw) and is_wsl(proc_version):
        raw = "/mnt/" + raw[0].lower() + raw[2:].replace("\\", "/")
    if raw == "~":
        return Path(home)
    if raw.startswith(("~/", "~\\")):
        return Path(home) / raw[2:]
    if not os.path.isabs(raw):
        raise ConfigDirRefused(f"CLAUDE_CONFIG_DIR={raw!r} is not an absolute path (" +
                               ("a Windows path off WSL" if WINPATH.match(raw) else "relative to an unknown folder") +
                               "): set it to an absolute path, or unset it")
    return Path(os.path.normpath(raw))


def _sha(q: Path):
    try:
        return U.sha256_file(q)
    except OSError:          # f4 C27 (i): a file swarmer cannot read is «unreadable», never an uncaught error
        return None


def _under(p: Path, bases) -> bool:
    ap = os.path.abspath(p)
    return any(ap == os.path.abspath(b) or ap.startswith(os.path.abspath(b) + os.sep) for b in bases)


def detect(home: Path, project: Path, pin: dict, manifest: dict, env=None) -> dict:
    """State word: absent | at-pin | partial | other-version | ambiguous | unreadable."""
    env = env if env is not None else os.environ
    try:
        cdir = claude_dir(home, env)
    except ConfigDirRefused as e:       # f4_3 K-011: never «absent» for a folder swarmer cannot place
        return {"roots": [], "missing": [], "modified": [], "foreign": [], "modules": [], "installed": [], "bad_src": {},
                "commit": None, "version": None, "other_targets": [], "state": "unreadable", "why": str(e)}
    roots = []
    for where, rel in STATE_FILES:
        p = (cdir / rel.split("/", 1)[1]) if where == "home" else project / rel
        if p.is_file():
            roots.append({"channel": "manual-" + where, "state_file": str(p), "root": str(p.parent.parent)})
    plug = set()
    for g in CACHE_GLOBS:
        for d in sorted(cdir.glob(g.split("/", 1)[1])):
            if d.is_dir():
                plug.add(str(d))
    for rel in PLUGIN_DIRS:
        if (cdir / rel / ".claude-plugin").is_dir():
            plug.add(str(cdir / rel))
    for k in PLUGIN_ENV:
        v = (env.get(k) or "").strip()
        if v and Path(v).is_dir():
            plug.add(str(Path(v)))
    roots += [{"channel": "plugin", "state_file": "", "root": d} for d in sorted(plug)]
    other = [str((home if w == "home" else project) / rel) for w, rel in OTHER_TARGETS
             if ((home if w == "home" else project) / rel).is_file()]
    rep = {"roots": roots, "missing": [], "modified": [], "foreign": [], "modules": [], "installed": [], "bad_src": {},
           "commit": None, "version": None, "other_targets": other}
    if not roots:
        rep["state"] = "absent"; return rep
    if len(roots) > 1:
        rep["state"] = "ambiguous"; return rep           # s8-4: never pick the first match
    r = roots[0]
    if r["channel"] == "plugin":
        pj = _json(Path(r["root"]) / ".claude-plugin" / "plugin.json") or {}
        rep["version"] = pj.get("version"); rep["commit"] = None
        same = 0
        for path, (sha, _) in manifest.items():
            q = Path(r["root"]) / path
            if q.is_file():
                h = _sha(q)
                if h is None:
                    rep["state"] = "unreadable"; rep["modified"].append(path); return rep
                if h == sha:
                    same += 1; rep["installed"].append(path)
                else:
                    rep["modified"].append(path)
            else:
                rep["missing"].append(path)          # f4 C06 / S1 (debugger's patch)
        # f5_2 sentinel-K2: a plugin carries no commit id, and «version == pin version» does not prove the pin
        # (tag v2.2.3 c05b2d66 and main@4adeee67 both say 2.2.3). A file whose bytes differ from the pin's MANIFEST is
        # another version's file: other-version. Only missing files with every present file at the pin read partial.
        if rep["version"] == pin["version"] and not rep["modified"] and not rep["missing"] and same:
            rep["state"] = "at-pin"
        elif rep["version"] != pin["version"] or rep["modified"] or not same:
            rep["state"] = "other-version"
        else:
            rep["state"] = "partial"
        return rep
    st = _json(Path(r["state_file"]))
    if not isinstance(st, dict) or "operations" not in st:
        rep["state"] = "unreadable"; return rep
    src = st.get("source") or {}
    rep["commit"], rep["version"] = src.get("repoCommit"), src.get("repoVersion")
    rep["modules"] = sorted((st.get("resolution") or {}).get("selectedModules") or [])
    if not rep["commit"]:                     # f4 C07: a version string alone never proves the pin
        rep["state"] = "unreadable"; rep["why"] = "install-state has no repoCommit"; return rep
    if rep["commit"] != pin["commit"]:
        rep["state"] = "other-version"; return rep
    bases = (home, project, cdir)
    for op in st.get("operations", []):
        dst = Path(op.get("destinationPath", "")); want = op.get("contentSha256")
        srcp = op.get("sourceRelativePath", "")
        if srcp not in manifest or not _under(dst, bases):   # f4 C07, C27 (ii): not the pin's, or outside the roots: never read
            rep["foreign"].append(str(dst)); rep["bad_src"][srcp] = "foreign"; continue
        if not dst.is_file():
            rep["missing"].append(str(dst)); rep["bad_src"][srcp] = "missing"; continue
        h = _sha(dst)
        if h is None:
            rep["state"] = "unreadable"; rep["modified"].append(str(dst)); return rep
        if want and h != want or manifest[srcp][0] != h and op.get("strategy", "copy") == "copy":
            rep["modified"].append(str(dst)); rep["bad_src"][srcp] = "modified"
        else:
            rep["installed"].append(srcp)
    rep["state"] = "at-pin" if not (rep["missing"] or rep["modified"] or rep["foreign"]) else "partial"
    return rep


def entry_point(row: dict, channel: str) -> str:
    """The documented entry point of an ECC feature in the harness (README «Install with Claude Code»)."""
    item = row["item"]; parts = item.split("/"); stem = parts[-1].rsplit(".", 1)[0]
    ns = "ecc:" if channel == "plugin" else ""
    if parts[0] == "agents":
        return f"agent {ns}{stem}"
    if parts[0] == "commands":
        return f"/{ns}{stem}"
    if parts[0] == "skills" and parts[-1] == "SKILL.md":
        return f"skill {ns}{parts[1]}"
    if parts[0] == "rules":
        return f"rule file {item}"
    return f"file {item}"


def module_of(item: str, modules_paths: dict) -> str | None:
    for m, paths in modules_paths.items():
        for p in paths:
            if item == p or item.startswith(p.rstrip("/") + "/"):
                return m
    return None


def _installed(row: dict, det: dict) -> bool:
    """f4_19 (AMENDMENT_30 item 12, slice 1): whether this item is installed, from the install's own record: for a
    manual install, an operation of install-state.json whose sourceRelativePath is the item and whose file is present
    at the pin (detect's `installed`); for a plugin root, the plugin at the pin. Module membership no longer decides
    (it called .cursor/, .opencode/ and .pi/ files installed that no install wrote)."""
    st = det["state"]; it = row["item"].split("#", 1)[0]
    channel = det["roots"][0]["channel"] if det.get("roots") else ""
    if channel == "plugin":
        return st == "at-pin"
    return st in ("at-pin", "partial") and it in set(det.get("installed", []))


def route(row: dict, det: dict, modules_paths: dict) -> dict:
    """What serves this feature now: native | ecc | unavailable, never an error."""
    st = det["state"]; path = row["path"]
    installed = _installed(row, det)
    if path == "native" or row["disposition"] == "rejected":
        # f4_19 item 12: an installed rejected file is said (a plugin root: the file present at the pin)
        if row["disposition"] == "rejected" and installed and row["item"].split("#", 1)[0] in set(det.get("installed", [])):
            return {"use": "native", "installed": True, "why": "rejected natively; installed by your ECC install and "
                    "kept as a conflict: ecc status lists it, and your U record decides it"}
        return {"use": "native", "why": "native form" if row["disposition"] != "rejected" else "rejected natively"}
    channel = det["roots"][0]["channel"] if det.get("roots") else ""
    it = row["item"].split("#", 1)[0]
    mod = module_of(it, modules_paths)
    ev = row.get("evidence", "")
    if " mcp;" in " " + ev and re.search(r"\bpinned n\b", ev):
        return {"use": "unavailable", "why": "an unpinned MCP server is never routed (nothing unpinned)", "hint": ""}
    # f4_19 (AMENDMENT_29 item 8, U-c2f25e855aea): ECC's src/llm is kept through swarmer's provider layer, not built in 1.0
    layer = "(B23-LLM, U-c2f25e855aea)" in row.get("original_disposition", "")
    if layer and not installed:
        return {"use": "unavailable", "why": "kept through swarmer's provider layer (B23-LLM, U-c2f25e855aea), which is "
                "not built in swarmer-ecc 1.0; off until then", "hint": "ECC's own module runs only inside an ECC you installed"}
    if path == "both":
        if installed and row["precedence"] == "ecc-first":
            return {"use": "ecc", "entry": entry_point(row, channel), "why": "ecc first, installed"}
        nin = f" (ecc {st}; this item is not installed)" if st in ("at-pin", "partial") else f" (ecc {st})"
        return {"use": "native", "also": entry_point(row, channel) if installed else "",
                "why": "native first" + ("; ecc also available" if installed else nin)}
    if installed:
        return {"use": "ecc", "entry": entry_point(row, channel), "why": "only ECC has it; installed by your ECC install" +
                ("; swarmer's provider layer (B23-LLM) is not built in 1.0" if layer else "")}
    if st in ("at-pin", "partial"):         # f4_19 item 12: the install has no operation for this item
        return {"use": "unavailable", "why": f"ECC {st}; this item is not installed",
                "hint": f"its module {mod} is not installed" if mod and mod not in det.get("modules", []) else
                "your ECC install did not write it (no operation in install-state.json)"}
    hint = {"absent": "install ECC on request: ecc install --plan", "other-version": "regenerate the rows: ecc update --check",
            "ambiguous": "choose one ECC root: ecc status --roots", "partial": f"install its module {mod}" if mod else "not in any module of this install",
            "unreadable": "repair ECC with its own doctor"}.get(st, "")
    return {"use": "unavailable", "why": f"ECC {st}", "hint": hint}


# 1.0.1 (DESIGN_REVIEW_1_0_1 §3 D, slice 1 R1, llm-3-R3): the files of a never-adopt item that run as programs
RUNNABLE = (".js", ".py", ".sh")


def invoking_commands(man_rows, read, never_adopt) -> list:
    """The commands of a pin whose usual invocation runs a file of a never-adopt item: a fenced code block of
    commands/<name>.md names that file's path (as `node "$ECC_ROOT/scripts/auto-update.js"` or `python3
    …/skills/continuous-learning-v2/scripts/instinct-cli.py status`). Rows {item, never_adopt, runs, evidence}; read(path)
    gives the pin's bytes (checked against MANIFEST.tsv by the caller). A command that only describes its steps, as
    instinct-export, runs no such file and is not listed."""
    anchors = sorted((a, n["n"]) for n in never_adopt for a in n["anchors"].split(",") if a.endswith(RUNNABLE))
    out = []
    for r in sorted(man_rows, key=lambda r: r["path"]):
        p = r["path"]
        if not (p.startswith("commands/") and p.endswith(".md") and p.count("/") == 1):
            continue
        lines = read(p).decode("utf-8", "replace").split("\n")
        fence, hits = False, {}
        for i, l in enumerate(lines, 1):
            if l.lstrip().startswith("```"):
                fence = not fence; continue
            if fence:
                for a, n in anchors:
                    if a in l and a not in hits:
                        hits[a] = (n, i)
        for a, (n, i) in sorted(hits.items(), key=lambda x: x[1][1]):
            out.append({"item": p, "never_adopt": n, "runs": a, "evidence": f"{p}:{i}"})
    return out


def conflicts(home: Path, project: Path, det: dict, never_adopt: list[dict], env=None, cited=None, invokes=None) -> list[dict]:
    """Every point where an installed ECC meets a swarmer guarantee. Read only. f4_19 (AMENDMENT_30 item 12): `cited`
    ({source path: never-adopt number}, from the ledger's original_disposition) adds every installed row a never-adopt
    item cites, beside the anchors of NEVER_ADOPT.tsv. 1.0.1 (§3 D): `invokes` ({command path: (number, file)}, the
    pin's data/INVOKES.tsv) adds every installed command whose usual invocation runs a file of a never-adopt item."""
    out = []
    absent = det.get("state") == "absent"

    def add(cid, what, guarantee, where):
        if absent:
            # f4_19 (AMENDMENT_29 item 6, f4_18 decision 3 (a), vm-18-1): with ECC absent the settings are the user's own:
            # said so, and no ECC command is offered; exit 2 stays (swarmer still reports the guarantee it meets)
            out.append({"id": cid, "what": what, "guarantee": guarantee, "where": where, "owner": "yours (ECC is absent)",
                        "choices": ["keep it: these are your own settings, not ECC's; swarmer only reports them",
                                    "change it yourself in that file, if you do not want it"]})
            return
        out.append({"id": cid, "what": what, "guarantee": guarantee, "where": where,
                    "choices": ["keep it (recorded as your U record; affected convenings are marked)",
                                "turn it off in ECC with ECC's own command", "uninstall ECC: ecc uninstall --plan"]})
    try:
        cds = [claude_dir(home, env)]
    except ConfigDirRefused as e:       # f4_3 K-011
        cds = []; add("config-dir-refused", str(e), "every read of the harness settings names its folder", "CLAUDE_CONFIG_DIR")
    for cd in cds + [project / ".claude"]:     # f4 C05: CLAUDE_CONFIG_DIR
        for s in sorted(cd.glob("settings*.json")) if cd.is_dir() else []:
            try:
                d = _json(s, strict=True)
            except Unparsable:   # f4 C09: a file swarmer cannot parse may still be loaded by the harness: fail closed
                t = s.read_bytes().decode("utf-8", "replace")
                add("settings-unparsable", "settings file swarmer cannot parse" + (" (mentions hooks)" if "hooks" in t else ""),
                    "D7: no hooks in the user's settings (not verifiable)", str(s))
                continue
            if isinstance(d, dict) and "hooks" in d:
                evs = sorted(d["hooks"]) if isinstance(d["hooks"], dict) else []
                add("d7-hooks-key", f"hooks key ({', '.join(evs)})", "D7: no hooks in the user's settings", str(s))
                # f4 C23: a hook on any event can return additionalContext; INJECTING names only the documented ones
                inj = sorted(set(evs) & INJECTING) or ["any event (additionalContext)"] if evs else []
                if inj:
                    add("sealed-briefs-injection", f"context may be injected at {', '.join(inj)}",
                        "every line an agent reads has its provenance; sealed briefs", str(s))
            if isinstance(d, dict) and "mcpServers" in d:
                add("mcp-servers", f"{len(d['mcpServers'])} MCP servers configured", "no third-party code run by swarmer", str(s))
    for base in (home, project):
        m = base / ".mcp.json"
        if m.is_file():
            add("mcp-servers", ".mcp.json present", "no third-party code run by swarmer", str(m))
    for r in det.get("roots", []):
        hj = Path(r["root"]) / "hooks" / "hooks.json"
        if r["channel"] == "plugin" and hj.is_file():
            d = _json(hj) or {}
            evs = sorted((d.get("hooks") or {}).keys())
            add("d7-plugin-hooks", f"plugin-managed hooks ({', '.join(evs)})", "D7: no hooks in the user's settings", str(hj))
            if evs:   # f4 C23
                add("sealed-briefs-injection", "plugin hooks may inject context", "sealed briefs", str(hj))
    if det["state"] == "ambiguous":
        add("s8-4-first-match", f"{len(det['roots'])} ECC roots", "one pinned, verified root", "; ".join(r["root"] for r in det["roots"]))
    anchors = {a: n["n"] for n in never_adopt for a in n["anchors"].split(",")}
    for t in det.get("other_targets", []):   # f4 C05: an ECC install for another harness swarmer also generates for
        add("ecc-other-target", f"ECC installed for another target: {t}", "the bridge reads only the claude roots", t)
    for r in det.get("roots", []):
        if r["channel"] == "plugin":   # f4 C08: a plugin root has no operations; its files are the evidence
            for a, n in sorted(anchors.items()):
                if (Path(r["root"]) / a).exists():
                    add(f"never-adopt-{int(n):02d}", f"installed: {a}",
                        "rejected natively (gap-3 §5); swarmer never runs it", str(Path(r["root"]) / a))
            continue
        st = _json(Path(r["state_file"])) if r["state_file"] else None
        for op in (st or {}).get("operations", []):
            n = anchors.get(op.get("sourceRelativePath", ""))
            how = "rejected natively (gap-3 §5); swarmer never runs it"
            if not n and cited and op.get("sourceRelativePath", "") in cited:      # f4_19 item 12 (instinct-import)
                n = cited[op["sourceRelativePath"]]; how = "an entry the ledger ties to this never-adopt item; rejected natively"
            if n:
                add(f"never-adopt-{int(n):02d}", f"installed: {op['sourceRelativePath']}", how, op.get("destinationPath", ""))
            elif invokes and op.get("sourceRelativePath", "") in invokes:    # 1.0.1 (§3 D, R1, llm-3-R3)
                n, f = invokes[op["sourceRelativePath"]]
                add(f"never-adopt-{int(n):02d}", f"installed: {op['sourceRelativePath']} (its usual invocation runs {f})",
                    f"a command that runs a file of never-adopt #{int(n)}; rejected natively, swarmer never runs it",
                    op.get("destinationPath", ""))
    return out
