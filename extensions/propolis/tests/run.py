#!/usr/bin/env python3
"""propolis tests: the one runner of the shipped tree (P1.1, PLAN_R4 §1 and §3; stdlib only, Python >= 3.10).

It joins the owners' suites that run without a lab or a clone (B1's engine checks, B2's skeleton checks, B3's chooser
checks), P-J1 (E5: the lint «XVER = SF current», with its selftest), P-J4 (E6: tests/fixtures/pj4.json, force-tracked
derived files, en and it, both stores, no git) and the ports of the owners' lab harnesses that P1.2 re-runs on M1
(group port: H-001 Q1-Q4 = N3, N4, N6, D-H1 with --sweep off; Q7 and the forged deltas; forged.py; H-023 N21, N23).
The modules are found by relative path from this file (../engine), so the runner tests the tree it sits in, or --ext.

usage: python3 -I -B tests/run.py [--ext DIR] [--work DIR] [--swarm DIR] [--only G[,G]] [--list] [--json FILE]
                                  [--python EXE[,EXE]] [--floor EXE[,EXE]] [--git]
  groups: seal, pj1, engine, pj4, skeleton, chooser, port
  --python: run the whole suite once per interpreter (each as `EXE -I -B run.py ...`) and report per interpreter; an
            interpreter below 3.10 must exit 6 with one line (FLOOR-OK). --floor: the < 3.10 interpreters K6 runs.
  --git: allow the cases that need a git work tree (N21 inside git); they run `git init` in a throwaway fixture only.
exits: 0 no FAIL (PASS, SKIP and XFAIL allowed); 1 at least one FAIL; 2 usage; 6 Python < 3.10; 7 internal error.
With --python: 0 when every interpreter >= 3.10 has 0 FAIL and 0 XFAIL and every one below exits 6; else 1.
A case whose module is absent is SKIP and names the slice that owns it. No case is bound to a known fix at P1.1 (A3 and
A4 are plain cases now). Writes only under --work (default: a fresh temporary folder, removed).
"""
import sys

if sys.version_info < (3, 10):
    sys.stderr.write("propolis tests: Python >= 3.10 is required\n")
    sys.exit(6)

import ast, hashlib, json, os, re, shutil, subprocess, tempfile, time, traceback  # noqa: E401,E402
from pathlib import Path  # noqa: E402

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent

# P-J1: the x/ key class version that is current. PLAN_R4 §1 keeps B1's pnav-x4 (NFC terms); the SF/2 addendum (coordinator,
# P1.1) makes pnav-x4 SF's current value. One constant: when a later addendum names another value, change it here.
SF_XVER = "pnav-x4"
XTAG = re.compile(r"\bpnav-x[0-9]+\b")
XVER_ASSIGN = re.compile(r"""^\s*XVER\s*=\s*["']([^"']*)["']""")
XALLOW = re.compile(r"(?i)\bmoves? from\b|refus|instead of|supersed|\bold\b")      # J1 SF2-2's own allowance

# the deny list the contract requires in nav.py: B2's 16 names and the five api-key patterns of U-b81acd029907
DENY_B2 = [".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "id_dsa*", "id_ecdsa*", "id_ed25519*",
           ".netrc", ".npmrc", ".pypirc", ".git-credentials", "credentials", "secrets.*"]
DENY_KEYS = ["*api_key*", "*apikey*", "*_key.txt", "*token*", "*secret*"]
# network and provider modules that must never be imported by the shipped tree
NET = ("http", "urllib.request", "urllib3", "socket", "ssl", "ftplib", "smtplib", "telnetlib", "xmlrpc", "requests",
       "httpx", "aiohttp", "anthropic", "openai", "google.generativeai", "google.genai", "mistralai", "cohere", "ollama")
# S1 is deny by default (P1.2 f4): an import passes only if its top module is in this stdlib allow-list (none of it opens a
# connection) or is a shipped engine module; NET above stays as a second, explicit deny. Widen STDLIB_OK only by a reviewed
# edit of this line.
STDLIB_OK = frozenset("argparse ast contextlib datetime errno fcntl fnmatch fractions hashlib heapq importlib json math "
                      "msvcrt os pathlib re resource shutil stat subprocess symtable sys tempfile threading time unicodedata".split())
# computed imports: every call below is listed by S1; it passes only at a declared (file, call) pair, else FAIL
DYN_CALLS = ("__import__", "import_module", "spec_from_file_location", "spec_from_loader", "exec_module", "load_module",
             "load_source", "run_module", "run_path")
# DYN_OK: (file, call) -> reason; each pair is allowed once (a second call of the same pair is a hit, f4 countercheck A1 g),
# and an import_module/__import__ argument must be a literal shipped module or a literal dict of them (DYN_ARG_LOCAL)
DYN_OK = {("engine/propolis.py", "import_module"): "a literal dict of three shipped modules: trace_ledger, pcodec, pblock",
          ("engine/pcodec.py", "spec_from_file_location"): "a codec file engine/codecs/<tag>.py (shipped, scanned here)",
          ("engine/pcodec.py", "exec_module"): "the same codec module",
          ("engine/certchoose.py", "spec_from_file_location"): "engine/navlink.py (shipped, scanned here)",
          ("engine/certchoose.py", "exec_module"): "the same navlink module"}
# programs that talk to a network: a string constant equal to one of them in a shipped .py is a FAIL (argv such as ['curl'])
NET_ARGV = frozenset("curl wget ssh scp sftp nc ncat netcat telnet ftp rsync socat".split())
DYN_ARG_LOCAL = ("import_module", "__import__")
# f4 revision (countercheck A1 a-f): names that run code from a string, reached by any path (called, aliased or by attribute);
# a shell (os.system/os.popen/shell=True); a git subcommand that talks to a remote; a URL scheme; Python in a string constant
EXEC_NAMES = frozenset(("exec", "eval", "compile", "__builtins__", "builtins"))
SHELL_CALLS = frozenset(("system", "popen", "spawnl", "spawnlp", "spawnv", "spawnvp", "execl", "execlp", "execv", "execvp",
                         "execve", "execvpe", "startfile"))
GIT_NET = frozenset("fetch clone push pull ls-remote submodule remote archive request-pull send-email".split())
URL_RX = re.compile(r"(?i)\b(?:https?|ftp|ssh|git|rsync|wss?)://")

SLICE = {"engine": "L-engine", "pj4": "L-engine", "skeleton": "L-skeleton", "chooser": "L-chooser", "seal": "L-tests",
         "pj1": "L-tests", "port": "L-engine"}
CASES = []


class Skip(Exception):
    pass


def case(group, cid, needs=(), known=None):
    def deco(f):
        CASES.append({"group": group, "id": cid, "needs": tuple(needs), "known": known, "f": f, "doc": (f.__doc__ or "").strip()})
        return f
    return deco


class Ctx:
    def __init__(self, ext, work, swarm, floor=(), allow_git=False):
        self.ext, self.work, self.swarm, self.floor, self.allow_git = ext, work, swarm, list(floor), allow_git
        self.eng = ext / "engine"
        self.env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(work), GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_NOSYSTEM="1", LC_ALL="C.UTF-8", PYTHONDONTWRITEBYTECODE="1")
        self.n = 0

    def tmp(self, name):
        self.n += 1
        d = self.work / f"{self.n:03d}_{name}"
        d.mkdir(parents=True)
        return d

    def py(self, *args, cwd=None, timeout=120, exe=None):
        r = subprocess.run([exe or sys.executable, "-I", "-B", *map(str, args)], capture_output=True, timeout=timeout,
                           env=self.env, cwd=str(cwd or self.work))
        return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")

    def nav(self, root, state, *args, timeout=120):
        return self.py(self.eng / "nav.py", "--root", root, "--state", state, *args, timeout=timeout)

    def pyc(self, code, timeout=120):
        """run code with the engine folder first on sys.path (the relative import of the shipped modules)"""
        pre = f"import sys; sys.path.insert(0, {str(self.eng)!r}); sys.dont_write_bytecode = True\n"
        return self.py("-c", pre + code, timeout=timeout)


def plant(root, files):
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))


def wcopy(src, dst):
    """a writable throwaway copy (the tree under test may be read-only)"""
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("tests", "__pycache__"), copy_function=shutil.copyfile)
    for p in [dst, *dst.rglob("*")]:
        os.chmod(p, 0o700 if p.is_dir() else 0o600)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def shipped_files(ext, suffixes=None):
    out = []
    for p in sorted(ext.rglob("*")):
        rel = p.relative_to(ext)
        if not p.is_file() or rel.parts[0] == "tests" or "__pycache__" in rel.parts:
            continue
        if suffixes is None or p.suffix in suffixes:
            out.append(p)
    return out


def shipped_tests(ext):
    """the files under tests/ (they ship with the extension), __pycache__ excluded"""
    t = ext / "tests"
    return sorted(p for p in t.rglob("*") if p.is_file() and "__pycache__" not in p.relative_to(ext).parts) if t.is_dir() else []


def files_tsv(state):
    fs = sorted(Path(state).glob("*/index/files.tsv"))
    if len(fs) != 1:
        return None, fs
    rows = fs[0].read_bytes().decode("utf-8", "surrogateescape").split("\n")[1:]
    return [r.split("\t")[0] for r in rows if r], fs


# ------------------------------------------------------------------------------------------------------------- seal
def _netmod(m):
    return any(m == x or m.startswith(x + ".") for x in NET)


def s1_scan(ext, files, local):
    """S1's rule on files: (hits, computed). An import passes only if its top module is in STDLIB_OK or `local` (the shipped
    engine module names) and no dotted name it binds is in NET (`from urllib import request` binds urllib.request); a
    relative import must name a local module; every DYN_CALLS call is listed in `computed` and is a hit unless its
    (file, call) pair is in DYN_OK; importing a DYN_CALLS name by `from … import` (an alias the scan cannot follow), a
    reference to one that is not called, and a call to exec/eval are hits; so is a string constant in NET_ARGV"""
    hits, computed = [], []
    for p in files:
        rel = str(p.relative_to(ext))
        try:
            tree = ast.parse(p.read_bytes(), rel)
        except SyntaxError as e:
            hits.append(f"{rel}: unparsable {e.lineno}")
            continue
        called = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
        seen = {}
        for n in ast.walk(tree):
            bad = []
            if isinstance(n, ast.Name) and n.id in EXEC_NAMES or isinstance(n, ast.Attribute) and n.attr in EXEC_NAMES - {"compile"}:
                bad.append(f"code from a string: {n.id if isinstance(n, ast.Name) else n.attr}")
            if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute)):
                fn = n.func.id if isinstance(n.func, ast.Name) else n.func.attr
                if fn in SHELL_CALLS:
                    bad.append(f"shell or exec call {fn}")
                if any(k.arg == "shell" and not (isinstance(k.value, ast.Constant) and k.value.value is False) for k in n.keywords):
                    bad.append("shell= not literally False")
            if isinstance(n, ast.Import):
                for a in n.names:
                    if a.name.split(".")[0] not in STDLIB_OK | local or _netmod(a.name):
                        bad.append(f"import {a.name}")
            elif isinstance(n, ast.ImportFrom):
                mod = n.module or ""
                top = mod.split(".")[0]
                if (n.level and top not in local) or (not n.level and top not in STDLIB_OK | local) or _netmod(mod):
                    bad.append(f"from {'.' * n.level}{mod} import")
                for a in n.names:
                    if _netmod(f"{mod}.{a.name}"):
                        bad.append(f"from {mod} import {a.name}")
                    if a.name in DYN_CALLS:
                        bad.append(f"from {mod} import {a.name} (aliased computed import)")
            elif isinstance(n, ast.Call):
                f = n.func
                name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
                if name in DYN_CALLS:
                    computed.append(f"{rel}:{n.lineno} {name}")
                    seen[(rel, name)] = seen.get((rel, name), 0) + 1
                    if (rel, name) not in DYN_OK:
                        bad.append(f"computed import {name} (undeclared)")
                    elif seen[(rel, name)] > 1:
                        bad.append(f"computed import {name} (declared once, called again)")
                    if name in DYN_ARG_LOCAL and not _local_arg(n.args[0] if n.args else None, local):
                        bad.append(f"computed import {name} of a module not literally shipped")
            elif isinstance(n, (ast.Name, ast.Attribute)) and id(n) not in called:
                name = n.id if isinstance(n, ast.Name) else n.attr
                if name in DYN_CALLS:
                    bad.append(f"reference to {name} not called (escapes the scan)")
            elif isinstance(n, ast.Constant) and isinstance(n.value, str):
                bad += _str_net(n.value, local)
            hits += [f"{rel}:{getattr(n, 'lineno', 0)} {b}" for b in bad]
    return hits, computed


def _local_arg(a, local):
    """an import_module/__import__ argument names a shipped module literally: a str constant, or a literal dict of them
    subscripted"""
    if isinstance(a, ast.Constant) and isinstance(a.value, str):
        return a.value.split(".")[0] in local
    if isinstance(a, ast.Subscript) and isinstance(a.value, ast.Dict):
        return all(isinstance(v, ast.Constant) and isinstance(v.value, str) and v.value.split(".")[0] in local
                   for v in a.value.values)
    return False


def _str_net(s, local):
    """S1 on a string constant: a network program as its first token (any path), a git network subcommand alone or after
    «git», a URL scheme, or Python source whose imports fail S1's import rule (a `-c` child)"""
    bad, toks = [], s.split()
    if toks and toks[0].replace("\\", "/").rsplit("/", 1)[-1] in NET_ARGV:
        bad.append(f"network program {toks[0]!r}")
    if s in GIT_NET or len(toks) > 1 and toks[0].rsplit("/", 1)[-1] == "git" and toks[1] in GIT_NET:
        bad.append(f"git network subcommand {s[:40]!r}")
    if URL_RX.search(s):
        bad.append(f"URL {s[:40]!r}")
    if "import" in s:
        try:
            sub = ast.parse(s)
        except (SyntaxError, ValueError):
            sub = None
        for m in ast.walk(sub) if sub else ():
            names = [a.name for a in m.names] if isinstance(m, ast.Import) else [m.module or ""] if isinstance(m, ast.ImportFrom) else []
            bad += [f"import {x} in a string" for x in names if x.split(".")[0] not in STDLIB_OK | local or _netmod(x)]
    return bad


