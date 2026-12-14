"""swarmer-ecc: the D7 audit across channels and targets (C-10, with H-036's correction).

Front-matter keys are checked against a per-target allowlist; `core.hooksPath` is asked of git itself
(`git config --show-origin --get-all core.hooksPath`) in the user's project, because only git resolves include,
includeIf, config.worktree, the global and system files and GIT_CONFIG_*; with no git the answer is «not read»,
never «clean». git is never run inside the ECC clone.
"""
from __future__ import annotations
import json, os, re, shutil, stat, subprocess
from pathlib import Path

# the keys swarmer itself writes (generate.py agent()) plus the documented descriptive keys of each target
CODE_EXT = (".js", ".mjs", ".cjs")      # architetto f4_9 A6: a workflow file, in any case
ALLOW = {
    "claude": {"name", "description", "model"},
    "codex": {"name", "description", "developer_instructions", "model"},
    "antigravity": {"name", "description", "model", "subagent", "mainAgent"},
    "gemini": {"name", "description", "model"},
    "agents": {"name", "description", "license", "metadata", "compatibility"},   # the open Agent Skills format
    "claude-skills": {"name", "description", "license", "metadata", "compatibility", "argument-hint",
                      "disable-model-invocation"},   # f4 C14 (4); keys swarmer itself writes
    # architetto f4_8 K-053 (VERDICT §6.1): Claude Code 2.1.330 loads .claude/commands/**.md through the skill reader
    # (A9e(…, "Custom command"), which validates «hooks»), so a command has the skill allowlist plus its documented
    # «model»; «allowed-tools» stays a PRIVILEGE finding, any other key a finding to look at
    "commands": {"name", "description", "license", "metadata", "compatibility", "argument-hint",
                 "disable-model-invocation", "model"},
    # architetto f4_9 A6: Claude Code 2.1.330 also reads the user folders output-styles/ (front matter: name, description,
    # keep-coding-instructions, force-for-plugin, as its bundle names them) and workflows/ (.js, code: every file is a
    # finding, no key is allowed)
    "output-styles": {"name", "description", "keep-coding-instructions", "force-for-plugin"},
    "workflows": set(),
    # 1.0.1 (DESIGN_REVIEW_1_0_1 §3 D, slice 1 R5): ECC's installer writes its `.agents/skills` under the harness folder
    # too (<project>/.claude/.agents/skills for claude-project, ~/.claude/.agents/skills for claude). No harness is known
    # to load that folder (not verified); it is read with the open Agent Skills allowlist anyway (over-reporting, the
    # safe side), so a SKILL.md there with allowed-tools is a finding
    "claude-agents": {"name", "description", "license", "metadata", "compatibility"},
}
PRIVILEGE = {"hooks", "mcpServers", "mcp_servers", "memory", "tools", "allowed-tools", "allowedTools", "permissionMode",
             "sandbox_mode", "approval_policy", "skills", "isolation", "background"}
# f4_7 K-043 (VERDICT §6.1, AMENDMENT_8): the settings keys whose value Claude Code runs as a command or a script, read
# from the settings schema of Claude Code 2.1.330 (its describe() text, read as text, never run): a hook in all but name
COMMAND_KEYS = ("apiKeyHelper", "awsAuthRefresh", "awsCredentialExport", "fileSuggestion", "gcpAuthRefresh", "otelHeadersHelper",
                "processWrapper", "proxyAuthHelper", "sshHostCommands", "statusLine", "subagentStatusLine")
# debugger f4_7 F4 (P9, X10's class): Claude Code 2.1.330's own «shellSettings» lists (fUl, Wta in its bundle, read as
# bytes) add policyHelpers at the top, and the executable paths bwrapPath, ripgrep and socatPath under «sandbox»
SHELL_KEYS = ("policyHelpers",)
SANDBOX_COMMAND_KEYS = ("bwrapPath", "ripgrep", "socatPath")
AGENT_DIRS = {"claude": (".claude/agents", ".md"), "codex": (".codex/agents", ".toml"),
              "antigravity": (".agents/agents", ".md"), "gemini": (".gemini/agents", ".md"),
              "agents": (".agents/skills", "SKILL.md"), "claude-skills": (".claude/skills", "SKILL.md"),
              "commands": (".claude/commands", ".md"), "output-styles": (".claude/output-styles", ".md"),
              "workflows": (".claude/workflows", CODE_EXT), "claude-agents": (".claude/.agents/skills", "SKILL.md")}
# architetto f4_8: every target folder is walked recursively (K-053: commands/sub/x.md is «sub:x»; arbitro-6 V7-2:
# agents/sub/a.md), and a name matches in any case (K-054: CC's /^skill\.md$/i; «.MD», «.Toml»), over-reporting
FLAT_TARGETS = ("claude", "claude-skills", "commands", "output-styles", "workflows", "claude-agents")     # what the harness reads under CLAUDE_CONFIG_DIR
# architetto f4_8 architetto-7-1 (C15): settings «env» reaches every command the harness starts (NODE_OPTIONS, PATH,
# LD_PRELOAD, BASH_ENV …); no name list is complete, so every name is reported (never a value), the safe side
ENV_KEY = "env"
# architetto f4_8 C13 and its class: what a plugin brings that the harness runs without a model turn, from Claude
# Code 2.1.330's plugin schema (read as bytes): MCP servers (.mcp.json, «mcpServers»), LSP servers (.lsp.json,
# «lspServers»), monitors (monitors/monitors.json, «monitors»: «unsandboxed, same trust tier as hooks») and the
# «settings» a plugin merges into the user's
PLUGIN_FILES = {".mcp.json": "mcpServers", ".lsp.json": "lspServers"}
PLUGIN_KEYS = ("mcpServers", "lspServers", "monitors", "channels", "workflows", "themes")
# architetto f4_9 A6 (f4_8 VERDICT §6.6), from Claude Code 2.1.330's plugin schema read as bytes: «workflows» (a
# workflows directory or .js file, also «experimental.workflows») is code, a command; «channels» and «themes» are
# «@internal» and what the harness does with them is not verified, so they are reported (over-reporting); a manifest's
# «outputStyles» names .md files whose front matter is read like commands (MANIFEST_MD_KEYS)
PLUGIN_KEY_PRIVILEGE = {"monitors": "command", "workflows": "command", "channels": "mcpServers"}
# architetto f4_8 architetto-7-1 (X10): a marketplace «headersHelper» (url sources, archive entries) and a plugin
# source {"source": "command", "command": …} are shell commands the harness runs at add, install, update and refresh
HELPER_KEYS = ("headersHelper",)
# architetto f4_8: in a plugin tree, the front matter of commands/, skills/ and agents/ is read for these keys only
# (CC ignores hooks and mcpServers in plugin agents, k5n, but not in plugin skills and commands: over-reporting)
PLUGIN_MD_DIRS = ("commands", "skills", "agents", "output-styles")
MANIFEST_MD_KEYS = ("commands", "skills", "agents", "outputStyles")


