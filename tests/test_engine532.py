#!/usr/bin/env python3
"""Tests of swarmer 5.3.2, K-100 and S18: python3 -I -B tests/test_engine532.py

- K-100: no module of the engine puts its folder, nor extensions.entry the named swarm's <swarm>/engine or the
  extension's own folder, on sys.path ahead of the standard library: a file named like a stdlib module, planted in
  those folders, never runs in its place;
- S18: a timestamp .pyc of the same size and mtime as its source, planted in their __pycache__, never runs in place of
  the source: the engine compiles its modules, and the extension modules, from their source;
- a clean run of every launch form writes no .pyc;
- the version: plugin.json says 5.3.4 (5.3.2, then the patches 5.3.3 and 5.3.4) and both CHANGELOGs open with it, then 5.3.3.

Every launch form, with `python3 -I -B` (swarmer.sh finds `python3` in the PATH, here the interpreter under test):
swarmer.sh (a command, help, an extension command through the loader extensions.entry), the engine's module scripts
and the installed wrappers, crossroads.py run directly, the repository layout, and across swarms (the clean engine of
one swarm with `--swarm` naming another one, which is planted). On one interpreter per version 3.8, 3.10 and 3.14 (5.6,
C-6: fixed slots, so M is the same on every host), taken from sys.executable, the paths SWARMER_TEST_PYTHONS lists
(5.5: an interpreter outside the PATH) or the PATH, in that order; a version not found prints a SKIP line, counted
apart (5.5, K-007). Installs the swarm with this tree's swarmer.sh, in a temporary folder. Exits with 1 if a check
fails.

5.6 (S6.4 K2, K-007): every child of a launch form runs through tests/_ownerlate.py with a fixture owner base (absent),
so its `crossroads derive` never stats the host's /var/lib/swarmer. That boot loads nothing before the child's own
loader (unlike tests/_ownerboot.py, which loads compat first and would hide a planted compat .pyc): it points the owner
module at the fixture only when the child's loader returns it. One more check, the converse: in a derive child of the
clean swarm, the folder the owner log would be read from without the fixture base is /var/lib/swarmer/<user>/owner,
and with it the fixture's approved.jsonl is found (the boot records both; the host is not touched).
"""
from __future__ import annotations

import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
sys.dont_write_bytecode = True
sys.path.append(str(HERE))
import _pyshim as PY  # noqa: E402   5.5 (I3): `bash swarmer.sh` runs this interpreter

LATE = HERE / "_ownerlate.py"   # 5.6 (S6.4 K2): the late boot of every child (K-007), after the child's own loader

WANTED = ("python3.8", "python3.10", "python3.14")

results: list[tuple[str, bool]] = []
skipped: list[str] = []
# names of stdlib modules that the engine, or crossroads, imports at its top or later (none of them is imported by the
# interpreter before a script runs, under -I)
STDLIB_NAMES = ("argparse", "ast", "base64", "bisect", "calendar", "datetime", "difflib", "fnmatch", "hashlib", "heapq",
                "hmac", "html", "json", "random", "secrets", "shutil", "string", "struct", "subprocess", "tempfile",
                "textwrap", "tokenize", "unicodedata")
TOY_IGNORE = (".git", "__pycache__", "tests", "swarmer.sh", "sciame.sh", "ROOT", "FACTORY.json", "RADICE",
              "FABBRICA.json")