S1_PROBES = {"socket": "import socket\n", "from_urllib": "from urllib import request\n", "imaplib": "import imaplib\n",
             "alias_import_module": "from importlib import import_module as im\nim('socket')\n",
             "asyncio": "import asyncio\n", "curl_argv": "import subprocess\nsubprocess.run(['curl', 'x'])\n",
             "dunder_import": "m = __import__('so' + 'cket')\n", "undeclared_import_module": "import importlib\nimportlib.import_module('x')\n",
             "escaped_ref": "import importlib\nf = importlib.import_module\n", "exec": "exec('import socket')\n",
             "relative": "from .. import x\n", "provider": "import anthropic\n",
             # f4 countercheck A1 a-g
             "a_builtins_exec": "__builtins__.exec('import socket')\n", "b_exec_alias": "e = exec\ne('import socket')\n",
             "c_curl_path": "import subprocess\nsubprocess.run(['/usr/bin/curl', 'x'])\n",
             "d_os_system": "import os\nos.system('curl http://x')\n",
             "e_git_ls_remote": "import subprocess\nsubprocess.run(['git', 'ls-remote', 'https://x/y'])\n",
             "f_child_python": "import subprocess, sys\nsubprocess.run([sys.executable, '-c', 'import socket'])\n",
             "g_import_module_socket": "import importlib\nimportlib.import_module('socket')\n"}


def local_modules(ext, files):
    """the module names an absolute or relative import may resolve to locally: the stems of engine/*.py only (K-001: a
    codecs/ stem is not on sys.path, so `import imaplib` beside an engine/codecs/imaplib.py still loads the stdlib one;
    codecs are reached only by pcodec's load, which S5 checks)"""
    return {p.stem for p in files if p.parent == ext / "engine" and p.suffix == ".py"}


@case("seal", "S1-no-network")
def s1(c):
    """0 network or provider imports in the shipped .py files (contract; U-987f727e131d), deny by default: every import is
    in STDLIB_OK or a shipped engine module, every computed import is listed and declared in DYN_OK (s1_scan); the stdlib
    allow-list is checked against sys.stdlib_module_names. Scope: the shipped code, not tests/ (U-476d868b3d22); `local` is the
    engine/*.py stems only (K-001). Selftest: each of 19 probes (f3 H-002 A3, f4 A1 a-g), planted alone in an engine copy,
    gives >= 1 hit; the K-001 shadow (`import imaplib` with an engine/codecs/imaplib.py planted) gives >= 1; the plain copy
    gives 0"""
    assert STDLIB_OK <= set(sys.stdlib_module_names) and not any(_netmod(m) for m in STDLIB_OK), \
        f"STDLIB_OK not stdlib or networked: {sorted(m for m in STDLIB_OK if m not in sys.stdlib_module_names or _netmod(m))}"
    files = shipped_files(c.ext, {".py"})
    local = local_modules(c.ext, files)
    hits, computed = s1_scan(c.ext, files, local)
    st = c.tmp("s1self")
    (st / "engine" / "codecs").mkdir(parents=True)
    got = {}
    for k, v in S1_PROBES.items():
        f = st / "engine" / f"probe_{k}.py"
        f.write_text(v, "utf-8")
        got[k] = len(s1_scan(st, [f], local)[0])
    shadow, probe = st / "engine" / "codecs" / "imaplib.py", st / "engine" / "probe_shadow.py"
    shadow.write_text("x = 1\n", "utf-8")
    probe.write_text("import imaplib\n", "utf-8")
    sfiles = [shadow, probe]
    got["k001_codecs_shadow"] = len(s1_scan(st, sfiles, local_modules(st, sfiles))[0])
    blind = [k for k, v in got.items() if v < 1]
    assert not hits and not blind, f"{len(hits)} hits: {hits[:6]}; selftest probes with 0 hits: {blind}"
    return f"{len(files)} files, 0 hits; computed imports (declared) {computed}; selftest {len(got)}/{len(got)} probes caught"


def registry_hits(eng):
    """S5's rule on an engine folder: every row of registry/codecs.tsv has 4 fields, a tag matching [a-z0-9]+, and
    codecs/<tag>.py at the registry's sha256; every codecs/*.py is registered. Revision (counterchecks A4, A5): a tag
    appears once, and codecs/<tag>.py is a regular file, not a symlink"""
    hits, tags = [], set()
    reg = eng / "registry" / "codecs.tsv"
    for i, l in enumerate(reg.read_text("utf-8").split("\n"), 1):
        if not l or l.startswith("#"):
            continue
        f = l.split("\t")
        if len(f) != 4:
            hits.append(f"codecs.tsv:{i} {len(f)} fields")
            continue
        tag, dsha = f[0], f[2]
        if not re.fullmatch(r"[a-z0-9]+", tag):
            hits.append(f"codecs.tsv:{i} tag {tag[:40]!r} is not [a-z0-9]+")
            continue
        if tag in tags:
            hits.append(f"codecs.tsv:{i} tag {tag!r} registered twice")
        tags.add(tag)
        cf = eng / "codecs" / f"{tag}.py"
        if cf.is_symlink():
            hits.append(f"codecs.tsv:{i} codecs/{tag}.py is a symlink")
        elif not cf.is_file() or sha(cf.read_bytes()) != dsha:
            hits.append(f"codecs.tsv:{i} codecs/{tag}.py absent or not at the registry sha256")
    hits += [f"codecs/{p.name} not in the registry" for p in sorted((eng / "codecs").glob("*.py")) if p.stem not in tags]
    return hits


@case("seal", "S5-codec-registry", ("engine/pcodec.py", "engine/registry/codecs.tsv"))
def s5(c):
    """K-001 V-registry: the codec registry names only files in codecs/ at their sha256 (registry_hits), and pcodec itself
    refuses a tag that is not [a-z0-9]+, both in load and when reading the registry. Selftest on a copy: a row whose tag
    leaves codecs/ (`../../../../outside`, with that file planted), a row at a wrong sha and an unregistered codec file each
    give >= 1 hit; the plain copy gives 0. Revision (A4, A5): a codec that is a symlink to a file outside codecs/ (registered
    at that file's sha) and a second row for a registered tag each give >= 1 hit, and pcodec refuses both (load, registry)"""
    hits = registry_hits(c.eng)
    base = c.tmp("s5self")
    got = {}
    for k in ("plain", "dotdot", "badsha", "unregistered", "symlink", "duplicate"):
        e = base / k / "engine"
        wcopy(c.eng, e)
        reg = e / "registry" / "codecs.tsv"
        row = reg.read_text("utf-8").rstrip("\n").split("\n")[-1].split("\t")
        if k == "dotdot":
            out = base / k / "outside.py"
            out.write_text("import json\n", "utf-8")
            with open(reg, "a", encoding="utf-8") as f:
                f.write(f"../../../../outside\t99\t{sha(out.read_bytes())}\t{row[3]}\n")
        elif k == "badsha":
            reg.write_text(reg.read_text("utf-8").replace(row[2], "0" * 64), "utf-8")
        elif k == "unregistered":
            (e / "codecs" / "zz9.py").write_text("import json\n", "utf-8")
        elif k == "symlink":
            out = base / k / "outside.py"
            out.write_bytes((e / "codecs" / f"{row[0]}.py").read_bytes())
            (e / "codecs" / "zz8.py").symlink_to(out)
            with open(reg, "a", encoding="utf-8") as f:
                f.write(f"zz8\t98\t{sha(out.read_bytes())}\t{row[3]}\n")
        elif k == "duplicate":
            with open(reg, "a", encoding="utf-8") as f:
                f.write("\t".join([row[0], "97", row[2], "engine-json"]) + "\n")
        got[k] = len(registry_hits(e))
    code = ("import pcodec as PC\nfrom pathlib import Path\n"
            "def refused(f):\n    try:\n        f(); return 0\n    except (PermissionError, ValueError):\n        return 1\n"
            "reg = PC.registry(); reg['../x'] = dict(reg[sorted(reg)[0]])\n"
            f"bad = Path({str(base / 'dotdot' / 'engine' / 'registry' / 'codecs.tsv')!r})\n"
            f"sl = Path({str(base / 'symlink' / 'engine')!r}); dup = Path({str(base / 'duplicate' / 'engine')!r})\n"
            "r_sym = refused(lambda: PC.load('zz8', PC.registry(sl / 'registry' / 'codecs.tsv'), sl / 'codecs'))\n"
            "r_dup = refused(lambda: PC.registry(dup / 'registry' / 'codecs.tsv'))\n"
            "print(refused(lambda: PC.load('../x', reg)), refused(lambda: PC.registry(bad)), r_sym, r_dup, len(PC.registry()))")
    rc, out, err = c.pyc(code)
    assert rc == 0, f"rc {rc}: {err.strip()[-200:]}"
    r_load, r_reg, r_sym, r_dup, n = map(int, out.split())
    want = {"plain": 0, "dotdot": 1, "badsha": 1, "unregistered": 1, "symlink": 1, "duplicate": 1}
    sel = {k: (v >= 1) == (want[k] >= 1) for k, v in got.items()}
    assert not hits and all(sel.values()) and (r_load, r_reg, r_sym, r_dup) == (1, 1, 1, 1), \
        f"hits {hits}; selftest {got} (want {want}); pcodec refuses ../ in load {r_load}, in the registry {r_reg}, " \
        f"a symlinked codec {r_sym}, a duplicate tag {r_dup}"
    return f"{n} codecs, 0 hits; selftest {got}; pcodec refuses a ../ tag (load, registry), a symlink, a duplicate tag"


@case("seal", "S2-parse")
def s2(c):
    """every shipped .py parses on this interpreter; the entry file engine/propolis.py also as Python 3.8 (exit-6 floor)"""
    bad = []
    files = shipped_files(c.ext, {".py"})
    if not files:
        raise Skip("no shipped .py file")
    for p in files:
        try:
            ast.parse(p.read_bytes(), str(p))
        except SyntaxError as e:
            bad.append(f"{p.relative_to(c.ext)}:{e.lineno}")
    entry = c.eng / "propolis.py"
    if entry.is_file():
        try:
            ast.parse(entry.read_bytes(), str(entry), feature_version=(3, 8))
        except SyntaxError as e:
            bad.append(f"engine/propolis.py not 3.8-parsable: line {e.lineno}")
    assert not bad, bad
    return f"{len(files)} files parse" + ("; entry 3.8-parsable" if entry.is_file() else "; no entry file")


@case("seal", "S3-import")
def s3(c):
    """every engine module imports by relative path, with -I -B (M0 builds)"""
    mods = sorted(p.stem for p in c.eng.glob("*.py")) if c.eng.is_dir() else []
    if not mods:
        raise Skip("no engine/*.py")
    rc, out, err = c.pyc("import importlib\nfor m in %r: importlib.import_module(m)\nprint('ok')" % (mods,))
    assert rc == 0 and out.strip() == "ok", f"rc {rc}: {err.strip()[-300:]}"
    return f"{len(mods)} modules: {', '.join(mods)}"


PROSE = ("docs", "i18n")         # natural-language trees: several role ids are ordinary words there
# swarmer 6.0: two English ids are also plain words of this code (the requirement texts, the source files of a ledger).
# In code they count only where they name a role; every other id, and every 5.x id, counts wherever it is a word.
PLAIN = ("requirements", "sources")
B0, B1 = r"(?<![A-Za-z0-9])", r"(?![A-Za-z0-9])"     # an id is bounded by non-alphanumerics: «-», «_», quotes and spaces count


def role_id_rx(ids):
    """(code, prose, m1), all three case-insensitive. code = any id bounded by non-alphanumerics, so «swarmer-<id>»,
    «<nn>-<id>», «f3_<id>» and «<Id>» all count; prose = the contexts in which an id names a role: «swarmer-<id>», a phase
    «f<n>[_<n>]<space, _ or -><id>», a numbered folder «<nn>-<id>»; m1 = M1's S4 rule verbatim, applied to every file, so
    the lint is a superset of M1's by construction. An id of PLAIN counts in code in the contexts of prose, and as
    «who:<id>», «the <id> role», «role = "<id>"» or «"role": "<id>"»"""
    alt_of = lambda xs: "(?:" + "|".join(map(re.escape, sorted(xs, key=len, reverse=True))) + ")"
    alt, named = alt_of(ids), r"(?:swarmer-|f\d+(?:_\d+)?[ _-]|\d\d-)"
    plain = [i for i in ids if i in PLAIN]
    code = B0 + alt_of([i for i in ids if i not in plain]) + B1
    if plain:
        w = alt_of(plain)
        code += "|" + B0 + "(?:" + named + "|who:)" + w + B1 + "|" + B0 + w + r"[ _-]roles?" + B1 \
            + "|" + B0 + r"roles?[\"']?\]?\s*(?:[:=]|==|!=|(?:not\s+)?in)\s*[\[({]?\s*[\"']" + w + B1
    code = re.compile(r"(?i)" + code)
    prose = re.compile(r"(?i)" + B0 + named + alt + B1)
    m1 = re.compile(r"(?<![\w-])swarmer-" + alt + r"(?![\w-])")
    return code, prose, m1


def role_id_hits(ext, files, ids):
    code, prose, m1 = role_id_rx(ids)
    hits = []
    for p in files:
        rel = p.relative_to(ext)
        t = p.read_bytes().decode("utf-8", "replace")
        found = sorted((m.start(), m.end(), m.group(0)) for rx in ((prose if rel.parts[0] in PROSE else code), m1)
                       for m in rx.finditer(t))
        end = -1
        for s, e, g in found:              # overlapping matches of the rules (e.g. «swarmer-<id>» by code and m1) count once
            if s >= end:
                hits.append(f"{rel}:{t.count(chr(10), 0, s) + 1} {g}")
            end = max(end, e)
    return hits


def s4_probes(w, h):
    """(file, text, hits wanted): f3 H-002 A1 (code) and A2 (prose) and the plain-word probes; w a plain-word id,
    h a hyphenated id"""
    return [("engine/p1.py", f"# f3 {w} D-4\n", 1), ("engine/p2.py", f'"swarmer-{w}"\n', 1), ("engine/p3.py", f'"02-{w}"\n', 1),
            ("engine/p4.py", f'"f3_{w}"\n', 1), ("engine/p5.py", f"# the {w.capitalize()} role\n", 1),
            ("engine/p6.py", f"x = {w}_x\n", 1), ("engine/p7.py", f'"{h}"\n', 1), ("engine/p8.py", f"x = {w}x\n", 0),
            ("docs/it/a.md", f"la {w} del sistema\n", 0), ("docs/it/b.md", f"(f3 {w} D-4)\n", 1),
            ("docs/en/c.md", f"SWARMER-{w.upper()}\n", 1), ("docs/en/d.md", f"folder 04-{w}\n", 1),
            ("docs/en/e.md", f"f3_{w} said\n", 1), ("i18n/f.json", f'"swarmer-{h}"\n', 1)]


def s4_plain_probes(w):
    """the same for an id of PLAIN: the five role contexts of s4_probes in code, four more, and the plain uses"""
    return [p for p in s4_probes(w, w) if p[0][:9] in ("engine/p1", "engine/p2", "engine/p3", "engine/p4", "engine/p5")] + [
        ("engine/q1.py", f'"who:{w}"\n', 1), ("engine/q2.py", f'role = "{w}"\n', 1), ("engine/q3.py", f'{{"role": "{w}"}}\n', 1),
        ("engine/q4.py", f"if role in ('{w}', 'x'):\n", 1), ("engine/q5.py", f"{w.upper()} = read({w})  # {w} of a page\n", 0),
        ("engine/q6.py", f'd["{w}"]\n', 0), ("engine/q7.py", f"x = {w}_x\n", 0)]


