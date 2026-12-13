"""swarmer-ecc: what ECC's official installer would execute and change, item by item, read as text from the pin.

The plan is derived from the pin's own manifests (install-profiles.json, install-modules.json), its MANIFEST.tsv and
the inventory; nothing is run. It is printed before the user's yes and its sha256 goes into the U record.
"""
from __future__ import annotations
import json, re
from urllib.parse import urlsplit
from pathlib import Path
import ecc_util as U

_ROOTS = ROOTS = {"claude": ("~/.claude", "~/.claude/ecc/install-state.json"),
         "claude-project": ("<project>/.claude", "<project>/.claude/ecc/install-state.json")}


class Refused(Exception):
    pass


def pinned_bytes(clone: Path, rel: str, manifest_rows) -> bytes:
    """f4 C03: a file the plan reads must be the pin's bytes (its MANIFEST sha256), never the working tree as it is now."""
    want = {r["path"]: r["sha256"] for r in manifest_rows}
    b = (clone / rel).read_bytes()
    if rel not in want or U.sha256_bytes(b) != want[rel]:
        raise Refused(f"{rel} differs from the pin: re-run ecc sync before the plan")
    return b


def modules_of(clone: Path, profile: str, target: str, extra=(), manifest_rows=None):
    rd = (lambda rel: pinned_bytes(clone, rel, manifest_rows).decode("utf-8")) if manifest_rows is not None else \
        (lambda rel: (clone / rel).read_text(encoding="utf-8"))
    prof = json.loads(rd("manifests/install-profiles.json"))["profiles"]
    mods = json.loads(rd("manifests/install-modules.json"))["modules"]
    byid = {m["id"]: m for m in mods}
    want = list(prof[profile]["modules"] if isinstance(prof[profile], dict) else prof[profile]) + list(extra)
    ok = lambda m: target.replace("-project", "") in [t.replace("-project", "") for t in byid[m].get("targets", [])]
    # f4 C20: the transitive closure over «dependencies», as install-manifests.js:718-791 resolves it
    order, seen, skipped = [], set(), []
    def visit(m):
        if m in seen:
            return
        seen.add(m)
        if m not in byid or not ok(m):
            skipped.append(m); return
        for d in byid[m].get("dependencies", []) or []:
            visit(d)
        order.append(m)
    for m in want:
        visit(m)
    return [byid[m] for m in order], skipped


SUPPORTED = tuple(ROOTS)

# f4_6 sicurezza-difensiva-1/-4 (M13): where ECC's claude adapters put each source path, read as text at 4adeee67 from
# scripts/lib/install-targets/{claude-home,claude-project,helpers}.js. A path under another platform's folder is never
# copied by a claude adapter (isForeignPlatformPath); claude-home also excludes .agents; rules/ goes under rules/ecc/;
# the children of .claude-plugin/ are synced to the harness root (nativeRootRelativePath, «sync-root-children»);
# hooks-runtime's hooks/ is merged into settings.json, and its hooks.json and hooks.metadata.json are not copied.
FOREIGN = (".codex", ".cursor", ".gemini", ".hermes", ".kimi", ".kimi-code", ".vibe", ".joycode", ".opencode",
           ".openclaw", ".pi", ".codebuddy", ".qwen", ".zed", ".adal")
HOME_EXCLUDED = (".agents",)
# ECC's state store: scripts/lib/state-store/index.js resolveStateStorePath, HOME/.claude/ecc/state.db, written by
# install-apply.js (projectCanonicalInstallState, homeDir = process HOME) for every target, CLAUDE_CONFIG_DIR or not
STATE_DB = "~/.claude/ecc/state.db"