# run by the interpreter under test: a timestamp .pyc (PEP 552 flags 0) for every source of a folder, with the mtime and
# the size of the source in its header, whose code appends to MARK and then runs the real source (so the outputs of a
# run do not change: only MARK tells)
PLANT_PYC = r'''
import importlib.util, marshal, os, sys
folder, mark = sys.argv[1], sys.argv[2]
for n in sorted(os.listdir(folder)):
    if not n.endswith(".py"):
        continue
    src = os.path.join(folder, n)
    st = os.stat(src)
    text = ("open(%r, 'a').write(%r)\n" % (mark, "pyc " + n + "\n")
            + "exec(compile(open(__file__, 'rb').read(), __file__, 'exec', dont_inherit=True))\n")
    code = compile(text, src, "exec", dont_inherit=True)
    pyc = importlib.util.cache_from_source(src)
    os.makedirs(os.path.dirname(pyc), exist_ok=True)
    with open(pyc, "wb") as f:
        f.write(importlib.util.MAGIC_NUMBER + (0).to_bytes(4, "little")
                + (int(st.st_mtime) & 0xFFFFFFFF).to_bytes(4, "little")
                + (st.st_size & 0xFFFFFFFF).to_bytes(4, "little")
                + marshal.dumps(code))
'''


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("ok   " if ok else "FAILED ") + name + ("" if ok or not detail else f"\n     {str(detail)[:1500]}"),
          flush=True)


def interpreters() -> list[tuple[str, str]]:
    """(label, path) of one interpreter per wanted version, 3.8, 3.10 and 3.14 (5.6, C-6: the slots are fixed, so M does
    not depend on the host). Candidates, in order: sys.executable, the paths in SWARMER_TEST_PYTHONS (os.pathsep between
    them: an explicit list, for an interpreter outside the PATH), then python3.8, python3.10 and python3.14 from the
    PATH; the first of each wanted version fills its slot. A slot that none fills gives a SKIP line (5.5, K-007: counted
    apart, never a pass). A candidate of another version fills no slot and is named on a line of its own, not a check
    (before 5.6 it added PER_INTERPRETER checks, so M changed with sys.executable). One check, always counted: every
    listed path is a python >= 3.8."""
    listed = [x for x in os.environ.get("SWARMER_TEST_PYTHONS", "").split(os.pathsep) if x]
    slots, seen, bad = {}, set(), []
    wanted = [n[len("python"):] for n in WANTED]
    for n in (sys.executable, *listed, *WANTED):
        p = n if os.sep in n else shutil.which(n)
        if not p:
            continue
        r = os.path.realpath(p)
        if r in seen:
            continue
        try:
            v = subprocess.run([p, "-I", "-B", "-c", "import sys; print('%d.%d' % sys.version_info[:2]); "
                                "sys.exit(sys.version_info < (3, 8))"], capture_output=True, timeout=60)
            ok = v.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            ok = False
        if not ok:
            if n in listed:
                bad.append(n)
            continue
        seen.add(r)
        label = v.stdout.decode().strip()
        if label in wanted and label not in slots:
            slots[label] = p
        else:
            print(f"interpreter {p} ({label}) fills no slot of {', '.join(wanted)}: not run here", flush=True)
    check(f"SWARMER_TEST_PYTHONS: every listed path is a python >= 3.8 ({len(listed)} listed)", not bad, bad)
    for n in WANTED:
        if n[len("python"):] not in slots:
            skipped.append(n)
            print(f"interpreter.{n} SKIP not in the PATH nor in SWARMER_TEST_PYTHONS: not checked", flush=True)
    return [(v, slots[v]) for v in wanted if v in slots]


