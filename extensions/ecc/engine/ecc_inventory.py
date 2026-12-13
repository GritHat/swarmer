"""swarmer-ecc: the features of a verified pin, regenerated from its MANIFEST.tsv and its admitted text (K8).

Nothing is hard-coded per pin: every row is derived from paths, modes and the JSON of the pin's own configuration
files, read as data. The family rules follow gap-3's Note 2 (slice 5's kinds → E01-E35); a path no rule places is
«unclassified», and `check` refuses it until a rule or a CROSSWALK-style row places it (E35: sync refuses
unclassified items).
"""
from __future__ import annotations
import hashlib, json, re
from pathlib import Path

LANGS = ("bengali|cpp|csharp|dart|django|fastapi|flutter|fsharp|gdscript|go|java|kotlin|php|python|pytorch|react|"
         "ruby|rust|swift|typescript|vue|harmonyos|mle|rag-pipeline|network-config|database|healthcare")
AGENT_CONF = {"conversation-analyzer", "loop-operator", "opensource-forker"}          # gap-3 E04
AGENT_MISS = {"marketing-agent", "seo-specialist", "chief-of-staff"}                  # gap-3 E03
EXEC_EXT = {".js", ".mjs", ".cjs", ".ts", ".sh", ".ps1", ".py", ".rs", ".bash", ".zsh", ".rb", ".go"}
CONTEXT_INJECT = {"session-start.js", "session-end.js", "pre-compact.js", "evaluate-session.js",
                  "session-end-marker.js", "user-prompt-submit.js"}                   # gap-3 E19


def kind_family(path: str, mode: str) -> tuple[str, str]:
    p = path; parts = p.split("/"); top = parts[0]; name = parts[-1]; stem = name.rsplit(".", 1)[0]
    ext = "." + name.rsplit(".", 1)[1] if "." in name else ""
    if top == "agents" and len(parts) == 2 and ext == ".md":
        if stem in AGENT_CONF:
            return "agent", "E04"
        if stem in AGENT_MISS:
            return "agent", "E03"
        if re.fullmatch(rf"({LANGS})-(reviewer|build-resolver|app-resolver)", stem):
            return "agent", "E02"
        return "agent", "E01"
    if top == "commands" and ext == ".md":
        return "command", "E06"
    if top == "legacy-command-shims":
        return "legacy-shim", "E06"
    if top == "skills" and len(parts) >= 3:
        if name == "SKILL.md":
            return "skill", "E09"
        if mode == "100755" or ext in EXEC_EXT:
            return "skill-file:exec", "E12"
        if "hooks" in parts:
            return "skill-file:hook", "E20" if "continuous-learning" in p else "E18"
        if "continuous-learning" in p or "instinct" in p:
            return "skill-file", "E20"
        return "skill-file", "E09"
    if top == "rules":
        if len(parts) >= 3 and parts[1] == "common":
            return "rule", "E13"
        return ("rule", "E14") if ext == ".md" else ("rule-pack", "E14")
    if top == "contexts":
        return "context", "E15"
    if p in ("AGENTS.md", "CLAUDE.md", "SOUL.md") or name in ("AGENTS.md", "CLAUDE.md", "GEMINI.md") and top.startswith("."):
        return "instruction-file", "E16"
    if top == "hooks":
        return ("hook-config", "E17") if ext == ".json" else ("hook", "E18")
    if top == "scripts" and len(parts) >= 3 and parts[1] == "hooks":
        if name in CONTEXT_INJECT:
            return "hook-script", "E19"
        return "hook-script", "E17"
    if top == "mcp-configs" or name == ".mcp.json":
        return "mcp-config", "E27"
    if top in (".claude", ".claude-plugin", ".codex", ".codex-plugin", ".cursor", ".gemini", ".agents", ".opencode",
               ".kiro", ".pi", "pi", ".qwen", ".zed", ".adal", ".antigravity-plugin", ".codebuddy", ".joycode",
               ".grok-plugin", ".kimi-code", ".vibe", "plugins", ".hermes", ".openclaw", ".qoder", ".trae",
               ".windsurf", ".copilot", ".augment", ".roo", ".cline"):
        return "harness-adapter", "E28"
    if top == "scripts" and len(parts) >= 3 and parts[1] in ("codex", "codex-git-hooks", "antigravity"):
        return "script:" + parts[1], "E28" if parts[1] != "codex-git-hooks" else "E29"
    if p in ("install.sh", "install.ps1", "package.json", "package-lock.json", "yarn.lock", "pyproject.toml") or \
            top == "scripts" and re.match(r"(install|uninstall|setup|repair|doctor|list-installed|auto-update|release|"
                                         r"sync-ecc|ecc\.js)", name):
        return "install", "E29"
    if top in ("manifests", "schemas", "config", "scaffolds", "integrations") or p in ("agent.yaml", "greptile.json"):
        return "manifest", "E30"
    if top == "scripts" and re.match(r"(dashboard|control-pane|status|statusline|cost|loop-status|operator-readiness|"
                                     r"orchestration-status|session-inspect)", name):
        return "dashboard", "E31"
    if top == "docs" or ext == ".md" and len(parts) == 1:
        return "docs", "E32"
    if top == "scripts" and len(parts) >= 3 and parts[1] == "lib" and name == "project-detect.js":
        return "script:lib project-detect", "E33"
    if top in ("scripts", "tests", "ecc2", "docker", "src", "examples", "assets", "workflows", ".github") \
            or p in ("ecc_dashboard.py", "commitlint.config.js", "eslint.config.js", "VERSION", "LICENSE",
                     ".gitignore", ".gitattributes", ".gitleaksignore", ".env.example", ".coderabbit.yaml",
                     ".npmignore", ".prettierrc", ".markdownlint.json", ".nvmrc", ".editorconfig", ".mcp.json"):
        return "other", "E35" if p in ("VERSION", "LICENSE") else "E34"
    if top.startswith("."):
        return "harness-adapter", "E28"
    return "unclassified", ""