def _in_md_dir(path: str, base: str, dirs=PLUGIN_MD_DIRS) -> bool:
    """architetto f4_8 R8 G3 (prestazioni-8c, A-p2): a plugin .md is a component when commands/, skills/ or agents/ is a
    folder of its path below the walk's base, never an ancestor of the base (a HOME under a folder named «skills»)."""
    path, base = os.path.normpath(path), os.path.normpath(base)
    if not path.startswith(base.rstrip(os.sep) + os.sep):
        return False
    # architetto f4_9 K-063: a folder name in any case (a case-insensitive file system serves «Commands» as commands)
    return any(x.lower() in dirs for x in path[len(base.rstrip(os.sep)) + 1:].split(os.sep)[:-1])
PLUGIN_MD_KEYS = ("hooks", "mcpServers", "unparsable-key")


KEY = r"[\"']?([A-Za-z_][A-Za-z0-9_-]*)[\"']?"

# debugger f4_5 F9 (B03, B05): every file the audit reads is opened without blocking, must be a regular file once open
# (a FIFO, a device or a link to one is not), and is read up to READ_CAP bytes; anything else raises Unreadable, which
# the caller turns into the finding «unreadable», never a hang, a MemoryError or a traceback.
READ_CAP = 64 << 20


class Unreadable(OSError):
    pass


def _read(p, encoding="utf-8-sig", errors="strict") -> str:
    try:
        fd = os.open(p, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))
    except OSError as e:
        raise Unreadable(f"cannot be opened: {e.strerror}") from None
    with os.fdopen(fd, "rb") as fh:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise Unreadable("not a regular file")
        b = fh.read(READ_CAP + 1)
    if len(b) > READ_CAP:
        raise Unreadable(f"larger than {READ_CAP} bytes")
    return b.decode(encoding, errors)


def _unreadable(sname, fq, e, priv=("hooks",)) -> dict:
    return {"target": "claude", "scope": sname, "file": fq, "keys": ["unreadable"], "privilege": list(priv), "why": str(e)[:200]}


def _expand(path: str, home) -> str:
    """debugger f4_5 F12 (P8): «~» is the audit's home, not the process's HOME."""
    if home is not None and (path == "~" or path.startswith("~/")):
        return str(Path(home)) + path[1:]
    return os.path.expanduser(path)


def front_keys(p: Path) -> list[str]:
    """f4 C14: quoted keys, TOML tables and dotted keys (the whole file), YAML flow mappings. Over-reporting is the
    safe side: a key found where the harness would not read it is a finding to look at, not a silent pass."""
    t = _read(p, errors="replace")     # debugger f4_5 F9; f4_4 K-029 (V2 Q5b): front matter after a UTF-8 BOM
    if os.path.splitext(os.path.basename(os.fspath(p)))[1].lower() == ".toml":     # f4_8 (K-054's class): «.TOML» too; R8 G4c: a str or a Path
        # architetto f4_9 K-062, arbitro-7 (E29p): one strict reader on every interpreter (ecc_toml, stdlib only) gives
        # the keys; a text it refuses, invalid TOML included, is «unparsable» on 3.10 as on 3.14. Where tomllib exists it
        # is a second reader: a document it refuses or reads otherwise is «unparsable» too (fail closed, never a pass)
        import ecc_toml
        def walk(o):
            # architetto f4_9 R9 (T9-REC, avversario P1): the same pre-order as the recursive walk of d64bf8c2, with an
            # explicit stack, so no tree depth can raise RecursionError here
            out, st = [], [iter(o.items())]
            while st:
                try:
                    k, v = next(st[-1])
                except StopIteration:
                    st.pop(); continue
                out.append(k)
                if isinstance(v, dict):
                    st.append(iter(v.items()))
                elif isinstance(v, list):
                    st.append(kv for i in v if isinstance(i, dict) for kv in i.items())
            return out
        try:
            doc = ecc_toml.loads(t)
        except ecc_toml.TomlError as e:     # the keys read before the refusal are listed too
            return walk(e.partial) + ["unparsable"]
        except RecursionError:              # architetto f4_9 R9: a guard behind D1's bound, never a traceback
            return ["unparsable"]
        ks = walk(doc)
        try:
            import tomllib
        except ImportError:
            return ks
        try:
            same = tomllib.loads(t) == doc
        except (ValueError, RecursionError):
            same = False
        return ks if same else ks + ["unparsable"]
    if not t.startswith("---"):
        return []
    # debugger f4_7 F1 (C11): a bare CR is a line break in YAML 1.1 and 1.2, and NEL, LS and PS are breaks in 1.1;
    # the regexes below and _plain_top split on «\n» only, so every break is made a «\n» first
    t = re.sub("\r\n?|[\x85\u2028\u2029]", "\n", t)
    end = t.find("\n---", 3); fm = t[3:end]
    ks = [m.group(1) for m in re.finditer(r"^" + KEY + r"\s*:", fm, re.M)]
    for line in fm.splitlines():
        if line.lstrip().startswith("{") or (":" in line and "{" in line.split(":", 1)[1]):
            ks += [m.group(1) for m in re.finditer(r"[{,]\s*" + KEY + r"\s*:", line)]
    if not _plain_top(fm):
        ks.append("unparsable-key")
    return ks