class Lab:
    """Two installations (the planted one, and the clean one whose engine names it with --swarm), a repository copy,
    and the environment of one interpreter."""

    def __init__(self, base: Path):
        self.base = base
        self.home = base / "home"
        self.home.mkdir()
        self.mark = base / "MARK"
        self.root = base / "root"
        self.other = base / "other"
        for r in (self.root, self.other):
            r.mkdir()
            rc, out = self.sh_raw(["bash", str(SOURCE / "swarmer.sh"), "-C", str(r), "install", "--language", "en"])
            assert rc == 0, out
            rc, out = self.sh_raw(["bash", str(r / "swarmer" / "swarmer.sh"), "extensions", "--add", "crossroads"],
                                  cwd=r)
            assert rc == 0, out
        self.sw = self.root / "swarmer"
        self.osw = self.other / "swarmer"
        self.repo = base / "repo"
        shutil.copytree(SOURCE, self.repo, ignore=shutil.ignore_patterns(*TOY_IGNORE))
        self.proj = base / "proj"          # the project root of the repository forms (the current folder)
        self.proj.mkdir()
        self.bin = base / "bin"
        self.bin.mkdir()
        self.ob = base / "owner-base"      # 5.6 (S6.4 K2): the fixture owner base of every child, absent (no store)

    def env(self) -> dict:
        e = {k: v for k, v in os.environ.items() if not k.startswith(("SWARMER_", "SCIAME_"))}
        e["PATH"] = str(self.bin) + os.pathsep + e.get("PATH", "")
        e.update(HOME=str(self.home), GIT_CEILING_DIRECTORIES=str(self.base), GIT_CONFIG_NOSYSTEM="1")
        return e

    def boot(self, py: str) -> list:
        """The argv prefix of a child run by `py` through the late boot, with the fixture owner base (S6.4 K2)."""
        return [py, "-I", "-B", str(LATE), str(self.ob), "-"]

    def use(self, py: str) -> None:
        """`python3` in the PATH is the interpreter under test (swarmer.sh runs python3), through the late boot."""
        link = self.bin / "python3"
        if link.is_symlink() or link.exists():
            link.unlink()
        link.write_text("#!/bin/sh\nexec " + " ".join("'" + a.replace("'", "'\\''") + "'" for a in self.boot(py))
                        + ' "$@"\n', encoding="utf-8")
        link.chmod(0o755)

    def sh_raw(self, argv, cwd=None):
        p = subprocess.run(argv, capture_output=True, stdin=subprocess.DEVNULL, cwd=cwd or self.base,
                           env=PY.env({k: v for k, v in os.environ.items()
                                       if not k.startswith(("SWARMER_", "SCIAME_"))}), timeout=600)
        return p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")

    def run(self, argv, cwd) -> tuple[int, str, str, str]:
        """rc, stdout, stderr and what the planted files wrote to MARK."""
        if self.mark.exists():
            self.mark.unlink()
        p = subprocess.run([str(a) for a in argv], capture_output=True, stdin=subprocess.DEVNULL, cwd=str(cwd),
                           env=self.env(), timeout=300)
        mark = self.mark.read_text(encoding="utf-8") if self.mark.exists() else ""
        if self.mark.exists():
            self.mark.unlink()
        return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace"), mark

    def forms(self, py: str) -> list[tuple[str, list, Path]]:
        sw, osw, repo, root = self.sw, self.osw, self.repo, self.root
        b = self.boot(py)
        q = ["roles", "--question", "a python bug"]
        return [
            ("swarmer.sh verify", ["bash", sw / "swarmer.sh", "verify"], root),
            ("swarmer.sh professionals", ["bash", sw / "swarmer.sh", "professionals"], root),
            ("swarmer.sh help", ["bash", sw / "swarmer.sh", "help"], root),
            ("swarmer.sh crossroads derive (extensions.entry)",
             ["bash", sw / "swarmer.sh", "crossroads", "derive"], root),
            ("engine/swarmer.py language", [*b, sw / "engine" / "swarmer.py", "--swarm", sw, "language"],
             root),
            ("engine/swarmer.py crossroads derive (extensions.entry)",
             [*b, sw / "engine" / "swarmer.py", "--swarm", sw, "crossroads", "derive"], root),
            ("convene.py roles (installed wrapper)", [*b, sw / "convene.py", *q], root),
            ("engine/convene.py roles", [*b, sw / "engine" / "convene.py", *q], root),
            ("jury.py requests (installed wrapper)", [*b, sw / "jury.py", "requests"], root),
            ("engine/jury.py requests", [*b, sw / "engine" / "jury.py", "requests"], root),
            ("generate_agents.py --list", [*b, sw / "generate_agents.py", "--list"], root),
            ("engine/professionals.py", [*b, sw / "engine" / "professionals.py"], root),
            ("crossroads.py derive, run directly",
             [*b, sw / "extensions" / "crossroads" / "engine" / "crossroads.py", "derive"], root),
            ("across swarms: the other swarm's clean engine, --swarm this one, crossroads derive",
             [*b, osw / "engine" / "swarmer.py", "--swarm", sw, "crossroads", "derive"], root),
            ("across swarms: the other swarm's clean engine, --swarm this one, verify",
             [*b, osw / "engine" / "swarmer.py", "--swarm", sw, "verify"], root),
            ("repository layout: engine/swarmer.py crossroads derive",
             [*b, repo / "engine" / "swarmer.py", "--swarm", repo, "crossroads", "derive"], self.proj),
            ("repository layout: engine/convene.py roles", [*b, repo / "engine" / "convene.py", *q],
             self.proj),
        ]

    def folders(self) -> list[Path]:
        """The planted folders: the engine and the extension folder of this swarm and of the repository copy."""
        return [d for s in (self.sw, self.repo) for d in (s / "engine", s / "extensions" / "crossroads" / "engine")]

    def plant_stdlib(self) -> None:
        for d in self.folders():
            for n in STDLIB_NAMES:
                (d / f"{n}.py").write_text(f"open({str(self.mark)!r}, 'a').write({'stdlib ' + n + chr(10)!r})\n",
                                           encoding="utf-8")

    def plant_pyc(self, py: str) -> None:
        for d in self.folders():
            rc = subprocess.run([py, "-I", "-B", "-c", PLANT_PYC, str(d), str(self.mark)], capture_output=True,
                                stdin=subprocess.DEVNULL, env=self.env(), timeout=120)
            assert rc.returncode == 0, rc.stderr.decode("utf-8", "replace")

    def unplant(self) -> None:
        for d in self.folders():
            shutil.rmtree(d / "__pycache__", ignore_errors=True)
            for n in STDLIB_NAMES:
                p = d / f"{n}.py"
                if p.exists():
                    p.unlink()

    def pycs(self) -> list[str]:
        out = []
        for top in (self.sw, self.osw, self.repo, self.proj):
            for dp, dn, fn in os.walk(top):
                out += [os.path.join(dp, x) for x in dn if x == "__pycache__"]
                out += [os.path.join(dp, x) for x in fn if x.endswith((".pyc", ".pyo"))]
        return sorted(out)