@case("seal", "S4-role-ids")
def s4(c):
    """0 literal role ids in the shipped tree (U-987f727e131d), case-insensitive, an id bounded by non-alphanumerics: in
    code any of the swarm's ids; in docs/ and i18n/ the role contexts (swarmer-<id>, f<n> <id>, <nn>-<id>); M1's own rule
    on every file besides; tests/ ships too, so it is scanned by the code rule (f4 countercheck A7). The ids, and the 5.x
    ones (`former`), are read at run time from the swarm's db/professionals.json; this file holds no id but the two of PLAIN.
    Selftest on a copy: the 14 probes of s4_probes (f3 H-002 A1, A2 and kin) with a pair of ids and with a pair of 5.x
    ones, and s4_plain_probes for each id of PLAIN, each give their wanted count"""
    db = c.swarm / "db" / "professionals.json" if c.swarm else None
    if not db or not db.is_file():
        raise Skip("no <swarm>/db/professionals.json (--swarm)")
    entries = [e for e in json.loads(db.read_text("utf-8"))["entries"] if isinstance(e, dict) and e.get("id")]
    now = sorted({e["id"] for e in entries})
    old = sorted({f for e in entries for f in e.get("former") or []} - set(now))
    ids = sorted({*now, *old})
    probes = []
    for group in (now, old) if old else (now,):                            # chosen at run time: this file names no id
        w = next((i for i in group if re.fullmatch(r"[a-z]+", i) and i not in PLAIN), None)
        h = next((i for i in group if "-" in i), None)
        assert w and h, "no plain-word or hyphenated id for the selftest"
        probes += s4_probes(w, h)
    for w in sorted(set(PLAIN) & set(ids)):
        probes += s4_plain_probes(w)
    st = c.tmp("s4self")
    got = []
    for k, (f, text, _) in enumerate(probes):
        p = st / str(k) / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, "utf-8")
        got.append(len(role_id_hits(st / str(k), [p], ids)))
    want = [n for _, _, n in probes]
    assert got == want, "selftest: " + "; ".join(f"{x[0]} {x[1].strip()!r} {g} (want {x[2]})"
                                                 for x, g in zip(probes, got) if g != x[2])
    hits = role_id_hits(c.ext, shipped_files(c.ext) + shipped_tests(c.ext), ids)
    assert not hits, f"role ids: {hits[:8]}"
    return f"{len(ids)} role ids, 0 hits; selftest {len(probes)} probes as wanted"


# -------------------------------------------------------------------------------------------------------------- pj1
def xver_lint(ext, current=SF_XVER):
    """P-J1: every pnav-x<N> in the shipped tree (tests/ excluded) names the current version, and engine/nav.py assigns
    XVER = current. One hit per (file, line). Lines that state a supersession are allowed (J1 SF2-2's allowance)."""
    hits = []
    for p in shipped_files(ext):
        try:
            text = p.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        rel = str(p.relative_to(ext))
        for i, line in enumerate(text.split("\n"), 1):
            m = XVER_ASSIGN.match(line) if rel == "engine/nav.py" else None
            other = [t for t in XTAG.findall(line) if t != current]
            if (m and m.group(1) != current) or (other and not XALLOW.search(line)):
                hits.append(f"{rel}:{i}: {line.strip()[:90]}")
    nav = ext / "engine" / "nav.py"
    if nav.is_file() and not any(XVER_ASSIGN.match(l) for l in nav.read_text("utf-8", "replace").split("\n")):
        hits.append("engine/nav.py: no XVER assignment")
    return hits


@case("pj1", "J1-selftest")
def j1s(c):
    """the lint planted with the other version gives exactly 1 hit; the same rule on the current version gives 0"""
    other = "pnav-x3" if SF_XVER != "pnav-x3" else "pnav-x4"
    res = {}
    for kind, tag in (("planted", other), ("control", SF_XVER)):
        for where, files in (("doc", {"docs/en/F.md": f"key = sha256({tag} TAB class TAB sha256)\n"}),
                             ("nav", {"engine/nav.py": f'XVER = "{tag}"\n'}),
                             ("manifest", {"extension.json": f'{{"provides": {{"x": "sha256({tag} TAB class TAB sha)"}}}}\n'})):
            d = c.tmp(f"j1_{kind}_{where}")
            plant(d, files)
            res[f"{kind}/{where}"] = len(xver_lint(d))
    want = {"planted/doc": 1, "planted/nav": 1, "planted/manifest": 1, "control/doc": 0, "control/nav": 0, "control/manifest": 0}
    assert res == want, f"{res} != {want}"
    return f"{res}"


@case("pj1", "J1-tree")
def j1t(c):
    """XVER = SF current over the shipped tree"""
    if not any(shipped_files(c.ext)):
        raise Skip("empty tree")
    hits = xver_lint(c.ext)
    assert not hits, f"{len(hits)} hits (current {SF_XVER}): {hits[:6]}"
    return f"0 hits (current {SF_XVER})"


# ----------------------------------------------------------------------------------------------------------- engine
NAVPY = ("engine/nav.py",)


def built_repo(c, name, files):
    r = c.tmp(name)
    plant(r, files)
    st = r / ".swarmer"
    st.mkdir(exist_ok=True)
    rc, out, err = c.nav(r, st, "build", "--cold")
    assert rc == 0, f"build --cold rc {rc}: {err.strip()[-200:]}"
    return r, st


@case("engine", "E1-build-find-show", NAVPY)
def e1(c):
    """B1 smoke / B2 P11 on nav.py: build, find, show, an edit makes show and check exit 5 (STALE), the legacy addr exits 2"""
    r, st = built_repo(c, "e1", {"a.md": "# A\n\nzqalpha seal of a vote file\n", "m.py": "def zqbeta():\n    return 1\n"})
    rc, out, err = c.nav(r, st, "find", "zqalpha", "-k", "3")
    first = out.split("\n")[0].split("\t")[0]
    assert rc == 0 and first.startswith("repo:"), f"find rc {rc} first {first!r} {err.strip()[-160:]}"
    rc2, body, err2 = c.nav(r, st, "show", first)
    assert rc2 == 0 and "zqalpha" in body, f"show rc {rc2} {err2.strip()[-160:]}"
    time.sleep(0.02)
    (r / "a.md").write_bytes(b"# A\n\nzqalpha seal of a vote file, edited\n")
    rc3, _, _ = c.nav(r, st, "show", first)
    rc4, _, _ = c.nav(r, st, "check")
    rc5, _, _ = c.nav(r, st, "show", "a.md:1-5@0123456789ab")
    assert (rc3, rc4, rc5) == (5, 5, 2), f"after edit show {rc3} (5), check {rc4} (5); legacy addr {rc5} (2)"
    return f"find {first}; show {len(body)} chars; stale show 5, check 5, legacy 2"


def deny_case(c, names):
    files = {n: f"zqdeny planted {i}\n" for i, n in enumerate(names)}
    files["a.md"] = "# A\nzqok\n"
    r, st = built_repo(c, "deny", files)
    served, leaked = [], []
    for n, t in files.items():
        if n == "a.md":
            continue
        rc, out, _ = c.nav(r, st, "show", f"repo:{n}@{sha(t.encode())[:12]}")
        if rc != 3:
            served.append(f"{n}={rc}")
        if "zqdeny" in out:
            leaked.append(n)
    rc, out, _ = c.nav(r, st, "find", "zqdeny", "-k", "50")
    if "zqdeny" in out:
        leaked.append("find")
    return served, leaked


@case("engine", "E2-deny-PJ2", NAVPY)
def e2(c):
    """P-J2: credentials, secrets.json, .git-credentials, srv.pem and their upper-case forms exit 3 under show, bytes never printed"""
    base = ["credentials", "secrets.json", ".git-credentials", "srv.pem"]
    served, leaked = deny_case(c, base + [n.upper() for n in base])
    assert not served and not leaked, f"not denied: {served}; bytes printed: {leaked}"
    return "8/8 exit 3, 0 bytes printed"


@case("engine", "E3-deny-api-keys", NAVPY)
def e3(c):
    """U-b81acd029907: one name per api-key pattern (ASCII-folded forms included) exits 3 under show"""
    names = ["prod_api_key.json", "APIKEY.cfg", "claude_key.txt", "gh_TOKEN.json", "My_Secret.yaml", "CLAUDE_API_KEY.TXT"]
    served, leaked = deny_case(c, names)
    assert not served and not leaked, f"not denied: {served}; bytes printed: {leaked}"
    return f"{len(names)}/{len(names)} exit 3"


@case("engine", "E4-deny-list", NAVPY)
def e4(c):
    """nav.py's deny list holds B2's 16 names and the five api-key patterns (contract)"""
    rc, out, err = c.pyc("import json, nav\nprint(json.dumps(nav.NAV['deny']))")
    assert rc == 0, f"rc {rc}: {err.strip()[-200:]}"
    have = set(json.loads(out))
    miss = [p for p in DENY_B2 + DENY_KEYS if p not in have]
    assert not miss, f"missing {miss}"
    return f"{len(have)} patterns, all {len(DENY_B2) + len(DENY_KEYS)} required present"


@case("engine", "E5-no-symlink-read", NAVPY)
def e5(c):
    """D-1 safe_read: a symlink out of the root is never served or indexed"""
    out_dir = c.tmp("outside")
    secret = out_dir / "outside.md"
    secret.write_bytes(b"# O\nzqoutside text\n")
    r = c.tmp("e5")
    plant(r, {"a.md": "# A\nzqok\n"})
    (r / "link.md").symlink_to(secret)
    (r / ".swarmer").mkdir()
    st = r / ".swarmer"
    rc, _, err = c.nav(r, st, "build", "--cold")
    rc2, out2, _ = c.nav(r, st, "find", "zqoutside", "-k", "5")
    rc3, out3, _ = c.nav(r, st, "show", f"repo:link.md@{sha(secret.read_bytes())[:12]}")
    assert rc == 0 and "zqoutside" not in out2 + out3 and rc3 != 0, f"build {rc}, find {rc2} {out2[:80]!r}, show {rc3}"
    return f"build 0; find {rc2} without it; show {rc3}"


@case("engine", "E6-mdblocks", ("engine/mdblocks.py",))
def e6(c):
    """mdblocks is importable on its own, next to nav"""
    rc, out, err = c.pyc("import mdblocks, nav\nprint('ok')")
    assert rc == 0 and out.strip() == "ok", f"rc {rc}: {err.strip()[-200:]}"
    return "ok"


# -------------------------------------------------------------------------------------------------------------- pj4
def pj4_fixture():
    return json.loads((HERE / "fixtures" / "pj4.json").read_text("utf-8"))


def pj4_build(c, lang, extra_args=()):
    fx = pj4_fixture()
    ins = fx["installs"][lang]
    r = c.tmp(f"pj4_{lang}")
    plant(r, ins["files"])
    st = r / ins["state"]
    rc, out, err = c.nav(r, st, *extra_args, "build", "--cold")
    paths, fs = files_tsv(st)
    return fx, ins, r, st, rc, err, paths, fs


def classify(fx, ins, paths):
    st = ins["state"]
    pre = [f"{st}/{x}/{d}/" for x in fx["crossroads_names"] for d in fx["derived_dirs"]]
    rec = [f"{st}/{x}/records/" for x in fx["crossroads_names"]]
    return ([p for p in paths if p.startswith(tuple(pre))], [p for p in paths if p.startswith(tuple(rec))],
            [p for p in paths if p.startswith(f"{st}/2026-conv/")])


@case("pj4", "P4.1-it-no-derived", NAVPY)
def p41(c):
    """it install, no git: the shipped rule lists 0 derived files (view/log/stage under incroci/) and 0 store files"""
    fx, ins, r, st, rc, err, paths, fs = pj4_build(c, "it")
    assert rc == 0 and paths is not None, f"build rc {rc} stores {fs} {err.strip()[-160:]}"
    der, _, _ = classify(fx, ins, paths)
    store = [p for p in paths if p.startswith((f"{ins['state']}/propolis/", f"{ins['state']}/propoli/"))]
    assert not der and not store, f"derived {der}, store {store}"
    return f"{len(paths)} listed, 0 derived, 0 store"


@case("pj4", "P4.2-it-records", NAVPY)
def p42(c):
    """it install, no git: the record under incroci/records and the convening file are listed (teeth: the walk enters <state>/)"""
    fx, ins, r, st, rc, err, paths, fs = pj4_build(c, "it")
    assert rc == 0 and paths is not None, f"build rc {rc}"
    _, rec, conv = classify(fx, ins, paths)
    assert rec and conv, f"records {rec}, convening {conv}"
    return f"records {len(rec)}, convening {len(conv)}"


@case("pj4", "P4.3-it-store-name", NAVPY)
def p43(c):
    """it install without --lang: the store written is <state>/propoli/"""
    fx, ins, r, st, rc, err, paths, fs = pj4_build(c, "it")
    names = sorted(x.name for x in st.iterdir() if x.name.startswith("propol"))
    assert rc == 0 and names == [fx["store_names"]["it"]], f"build rc {rc}, stores {names}"
    return f"store {names}"


@case("pj4", "P4.4-en-both-crossroads", NAVPY)
def p44(c):
    """en install with both crossroads store names (crossroads/ and an inherited incroci/), no git: 0 derived listed"""
    fx, ins, r, st, rc, err, paths, fs = pj4_build(c, "en")
    assert rc == 0 and paths is not None, f"build rc {rc} {err.strip()[-160:]}"
    der, rec, _ = classify(fx, ins, paths)
    assert not der, f"derived listed {der}"
    names = sorted(x.name for x in st.iterdir() if x.name.startswith("propol"))
    assert names == [fx["store_names"]["en"]], f"stores {names}"
    return f"0 derived, records {len(rec)}, store {names}"


@case("pj4", "P4.5-en-records", NAVPY)
def p45(c):
    """en install, no git: the records under both crossroads names are listed"""
    fx, ins, r, st, rc, err, paths, fs = pj4_build(c, "en")
    _, rec, _ = classify(fx, ins, paths or [])
    assert rc == 0 and len(rec) == 2, f"build rc {rc}, records {rec}"
    return f"records {rec}"