def executes(path: str, mode: str) -> bool:
    name = path.rsplit("/", 1)[-1]; ext = "." + name.rsplit(".", 1)[1] if "." in name else ""
    return mode == "100755" or ext in EXEC_EXT


SEG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*", re.ASCII)     # FORMATS_2 A.3 [PP]
HOOK_FILE = r"hooks/[A-Za-z0-9_.-]*hooks\.json"     # V10-5 (f4_11): the hook files whose «#» parts the engine splits; ecc_ledger uses it too


class InventoryRefused(ValueError):
    """FORMATS_2 A.3 [PP]: a server or event name outside `seg` is refused by name, never rewritten."""


def seg_ok(name, what: str, rel: str) -> str:
    if not isinstance(name, str) or not SEG.fullmatch(name):
        raise InventoryRefused(f"{rel}: {what} name {name!r} is outside the path#pointer grammar")
    return name


NPX_PIN = re.compile(r"^(@[^/@\s]+/)?[^@\s]+@\d+\.\d+\.\d+([-+][0-9A-Za-z.-]+)?$")
UVX_PIN = re.compile(r"^[A-Za-z0-9_.\[\]-]+(==|@)\d+(\.\d+)*$")


def package_spec(args: list) -> str | None:
    for a in args:
        if isinstance(a, str) and not a.startswith("-"):
            return a
    return None