def one_interpreter(lab: Lab, label: str, py: str) -> None:
    L = f"[python {label}]"
    lab.use(py)
    lab.unplant()
    clean = {}
    for name, argv, cwd in lab.forms(py):
        clean[name] = r = lab.run(argv, cwd)
        check(f"{L} {name}: the clean run ends without a traceback", "Traceback" not in r[2], (r[0], r[2][-800:]))
    left = lab.pycs()
    check(f"{L}: a clean run of every launch form writes no __pycache__ and no .pyc", not left, left)
    for kind in ("stdlib", "pyc"):
        what = ("a file named like a stdlib module, planted in the engine and extension folders, never runs"
                if kind == "stdlib" else
                "a timestamp .pyc of the same size and mtime as its source, planted, never runs instead of the source")
        lab.unplant()
        lab.plant_stdlib() if kind == "stdlib" else lab.plant_pyc(py)
        for name, argv, cwd in lab.forms(py):
            r = lab.run(argv, cwd)
            check(f"{L} {name}: {what}", r[3] == "", (r[3], r[0], r[2][-600:]))
            check(f"{L} {name}: with the {kind} plants, the same exit code and output as the clean run",
                  r[:2] == clean[name][:2], (r[0], clean[name][0], r[1][-400:], clean[name][1][-400:], r[2][-400:]))
        lab.unplant()