# f4_17 K-106 (AMENDMENT_22, f5_20 Q2-6, VERIFY V3/V9): every program the official commands execute on the claude and
# claude-project targets, rebuilt from Q2's execve trace (f5_20/Q2/RUN/logs/trace/) and read as text at 4adeee67 from
# install.sh, scripts/ecc.js and the require-closures of install-apply.js and uninstall.js (tests/t_r31.py checks both).
# Fields: program (the basename execve runs), args, by (the official command it runs under), when, source.
PROGRAMS = (
    ("env", "bash", "./install.sh", "always: install.sh's #! line is `/usr/bin/env bash`", "install.sh:1"),
    ("bash", "install.sh", "./install.sh", "always, through env; install.sh also re-execs `bash \"$0\"` itself when a "
     "POSIX sh without [[ runs it", "install.sh:1, install.sh:11-13"),
    ("dirname", "<install.sh path>", "./install.sh", "always, once (SCRIPT_DIR); once more per symlink hop",
     "install.sh:19, install.sh:23"),
    ("readlink", "<install.sh path>", "./install.sh", "only when install.sh is reached through a symlink, once per hop",
     "install.sh:17-21"),
    ("cygpath", "-w <checkout>/scripts/install-apply.js", "./install.sh",
     "only when `command -v cygpath` finds it on PATH (MSYS2, Git Bash, Cygwin)", "install.sh:36-37"),
    ("npm", "install --ignore-scripts --no-audit --no-fund --loglevel=error", "./install.sh",
     "only when <checkout>/node_modules is absent; npm runs under node (its #! is env node); network: the hosts of "
     "network_hosts", "install.sh:28-31"),
    ("node", "scripts/install-apply.js --profile <profile> --target <target>", "./install.sh", "always (exec)",
     "install.sh:42"),
    ("node", "scripts/install-apply.js <args> (process.execPath)", "node scripts/ecc.js install --dry-run", "always",
     "scripts/ecc.js:277-278"),
    ("git", "rev-parse HEAD", "node scripts/install-apply.js (./install.sh and the dry run)",
     "always, cwd the checkout, read-only, no network, 5 s timeout, a failure ignored; the user's global git config "
     "applies", "scripts/lib/install/plan.js:48-58 (from install-executor.js:491, plan.js:354)"),
    ("node", "scripts/uninstall.js --target <target> [--dry-run] (process.execPath)", "node scripts/ecc.js uninstall",
     "always", "scripts/ecc.js:277-278"),
)


def network_hosts(lock_text: str):
    """f4_17 K-106: the hosts npm downloads from, read from the pin's package-lock.json «resolved» URLs (Q2-4 measured
    the same set: 304 GET 200 https://registry.npmjs.org per target)."""
    hosts = {}
    for v in json.loads(lock_text).get("packages", {}).values():
        r = v.get("resolved") if isinstance(v, dict) else None
        if isinstance(r, str) and r:
            s = urlsplit(r); k = (s.scheme or "?") + "://" + (s.hostname or r)
            hosts[k] = hosts.get(k, 0) + 1
    return [{"host": urlsplit(k).hostname or k, "scheme": urlsplit(k).scheme, "resolved": n, "by": "npm install",
             "source": "package-lock.json resolved"} for k, n in sorted(hosts.items())]


def _execs(by_prefix: str) -> str:
    seen = []
    for prog, args, by, when, _src in PROGRAMS:
        if by.startswith(by_prefix):
            s = f"{prog} {args}" + ("" if when.startswith("always") else f" ({when.split(';')[0]})")
            seen.append(s)
    return "; ".join(seen)


def _under_prefix(path: str, prefixes) -> bool:
    return any(path == x or path.startswith(x + "/") for x in prefixes)


def destination(rel: str, target: str, module_id: str = "") -> str | None:
    """The path under the harness folder where ECC's claude adapter writes the source file rel; None when it does not
    copy it (another platform's folder, .agents for the home target, hooks.json merged into settings.json)."""
    if _under_prefix(rel, FOREIGN) or (target == "claude" and _under_prefix(rel, HOME_EXCLUDED)):
        return None
    if module_id == "hooks-runtime" and rel in ("hooks/hooks.json", "hooks/hooks.metadata.json"):
        return None
    if rel.startswith("rules/"):
        return "rules/ecc/" + rel[len("rules/"):]
    if rel.startswith(".claude-plugin/"):
        return rel[len(".claude-plugin/"):]
    return rel