TOP_KEY = re.compile(r"^" + KEY + r"\s*:")


def _plain_top(fm: str) -> bool:
    """f4_7 K-045 (VERDICT §6.3, AMENDMENT_8): the top level of the front matter is read by the regex above only when
    every line is one the regex can spell: blank, a comment, a column-0 key without an escape (KEY), a column-0
    flow mapping closed on its line, or, after a key, an indented line or a «-» item (its value). Anything else a YAML
    1.1 reader may turn into a top-level key: a merge key «<<», an explicit «? key», an escape in a quoted key, a tag
    «!», an anchor «&» or an alias «*» in key position, an indented or flow top level, text after the opening «---».
    Then the file fails closed (unparsable-key), the safe side the module states."""
    lines = fm.split("\n")
    if lines and lines[0].strip():
        return False        # «--- {hooks: x}» or «---hooks: x»: content on the opening line
    seen = False
    for line in lines[1:]:
        st = line.strip()
        if not st or st.startswith("#"):
            continue
        if line[0] == "\t":
            return False        # architetto f4_8 arbitro-6 (V7-4): YAML never indents with a tab; a lenient reader may
                                # read «\thooks: x» after a scalar as a key, so a column-0 tab fails closed
        if line[0] == " ":
            if not seen:
                return False    # an indented first key: the whole top level is indented
            continue
        if line[0] == "-" and (len(line) == 1 or line[1] in " \t"):
            if not seen:
                return False
            continue
        if line[0] == "{":
            if line.count("{") != line.count("}") or re.search(r"[\\?!&*]", line):
                return False    # debugger f4_7 F2 (C12): an escape, «?», a tag, an anchor or an alias the flow regex cannot spell
            seen = True; continue
        if not TOP_KEY.match(line):
            return False
        seen = True
    return True


def hooks_path(project: Path, env=None) -> dict:
    git = shutil.which("git", path=(env or os.environ).get("PATH"))
    if not git:
        return {"state": "not read", "why": "no git on PATH", "values": []}
    # f4_6 K-041 (VERDICT §6.3): no --show-scope (git 2.26+); --show-origin exists since git 2.8. A git that times out
    # or cannot be started is «not read», and cmd_audit gives rc 2 for «not read» (fail closed, never «clean»)
    try:
        r = subprocess.run([git, "-C", str(project), "config", "--show-origin", "--get-all", "core.hooksPath"],
                           capture_output=True, text=True, env=env, timeout=20, errors="surrogateescape")
    except subprocess.TimeoutExpired:
        return {"state": "not read", "why": "git config timed out (20 s)", "values": []}
    except OSError as e:
        return {"state": "not read", "why": f"git could not run: {e.strerror}", "values": []}
    if r.returncode == 1 and not r.stdout:
        return {"state": "clean", "values": []}
    if r.returncode not in (0, 1):
        return {"state": "not read", "why": r.stderr.strip()[:200], "values": []}
    vals = [l.split("\t") for l in r.stdout.strip().splitlines()]
    return {"state": "set", "values": vals}


def _hooks_in(o) -> bool:
    """A plugin manifest that declares hooks: a «hooks» key at the top, or in any entry of a marketplace's «plugins»."""
    if not isinstance(o, dict):
        return False
    return "hooks" in o or any(isinstance(e, dict) and "hooks" in e for e in o.get("plugins", []) if isinstance(o.get("plugins"), list))


def _keys_in(o, keys) -> list:
    """architetto f4_8 C13: the keys of `keys` a plugin manifest declares, at the top or in an entry of «plugins»."""
    if not isinstance(o, dict):
        return []
    ents = [o] + [e for e in (o.get("plugins") if isinstance(o.get("plugins"), list) else []) if isinstance(e, dict)]
    ks = {k for e in ents for k in keys if e.get(k) is not None}
    # architetto f4_9 A6: «experimental.workflows» (the schema's own name), at the top or in an entry
    ks |= {"experimental." + k for e in ents if isinstance(e.get("experimental"), dict)
           for k in keys if e["experimental"].get(k) is not None}
    return sorted(ks)


def _helpers(o, prefix="") -> list:
    """architetto f4_8 architetto-7-1 (X10): the JSON paths of every «headersHelper» and every {"source": "command"}
    anywhere in o (settings, known_marketplaces.json, marketplace.json, plugin.json). Iterative, so a deep file costs
    no recursion; over-reporting (a helper the harness would not run is a finding to look at)."""
    out, stack = [], [(prefix, o)]
    while stack:
        path, v = stack.pop()
        if isinstance(v, dict):
            for k in HELPER_KEYS:
                if v.get(k) is not None:
                    out.append(f"{path}.{k}".lstrip("."))
            if v.get("source") == "command":
                out.append(f"{path}.source".lstrip(".") + "=command")
            stack.extend((f"{path}.{k}", x) for k, x in v.items() if isinstance(x, (dict, list)))
        elif isinstance(v, list):
            stack.extend((f"{path}[{i}]", x) for i, x in enumerate(v) if isinstance(x, (dict, list)))
    return sorted(out)


def _settings_cmd(so: dict, where="") -> list:
    """The command channels of one settings object (f4_7 K-043, D4; f4_8 env and helpers): the names, never values."""
    cmd = [where + k for k in COMMAND_KEYS + SHELL_KEYS if so.get(k) is not None]     # f4_7 K-043: any value but null
    sb = so.get("sandbox")
    cmd += [f"{where}sandbox.{k}" for k in SANDBOX_COMMAND_KEYS if isinstance(sb, dict) and sb.get(k) is not None]
    ev = so.get(ENV_KEY)
    if isinstance(ev, dict):
        cmd += [f"{where}env.{k}" for k in sorted(ev)]
    elif ev is not None:
        cmd.append(f"{where}env")       # not an object: what the harness would export is not known, the safe side
    cmd += [where + h for h in _helpers(so)]
    return cmd