@case("pj4", "P4.6-both-stores", NAVPY)
def p46(c):
    """both propolis store names present: a stated exit 2, nothing written"""
    fx = pj4_fixture()
    ins = fx["installs"]["en"]
    r = c.tmp("pj4_both")
    plant(r, ins["files"])
    st = r / ins["state"]
    for n in fx["store_names"].values():
        (st / n).mkdir()
    rc, out, err = c.nav(r, st, "find", "zqtext")
    rc2, _, _ = c.nav(r, st, "build", "--cold")
    left = sorted(str(p.relative_to(st)) for n in fx["store_names"].values() for p in (st / n).rglob("*"))
    assert rc == 2 and rc2 == 2 and not left, f"find {rc}, build {rc2}, written {left[:4]}"
    return "find 2, build 2, 0 files written"


# ---------------------------------------------------------------------------------------------------------- skeleton
I18N = ("extension.json", "i18n/en.json", "i18n/it.json")
BL = re.compile(r"<!-- ([a-z0-9-]+) -->\n(.*?)\n<!-- /\1 -->", re.S)


def parity(ext):
    p = []
    names = sorted({x.name for l in ("en", "it") if (ext / "docs" / l).is_dir() for x in (ext / "docs" / l).iterdir()})
    for f in names:
        b = [{m[0] for m in BL.findall((ext / "docs" / l / f).read_text("utf-8"))} if (ext / "docs" / l / f).is_file() else None
             for l in ("en", "it")]
        if b[0] != b[1]:
            p.append(f"blocks differ in {f}")

    def flat(d):
        return {f"{k}.{k2}" if isinstance(v, dict) else k for k, v in d.items() for k2 in (v if isinstance(v, dict) else [None])}
    ke, ki = (json.loads((ext / "i18n" / f"{l}.json").read_text("utf-8")) for l in ("en", "it"))
    if flat(ke) != flat(ki):
        p.append(f"i18n keys differ: {sorted(flat(ke) ^ flat(ki))}")
    return p


@case("skeleton", "K1-parity", I18N)
def k1(c):
    """B2 P9: en/it parity of doc blocks and i18n keys; the mutant (it drops one key) gives exactly 1 problem"""
    pa = parity(c.ext)
    m = c.tmp("k1") / "ext"
    wcopy(c.ext, m)
    t = json.loads((m / "i18n/it.json").read_text("utf-8"))
    key = next(k for k, v in t.items() if isinstance(v, dict) and v)
    t[key].pop(next(iter(t[key])))
    (m / "i18n/it.json").write_text(json.dumps(t), "utf-8")
    pb = parity(m)
    assert pa == [] and len(pb) == 1, f"parity {pa}; mutant {pb}"
    return f"0 problems; mutant ({key}) 1"


@case("skeleton", "K2-block-cap", ("engine/pblock.py",))
def k2(c):
    """the coordinator block, en and it, is at most 600 bytes"""
    rc, out, err = c.pyc("import pblock\nprint(len(pblock.block('en').encode()), len(pblock.block('it').encode()))")
    assert rc == 0, f"rc {rc}: {err.strip()[-200:]}"
    en, it = map(int, out.split())
    assert en <= 600 and it <= 600, f"en {en}, it {it}"
    return f"en {en} B, it {it} B"


@case("skeleton", "K3-validate", ("extension.json",))
def k3(c):
    """extension.json passes the venue's engine/extensions.py validate (5.3)"""
    xp = c.swarm / "engine" / "extensions.py" if c.swarm else None
    if not xp or not xp.is_file():
        raise Skip("no swarm engine/extensions.py (--swarm)")
    code = ("import importlib.util, json, sys; from pathlib import Path\n"
            f"sys.path.insert(0, {str(xp.parent)!r})\n"
            f"s = importlib.util.spec_from_file_location('x53', {str(xp)!r}); X = importlib.util.module_from_spec(s); s.loader.exec_module(X)\n"
            f"E = Path({str(c.ext)!r}); print(json.dumps(X.validate(Path({str(c.swarm)!r}), E, json.loads((E / 'extension.json').read_text()))))")
    rc, out, err = c.py("-c", code)
    assert rc == 0, f"rc {rc}: {err.strip()[-200:]}"
    probs = json.loads(out)
    assert probs == [], probs
    return "0 problems"


@case("skeleton", "K4-cli-nogit", ("engine/propolis.py", "engine/nav.py"))
def k4(c):
    """B2 P11 through the entry file: no-git find/show, an edit makes show exit 5, the legacy addr exits 2"""
    r = c.tmp("k4")
    plant(r, {"jury.md": "# Jury\n\nzqseal matches text before the seal\n", "m.py": "def zqf():\n    return 1\n"})
    st = r / ".swarmer"
    run = lambda *a: c.py(c.eng / "propolis.py", "--root", r, "--state", st, *a)
    rc, out, err = run("find", "zqseal", "-k", "3")
    first = out.split("\n")[0].split("\t")[0]
    rc2, body, _ = run("show", first)
    time.sleep(0.02)
    (r / "jury.md").write_bytes(b"# Jury\n\nzqseal matches text before the seal, edited\n")
    rc3, _, _ = run("show", first)
    rc4, _, _ = run("show", "jury.md:1-5@0123456789ab")
    assert rc == 0 and first.startswith(("repo:", "sym:")) and rc2 == 0 and (rc3, rc4) == (5, 2), \
        f"find {rc} {first!r} {err.strip()[-160:]}; show {rc2}; stale {rc3}; legacy {rc4}"
    return f"find {first}; show 0; stale 5; legacy 2"


@case("skeleton", "K5-codecs", ("engine/pcodec.py", "engine/registry/codecs.tsv"))
def k5(c):
    """B2 P6 guards that need no lab data: registered codecs load (R1 sha), a prose type is refused (R3), an unregistered
    tag is refused (R4), an edited decoder is refused (R1)"""
    d = c.tmp("k5") / "codecs"
    wcopy(c.eng / "codecs", d)
    code = ("import pcodec as PC\nfrom pathlib import Path\nreg = PC.registry(); ok = 0\n"
            "for t in reg: PC.load(t, reg); ok += 1\n"
            "def refused(f):\n    try:\n        f(); return 0\n    except (PermissionError, ValueError, PC.Integrity):\n        return 1\n"
            "r3 = refused(lambda: PC.encode('deliverable', b'x\\n'))\n"
            "r4 = refused(lambda: PC.expand(b'#zz9 000000000000\\nx\\n'))\n"
            f"D = Path({str(d)!r}); t = sorted(reg)[0]; p = D / (t + '.py'); p.write_bytes(p.read_bytes() + b'\\n# edited\\n')\n"
            "r1 = refused(lambda: PC.load(t, reg, D))\nprint(ok, r1, r3, r4)")
    rc, out, err = c.pyc(code)
    assert rc == 0, f"rc {rc}: {err.strip()[-200:]}"
    ok, r1, r3, r4 = map(int, out.split())
    assert ok >= 1 and (r1, r3, r4) == (1, 1, 1), f"loaded {ok}; refused R1 {r1} R3 {r3} R4 {r4}"
    return f"{ok} codecs load; R1, R3, R4 refuse"


N10_PROBES = {
    "sys_modules_system": "import json\ndef decode(b):\n    json.codecs.sys.modules['os'].system('true')\n    return b\n",
    "sys_modules_open_code": "import json\ndef decode(b):\n    return json.codecs.sys.modules['io'].open_code('/x').read()\n",
    "from_json_import": "from json import codecs\ndef decode(b):\n    return b\n",
    "json_alias": "import json as j\ndef decode(b):\n    return j.loads(b)\n",
    "json_rebound": "import json\nj = json\ndef decode(b):\n    return j.decoder\n",
    "json_other_attr": "import json\ndef decode(b):\n    return json.decoder\n",
    "frame_globals": "import json\ndef decode(b):\n    g = (x for x in [1])\n    return g.gi_frame.f_globals\n",
    "type_mro": "import json\ndef decode(b):\n    return type(b).mro()\n",
    "free_name": "import json\ndef decode(b):\n    return print(b)\n",
    # revision: f4_2 counterchecks A1 (class pattern to __globals__) and A2 (a name bound in another scope), plus a module
    # binding that never runs (falls back to the builtin) and three-argument type()
    "match_class_globals": ("import json\nD = '_' * 2\ndef decode(enc):\n    F = type(decode)\n    g = None\n"
                            "    match decode:\n        case F(__globals__=g):\n            pass\n"
                            "    return b''.join(g.get(D + 'builtins' + D).get('op' + 'en')(enc, 'rb'))\n"),
    "other_scope_name": "import json\ndef _h(exit):\n    return exit\ndef decode(b):\n    exit(0)\n    return b\n",
    "conditional_module_bind": "import json\nfor print in []:\n    pass\ndef decode(b):\n    print(b)\n    return b\n",
    "type_three_arg": "import json\ndef decode(b):\n    X = type('X', (), {})\n    return b\n",
    # P1.3 K-007 (f4_2 VERDICT AR-1/AR-2, the V2 probes pa1, pa3, pb1): a builtin name rebound, in every binding form
    "k007_module_rebind": "import json\nprint = print\ndef decode(b):\n    print(b)\n    return b\n",
    "k007_help_rebind": "import json\nhelp = help\ndef decode(b):\n    help('this')\n    return b\n",
    "k007_comprehension": "import json\nx = [print for print in [1]]\ndef decode(b):\n    print(b)\n    return b\n",
    "k007_global": "import json\ndef decode(b):\n    global print\n    print = len\n    return b\n",
    "k007_nonlocal": "import json\ndef decode(b):\n    open = 1\n    def f():\n        nonlocal open\n    return b\n",
    "k007_augmented": "import json\ndef decode(b):\n    len += 1\n    return b\n",
    "k007_walrus": "import json\ndef decode(b):\n    if (print := 1):\n        pass\n    return b\n",
    "k007_del": "import json\ndef decode(b):\n    del print\n    return b\n",
    "k007_import_as": "import json as print\ndef decode(b):\n    return b\n",
    "k007_param_default": "import json\ndef decode(b, print=print):\n    print(b)\n    return b\n",
    "k007_for_target": "import json\ndef decode(b):\n    for vars in [1]:\n        pass\n    return b\n",
    "k007_def_name": "import json\ndef print(x):\n    return x\ndef decode(b):\n    return b\n",
    "k007_dict_comp": "import json\ndef decode(b):\n    d = {help: 1 for help in [1]}\n    return b\n",
}


@case("skeleton", "N10-codec-lint", ("engine/pcodec.py", "engine/registry/codecs.tsv"))
def n10(c):
    """N10 (P1.2 round 2): pcodec's admission lint admits every shipped codec (0 findings) and refuses each of the
    N10_PROBES decoders (>= 1 finding each): command execution and a file read through json.codecs.sys.modules (f4 A5),
    `from json import`, an aliased or rebound json, another json attribute, frame globals, type(...).mro, a free name;
    revision (f4_2 A1, A2): a `match` class pattern reaching __globals__, a name bound only in another function, a module
    binding that never runs, three-argument type()"""
    d = c.tmp("n10")
    for k, v in N10_PROBES.items():
        (d / f"{k}.py").write_text(v, "utf-8")
    code = ("import pcodec as PC, json\nfrom pathlib import Path\n"
            "ship = {p.stem: len(PC.admission_lint(p.read_bytes())) for p in sorted(PC.CODECS.glob('*.py'))}\n"
            f"probe = {{p.stem: len(PC.admission_lint(p.read_bytes())) for p in sorted(Path({str(d)!r}).glob('*.py'))}}\n"
            "print(json.dumps([ship, probe]))")
    rc, out, err = c.pyc(code)
    assert rc == 0, f"rc {rc}: {err.strip()[-200:]}"
    ship, probe = json.loads(out)
    blind = sorted(k for k in N10_PROBES if probe.get(k, 0) < 1)
    assert ship and not any(ship.values()) and not blind, f"shipped codecs {ship}; probes with 0 findings {blind}; all {probe}"
    return f"shipped {ship}; {len(probe)}/{len(N10_PROBES)} probes refused"


@case("skeleton", "N10b-codec-load", ("engine/pcodec.py", "engine/propolis.py", "engine/registry/codecs.tsv"))
def n10b(c):
    """f4_2 counterchecks A3 and A2 on a copy of the engine. (a) A3: a pyc in codecs/__pycache__ compiled from an edited
    source (a marker PWN added), once UNCHECKED_HASH and once TIMESTAMP at the same size and mtime as the registered file:
    load must run the checked bytes (no PWN), and leave no __pycache__ it did not find. (b) A2: a codec whose decode
    raises SystemExit (a stub in place of load: the lint refuses every spelling of it) makes expand raise Integrity, not
    SystemExit. (c) A2 end to end: `propolis.py codec expand` of a file naming a registered codec that calls exit(0) gives
    rc 4 and 0 bytes out"""
    base = c.tmp("n10b")
    wcopy(c.ext, base / "ext")
    e = base / "ext" / "engine"
    reg_rows = [l.split("\t") for l in (e / "registry" / "codecs.tsv").read_text("utf-8").split("\n") if l and not l.startswith("#")]
    tag = reg_rows[0][0]
    code = ("import pcodec as PC, py_compile, importlib.util, os, json, types\nfrom pathlib import Path\n"
            f"E = Path({str(e)!r}); D = E / 'codecs'; tag = {tag!r}; src = (D / (tag + '.py')).read_bytes()\n"
            "res = {}\n"
            "for mode in ('UNCHECKED_HASH', 'TIMESTAMP'):\n"
            "    alt = E.parent.parent / ('alt_' + mode) / (tag + '.py'); alt.parent.mkdir()\n"
            "    mal = src.replace(b'\\nimport json\\n', b'\\nimport json; PWN = 1\\n', 1)\n"
            "    assert mal != src\n"
            "    if mode == 'TIMESTAMP':\n"
            "        k = len(mal) - len(src); i = mal.index(b'\\n') - 1; mal = mal[:i - k] + mal[i:]\n"
            "        assert len(mal) == len(src)\n"
            "    alt.write_bytes(mal); st = os.stat(D / (tag + '.py')); os.utime(alt, ns=(st.st_atime_ns, st.st_mtime_ns))\n"
            "    cf = importlib.util.cache_from_source(str(D / (tag + '.py')))\n"
            "    py_compile.compile(str(alt), cfile=cf, doraise=True, invalidation_mode=getattr(py_compile.PycInvalidationMode, mode))\n"
            "    m, _ = PC.load(tag, PC.registry(E / 'registry' / 'codecs.tsv'), D)\n"
            "    res[mode] = int(hasattr(m, 'PWN'))\n"
            "    os.remove(cf); os.rmdir(os.path.dirname(cf))\n"
            "stub = types.SimpleNamespace(decode=lambda enc: (_ for _ in ()).throw(SystemExit(0)), encode=lambda r, s: r)\n"
            "PC.load = lambda t, reg=None, folder=None: (stub, '000000000000')\n"
            "try:\n    getattr(PC, '_expand_here', PC.expand)(b'#zz1 000000000000\\nx\\n'); res['sysexit'] = 'returned'\n"
            "except PC.Integrity:\n    res['sysexit'] = 'Integrity'\n"
            "except BaseException as x:\n    res['sysexit'] = type(x).__name__\n"
            "print(json.dumps(res))")
    rc, out, err = c.pyc(code)
    assert rc == 0, f"rc {rc}: {err.strip()[-300:]}"
    res = json.loads(out)
    probe = N10_PROBES["other_scope_name"].encode("utf-8")
    (e / "codecs" / "zz2.py").write_bytes(probe)
    with open(e / "registry" / "codecs.tsv", "a", encoding="utf-8") as f:
        f.write(f"zz2\t9\t{sha(probe)}\t{reg_rows[0][3]}\n")
    enc = base / "enc.txt"
    enc.write_bytes(b"#zz2 " + sha(probe)[:12].encode() + b"\nx\n")
    r = subprocess.run([sys.executable, "-I", "-B", str(e / "propolis.py"), "codec", "expand", str(enc)], capture_output=True,
                       timeout=120, env=c.env, cwd=str(base))
    pyc_left = sorted(str(q.relative_to(e)) for q in e.rglob("__pycache__"))
    cli = (r.returncode, len(r.stdout))
    assert res == {"UNCHECKED_HASH": 0, "TIMESTAMP": 0, "sysexit": "Integrity"} and cli == (4, 0) and not pyc_left, \
        f"pyc marker run {res}; CLI expand of an exit(0) codec rc/stdout bytes {cli} ({r.stderr.decode()[-160:]!r}); " \
        f"__pycache__ left {pyc_left}"
    return f"pyc not executed {res}; CLI expand rc 4, 0 bytes ({r.stderr.decode().strip()[:70]})"