def converse(lab: Lab) -> None:
    """S6.4 K2, the converse: a derive child of the clean swarm, through the late boot in record mode, with a fixture
    base that holds <user>/owner/approved.jsonl. Without the fixture base it would read /var/lib/swarmer/<user>/owner
    (the folder its owner module computes, recorded before the boot points it); with it, it finds the fixture's log."""
    user = pwd.getpwuid(os.getuid()).pw_name
    fb, rec = lab.base / "converse-base", lab.base / "converse.rec"
    (fb / user / "owner").mkdir(parents=True)
    (fb / user / "owner" / "approved.jsonl").write_text("", encoding="utf-8")
    lab.unplant()
    argv = [sys.executable, "-I", "-B", LATE, fb, rec, lab.sw / "engine" / "swarmer.py", "--swarm", lab.sw,
            "crossroads", "derive"]
    r = lab.run(argv, lab.root)
    lines = rec.read_text(encoding="utf-8").splitlines() if rec.exists() else []
    want = ["default " + os.path.join("/var/lib/swarmer", user, "owner"),
            "log " + os.path.join(str(fb), user, "owner", "approved.jsonl") + " found"]
    check("converse (S6.4 K2): without the fixture base a derive child reads /var/lib/swarmer/<user>/owner; with it, "
          "the fixture's approved.jsonl", r[0] == 0 and want[0] in lines and want[1] in lines
          and not any(x.startswith("log /var/lib/swarmer") for x in lines), (r[0], lines, r[2][-400:]))


def version():
    plugin = json.loads((SOURCE / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    check("version: plugin.json is 5.6.1", plugin.get("version") == "5.6.1", plugin.get("version"))
    for name in ("CHANGELOG.md", "CHANGELOG.it.md"):
        heads = re.findall(r"^## (\S+)", (SOURCE / name).read_text(encoding="utf-8"), re.M)
        check(f"version: {name} opens with 5.6.1, then 5.6.0", heads[:2] == ["5.6.1", "5.6.0"], heads[:3])


PER_INTERPRETER = 86   # the checks of one_interpreter() for one interpreter (S5.4: declared, so M is fixed in advance)
VERSION_CHECKS = 3     # version(): plugin.json and the two CHANGELOGs
CONVERSE_CHECKS = 1    # converse() (S6.4 K2)


def main():
    if (SOURCE / ".claude-plugin" / "plugin.json").is_file():   # the repository (an installed swarm has none)
        version()
    else:   # S5.4 (D2): counted, never dropped
        for i in range(VERSION_CHECKS):
            skipped.append("version")
            print(f"version.{i + 1} SKIP plugin.json and the CHANGELOGs are absent in an installation: not checked")
    pys = interpreters()
    missing = len(WANTED) - len(pys)
    # 5.6 (C-6): M is fixed, the same on every host: the version checks, the listed-paths check and PER_INTERPRETER for
    # each wanted version, run or skipped (before 5.6 it grew with each listed path and with an unwanted sys.executable)
    declared = VERSION_CHECKS + 1 + PER_INTERPRETER * len(WANTED) + CONVERSE_CHECKS
    skipped.extend(["interpreter"] * ((PER_INTERPRETER - 1) * missing))   # a missing interpreter skips all its checks
    with tempfile.TemporaryDirectory() as b:
        try:
            lab = Lab(Path(b))
        except Exception:  # noqa: BLE001
            check("the two installations and the repository copy are made", False, traceback.format_exc())
            lab = None
        if lab is not None:
            for label, py in pys:
                try:
                    one_interpreter(lab, label, py)
                except Exception:  # noqa: BLE001
                    check(f"[python {label}] ran to the end", False, traceback.format_exc())
            try:
                converse(lab)
            except Exception:  # noqa: BLE001
                check("converse (S6.4 K2) ran to the end", False, traceback.format_exc())
        else:
            skipped.append("converse")
    failed = [n for n, ok in results if not ok]
    if len(results) + len(skipped) != declared:
        print(f"\nM.declared FAIL declared {declared}, counted {len(results) + len(skipped)}")
        failed.append("M.declared")
    print(f"\n{len(results) - len([n for n, ok in results if not ok])}/{declared} checks passed; FAIL {len(failed)}, "
          f"ERROR 0, SKIP {len(skipped)}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