# f4_5 K-034 (V2 Q3: a plugin folder linked to /usr took 18.7-20.4 s): the plugin walk is bounded. A link whose target
# lies under a plugin root (the scope's plugins/ folder, a local extraKnownMarketplaces source, a known_marketplaces.json
# installLocation) is followed; a link to anywhere else is followed for at most LINK_CAP entries, and one audit walks at
# most CAP entries. Past either cap the walk stops there and gives a finding (link-cap, audit-cap), never a silent pass.
# Entry counts, not a clock, so the outcome does not depend on the machine's load.
LINK_CAP = 20000
CAP = 400000
# f4_12 AMENDMENT_13 (PF15-CC (c)): the commands target (.claude/commands in the project, the home and CLAUDE_CONFIG_DIR,
# one count for all three) has its own entry cap, because each of its .md files is read (front_keys): at CAP it took
# 9.73 s. Past CMD_CAP the walk stops with the same audit-cap finding (rc 2). An entry count, not a clock: the outcome is
# the same on every machine. The value is measured (MERGE.md, PF15-CC): the worst case at CMD_CAP stays at or under ~2.5 s.
CMD_CAP = 85000


class Walk:
    """The state one audit's plugin walks share: the folders already entered (by realpath, so a link loop or a
    marketplace reached twice is walked once) and the entry count against CAP."""
    def __init__(self, cap=None):
        self.seen, self.n, self.capped = set(), 0, False
        self.cap = CAP if cap is None else cap       # f4_12 AMENDMENT_13: CMD_CAP for the commands target


def _under(t: str, roots) -> bool:
    return any(t == r or t.startswith(r.rstrip(os.sep) + os.sep) for r in roots)


def _rel(q: str, rel: Path) -> str:
    return str(Path(q).relative_to(rel)) if q.startswith(str(rel) + os.sep) else q


def plugin_hooks(sd: Path, rel: Path, sname: str, allowed=(), w=None, home=None) -> list:
    """f4_4 K-028 (V2 Q7): Claude Code loads a plugin's hooks from its hooks/hooks.json (found without any manifest
    line) and from a «hooks» key of .claude-plugin/plugin.json (or of a marketplace.json entry). Every such file under
    <harness>/plugins/ (cache/ and marketplaces/ alike, enabled or not: the audit cannot know what the harness enables) is
    a finding; an unparsable manifest is a finding too, never a silent pass. ECC itself ships both files at 4adeee67."""
    base = sd / "plugins"
    return _walk_hooks(base, rel, sname, list(allowed) + [os.path.realpath(base)], w or Walk(), home)


def _plugin_sources(o, root: Path, home) -> list:
    """debugger f4_5 F11 (B04): the folders of a marketplace.json's plugins with a local source (a string path, or a dict
    with a «path»), relative to the marketplace root; a remote source is fetched under plugins/, walked there."""
    out = []
    for e in o.get("plugins", []) if isinstance(o, dict) and isinstance(o.get("plugins"), list) else []:
        src = e.get("source") if isinstance(e, dict) else None
        src = src.get("path") if isinstance(src, dict) else src
        if isinstance(src, str) and src:
            m = Path(_expand(src, home)); m = m if m.is_absolute() else root / m
            if m.is_dir():
                out.append(os.path.normpath(str(m)))
    return out


def _manifest_md(o, root: Path, w: "Walk", rel: Path, sname: str):
    """debugger f4_8 D2 (C18): the .md files a plugin.json's «commands», «agents» and «skills» name (a path, a list
    of paths, or an object whose values hold a «source» path), relative to the plugin root; a folder is walked like
    the targets (any-case .md, bounded by CAP and LINK_CAP). (files, findings): a cap is a finding, never dropped."""
    out, bad = [], []
    for k in MANIFEST_MD_KEYS:
        v = o.get(k)
        vs = [v] if isinstance(v, str) else v if isinstance(v, list) else \
             [x.get("source") if isinstance(x, dict) else x for x in v.values()] if isinstance(v, dict) else []
        for s in vs:
            if not isinstance(s, str) or not s:
                continue
            p = Path(s); p = p if p.is_absolute() else root / p
            if p.is_dir():
                fs, cf = _skill_files(p, rel, sname, w, lambda n: n.lower().endswith(".md"))
                out += [str(x) for x in fs]; bad += [dict(x, privilege=["hooks"]) for x in cf]
            elif os.path.lexists(p) and str(p).lower().endswith(".md"):
                out.append(os.path.normpath(str(p)))
    return out, bad