def plan(clone, manifest_rows, features, profile="minimal", target="claude", pin=None, claude_dir=None):
    """f4_3 K-011: with CLAUDE_CONFIG_DIR set, claude_dir is the folder ECC's installer writes (ecc_bridge.claude_dir),
    and the write set names it in place of «~/.claude»; without it the disclosure is byte-equal to round 2's."""
    ROOTS = dict(_ROOTS)
    if claude_dir and target == "claude":
        ROOTS["claude"] = (claude_dir, claude_dir.rstrip("/") + "/ecc/install-state.json")
    clone = Path(clone)
    if target not in SUPPORTED:   # f4 C04: no «?» write set; a target the disclosure cannot name is refused
        raise Refused(f"target {target}: the disclosure covers {', '.join(SUPPORTED)} only")
    sel, skipped = modules_of(clone, profile, target, manifest_rows=manifest_rows)
    files, dest = [], {}
    for m in sel:
        for p in m.get("paths", []):
            for r in manifest_rows:
                if r["path"] == p or r["path"].startswith(p.rstrip("/") + "/"):
                    dq = destination(r["path"], target, m["id"])
                    if dq is not None:      # f4_6 sicurezza-difensiva-4: only what the claude adapter copies
                        files.append(r); dest[r["path"]] = dq
    # f4_6 sicurezza-difensiva-1: the extra files the claude adapters write (scripts/package.json for commands-core's
    # scripts; scripts/{hooks,lib}/package.json for claude-project's hooks-runtime)
    extra = []
    if any(m["id"] == "commands-core" and any(p.startswith("scripts/") for p in m.get("paths", [])) for m in sel):
        extra.append("scripts/package.json")
    if target == "claude-project" and any(m["id"] == "hooks-runtime" for m in sel):
        extra += ["scripts/hooks/package.json", "scripts/lib/package.json"]
    paths = {r["path"] for r in files}
    feats = {f["item"]: f for f in features}
    items = []

    def add(what, kind, executes, changes, conflict, detail):
        items.append({"n": len(items) + 1, "what": what, "kind": kind, "executes": executes, "changes": changes,
                      "conflict": conflict, "detail": detail})
    pkg = json.loads(pinned_bytes(clone, "package.json", manifest_rows).decode("utf-8"))
    lock = pinned_bytes(clone, "package-lock.json", manifest_rows).decode("utf-8")
    deps = pkg.get("dependencies", {})
    exact = sum(bool(re.fullmatch(r"\d+\.\d+\.\d+", v)) for v in deps.values()); integ = lock.count('"integrity"')
    # f4_6 sicurezza-difensiva-5 (M13): npm rewrites the checkout's yarn.lock when the pin ships one
    yarn = any(r["path"] == "yarn.lock" for r in manifest_rows)
    hosts = network_hosts(lock)
    add("./install.sh: npm install --ignore-scripts (only when node_modules is absent)", "install",
        _execs("./install.sh") + "; network: " + (", ".join(h["host"] for h in hosts) or "none named in the lock"),
        "<checkout>/node_modules" + (", <checkout>/yarn.lock (rewritten by npm)" if yarn else ""),
        "downloads at install time (the user's yes)",
        f"{len(deps)} dependencies, {exact} exact; {integ} integrity hashes in package-lock.json")
    add("node scripts/install-apply.js --profile %s --target %s" % (profile, target), "install",
        "node; " + _execs("node scripts/install-apply.js"), ROOTS.get(target, ("?",))[0],
        "", f"{len(sel)} modules: {', '.join(m['id'] for m in sel)}; skipped: {', '.join(skipped) or 'none'}")
    add("files copied", "files", "no", ROOTS.get(target, ("?",))[0], "", f"{len(files)} files from the pin")
    add("install-state written", "state", "no", ROOTS.get(target, ("?", "?"))[1], "", "ecc.install.v1, owned by ECC")
    # f4_6 sicurezza-difensiva-2 (M13): the SQLite state store, in HOME for every target (claude-project included)
    add("ECC state store written", "state", "no", STATE_DB, "", "SQLite, owned by ECC; ECC's uninstall rewrites it")
    # f4_6 sicurezza-difensiva-4 (M13): the settings.json keys ECC's installer writes (scripts/lib/install/apply.js,
    # claude-commit-attribution.js, the claude adapters' merge-hook-ids), read as text
    keys = []
    if any(not d.startswith("docs/") for d in dest.values()) or extra:
        keys.append("includeCoAuthoredBy: false (only when no attribution preference is set)")
    if any(m["id"] in ("hooks-runtime", "config-health") for m in sel):
        keys.append("hooks (merged by hook id)")
    add("settings keys written", "settings", "no", ROOTS[target][0] + "/settings.json", "",
        "; ".join(keys) or "none")
    scripts = pkg.get("scripts", {})
    lifecycle = sorted(k for k in scripts if k in ("preinstall", "install", "postinstall", "prepare", "prepack", "postpack"))
    add("package.json lifecycle scripts", "s8-9", "only on a git-dependency install or npm pack", "-",
        "" if not lifecycle else "prepack runs build:opencode when npm installs a git dependency",
        f"{len(scripts)} scripts; lifecycle: {', '.join(lifecycle) or 'none'}; bins {len(pkg.get('bin', {}))}")
    hooks = [f for f in features if f["kind"] == "hook" and f["item"].startswith("hooks/hooks.json#")]
    if any(m["id"] == "hooks-runtime" for m in sel):
        for h in hooks:
            add(f"hook {h['event']} {h['matcher'] or '*'}", "hook", f"{h['runner']} -e resolver → {h['scripts'] or h['hook_id']}",
                "settings hooks key (plugin-managed or merged)", "D7 (no hooks in the user's settings); never-adopt #1",
                h["item"])
    else:
        add("hooks", "hook", "none", "none", "", f"profile {profile} excludes hooks-runtime: 0 of {len(hooks)} hook commands")
    for nm, nv in (("scripts/auto-update.js", "never-adopt #6: git pull then run the pulled installer, no pin"),
                   ("scripts/sync-ecc-to-codex.sh", "never-adopt #8: sets the global core.hooksPath"),
                   ("scripts/hooks/mcp-health-check.js", "never-adopt #7: starts MCP servers from a hook"),
                   ("scripts/hooks/post-edit-accumulator.js", "s8-5: a predictable /tmp file")):
        if nm in paths:
            add(f"{nm} installed", "script", "only when invoked (or by a hook)", ROOTS.get(target, ("?",))[0], nv, "")
    mcp = [f for f in features if f["kind"] == "mcp"]
    if "mcp-configs/mcp-servers.json" in paths:
        for s in mcp:
            add(f"MCP server {s['item'].split('#', 1)[1]}", "mcp", f"{s['runner']} {s['spec']}".strip(),
                "only if the user merges it into a config", "never-adopt #7 as a configuration" +
                ("; unpinned" if s["pinned"] == "n" else "") + ("; @latest" if s["latest"] == "y" else ""),
                f"pinned {s['pinned']}; tokens {s['tokens'] or 'none'}")
    npx_lines = 0
    for r in files:
        if r["text"] == "y" and r["path"].endswith(".md"):
            t = (clone / r["path"]).read_text(encoding="utf-8")
            npx_lines += len(re.findall(r"\bnpx\s+(?!-)(@?[A-Za-z0-9][\w./-]*)(?![@\w])", t))
    add("instructions that tell the agent to run npx without a version", "s8-3", "by the agent, if it follows them",
        "-", "never-adopt #9", f"{npx_lines} occurrences in the installed text")
    # f4 C24 + economista E11: rules are loaded into every session (README «always-loaded»); name them and their size
    rules = [r for r in files if r["path"].startswith("rules/")]
    lists = [r for r in files if r["path"].startswith(("agents/", "commands/")) or r["path"].endswith("/SKILL.md")]
    add("rules loaded into every session of the harness", "context", "no", ROOTS[target][0] + "/rules/ecc",
        "every agent reads text outside its sealed brief (provenance of every line)",
        f"{len(rules)} files, {sum(int(r['bytes']) for r in rules)} B installed under rules/ (README «always-loaded»; "
        f"the bytes the harness loads per session are not verified); "
        f"{len(lists)} agent/command/skill files listed by the harness")
    execs = [r for r in files if feats.get(r["path"], {}).get("executes") == "y"]
    add("executable files installed", "exec", "only when ECC or the agent runs them", ROOTS.get(target, ("?",))[0],
        "nothing of it is run by swarmer", f"{len(execs)} files")
    out = {"format": "swarmer-ecc-disclosure/2", "pin": pin, "profile": profile, "target": target,
           "official_command": f"./install.sh --profile {profile} --target {target}",
           "official_dry_run": f"node scripts/ecc.js install --profile {profile} --target {target} --dry-run",
           # f4 C29: --target, or ECC's uninstall removes every target's install in home and project
           "official_uninstall": f"node scripts/ecc.js uninstall --target {target} --dry-run; "
                                 f"node scripts/ecc.js uninstall --target {target}",
           # f4 C02: npm install adds node_modules/ and the verified clone would then refuse; run in a fresh copy
           "run_in": "a fresh copy of the verified tree, never the verified clone",
           "upstream": "https://github.com/affaan-m/ECC", "modules": [m["id"] for m in sel],
           # f4_17 K-106: every program executed, with its condition and source line, and the network hosts
           "programs": [{"program": a, "args": b, "by": c, "when": w, "source": s} for a, b, c, w, s in PROGRAMS],
           "network_hosts": hosts,
           "write_set": sorted({ROOTS[target][1], ROOTS[target][0] + "/settings.json"} |
                               {ROOTS[target][0] + "/" + dest[r["path"]] for r in files} |
                               {ROOTS[target][0] + "/" + x for x in extra} | {STATE_DB} |
                               ({"<project>/CLAUDE.md"} if target == "claude-project" else set())),   # f4 C21
           "items": items}
    if "hooks-runtime" in out["modules"]:
        # f4_20 (AMENDMENT_31 item 4, Q2 proposal 10, U-3d458da1abe9): a profile with ECC's hook runtime is installed by
        # swarmer-ecc 1.0 only with --no-hooks: the disclosure names that command, and R31 reads it (minimal's bytes and
        # sha256 are unchanged: it selects no hook runtime)
        out["official_command_no_hooks"] = f"./install.sh --profile {profile} --target {target} --no-hooks"
        out["official_dry_run_no_hooks"] = (f"node scripts/ecc.js install --profile {profile} --target {target} --no-hooks "
                                            "--dry-run")
    out["sha256"] = U.sha256_bytes(U.jdump(out).encode())
    return out