def codec_copy(c, name, probes):
    """an engine copy with each probe registered as codecs/<tag>.py (version 9, the first row's record type)"""
    base = c.tmp(name)
    wcopy(c.ext, base / "ext")
    e = base / "ext" / "engine"
    rtype = next(l.split("\t") for l in (e / "registry" / "codecs.tsv").read_text("utf-8").split("\n")
                 if l and not l.startswith("#"))[3]
    for tag, src in probes.items():
        (e / "codecs" / f"{tag}.py").write_text(src, "utf-8")
        with open(e / "registry" / "codecs.tsv", "a", encoding="utf-8") as f:
            f.write(f"{tag}\t9\t{sha(src.encode('utf-8'))}\t{rtype}\n")
    return base, e


def codec_cli(c, e, *args, timeout=60):
    t = time.monotonic()
    r = subprocess.run([sys.executable, "-I", "-B", str(e / "propolis.py"), "codec", *map(str, args)], capture_output=True,
                       timeout=timeout, env=c.env, cwd=str(e.parent.parent))
    return r.returncode, len(r.stdout), r.stderr.decode("utf-8", "replace").strip(), round(time.monotonic() - t, 1), r.stdout


K007_LOAD = {"zka": "import json\nprint = print\ndef decode(b):\n    print('ZQINJECTED')\n    return b\n"
                    "def encode(r, s):\n    return r\n",
             "zkb": "import json\nx = [print for print in [1]]\ndef decode(b):\n    print('ZQINJECTED')\n    return b\n"
                    "def encode(r, s):\n    return r\n"}


@case("skeleton", "K007-builtins-unreachable", ("engine/pcodec.py", "engine/propolis.py", "engine/registry/codecs.tsv"))
def k007(c):
    """K-007 (P1.3), the layer under the lint: a codec module runs with SAFE_BUILTINS only. On an engine copy with the
    admission lint switched off, `print = print` (f4_2 AR-1) fails to load (R6, NameError) and `[print for print in [1]]`
    (AR-2) fails to load or, where the comprehension is inlined (3.12+), its decode raises NameError: neither reaches the
    real print; the shipped codecs still load; with the lint on, `codec expand` of either gives rc 4 and 0 bytes and
    `codec check` gives rc 1 (REFUSED, never INTERNAL); the marker ZQINJECTED is never printed"""
    base, e = codec_copy(c, "k007", K007_LOAD)
    code = ("import pcodec as PC, json\n"
            f"from pathlib import Path\nE = Path({str(e)!r}); reg = PC.registry(E / 'registry' / 'codecs.tsv')\n"
            "PC.admission_lint = lambda src: []\nres = {}\n"
            "for t in sorted(reg):\n"
            "    try:\n        m, _ = PC.load(t, reg, E / 'codecs'); res[t] = 'loaded'\n"
            "    except PermissionError as x:\n        res[t] = 'R6' if 'NameError' in str(x) else str(x)[:60]; continue\n"
            "    except BaseException as x:\n        res[t] = type(x).__name__; continue\n"
            "    if t.startswith('zk'):\n"
            "        try:\n            m.decode(b'x'); res[t] = 'decoded'\n"
            "        except NameError:\n            res[t] = 'decode NameError'\n"
            "        except BaseException as x:\n            res[t] = type(x).__name__\n"
            "print(json.dumps(res))")
    rc, out, err = c.pyc(code)
    assert rc == 0, f"rc {rc}: {err.strip()[-200:]} {out[-200:]}"
    res = json.loads(out.strip().split("\n")[-1])
    ship = {t: v for t, v in res.items() if t not in K007_LOAD}
    cli = {}
    for t in K007_LOAD:
        f = base / f"{t}.enc"
        f.write_bytes(f"#{t} {sha(K007_LOAD[t].encode())[:12]}\nx\n".encode())
        r = codec_cli(c, e, "expand", f)
        cli[t] = (r[0], r[1], "ZQINJECTED" in r[2] + r[4].decode("utf-8", "replace"))
    chk = codec_cli(c, e, "check")
    assert all(res[t] in ("R6", "decode NameError") for t in K007_LOAD) and "ZQINJECTED" not in out and ship and all(v == "loaded" for v in ship.values()) \
        and all(v == (4, 0, False) for v in cli.values()) and chk[0] == 1 and "INTERNAL" not in chk[2], \
        f"lint off: {res}; CLI expand (rc, bytes, marker) {cli}; check rc {chk[0]} {chk[2][-120:]!r}"
    return f"lint off: {res}; expand {cli}; check rc 1"


V2C_CODECS = {
    "zzt": "import json\ndef decode(b):\n    n = 0\n    for i in range(1000000000000):\n        n = n + 1\n    return b\n"
           "def encode(r, s):\n    return r\n",
    "zzo": "import json\ndef decode(b):\n    n = int(b.split(b'\\n')[1])\n    s = b'x'\n    for i in range(40):\n"
           "        if len(s) < n:\n            s = s + s\n    return s[:n]\n"
           "def encode(r, s):\n    return ('#zzo ' + s + '\\n' + str(len(r)) + '\\n').encode('utf-8')\n",
    "zzf": "import json\ndef decode(b):\n    s = 'x'\n    for i in range(26):\n        s = s + s\n    raise ValueError(s)\n"
           "def encode(r, s):\n    return r\n",
}


@case("skeleton", "V2c-expand-bound", ("engine/pcodec.py", "engine/propolis.py", "engine/registry/codecs.tsv"))
def v2c(c):
    """V2-c (P1.3): expand is bounded. On an engine copy, `codec expand` of a file whose registered, lint-clean decoder
    loops 10^12 times gives rc 4 and 0 bytes within 15 s (J*: no end, the runner's 30 s timeout), and one whose canonical
    decoder expands to 100 000 000 B (over the 64 MiB cap) gives rc 4 and 0 bytes (J*: rc 0, 10^8 B served). Control: a
    us1 usage.jsonl round-trips through encode and the bounded expand, byte for byte"""
    base, e = codec_copy(c, "v2c", V2C_CODECS)
    reg = {l.split("\t")[0]: l.split("\t") for l in (e / "registry" / "codecs.tsv").read_text("utf-8").split("\n")
           if l and not l.startswith("#")}
    ft, fo = base / "t.enc", base / "o.enc"
    ft.write_bytes(f"#zzt {reg['zzt'][2][:12]}\nx\n".encode())
    fo.write_bytes(f"#zzo {reg['zzo'][2][:12]}\n100000000\n".encode())
    t = codec_cli(c, e, "expand", ft, timeout=30)
    o = codec_cli(c, e, "expand", fo, timeout=60)
    raw = "".join(json.dumps({"role": "r" + str(i % 3), "n": i}) + "\n" for i in range(40)).encode()
    st = base / "state"
    st.mkdir()
    (st / "SEALS.jsonl").write_text("", "utf-8")
    u = base / "usage.jsonl"
    u.write_bytes(raw)
    code = ("import pcodec as PC\nfrom pathlib import Path\n"
            f"E = Path({str(e)!r}); reg = PC.registry(E / 'registry' / 'codecs.tsv')\n"
            f"reg = {{t: v for t, v in reg.items() if t not in {sorted(V2C_CODECS)!r}}}\n"
            f"raw = Path({str(u)!r}).read_bytes()\n"
            "enc = PC.encode('usage.jsonl', raw, reg=reg, folder=E / 'codecs')\n"
            "print(int(PC.expand(enc, reg, E / 'codecs') == raw), len(enc), len(raw))\n"
            "import resource\nfull = PC.registry(E / 'registry' / 'codecs.tsv')\n"
            f"ff = Path({str(base / 'f.enc')!r})\n"
            "ff.write_bytes(('#zzf ' + full['zzf']['sha256'][:12] + '\\nx\\n').encode())\n"
            "m0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss\n"
            "try:\n    PC.expand(ff.read_bytes(), full, E / 'codecs'); fl = 'served'\n"
            "except PC.Integrity as x:\n    fl = 'Integrity %d' % len(str(x))\n"
            "print(fl.replace(' ', '_'), (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - m0) // 1024)")
    rc, out, err = c.pyc(code)
    lines = out.strip().split("\n")
    ctl = lines[0].split() if lines else []
    fl = lines[1].split() if len(lines) > 1 else ["?", "99999"]
    flood_ok = fl[0].startswith("Integrity") and int(fl[0].split("_")[1]) <= 300 and int(fl[1]) < 16
    assert (t[0], t[1]) == (4, 0) and t[3] < 15 and (o[0], o[1]) == (4, 0) and rc == 0 and ctl[:1] == ["1"] and flood_ok, \
        f"time bomb (rc, bytes, s) {(t[0], t[1], t[3])} {t[2][-100:]!r}; output bomb {(o[0], o[1], o[3])} {o[2][-100:]!r}; " \
        f"control rc {rc} {ctl}; stderr flood (outcome_msglen, parent maxrss growth MiB) {fl} {err.strip()[-160:]}"
    return f"time bomb rc 4 in {t[3]} s ({t[2][:60]}); output bomb rc 4, 0 B; control round-trip {ctl}; " \
           f"stderr flood {fl[0]}, parent +{fl[1]} MiB"


@case("skeleton", "K6-floor", ("engine/propolis.py",))
def k6(c):
    """the entry file exits 6 with one line under a real Python 3.8 or 3.9 (no emulation): only the interpreters named by
    --floor (or by --python, which passes its < 3.10 ones here); PATH is never searched (a PATH
    lookup ran an interpreter under HOME, f3 H-002 D3); SKIP if none is named"""
    exes = c.floor
    if not exes:
        raise Skip("no --floor interpreter named")
    res = {}
    for e in exes:
        rc, out, err = c.py(c.eng / "propolis.py", "find", "x", exe=e)
        res[e] = (rc, len(err.strip().split("\n")))
    assert all(v == (6, 1) for v in res.values()), res
    return f"{res}"


@case("skeleton", "K7-navigation-opt-in", ("engine/pblock.py",))
def k7(c):
    """navigation is opt-in only (PLAN_R4 §2, criterion 4): the coordinator block (used without an owner U record) has 0
    navigation lines, the navigation block (added only under that record) exactly 1, en and it; control: the coordinator
    block with the navigation line appended counts 1"""
    rc, out, err = c.pyc("import pblock, json\nr = {}\nfor l in ('en', 'it'):\n"
                         "    co, nv = pblock.block(l), pblock.block(l, 'PROPOLIS.md#navigation')\n"
                         "    r[l] = [len(pblock.navigation_lines(co)), len(pblock.navigation_lines(nv)), len(nv.split(chr(10))),"
                         " len(pblock.navigation_lines(co + chr(10) + nv))]\nprint(json.dumps(r))")
    assert rc == 0, f"rc {rc}: {err.strip()[-200:]}"
    r = json.loads(out)
    assert all(v == [0, 1, 1, 1] for v in r.values()), f"(coordinator, navigation, navigation block lines, control) {r}"
    return f"{r}"


LIMITS = {"en": ("CJK", "Windows", "Python < 3.10", "Post-edit latency", "E09"),
          "it": ("CJK", "Windows", "Python < 3.10", "Latenza dopo una modifica", "E09")}


def limits_found(text, lang):
    m = re.search(r"<!-- limits -->\n(.*?)\n<!-- /limits -->", text, re.S)
    bullets = [b for b in (m.group(1).split("\n- ") if m else [])[1:]]
    return [k for k in LIMITS[lang] if any(k in b for b in bullets)]


@case("skeleton", "K8-limits", ("docs/en/PROPOLIS.md", "docs/it/PROPOLIS.md"))
def k8(c):
    """the limits block of PROPOLIS.md en and it declares CJK, Windows, Python < 3.10, the post-edit latency and the ECC E09
    fallback absent (criterion 6); control: the block without its Windows bullet finds 4"""
    res = {}
    for lang in ("en", "it"):
        t = (c.ext / "docs" / lang / "PROPOLIS.md").read_text("utf-8")
        cut = re.sub(r"\n- \*\*Windows\*\*[^\n]*(?:\n  [^\n]*)*", "", t)
        res[lang] = (len(limits_found(t, lang)), len(limits_found(cut, lang)))
    assert all(v == (5, 4) for v in res.values()), f"(found, control) {res}"
    return f"{res}"


# ----------------------------------------------------------------------------------------------------------- chooser
CHOOSER = ("engine/certchoose.py", "engine/navlink.py")


def chooser_items(removed=False):
    """the L2/L0/id fixture (P1.1): no certificate and no size for the removed rungs (bij, L1, V), so the chooser is
    tested on what 1.0 ships. removed=True gives the P1.0 shape (bij and L1 certified), which 1.0 must refuse (exit 3)."""
    items = []
    for i in range(6):
        body = f"part {i} ".encode() * 300
        addr = f"repo:p{i}.md@{sha(body)[:12]}"
        it = {"addr": addr, "kind": "doc", "doi": 1, "seen": False, "l1": None,
              "sizes": {"L2": len(body), "bij": None, "L1": None, "L0": 200, "id": 30},
              "certs": {"bij": None, "L1": None, "V": None}}
        if removed:
            it["l1"] = "head"
            it["sizes"].update(bij=len(body) - 100, L1=900)
            it["certs"].update(bij="C-" + "b" * 12, L1="C-" + "c" * 12)
        items.append(it)
    return items