def _walk_hooks(base: Path, rel: Path, sname: str, allowed, w: "Walk", home=None) -> list:
    """debugger f4_4 F6 (A02a): a linked plugin folder is entered (a link loop is entered once, by realpath).
    f4_5 K-034: bounded as LINK_CAP and CAP say; folders in sorted order, depth first, files before subfolders."""
    out = []
    if w.capped or not base.is_dir():
        return out
    stack = [(str(base), None)]
    while stack:
        d, link = stack.pop()
        if link is not None and link["over"]:
            continue
        rp = os.path.realpath(d)
        if rp in w.seen:
            continue
        w.seen.add(rp)
        # f4_5 R5 (prestazioni-5a, PF15-L flat): count while iterating and stop one entry past the nearer cap, so one flat
        # folder costs O(cap), not O(its size); only the kept entries are sorted. Past a cap the outcome is the same finding.
        budget = w.cap - w.n + 1
        if link is not None:
            budget = min(budget, LINK_CAP - link["n"] + 1)
        try:
            ents = []
            with os.scandir(d) as it:
                for e in it:
                    ents.append(e)
                    if len(ents) >= budget:
                        break
            ents.sort(key=lambda e: e.name)
        except OSError as e:       # debugger f4_5 F9 (B05): an unreadable folder is a finding, never a silent pass
            if os.path.isdir(d):
                out.append(_unreadable(sname, _rel(d, rel), f"folder: {e.strerror}"))
            continue
        w.n += len(ents)
        if w.n > w.cap:
            w.capped = True
            out.append({"target": "claude", "scope": sname, "file": _rel(d, rel), "keys": ["audit-cap"], "privilege": ["hooks"],
                        "why": f"the plugin walk passed {w.cap} entries: the rest is not read"})
            return out
        if link is not None:
            link["n"] += len(ents)
            if link["n"] > LINK_CAP:
                link["over"] = True
                out.append({"target": "claude", "scope": sname, "file": _rel(link["path"], rel), "keys": ["link-cap"],
                            "privilege": ["hooks"], "why": f"a link to {os.path.realpath(link['path'])}, outside the plugin "
                            f"roots, holds more than {LINK_CAP} entries: the rest is not read"})
                continue
        dname = os.path.basename(d).lower(); subs = []     # architetto f4_9 K-063: names compared in lower case
        for e in ents:
            try:
                isdir = e.is_dir()          # a link to a folder is a folder here (followed)
            except OSError:
                isdir = False
            if isdir:
                lk = link
                if lk is None and e.is_symlink() and not _under(os.path.realpath(e.path), allowed):
                    lk = {"n": 0, "over": False, "path": e.path}
                subs.append((e.path, lk)); continue
            fn = e.name.lower()
            hookfile = fn == "hooks.json" and dname == "hooks"
            manifest = fn in ("plugin.json", "marketplace.json") and dname == ".claude-plugin"
            # debugger f4_8 D5 (A1): _rel (Path.relative_to, O(depth) Path objects) only for a file that is reported or
            # read, never for every entry of the walk (18 344 calls under a link to /usr: 0.12 s -> 0.66 s)
            if fn in PLUGIN_FILES or (fn == "monitors.json" and dname == "monitors"):     # architetto f4_8 C13
                fq = _rel(e.path, rel)
                k = PLUGIN_FILES.get(fn, "monitors")
                out.append({"target": "claude", "scope": sname, "file": fq, "keys": [k],
                            "privilege": [k if k != "monitors" else "command"], "channel": "plugin"}); continue
            if fn.endswith(CODE_EXT) and _in_md_dir(e.path, str(base), ("workflows",)):     # architetto f4_9 A6
                out.append({"target": "claude", "scope": sname, "file": _rel(e.path, rel), "keys": ["workflows"],
                            "privilege": ["command"], "channel": "plugin"}); continue
            if _in_md_dir(e.path, str(base), ("themes",)):     # architetto f4_9 A6: not verified, reported
                out.append({"target": "claude", "scope": sname, "file": _rel(e.path, rel), "keys": ["themes"],
                            "privilege": ["themes"], "channel": "plugin"}); continue
            if fn.endswith(".md") and _in_md_dir(e.path, str(base)):     # architetto f4_8 R8 G3
                fq = _rel(e.path, rel)
                try:        # architetto f4_8 (K-053's class in a plugin): a plugin command or skill with front-matter hooks
                    pk = sorted(set(front_keys(Path(e.path))) & set(PLUGIN_MD_KEYS))
                except Unreadable as x:
                    out.append(_unreadable(sname, fq, x)); continue
                if pk:
                    out.append({"target": "claude", "scope": sname, "file": fq, "keys": pk, "channel": "plugin",
                                "privilege": sorted({"hooks" if k == "unparsable-key" else k for k in pk})})
                continue
            if not (hookfile or manifest):
                continue
            fq = _rel(e.path, rel)
            try:
                o = json.loads(_read(e.path))
            except Unreadable as x:     # debugger f4_5 F9 (B03)
                out.append(_unreadable(sname, fq, x)); continue
            except (ValueError, OSError, RecursionError) as x:     # debugger f4_6 D2 (C01): nested too deep is unparsable
                out.append({"target": "claude", "scope": sname, "file": fq, "keys": ["unparsable"],
                            "privilege": ["hooks"], **({"why": "nested too deep"} if isinstance(x, RecursionError) else {})}); continue
            if manifest and not isinstance(o, dict):    # f4_6 K-039: a plugin.json or marketplace.json that is not an object
                out.append({"target": "claude", "scope": sname, "file": fq, "keys": ["unparsable"], "privilege": ["hooks"],
                            "why": f"not a JSON object ({type(o).__name__})"}); continue
            if hookfile or _hooks_in(o):
                out.append({"target": "claude", "scope": sname, "file": fq, "keys": ["hooks"],
                            "privilege": ["hooks"], "channel": "plugin"})
            if manifest:        # architetto f4_8 C13, architetto-7-1: servers, monitors, helpers and merged settings
                pk = _keys_in(o, PLUGIN_KEYS)
                if pk:
                    out.append({"target": "claude", "scope": sname, "file": fq, "keys": pk, "channel": "plugin",
                                "privilege": sorted({PLUGIN_KEY_PRIVILEGE.get(k.rsplit(".", 1)[-1], k) for k in pk})})
                # debugger f4_8 D3 (C20): a marketplace entry's «settings» too (with «strict»: false the entry is the
                # manifest), named by its JSON path
                ents = [("", o)] + [(f"plugins[{i}].", e) for i, e in enumerate(o.get("plugins") if isinstance(o.get("plugins"), list) else [])
                                     if isinstance(e, dict)]
                cmd = _helpers(o)
                for pre, e in ents:
                    ps = e.get("settings")
                    cmd += _settings_cmd(ps, pre + "settings.") if isinstance(ps, dict) else []
                    if isinstance(ps, dict) and "hooks" in ps:
                        out.append({"target": "claude", "scope": sname, "file": fq, "keys": ["hooks"], "privilege": ["hooks"],
                                    "channel": "plugin", "settings": [pre + "settings.hooks"]})
                cmd = sorted(set(cmd))
                # debugger f4_8 D2 (C18): plugin.json «commands», «agents», «skills» may name files or folders at any path
                # under the plugin root («When set, the commands/ directory is not auto-loaded»): their .md front matter
                # is read for PLUGIN_MD_KEYS, bounded by the same walk
                if fn == "plugin.json":
                    mf, mbad = _manifest_md(o, Path(d).parent, w, rel, sname); out += mbad
                    for p in mf:
                        if _in_md_dir(p, str(base)) and _under(os.path.realpath(p), [os.path.realpath(base)]):     # R8 G3
                            continue        # already read by the walk of this tree (no duplicate finding)
                        try:
                            pk = sorted(set(front_keys(Path(p))) & set(PLUGIN_MD_KEYS))
                        except Unreadable as x:
                            out.append(_unreadable(sname, _rel(p, rel), x)); continue
                        if pk:
                            out.append({"target": "claude", "scope": sname, "file": _rel(p, rel), "keys": pk, "channel": "plugin",
                                        "privilege": sorted({"hooks" if k == "unparsable-key" else k for k in pk}),
                                        "via": "plugin.json"})
                if cmd:
                    out.append({"target": "claude", "scope": sname, "file": fq, "keys": ["command"], "privilege": ["command"],
                                "channel": "plugin", "settings": cmd})
            if manifest and fn == "marketplace.json":       # debugger f4_5 F11 (B04): a local plugin source is walked
                for q in _plugin_sources(o, Path(d).parent, home):
                    lk = link if link is not None or _under(os.path.realpath(q), allowed) else {"n": 0, "over": False, "path": q}
                    subs.append((q, lk))
        stack.extend(reversed(subs))
    return out