def mcp_items(clone: Path, rel="mcp-configs/mcp-servers.json") -> list[dict]:
    try:
        data = json.loads((clone / rel).read_text(encoding="utf-8"))
    except ValueError:
        return [{"item": f"{rel}#!unparsable", "kind": "mcp", "family": "", "runner": "", "spec": "", "pinned": "n",
                 "latest": "n", "tokens": "", "executes": "y"}]
    out = []
    for name, v in sorted(data.get("mcpServers", {}).items()):
        seg_ok(name, "server", rel)
        cmd = v.get("command"); args = v.get("args", []); url = v.get("url")
        runner = cmd if cmd in ("npx", "uvx", "bunx", "pnpm", "docker") else ("remote" if url else "local")
        spec = package_spec(args) if runner in ("npx", "uvx", "bunx") else None
        pinned = bool(spec and (NPX_PIN.match(spec) if runner in ("npx", "bunx") else UVX_PIN.match(spec)))
        tokens = sorted(k for k in (v.get("env") or {}) if re.search(r"KEY|TOKEN|SECRET|PAT|PASSWORD", k))
        out.append({"item": f"{rel}#{name}", "kind": "mcp", "family": "E27", "runner": runner, "spec": spec or "",
                    "pinned": "y" if pinned else ("n" if runner in ("npx", "uvx", "bunx") else "-"),
                    "latest": "y" if spec and spec.endswith("@latest") else "n", "tokens": ",".join(tokens),
                    "executes": "y" if runner != "remote" else "n",     # debugger F10 (C33): what it runs, no env value
                    "spec_sha256": hashlib.sha256(json.dumps([cmd, args, url, sorted(v.get("env") or {})],
                                                             sort_keys=True).encode()).hexdigest()})
    return out


HOOK_REF = re.compile(r"(scripts/hooks/[A-Za-z0-9_.-]+\.js|run-with-flags\.js[^'\"]*['\"]([a-z]+:[A-Za-z0-9:_-]+))")


def hook_items(clone: Path, rel: str) -> list[dict]:
    try:
        data = json.loads((clone / rel).read_text(encoding="utf-8"))
    except ValueError:      # fail closed: an unparsable hook config is one unclassified, executing item
        return [{"item": f"{rel}#!unparsable", "kind": "hook", "family": "", "event": "", "matcher": "", "hook_id": "",
                 "scripts": "", "runner": "", "executes": "y", "timeout": ""}]
    hooks = data.get("hooks", data) if isinstance(data, dict) else {}
    out = []
    if not isinstance(hooks, dict):
        return out
    for ev in sorted(hooks):
        seg_ok(ev, "event", rel)
        arr = hooks[ev] if isinstance(hooks[ev], list) else []
        for i, grp in enumerate(arr):
            inner = grp.get("hooks", [grp]) if isinstance(grp, dict) else []
            for j, h in enumerate(inner):
                if not isinstance(h, dict) or h.get("type", "command") != "command" or "command" not in h:
                    continue
                c = h["command"]
                ids = re.findall(r"['\"]((?:pre|post|stop|session|pre-compact|user|notify|subagent)[a-z-]*:[A-Za-z0-9:_.-]+)['\"]", c)
                scripts = sorted(set(re.findall(r"scripts/hooks/[A-Za-z0-9_.-]+\.js", c)))
                out.append({"item": f"{rel}#{ev}/{i}/{j}", "kind": "hook", "family": "E19" if ev in (
                    "SessionStart", "UserPromptSubmit", "PreCompact", "SessionEnd") else "E17", "event": ev,
                    "matcher": grp.get("matcher", "") if isinstance(grp, dict) else "", "hook_id": ",".join(ids[:3]),
                    "scripts": ",".join(scripts), "runner": c.split()[0] if c.split() else "",
                    "executes": "y", "timeout": h.get("timeout", ""),
                    "cmd_sha256": hashlib.sha256(c.encode("utf-8", "surrogatepass")).hexdigest()})   # debugger F10 (C33)
    return out


def inventory(manifest_rows: list[dict], clone: Path) -> list[dict]:
    """One feature row per MANIFEST entry, plus one per hook command and per MCP server."""
    out = []
    for r in manifest_rows:
        k, f = kind_family(r["path"], r["mode"])
        out.append({"item": r["path"], "kind": k, "family": f, "executes": "y" if executes(r["path"], r["mode"]) else "n",
                    "sha256": r["sha256"], "text": r["text"]})
    paths = {r["path"] for r in manifest_rows}
    for rel in sorted(p for p in paths if re.fullmatch(HOOK_FILE, p)):
        out += hook_items(clone, rel)
    if "mcp-configs/mcp-servers.json" in paths:
        out += mcp_items(clone)
    return out