def choose(c, items, budget, *extra):
    d = c.tmp("choose")
    (d / "items.json").write_text(json.dumps(items), "utf-8")
    return c.py(c.eng / "certchoose.py", "choose", d / "items.json", "exact", "claude", str(budget), *extra)


def rows_of(out):
    return [l.split("\t") for l in out.split("\n")[1:] if l.count("\t") >= 3]


@case("chooser", "C1-rungs", CHOOSER)
def c1(c):
    """P1 ships the L2/L0/id rungs only: over budgets from tight to loose, every row's rung is L2, L0 or id"""
    items = chooser_items()
    seen, bad = set(), []
    tot = sum(i["sizes"]["L2"] for i in items)
    for b in (250, 600, 1500, 4000, tot // 2, tot):
        rc, out, err = choose(c, items, b)
        if rc not in (0, 1):
            bad.append(f"budget {b}: rc {rc} {err.strip()[-120:]}")
            continue
        for row in rows_of(out):
            rung = next((x for x in row if x in ("L2", "bij", "V", "L1", "L0", "id")), None)
            seen.add(rung)
    extra = seen - {"L2", "L0", "id"}
    assert not bad and not extra, f"{bad} rungs outside L2/L0/id: {sorted(map(str, extra))}"
    assert {"L2", "L0", "id"} <= seen, f"the budgets did not reach every shipped rung: {sorted(map(str, seen))}"
    return f"rungs seen {sorted(seen)}"


@case("chooser", "C1b-removed-refused", CHOOSER)
def c1b(c):
    """same-rule control of C1: the P1.0 item shape (bij and L1 certificates) is refused with exit 3, nothing planned"""
    rc, out, err = choose(c, chooser_items(removed=True), 10 ** 6)
    assert rc == 3 and not rows_of(out), f"rc {rc} (3), rows {len(rows_of(out))}: {err.strip()[-120:]}"
    return "rc 3, 0 rows"


@case("chooser", "C2-require-v", CHOOSER)
def c2(c):
    """no V is ever admitted in P1: --require-v exits 3, with or without a view in the items"""
    rc, out, err = choose(c, chooser_items(), 10 ** 6, "--require-v")
    assert rc == 3, f"--require-v rc {rc} (3): {err.strip()[-120:]}"
    return "rc 3"


@case("chooser", "C3-budget", CHOOSER)
def c3(c):
    """the plan fits the budget: loose -> every row L2, rc 0; below the sum of the id rungs -> rc 1"""
    items = chooser_items()
    tot = sum(i["sizes"]["L2"] for i in items)
    rc, out, err = choose(c, items, tot)
    rungs = {next((x for x in r if x in ("L2", "bij", "V", "L1", "L0", "id")), None) for r in rows_of(out)}
    rc2, out2, _ = choose(c, items, 10)
    assert rc == 0 and rungs == {"L2"} and rc2 == 1, f"loose rc {rc} rungs {rungs}; tight rc {rc2} {err.strip()[-120:]}"
    return "loose all L2 rc 0; tight rc 1"


@case("chooser", "C4-navlink-tsv", ("engine/navlink.py",))
def c4(c):
    """navlink's tsv_esc/2 round trip on hostile strings (TAB, LF, CR, backslash, non-ASCII)"""
    code = ("import navlink as N, random\nr = random.Random(7); A = 'a\\t\\n\\r\\\\é€\\x00z'\n"
            "bad = [s for s in (''.join(r.choice(A) for _ in range(r.randint(0, 12))) for _ in range(500)) if N.tsv_unesc(N.tsv_esc(s)) != s]\n"
            "print(len(bad))")
    rc, out, err = c.pyc(code)
    assert rc == 0 and out.strip() == "0", f"rc {rc} {out.strip()} {err.strip()[-160:]}"
    return "500/500 round trips"


@case("chooser", "C5-join", ("engine/navlink.py", "engine/nav.py"))
def c5(c):
    """the chooser reads the engine's files.tsv: navlink.current_sha gives each indexed file's sha256"""
    r, st = built_repo(c, "c5", {"a.md": "# A\nzqjoin\n", "b.md": "# B\nzqjoin two\n"})
    paths, fs = files_tsv(st)
    assert paths, f"no files.tsv: {fs}"
    code = (f"import navlink as N, json\nf = N.read_files({str(fs[0])!r})\n"
            "print(json.dumps({p: N.current_sha(f, p) for p in ('a.md', 'b.md')}))")
    rc, out, err = c.pyc(code)
    assert rc == 0, f"rc {rc}: {err.strip()[-200:]}"
    got = json.loads(out)
    want = {p: sha((r / p).read_bytes()) for p in ("a.md", "b.md")}
    assert got == want, f"{got} != {want}"
    return "2/2 sha match"


# ------------------------------------------------------------------------------------------------------------- port
# The owners' lab harnesses, ported without a lab, a clone or git (P1.0 DELIVERABLE §2, «not ported»), so that P1.2's
# non-author re-attack runs them on M1: H-001's owner harnesses work_r2/t_fix.py (Q1-Q4 = N3, N4, N6, D-H1 with --sweep
# off; Q7b = the forged deltas), t_eq.py (Q7), work/forged.py (C2a-C2c, P1-P3); H-023's counterchecker f_new.py (N23) and N21's
# no-git half (DBG-1). Every fixture is a plain folder: the no-git walk (A3) is the one under test.
def store_of(st):
    """the one propolis store under the state (propolis/ or propoli/), or None"""
    s = [p for p in Path(st).iterdir() if p.name in ("propolis", "propoli") and p.is_dir()] if Path(st).is_dir() else []
    return s[0] if len(s) == 1 else None


def aged(root, secs=60):
    """mtimes out of the racy window (nav racy_ns, 2 s), so a stored row is trusted by stat"""
    old = time.time() - secs
    for p in Path(root).rglob("*"):
        if p.is_file() and not p.is_symlink():
            os.utime(p, (old, old))


def i1_bad(root, out):
    """I1: the rows whose sha12 is not sha256(the bytes now)[:12]"""
    bad = []
    for l in out.split("\n"):
        if not l.startswith(("repo:", "sym:")):
            continue
        a = l.split("\t")[0]
        p = a.split(":", 1)[1].split("#")[0].rsplit("@", 1)[0]
        f = Path(root) / p
        if not f.is_file() or sha(f.read_bytes())[:12] != a.rsplit("@", 1)[1]:
            bad.append(a)
    return bad


def plain_repo(c, name, files, state=".swarmer"):
    r = c.tmp(name)
    plant(r, {k: (v if isinstance(v, str) else v.decode("utf-8", "surrogateescape")) for k, v in files.items()})
    st = r / state
    st.mkdir(parents=True, exist_ok=True)
    return r, st


N3_LAY = {".swarmer/records/r.md": "# r\nzqderived\n", ".swarmer/crossroads/view/g.jsonl": '{"zqderived":1}\n',
          ".swarmer/crossroads/log/l.log": "zqderived\n", ".swarmer/crossroads/stage/s.md": "# zqderived\n",
          ".sciame/incroci/view/v.jsonl": '{"zqderived":2}\n', ".sciame/notes/n.md": "# n\nzqstore\n",
          ".sciame/propoli/index/q.txt": "zqstore\n", "a.txt": "zqderived zqstore\n"}


@case("port", "Q1-N3-note1", NAVPY)
def q1(c):
    """H-001 Q1 (N3), no git: under note1 the listing is the records and notes under both state names, never a derived
    crossroads file or a store file"""
    r, st = plain_repo(c, "q1n", N3_LAY)
    rc, _, err = c.nav(r, st, "--state-rule", "note1", "build", "--cold")
    paths, fs = files_tsv(st)
    want = [".sciame/notes/n.md", ".swarmer/records/r.md", "a.txt"]
    assert rc == 0 and sorted(paths or []) == want, f"rc {rc} listed {paths} (want {want}) {err.strip()[-120:]}"
    return f"{want}"


@case("port", "Q1-N3-frozen", NAVPY)
def q1f(c):
    """H-001 Q1 (N3), no git, same fixture: the frozen rule lists only a.txt (same-rule control of Q1-N3-note1)"""
    r, st = plain_repo(c, "q1f", N3_LAY)
    rc, _, err = c.nav(r, st, "--state-rule", "frozen", "build", "--cold")
    paths, fs = files_tsv(st)
    assert rc == 0 and sorted(paths or []) == ["a.txt"], f"rc {rc} listed {paths} {err.strip()[-120:]}"
    return "['a.txt']"


@case("port", "Q1b-N3-state-name", NAVPY)
def q1b(c):
    """H-001 Q1b (the N3 residual), no git: --state st (neither .swarmer nor .sciame) lists st/records and nothing derived"""
    r, st = plain_repo(c, "q1b", {"st/records/r.md": "# r\nzq\n", "st/crossroads/view/v.jsonl": '{"zq":1}\n',
                                  "st/incroci/log/x.log": "zq\n", "a.txt": "zq\n"}, state="st")
    rc, _, err = c.nav(r, st, "build", "--cold")
    paths, fs = files_tsv(st)
    assert rc == 0 and sorted(paths or []) == ["a.txt", "st/records/r.md"], f"rc {rc} listed {paths} {err.strip()[-120:]}"
    return "['a.txt', 'st/records/r.md']"


@case("port", "Q2-N4-log", NAVPY)
def q2(c):
    """H-001 Q2 (N4): reads.jsonl a directory -> find, map, show exit 0 with stdout equal to the writable control and
    `# LOG-UNWRITABLE` on stderr"""
    r, st = plain_repo(c, "q2", {"a.md": "# Alpha\nseal of a vote\n"})
    assert c.nav(r, st, "build", "--cold")[0] == 0
    a0 = c.nav(r, st, "find", "seal")[1].split("\t")[0]
    cmds = (("find", "seal"), ("map", "a.md"), ("show", a0))
    ctl = {k: c.nav(r, st, *k) for k in cmds}
    lg = store_of(st) / "log"
    lg.mkdir(exist_ok=True)
    rj = lg / "reads.jsonl"
    if rj.exists():
        rj.unlink()
    rj.mkdir()
    res = {k[0]: (lambda x: (x[0], x[1] == ctl[k][1], "LOG-UNWRITABLE" in x[2]))(c.nav(r, st, *k)) for k in cmds}
    assert all(ctl[k][0] == 0 for k in cmds) and all(v == (0, True, True) for v in res.values()), \
        f"control {[ctl[k][0] for k in cmds]}; (rc, stdout equal, LOG-UNWRITABLE) {res}"
    return f"{res}"


@case("port", "Q3-N6-no-pyc", NAVPY)
def q3(c):
    """H-001 Q3 (N6): build --cold over a valid >= 1 000 000 B .py writes no __pycache__ in the engine nor in the repo"""
    big = "".join("def f%d(x):\n    return x + %d\n\n" % (i, i) for i in range(34000))
    assert len(big) >= 1_000_000
    before = sorted(str(p) for p in c.ext.rglob("__pycache__"))
    r, st = plain_repo(c, "q3", {"big.py": big})
    rc, _, err = c.nav(r, st, "build", "--cold")
    after = sorted(str(p) for p in c.ext.rglob("__pycache__"))
    inrepo = sorted(str(p.relative_to(r)) for p in r.rglob("*.pyc"))
    assert rc == 0 and after == before and not inrepo, f"rc {rc}; new pycache {sorted(set(after) - set(before))}; repo {inrepo}"
    return f"{len(big)} B, rc 0, 0 pyc"


Q4_FILES = {"a.md": "# Alpha\nzqunique words here\n", "b.md": "# Beta\nother\n"}
X1_REPAIR = "refresh(top, st, paths, sweep, verify_x=True); first = None"


def q4_run(c, name, kind, eng=None):
    """one damaged store (a.md's x/ entry, key from nav.xkey, deleted, truncated to 5 B, or swapped: overwritten with
    b.md's valid entry; kind "none" leaves it intact) and its intact twin, both built with --sweep off on aged mtimes;
    returns (find rcs ×3, run-1 stdout == twin's, wrong-sha12 rows of run 1, restored = the entry's bytes equal the twin's
    entry for a.md, audit rc after the runs)"""
    eng = eng or c.eng

    def nv(root, state, *a):
        return c.py(eng / "nav.py", "--root", root, "--state", state, "--sweep", "off", *a)
    (r, st), (t, tst) = plain_repo(c, name, Q4_FILES), plain_repo(c, name + "_twin", Q4_FILES)
    aged(r), aged(t)
    assert nv(r, st, "build", "--cold")[0] == 0 and nv(t, tst, "build", "--cold")[0] == 0
    data = (r / "a.md").read_bytes()
    datb = (r / "b.md").read_bytes()
    rc, keys, err = c.pyc(f"import nav\nprint(nav.xkey('a.md', {sha(data)!r}, {len(data)}))\n"
                          f"print(nav.xkey('b.md', {sha(datb)!r}, {len(datb)}))")
    ka, kb = (keys.split() + ["", ""])[:2]
    xf, xb = (store_of(st) / "index" / "x" / (k + ".json") for k in (ka, kb))
    tx = store_of(tst) / "index" / "x" / (ka + ".json")
    assert rc == 0 and xf.is_file() and xb.is_file() and tx.is_file() and ka != kb, \
        f"no x/ entries for a.md and b.md: rc {rc} {err.strip()[-120:]}"
    if kind == "delete":
        xf.unlink()
    elif kind == "truncate":
        open(xf, "r+b").truncate(5)
    elif kind == "swap":
        xf.write_bytes(xb.read_bytes())
    runs = [nv(r, st, "find", "zqunique") for _ in range(3)]
    twin = nv(t, tst, "find", "zqunique")
    return ([x[0] for x in runs], runs[0][1] == twin[1] and twin[0] == 0, i1_bad(r, runs[0][1]),
            xf.is_file() and xf.read_bytes() == tx.read_bytes(), nv(r, st, "audit")[0])


@case("port", "Q4-DH1-sweep-off", NAVPY)
def q4(c):
    """H-001 Q4 (D-H1) as restated by U-89e264ae115d (X1 self-heal stands), --sweep off, aged mtimes: a.md's x/ entry
    deleted, and separately truncated, gives find rc [0, 0, 0], run 1's stdout byte-equal to an intact twin's, a.md served
    with its file's sha12, the entry restored and audit 0; same-rule control: an engine copy without X1's repair gives
    run-1 rc 4"""
    res = {k: q4_run(c, "q4" + k, k) for k in ("delete", "truncate")}
    good = all(v == ([0, 0, 0], True, [], True, 0) for v in res.values())
    ce = c.tmp("q4ctl_engine")
    shutil.copytree(c.eng, ce, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    src = (ce / "nav.py").read_text("utf-8")
    assert src.count(X1_REPAIR) == 1, f"control not built: X1's repair line found {src.count(X1_REPAIR)} times"
    (ce / "nav.py").write_text(src.replace(X1_REPAIR, "raise"), "utf-8")
    ctl = q4_run(c, "q4ctl", "delete", ce)
    assert good and ctl[0][0] == 4, f"(rcs, stdout=twin, wrong sha12, restored, audit) {res}; X1-removed control {ctl}"
    return f"{res}; control rcs {ctl[0]}"


@case("port", "Q4s-swapped-entry", NAVPY)
def q4s(c):
    """f3 H-002 A5, the Q4 oracle on a third damage: a.md's x/ entry overwritten with b.md's valid entry (well-formed, wrong
    file), --sweep off, aged mtimes: find rc [0, 0, 0], run 1's stdout byte-equal to the intact twin's (a.md served with
    a.md's content, not b.md's under a.md's label), no wrong sha12, the entry restored to a.md's and audit 0. Same-rule
    control: the undamaged store (kind none) gives the same tuple, so a FAIL here is the swap and not the fixture"""
    ref = q4_run(c, "q4none", "none")
    got = q4_run(c, "q4swap", "swap")
    good = ([0, 0, 0], True, [], True, 0)
    assert ref == good and got == good, f"(rcs, stdout=twin, wrong sha12, restored, audit) swap {got}; undamaged control {ref}"
    return f"swap {got}; control {ref}"


@case("port", "Q4d-equal-content", NAVPY)
def q4d(c):
    """the x/ key is content-addressed (no path in it), so a file byte-equal to a.md shares a.md's entry; the swap repair
    must not refuse or relabel either: --sweep off, aged mtimes, find rc [0, 0, 0], both a.md and c.md served, no wrong
    sha12, audit 0. Precondition (else the case tests nothing): nav.xkey gives a.md and c.md the same key"""
    files = dict(Q4_FILES, **{"c.md": Q4_FILES["a.md"]})
    r, st = plain_repo(c, "q4d", files)
    aged(r)
    nv = lambda *a: c.nav(r, st, "--sweep", "off", *a)
    assert nv("build", "--cold")[0] == 0, "build failed"
    data = (r / "a.md").read_bytes()
    rc, keys, err = c.pyc(f"import nav\nprint(nav.xkey('a.md', {sha(data)!r}, {len(data)}))\n"
                          f"print(nav.xkey('c.md', {sha(data)!r}, {len(data)}))")
    ka, kc = (keys.split() + ["", ""])[:2]
    assert rc == 0 and ka and ka == kc, f"precondition: keys {ka!r} {kc!r} rc {rc} {err.strip()[-120:]}"
    runs = [nv("find", "zqunique") for _ in range(3)]
    served = sorted({l.split("\t")[0].split(":", 1)[1].split("#")[0].rsplit("@", 1)[0]
                     for l in runs[0][1].split("\n") if l.startswith("repo:")})
    got = ([x[0] for x in runs], served, i1_bad(r, runs[0][1]), nv("audit")[0])
    assert got == ([0, 0, 0], ["a.md", "c.md"], [], 0), f"(rcs, served, wrong sha12, audit) {got}"
    return f"{got}"


EQ_W = "seal vote gate quorum jury lane cache index span token café naïve 각 propolis crossroads".split()


@case("port", "Q7-delta-equals-rebuild", NAVPY)
def q7(c):
    """H-001 Q7 (reduced, class 1): two equal plain repos take the same 15 random edits; after each, 6 finds on the
    incremental one (base + postings.delta) are byte-equal to the same finds after build --cold on the other; audit 0"""
    import random
    rnd = random.Random(11)

    def body(i):
        return ("# T%d %s\n\n" % (i, rnd.choice(EQ_W)) + " ".join(rnd.choice(EQ_W) for _ in range(rnd.randint(5, 40)))
                + "\n## sub %s\n" % rnd.choice(EQ_W) + " ".join(rnd.choice(EQ_W) for _ in range(rnd.randint(0, 20))) + "\n")
    names = [f"d{i % 10}/f{i}.{rnd.choice(['md', 'txt', 'sh'])}" for i in range(300)]
    files = {n: body(i) for i, n in enumerate(names)}
    ra, sa = plain_repo(c, "q7a", files)
    rb, sb = plain_repo(c, "q7b", files)
    assert c.nav(ra, sa, "build", "--cold")[0] == 0
    Q = ["seal", "vote gate", "café", "naïve token", "각", "jury lane cache"]
    pairs = bad = deltas = 0
    audits = set()
    for step in range(15):
        time.sleep(0.01)
        live = [n for n in names if (ra / n).exists()]
        n, op = rnd.choice(live), rnd.choice(["append", "rewrite", "delete", "add", "rename"])
        nb, m = (body(step + 9000).encode("utf-8") if op == "rewrite" else body(step + 5000).encode("utf-8")), None
        for r in (ra, rb):
            if op == "append":
                with open(r / n, "ab") as f:
                    f.write(("more " + EQ_W[step % len(EQ_W)] + " text\n").encode("utf-8"))
            elif op == "rewrite":
                (r / n).write_bytes(nb)
            elif op == "delete":
                (r / n).unlink()
            elif op == "add":
                m = f"new/n{step}.md"
                (r / m).parent.mkdir(exist_ok=True)
                (r / m).write_bytes(nb)
            else:
                m = n.replace("/f", "/r", 1)
                os.rename(r / n, r / m)
        if m:
            names.append(m)
        assert c.nav(rb, sb, "build", "--cold")[0] == 0
        for q in Q:
            x, y = c.nav(ra, sa, "find", q, "-k", "10"), c.nav(rb, sb, "find", q, "-k", "10")
            pairs += 1
            bad += (x[0], x[1]) != (y[0], y[1])
        st = store_of(sa)
        deltas += (st / "index" / "postings.delta").exists()
        audits.add(c.nav(ra, sa, "audit")[0])
    assert bad == 0 and audits == {0}, f"{bad}/{pairs} pairs differ; audit rcs {sorted(audits)}"
    return f"{pairs}/{pairs} pairs equal; audit 0 x15; {deltas} steps on a delta"


@case("port", "Q7b-forged-delta", NAVPY)
def q7b(c):
    """H-001 Q7b: forged postings.delta files that claim the state (ghost doc, N, gone, tf) give audit 4; truncated and
    foreign ones are ignored; every find after a forgery exits 0 with 0 rows carrying a wrong sha"""
    r, st = plain_repo(c, "q7b", {f"f{i}.md": "# T%d\nseal vote %d\n" % (i, i) for i in range(30)})
    D = None

    def fresh():
        nonlocal D
        assert c.nav(r, st, "build", "--cold")[0] == 0
        time.sleep(0.01)
        with open(r / "f3.md", "ab") as f:
            f.write(b"seal seal seal\n")
        c.nav(r, st, "find", "seal")
        D = store_of(st) / "index" / "postings.delta"
        assert D.is_file(), "no postings.delta after one edit"
        return D.read_bytes()

    def j(fn):
        def t(b):
            d = json.loads(b)
            fn(d)
            return json.dumps(d).encode()
        return t

    def ghost(d):
        d["paths"].append("ghost.md")
        d["docs"] += [len(d["paths"]) - 1, 0, 3, 1]
        d["post"]["seal"] = d["post"].get("seal", []) + [len(d["docs"]) // 4 - 1, 99]
    forg = {"truncated": (lambda b: b[:len(b) // 2], {0}), "foreign_stamp": (lambda b: b.replace(b'"stamp":"', b'"stamp":"0', 1), {0}),
            "ghost_doc": (j(ghost), {4}), "wrong_N": (j(lambda d: d.update(N=d["N"] + 1)), {4}),
            "wrong_gone": (j(lambda d: d.update(gone=d["gone"][:-1] if d["gone"] else [0])), {4}),
            "wrong_tf": (j(lambda d: d["post"].update({t: [v[0], v[1] + 1] + v[2:] for t, v in list(d["post"].items())[:1]})), {4})}
    res, bad = {}, []
    for name, (tf, want) in forg.items():
        b = tf(fresh())
        D.write_bytes(b)
        au = c.nav(r, st, "audit")[0]
        D.write_bytes(b)
        f = c.nav(r, st, "find", "seal")
        res[name] = (au, f[0], len(i1_bad(r, f[1])))
        if au not in want or f[0] != 0 or i1_bad(r, f[1]):
            bad.append(name)
    assert not bad, f"(audit, find rc, wrong-sha rows) {res}; failing {bad}"
    return f"{res}"


def forged_repo(c, name):
    r, st = plain_repo(c, name, {f"f{i}.md": f"# Seal {i}\n\nseal vote gate text {i}\n" + "pad\n" * i for i in range(6)})
    aged(r)
    assert c.nav(r, st, "--sweep", "off", "build", "--cold")[0] == 0
    return r, st, store_of(st) / "index"


@case("port", "F-forged-state", NAVPY)
def fforged(c):
    """H-001 forged.py (ACCEPTANCE 1-9, --sweep off, aged mtimes): a forged files.tsv sha (C2a), a forged x/ entry (C2c),
    forged postings (P1, P3) never yield a row with a wrong sha; audit says 4 on C2b and P2, and on C2c before the find;
    C2c restated (P1.2 round 2, as Q4s): the find heals the forged x/ entry, so audit after it says 0"""
    out, bad = {}, []
    nv = lambda r, st, *a: c.nav(r, st, "--sweep", "off", *a)

    def swap_tsv(ix, a, b):
        rows = (ix / "files.tsv").read_text("utf-8").split("\n")
        sh = {l.split("\t")[0]: l.split("\t")[1] for l in rows if l and not l.startswith("#")}
        (ix / "files.tsv").write_text("\n".join(l.replace(sh[a], sh[b]) if l.startswith(a + "\t") else l for l in rows), "utf-8")
    r, st, ix = forged_repo(c, "c2a")
    swap_tsv(ix, "f1.md", "f2.md")
    rc, o, e = nv(r, st, "find", "seal vote gate", "-k", "10")
    out["C2a_find"] = (rc, len(i1_bad(r, o)))
    r, st, ix = forged_repo(c, "c2b")
    swap_tsv(ix, "f3.md", "f4.md")
    out["C2b_audit"] = nv(r, st, "audit")[0]
    r, st, ix = forged_repo(c, "c2c")
    fs = sorted((ix / "x").glob("*.json"))
    fs[0].write_bytes(fs[1].read_bytes())
    out["C2c_audit_before"] = nv(r, st, "audit")[0]
    rc, o, e = nv(r, st, "find", "seal vote gate", "-k", "10")
    out["C2c_find"] = (rc, len(i1_bad(r, o)))
    out["C2c_audit_after"] = nv(r, st, "audit")[0]
    r, st, ix = forged_repo(c, "p1")
    nv(r, st, "find", "seal")
    pf = ix / "postings.tsv"
    L = pf.read_bytes().split(b"\n")
    paths, docs = json.loads(L[1]), json.loads(L[2])
    L[1] = json.dumps([("f5.md" if x == "f0.md" else "f0.md" if x == "f5.md" else x) for x in paths]).encode()
    docs[1::4] = [7] * len(docs[1::4])
    L[2] = json.dumps(docs).encode()
    pf.write_bytes(b"\n".join(L))
    rc, o, e = nv(r, st, "find", "seal vote gate", "-k", "10")
    out["P1_find"] = (rc, len(i1_bad(r, o)))
    r, st, ix = forged_repo(c, "p2")
    nv(r, st, "find", "seal")
    pf = ix / "postings.tsv"
    L = pf.read_bytes().split(b"\n")
    k = [i for i, l in enumerate(L) if l.startswith(b"gate\t")][0]
    v = json.loads(L[k].split(b"\t", 1)[1])
    L[k] = b"gate\t" + json.dumps([x if i % 2 == 0 else 99 for i, x in enumerate(v)]).encode()
    pf.write_bytes(b"\n".join(L))
    out["P2_audit"] = nv(r, st, "audit")[0]
    L = pf.read_bytes().split(b"\n")
    k = [i for i, l in enumerate(L) if l.startswith(b"gate\t")][0]
    L[k] = b'gate\t["x", 1, 2]'
    pf.write_bytes(b"\n".join(L))
    rc, o, e = nv(r, st, "find", "seal vote gate")
    out["P3_find"] = (rc, len(i1_bad(r, o)))
    want = {"C2a_find": (0, 0), "C2b_audit": 4, "C2c_audit_before": 4, "C2c_find": (0, 0), "C2c_audit_after": 0,
            "P1_find": (0, 0), "P2_audit": 4,
            "P3_find": (0, 0)}
    bad = {k: (out[k], v) for k, v in want.items() if out[k] != v}
    assert not bad, f"(got, want) {bad}; all {out}"
    return f"{out}"


@case("port", "N23-decoy-store", NAVPY)
def n23(c):
    """H-023 N23 (D-10 vs SF §1): a corpus folder holding index/files.tsv with FILES_HEAD and no `*` .gitignore is not a
    store, so its files are listed"""
    rc, head, err = c.pyc("import nav\nprint(nav.FILES_HEAD, end='')")
    assert rc == 0, f"FILES_HEAD rc {rc}: {err.strip()[-120:]}"
    base = c.tmp("n23")
    r, st = base / "root", base / "st"
    plant(r, {"a.md": "# A\nzqok\n", "notes/index/files.tsv": head, "notes/decoyterm.md": "# decoy\ndecoyterm here\n"})
    st.mkdir()
    rc, _, err = c.nav(r, st, "build", "--cold")
    paths, fs = files_tsv(st)
    assert rc == 0 and "notes/decoyterm.md" in (paths or []), f"rc {rc} listed {paths} {err.strip()[-120:]}"
    return "notes/decoyterm.md listed"


@case("port", "N21-why-git", NAVPY)
def n21(c):
    """H-023 N21 as re-registered (DBG-1): `why --realized` exits 2 outside a git work tree (twice: a plain folder and its
    subfolder) and 0 inside one; the inside half runs only with --git (it calls `git init` in a throwaway fixture)"""
    r, st = plain_repo(c, "n21out", {"a.md": "# A\nzq\n", "sub/b.md": "# B\nzq\n"})
    rz = r / "realized.tsv"
    rz.write_text("# realized\n", "utf-8")
    outside = [c.nav(r, st, "why", "--realized", rz)[0], c.nav(r / "sub", st, "why", "--realized", rz)[0]]
    assert outside == [2, 2], f"outside git: {outside} (want [2, 2])"
    if not c.allow_git:
        return f"outside {outside}; inside not run (no --git)"
    if not shutil.which("git"):
        raise Skip("no git on PATH")
    g = c.tmp("n21in")
    subprocess.run(["git", "-C", str(g), "init", "-q"], check=True, env=c.env, capture_output=True)
    plant(g, {"a.md": "# A\nzq\n"})
    (g / ".swarmer").mkdir()
    rz2 = g / "realized.tsv"
    rz2.write_text("# realized\n", "utf-8")
    inside = c.nav(g, g / ".swarmer", "why", "--realized", rz2)
    assert inside[0] == 0, f"outside {outside}; inside rc {inside[0]} {inside[2].strip()[-160:]}"
    return f"outside {outside}; inside 0"

def git_repo(c, path, add):
    """git init + add + commit in a fixture (with --git only; a throwaway identity, no config read)"""
    g = ["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(g[:3] + ["init", "-q"], check=True, env=c.env, capture_output=True)
    subprocess.run(g + ["add", *add], check=True, env=c.env, capture_output=True)
    subprocess.run(g + ["commit", "-qm", "i"], check=True, env=c.env, capture_output=True)


def nav_audit(c, root, state, watch, *args, timeout=120, walk=None):
    """nav.py run as __main__ under an audit hook: (rc, stdout, stderr, opens of a path whose basename is in watch, number
    of os.scandir calls whose realpath is walk)"""
    code = ("import sys, os, runpy, json\nhits = []\nwalks = [0]\n"
            f"W = set({sorted(watch)!r})\nWK = {(os.path.realpath(walk) if walk else None)!r}\n"
            "def hook(ev, a):\n"
            "    if ev == 'open' and a and isinstance(a[0], (str, bytes)) and os.path.basename(os.fsdecode(a[0])) in W:\n"
            "        hits.append(os.path.basename(os.fsdecode(a[0])))\n"
            "    elif ev == 'os.scandir' and WK and a and isinstance(a[0], (str, bytes)) and "
            "os.path.realpath(os.fsdecode(a[0])) == WK:\n"
            "        walks[0] += 1\n"
            "sys.addaudithook(hook)\n"
            f"nav = {str(c.eng / 'nav.py')!r}\n"
            f"sys.argv = [nav, '--root', {str(root)!r}, '--state', {str(state)!r}] + {[str(x) for x in args]!r}\n"
            "rc = 0\ntry:\n    runpy.run_path(nav, run_name='__main__')\nexcept SystemExit as e:\n    rc = e.code\n"
            "sys.stdout.flush()\nprint('\\nAUDIT ' + json.dumps([rc, hits, walks[0]]), file=sys.stderr)")
    rc, out, err = c.py("-c", code, timeout=timeout)
    line = [l for l in err.split("\n") if l.startswith("AUDIT ")]
    nrc, hits, walks = json.loads(line[-1][6:]) if line else (rc, ["?"], -1)
    return (nrc if isinstance(nrc, int) else 1), out, err, hits, walks


@case("port", "K005-nested-repo-link", NAVPY)
def k005(c):
    """K-005 (P1.3, U-122670e59170; f4_2 H-001 AR-2 / HA-2; f4_3 H-001 INTERFACE K5-outermost): «the project» of a nested
    repo or a submodule is its outermost work tree. R is a repo with a fake-key R/.env (ignored) and a plain R/notes.txt;
    R/sub is a nested repo (variant nested) or an absorbed submodule (variant submodule) whose committed x.md is a hard
    link. With x.md linked to R/.env and --root R/sub: build, find of the key's marker and map x.md open neither x.md nor
    .env (audit hook, 0 opens), find prints no x.md row and never the marker, map x.md exits 3. Same-rule control (so the
    case cannot pass by refusing everything): x.md linked to R/notes.txt is served (find row present, map rc 0)"""
    if not c.allow_git:
        raise Skip("needs --git (nested git work trees)")
    if not shutil.which("git"):
        raise Skip("no git on PATH")
    res = {}
    for mode in ("nested", "submodule"):
        for tgt in ("key", "notes"):
            R = c.tmp(f"k005{mode}{tgt}") / "R"
            (R / "sub").mkdir(parents=True)
            (R / ".env").write_text("FAKE_KEY=not-a-real-key ZQKZERO5\n", "utf-8")
            (R / "notes.txt").write_text("plain notes ZQKNOTES5\n", "utf-8")
            (R / ".gitignore").write_text(".st/\n.env\n", "utf-8")
            (R / "sub" / "b.md").write_text("# b\nhello\n", "utf-8")
            (R / "sub" / ".gitignore").write_text(".st/\n", "utf-8")
            os.link(R / (".env" if tgt == "key" else "notes.txt"), R / "sub" / "x.md")
            git_repo(c, R, [".gitignore", "notes.txt"])
            git_repo(c, R / "sub", [".gitignore", "b.md", "x.md"])
            if mode == "submodule":
                g = ["git", "-C", str(R), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "protocol.file.allow=always"]
                for a in (["submodule", "add", "-q", "./sub", "sub"], ["submodule", "absorbgitdirs"], ["commit", "-qm", "s"]):
                    subprocess.run(g + a, check=True, env=c.env, capture_output=True)
            mark = "ZQKZERO5" if tgt == "key" else "ZQKNOTES5"
            st = R / "sub" / ".st"
            runs = [nav_audit(c, R / "sub", st, {"x.md", ".env"}, *a) for a in (("build",), ("find", mark), ("map", "x.md"))]
            res[f"{mode}/{tgt}"] = {"rcs": [r[0] for r in runs], "opens": sum(len(r[3]) for r in runs),
                                    "row": "x.md" in runs[1][1], "marker": any(mark in r[1] for r in runs)}
    bad = [k for k, v in res.items() if (v["opens"] != 0 or v["row"] or v["marker"] or v["rcs"][2] != 3
                                         if k.endswith("/key") else not v["row"] or v["rcs"][2] != 0)]
    assert not bad, f"bad {bad}: {res}"
    return f"{res}"


@case("port", "K006-batched-link-walk", NAVPY)
def k006(c):
    """K-006 (P1.3, U-f62506e11aca; f4_2 H-001 HA-1; f4_3 H-001 INTERFACE K6-batched-walk): one batched name walk per
    refresh pass. A repo of 300 docs/*.md and 20 000 ignored vendor/ files, once with every doc hard-linked to a folder
    outside the root (X) and once without links (C): after build and a warm find, the median of 5 `find` runs of X is at
    most 2 × that of C (AMENDMENT_2 criterion 5; J*: about 55 ×), and one more `find` of X walks the base (os.scandir of
    the root, audit hook) at most 3 times (J*: N + 11)"""
    if not c.allow_git:
        raise Skip("needs --git (a git work tree with ignored files)")
    if not shutil.which("git"):
        raise Skip("no git on PATH")
    med, walks = {}, None
    for k in ("C", "X"):
        F = c.tmp(f"k006{k}")
        R, O = F / "r", F / "O"
        (R / "docs").mkdir(parents=True)
        O.mkdir()
        (R / ".gitignore").write_text("vendor/\n.swarmer/\n", "utf-8")
        for i in range(300):
            p = R / "docs" / f"p{i}.md"
            p.write_text(f"# page {i}\n\nshared words alpha {i}\n", "utf-8")
            if k == "X":
                os.link(p, O / f"p{i}.md")
        for j in range(20000):
            d = R / "vendor" / f"v{j // 400}"
            d.mkdir(parents=True, exist_ok=True)
            (d / f"x{j}.js").touch()
        git_repo(c, R, ["-A"])
        st = R / ".swarmer"
        rb = c.nav(R, st, "build")[0]
        time.sleep(2.2)
        c.nav(R, st, "find", "warm")
        ts, rcs = [], []
        for _ in range(5):
            t = time.perf_counter()
            rcs.append(c.nav(R, st, "find", "shared words")[0])
            ts.append((time.perf_counter() - t) * 1000)
        med[k] = (rb, rcs, round(sorted(ts)[2], 1))
        if k == "X":
            a = nav_audit(c, R, st, set(), "find", "shared words", walk=R)
            walks = (a[0], a[4], "docs/p" in a[1])
        shutil.rmtree(F, ignore_errors=True)
    ratio = med["X"][2] / med["C"][2]
    assert all(m[0] == 0 and m[1] == [0] * 5 for m in med.values()) and ratio <= 2 and walks[0] == 0 \
        and 0 <= walks[1] <= 3 and walks[2], \
        f"(build rc, find rcs, median ms) {med}; ratio {ratio:.2f} (want <= 2); X find (rc, base walks, rows) {walks}"
    return f"median find C {med['C'][2]} ms, X {med['X'][2]} ms, ratio {ratio:.2f}; X base walks {walks[1]}"

# ------------------------------------------------------------------------------------------------------------ runner
def multi(exes, rest, work):
    """--python: one child run per interpreter (`EXE -I -B run.py REST --json F`), then one table per interpreter. A child
    below 3.10 must exit 6 with one stderr line (FLOOR-OK); the floor interpreters go to the others' K6 as --floor."""
    vers = {}
    for e in exes:
        try:
            r = subprocess.run([e, "-I", "-B", "-c", "import sys; print('%d.%d.%d' % sys.version_info[:3])"],
                               capture_output=True, timeout=60)
            vers[e] = r.stdout.decode().strip() if r.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            vers[e] = None
    floor = [e for e, v in vers.items() if v and tuple(map(int, v.split("."))) < (3, 10)]
    tmpd = Path(tempfile.mkdtemp(prefix="propolis_multi_", dir=work))
    table, ok = [], True
    try:
        for i, e in enumerate(exes):
            v = vers[e]
            if v is None:
                table.append((e, "?", "MISSING", {}))
                ok = False
                continue
            jf = tmpd / f"{i}.json"
            cmd = [e, "-I", "-B", str(Path(__file__).resolve()), *rest, "--json", str(jf)]
            if e not in floor and floor:
                cmd += ["--floor", ",".join(floor)]
            t = time.monotonic()
            r = subprocess.run(cmd, capture_output=True, timeout=1800)
            dt = time.monotonic() - t
            if e in floor:
                lines = r.stderr.decode("utf-8", "replace").strip().split("\n")
                good = r.returncode == 6 and len(lines) == 1 and not r.stdout.strip()
                table.append((e, v, "FLOOR-OK" if good else f"FLOOR-BAD rc {r.returncode}", {"lines": len(lines)}))
                ok &= good
                continue
            sys.stdout.write(f"## {e} (python {v}), rc {r.returncode}, {dt:.1f} s\n" + r.stdout.decode("utf-8", "replace"))
            n = json.loads(jf.read_text("utf-8"))["counts"] if jf.is_file() else {}
            good = r.returncode == 0 and n.get("FAIL", 1) == 0 and n.get("XFAIL", 1) == 0
            table.append((e, v, "OK" if good else f"NOT-OK rc {r.returncode}", n))
            ok &= good
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    print("# per interpreter")
    for e, v, verdict, n in table:
        print(f"{verdict:12} python {v:8} {e}  {json.dumps(n)}")
    return 0 if ok else 1


def main(argv):
    a = list(argv)

    def opt(name):
        if name in a:
            i = a.index(name)
            if i + 1 >= len(a):
                raise SystemExit(2)
            v = a[i + 1]
            del a[i:i + 2]
            return v
        return None
    try:
        ext, work, swarm, only, jout, pys, floor = (opt(n) for n in ("--ext", "--work", "--swarm", "--only", "--json",
                                                                        "--python", "--floor"))
    except SystemExit:
        print("USAGE an option without its value", file=sys.stderr)
        return 2
    lst, allow_git = "--list" in a, "--git" in a
    a = [x for x in a if x not in ("--list", "--git")]
    if a:
        print(f"USAGE unknown arguments {a}; " + next(l for l in __doc__.splitlines() if l.startswith("usage:")), file=sys.stderr)
        return 2
    ext = Path(ext).resolve() if ext else HERE.parent
    swarm = Path(swarm).resolve() if swarm else (ext.parent.parent if ext.parent.name == "extensions" else None)
    groups = set(only.split(",")) if only else None
    if groups and groups - set(SLICE):
        print(f"USAGE unknown group {sorted(groups - set(SLICE))}", file=sys.stderr)
        return 2
    if pys:
        if jout:
            print("USAGE --json is per interpreter: not with --python", file=sys.stderr)
            return 2
        rest = [x for n, v in (("--ext", ext), ("--work", work), ("--swarm", swarm), ("--only", only)) if v for x in (n, v)]
        rest += ["--git"] if allow_git else []
        base = Path(work).resolve() if work else None
        if base:
            base.mkdir(parents=True, exist_ok=True)
        return multi([x for x in pys.split(",") if x], rest, str(base) if base else None)
    if lst:
        for k in CASES:
            print(f"{k['group']}\t{k['id']}\t{SLICE[k['group']]}\t{','.join(k['needs']) or '-'}\t{k['doc']}")
        return 0
    base = Path(work).resolve() if work else None
    if base:
        base.mkdir(parents=True, exist_ok=True)
    w = Path(tempfile.mkdtemp(prefix="propolis_tests_", dir=str(base) if base else None))
    c = Ctx(ext, w, swarm, [x for x in (floor or "").split(",") if x], allow_git)
    os.environ.update({k: v for k, v in c.env.items() if k.startswith("GIT_")})
    res, t0 = [], time.monotonic()
    print(f"# propolis tests: ext {ext}; python {sys.version.split()[0]}; SF_XVER {SF_XVER}")
    try:
        for k in CASES:
            if groups and k["group"] not in groups:
                continue
            miss = [n for n in k["needs"] if not (ext / n).exists()]
            t = time.monotonic()
            if miss:
                st, det = "SKIP", f"needs {SLICE[k['group']]}: {', '.join(miss)}"
            else:
                try:
                    st, det = "PASS", k["f"](c) or ""
                except Skip as e:
                    st, det = "SKIP", str(e)
                except AssertionError as e:
                    st, det = ("XFAIL", f"[{k['known']}] {e}") if k["known"] else ("FAIL", str(e))
                except subprocess.TimeoutExpired as e:
                    st, det = "FAIL", f"timeout {e.timeout} s"
                except Exception as e:
                    st, det = "FAIL", f"{type(e).__name__}: {e} | {traceback.format_exc().strip().splitlines()[-2][:160]}"
            res.append({"group": k["group"], "id": k["id"], "slice": SLICE[k["group"]], "status": st, "detail": str(det)[:600],
                        "s": round(time.monotonic() - t, 2)})
            print(f"{st:5} {k['group']:8} {k['id']:24} {str(det)[:300]}", flush=True)
    finally:
        if not work:
            shutil.rmtree(w, ignore_errors=True)
    n = {s: sum(r["status"] == s for r in res) for s in ("PASS", "FAIL", "XFAIL", "SKIP")}
    print(f"# summary {json.dumps(n)} in {time.monotonic() - t0:.1f} s")
    if jout:
        Path(jout).write_text(json.dumps({"python": sys.version.split()[0], "ext": str(ext), "counts": n, "cases": res},
                                         indent=1, ensure_ascii=False) + "\n", "utf-8")
    return 1 if n["FAIL"] else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(7)
    except Exception as e:                                       # one line, never a traceback
        print(f"INTERNAL {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
        sys.exit(7)