def _skill_files(base: Path, rel: Path, sname: str, w: "Walk", match=None):
    """f4_6 K-038 (VERDICT §6.4, V5-1): every SKILL.md under base, descending into linked folders too (Path.rglob does
    not follow a symlinked skill folder before 3.13). The K-034 bounds hold: a link whose target is outside base is
    followed for at most LINK_CAP entries, the audit's skill walks share CAP, and the folders entered are kept by
    realpath (a loop is entered once). (files, findings); past a cap the finding is link-cap / audit-cap.
    architetto f4_8: the walk of every target (agents, commands, skills); `match` takes a file name, by default
    K-054's «skill.md in any case»."""
    match = match or (lambda n: n.lower() == "skill.md")
    files, out = [], []
    if w.capped or not base.is_dir():
        return files, out
    allowed = [os.path.realpath(base)]
    seen = set()        # per base: two targets (agents, claude-skills) with different allowlists each read the same folder
    stack = [(str(base), None)]
    while stack:
        d, link = stack.pop()
        if link is not None and link["over"]:
            continue
        rp = os.path.realpath(d)
        if rp in seen:
            continue
        seen.add(rp)
        budget = w.cap - w.n + 1
        if link is not None:
            budget = min(budget, LINK_CAP - link["n"] + 1)
        try:
            ents = []
            with os.scandir(d) as it:
                for e in it:
                    ents.append(e)
                    if len(ents) >= budget:
                        break
            ents.sort(key=lambda e: e.name)
        except OSError as e:
            if os.path.isdir(d):
                out.append(_unreadable(sname, _rel(d, rel), f"folder: {e.strerror}", ()))
            continue
        w.n += len(ents)
        if w.n > w.cap:
            w.capped = True
            out.append({"target": "claude", "scope": sname, "file": _rel(d, rel), "keys": ["audit-cap"], "privilege": [],
                        "why": f"the {'commands' if w.cap != CAP else 'skill'} walk passed {w.cap} entries: the rest is not read"})
            return files, out
        if link is not None:
            link["n"] += len(ents)
            if link["n"] > LINK_CAP:
                link["over"] = True
                out.append({"target": "claude", "scope": sname, "file": _rel(link["path"], rel), "keys": ["link-cap"],
                            "privilege": [], "why": f"a link to {os.path.realpath(link['path'])}, outside the {base.name} "     # R8 G5 (E28)
                            f"folder, holds more than {LINK_CAP} entries: the rest is not read"})
                continue
        subs = []
        for e in ents:
            try:
                isdir = e.is_dir()          # a link to a folder is a folder here (followed)
            except OSError:
                isdir = False
            if isdir:
                lk = link
                if lk is None and e.is_symlink() and not _under(os.path.realpath(e.path), allowed):
                    lk = {"n": 0, "over": False, "path": e.path}
                subs.append((e.path, lk))
            elif match(e.name):
                files.append(e.path)     # architetto f4_8 R8 G4 (A-p1): a str, not a Path, per file found
        stack.extend(reversed(subs))
    # R8 G4b: Path's order on posix (by components) is the str order with the separator as the smallest character
    return sorted(files, key=lambda x: x.replace(os.sep, "\0")), out


def _local_sources(so, s: Path, home=None) -> list:
    """debugger f4_4 F6 (A02b): (name, raw path, folder) of each extraKnownMarketplaces entry with a local source."""
    out = []
    ekm = so.get("extraKnownMarketplaces") if isinstance(so, dict) else None
    for name, e in (ekm.items() if isinstance(ekm, dict) else []):
        src = e.get("source") if isinstance(e, dict) else None
        path = src.get("path") if isinstance(src, dict) else None
        if not isinstance(path, str):
            continue        # a remote source is fetched under plugins/marketplaces, walked there
        m = Path(_expand(path, home)); m = m if m.is_absolute() else s.parent / m
        m = m.parent.parent if m.is_file() else m       # a file source names .claude-plugin/marketplace.json
        out.append((name, path, m))
    return out


def _known(sd: Path, rel: Path, sname: str, home=None):
    """f4_5 K-033 (V2 Q2): plugins/known_marketplaces.json records every marketplace Claude Code has added, a
    directory one at its installLocation outside plugins/ (read in place). (folders to walk, findings): an entry
    without a readable installLocation, or a file that does not parse, is a finding, never a silent pass."""
    f = sd / "plugins" / "known_marketplaces.json"
    if not os.path.lexists(f):      # architetto f4_7 F5 (E23c's class): a non-regular file goes to _read, never «absent»
        return [], []
    fq = _rel(str(f), rel)
    try:
        o = json.loads(_read(f))
    except Unreadable as x:     # debugger f4_5 F9
        return [], [_unreadable(sname, fq, x)]
    except (ValueError, OSError, RecursionError):     # debugger f4_6 D2 (C01)
        return [], [{"target": "claude", "scope": sname, "file": fq, "keys": ["unparsable"], "privilege": ["hooks"]}]
    if not isinstance(o, dict):     # f4_6 K-039 (VERDICT §6.1): anything but an object is «unparsable»
        return [], [{"target": "claude", "scope": sname, "file": fq, "keys": ["unparsable"], "privilege": ["hooks"],
                     "why": f"not an object of marketplaces ({type(o).__name__})"}]
    dirs, bad = [], []
    hp = _helpers(o)        # architetto f4_8 architetto-7-1: a marketplace's headersHelper or a command source
    if hp:
        bad.append({"target": "claude", "scope": sname, "file": fq, "keys": ["command"], "privilege": ["command"], "settings": hp})
    for name in sorted(o):
        e = o[name]; loc = e.get("installLocation") if isinstance(e, dict) else None
        m = Path(_expand(loc, home)) if isinstance(loc, str) and loc else None
        if m is not None and not m.is_absolute():
            m = sd / "plugins" / m
        if m is None or not m.is_dir():
            bad.append({"target": "claude", "scope": sname, "file": fq, "keys": ["unreadable-marketplace"], "privilege": ["hooks"],
                        "why": f"known_marketplaces.{name}: installLocation {loc!r}"})
        else:
            dirs.append(m)
    return dirs, bad


GLOBAL_NAMES = (".claude.json", ".claude-custom-oauth.json", ".claude-staging-oauth.json", ".claude-local-oauth.json")


def _claude_json(p: Path, sname: str, fq: str = ".claude.json") -> list:
    """f4_7 K-044: ~/.claude.json (and $CLAUDE_CONFIG_DIR/.claude.json) is large and full of state: it is read under
    READ_CAP and only the places of non-empty «mcpServers» are reported (its top level and projects.<path>), never their
    values. A file that cannot be read or parsed is a finding, never a silent pass; an absent file is no channel."""
    if not os.path.lexists(p):     # architetto f4_7 F5 (E23c): a FIFO or a device is not «absent»; _read refuses it
        return []
    try:
        o = json.loads(_read(p))
    except Unreadable as x:
        return [_unreadable(sname, fq, x, ("mcpServers",))]
    except (ValueError, OSError, RecursionError) as x:
        return [{"target": "claude", "scope": sname, "file": fq, "keys": ["unparsable"], "privilege": ["mcpServers"],
                 **({"why": "nested too deep"} if isinstance(x, RecursionError) else {})}]
    if not isinstance(o, dict):
        return [{"target": "claude", "scope": sname, "file": fq, "keys": ["unparsable"], "privilege": ["mcpServers"],
                 "why": f"not a JSON object ({type(o).__name__})"}]
    where = ["mcpServers"] if o.get("mcpServers") not in (None, {}) else []
    pj = o.get("projects")
    if isinstance(pj, dict):
        where += [f"projects.{k}.mcpServers" for k in sorted(pj) if isinstance(pj[k], dict) and pj[k].get("mcpServers") not in (None, {})]
    elif pj is not None:
        where.append("projects")        # not an object: what the harness would read is not known, the safe side
    if not where:
        return []
    return [{"target": "claude", "scope": sname, "file": fq, "keys": ["mcpServers"], "privilege": ["mcpServers"], "where": where}]


def audit(project: Path, targets=tuple(ALLOW), env=None, home=None) -> dict:
    """home None → the HOME of env (else the process's), r2 DEFECTS A2: never skipped silently; home False → the
    project only (f4_4 Q9: no home, no CLAUDE_CONFIG_DIR and no plugin scope, as this line says)."""
    project_only = home is False
    if home is None:
        home = Path((env or os.environ).get("HOME") or Path.home())
    elif home is False:
        home = None
    f = []
    cdir = None     # debugger f4_3 D3 (R03): the folder the harness reads under CLAUDE_CONFIG_DIR is a scope too
    import ecc_bridge as B
    try:
        if not project_only:
            c = B.claude_dir(Path(home), env)
            cdir = c if os.path.abspath(c) != os.path.abspath(Path(home) / ".claude") else None
    except B.ConfigDirRefused as e:      # a CLAUDE_CONFIG_DIR swarmer cannot place is a finding, never a silent pass
        f.append({"target": "claude", "scope": "config-dir", "file": "CLAUDE_CONFIG_DIR", "keys": ["unplaceable"],
                  "privilege": [], "why": str(e)[:200]})
    scopes = [(project, "project", False)] + ([(home, "home", False)] if home else []) + ([(cdir, "config-dir", True)] if cdir else [])
    ws = Walk()     # f4_6 K-038: one CAP for every skill walk of this audit
    wc = Walk(CMD_CAP)      # f4_12 AMENDMENT_13 (PF15-CC): one CMD_CAP for the commands walks of this audit
    for scope, sname, flat in scopes:     # f4 C14 (7): the home scope too
        for t in targets:
            d, ext = AGENT_DIRS[t]
            if flat and t not in FLAT_TARGETS:
                continue
            base = scope / (d[len(".claude/"):] if flat else d)
            # f4_6 K-038: through linked folders, bounded; architetto f4_8 K-053, K-054, arbitro-6 (V7-2): every target
            # recursively, the name in any case
            m = None if ext == "SKILL.md" else (lambda n, x=ext: n.lower().endswith(x))
            files, capf = _skill_files(base, scope, sname, wc if t == "commands" else ws, m)
            f += [dict(x, target=t) for x in capf]
            for p in files:     # R8 G4c: a str; a Path only for a file that is reported
                if t == "workflows":        # architetto f4_9 A6: code the harness runs, never read as keys
                    f.append({"target": t, "scope": sname, "file": str(Path(p).relative_to(scope)), "keys": ["workflows"],
                              "privilege": ["command"]}); continue
                try:
                    ks = front_keys(p)
                except Unreadable as x:     # debugger f4_5 F9 (P2): a FIFO agent file is a finding, never a hang
                    f.append(_unreadable(sname, str(Path(p).relative_to(scope)), x, ())); continue
                bad = sorted(set(k for k in ks if k not in ALLOW[t]))
                if bad:
                    f.append({"target": t, "scope": sname,
                              "file": str(Path(p).relative_to(scope)), "keys": bad,     # f4_7 K-045: what it may hide
                              "privilege": sorted(set(bad) & PRIVILEGE | ({"hooks"} if {"unparsable-key", "unparsable"} & set(bad) else set()))})
    # debugger f4_3 D3 (R03): the settings the harness reads at home and under CLAUDE_CONFIG_DIR too
    sdirs = [(project / ".claude", project, "project")] + ([(Path(home) / ".claude", Path(home), "home")] if home else []) + \
            ([(cdir, cdir, "config-dir")] if cdir else [])
    w = Walk()      # f4_5 K-034: one bound and one seen set for every plugin walk of this audit
    for sd, rel, sname in sdirs:
        local = []      # (settings file, name, raw path, folder) of the local marketplace sources
        # architetto f4_9 K-063: «Settings.json» is the harness's settings.json on a case-insensitive file system
        try:
            sf = sorted(x for x in sd.iterdir() if x.name.lower().startswith("settings") and
                        x.name.lower().endswith(".json")) if sd.is_dir() else []
        except OSError as x:        # an unreadable harness folder is a finding (glob dropped it in silence)
            sf = []; f.append(_unreadable(sname, str(sd.relative_to(rel)), f"folder: {x.strerror}"))
        for s in sf:
            try:
                so = json.loads(_read(s))
                if not isinstance(so, dict):    # f4_6 K-039 (VERDICT §6.1): null, 42, "hooks", [] are not settings
                    f.append({"target": "claude", "scope": sname, "file": str(s.relative_to(rel)), "keys": ["unparsable"],
                              "privilege": ["hooks"], "why": f"not a JSON object ({type(so).__name__})"}); continue
                if "hooks" in so:
                    f.append({"target": "claude", "scope": sname, "file": str(s.relative_to(rel)), "keys": ["hooks"], "privilege": ["hooks"]})
                cmd = _settings_cmd(so)     # f4_7 K-043, D4; architetto f4_8: env names, headersHelper, command sources
                if cmd:
                    f.append({"target": "claude", "scope": sname, "file": str(s.relative_to(rel)), "keys": ["command"],
                              "privilege": ["command"], "settings": cmd})
                local += [(s,) + x for x in _local_sources(so, s, home)]
            except Unreadable as x:     # debugger f4_5 F9 (P2, P3): a FIFO or mode-000 settings file
                f.append(_unreadable(sname, str(s.relative_to(rel)), x))
            except (ValueError, RecursionError):     # debugger f4_6 D2 (C01): nested too deep is unparsable
                f.append({"target": "claude", "scope": sname, "file": str(s.relative_to(rel)), "keys": ["unparsable"], "privilege": []})
        known, kbad = _known(sd, rel, sname, home); f += kbad
        allowed = [os.path.realpath(x) for x in [m for *_, m in local] + known if x.is_dir()]
        f += plugin_hooks(sd, rel, sname, allowed, w, home)     # f4_4 K-028 (V2 Q7): the hooks a plugin brings
        for s, name, path, m in local:      # debugger f4_4 F6 (A02b): read in place, outside plugins/
            if m.is_dir():
                f += _walk_hooks(m, rel, sname, allowed, w, home)
            else:
                f.append({"target": "claude", "scope": sname, "file": str(s.relative_to(rel)), "keys": ["unreadable-marketplace"],
                          "privilege": ["hooks"], "why": f"extraKnownMarketplaces.{name}: {path}"})
        for m in known:                     # f4_5 K-033 (V2 Q2): a directory marketplace at its installLocation
            f += _walk_hooks(m, rel, sname, allowed, w, home)
    if os.path.lexists(project / ".mcp.json"):     # architetto f4_7 F5 (E23c's class): any kind of entry is a finding
        f.append({"target": "all", "file": ".mcp.json", "keys": ["mcpServers"], "privilege": ["mcpServers"]})
    # f4_7 K-044 (VERDICT §6.2, AMENDMENT_8): the user-scope and per-project MCP servers that `claude mcp add` writes
    cj = [(Path(home), "home")] + ([(cdir, "config-dir")] if cdir else []) if home else []
    for d, sname in cj:
        # debugger f4_7 F3: Claude Code 2.1.330 names its global config `.claude${xI()}.json` (xI() = «-custom-oauth»
        # when CLAUDE_CODE_CUSTOM_OAUTH_URL is set; «-staging-oauth», «-local-oauth» in other builds) and probes a
        # legacy `.config.json`; each is read the same way (over-reporting, the safe side)
        for n in GLOBAL_NAMES:
            f += _claude_json(d / n, sname, n)
        lg = (d / ".claude" / ".config.json", ".claude/.config.json") if sname == "home" else (d / ".config.json", ".config.json")
        f += _claude_json(lg[0], sname, lg[1])
    return {"findings": f, "hooksPath": hooks_path(project, env)}
