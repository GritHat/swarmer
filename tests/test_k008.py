#!/usr/bin/env python3
"""5.4 suite (PLAN_54 E-6, K-008): the db JSON files end with a newline, db_text is the one serializer (the K-002 (a)
repair writes through it), and a fresh install from source equals a fresh install from the bundle (TB = TF), en and
it. 6.0 (K-002): the repair the README documents after an older swarmer.sh ran over a 6.0 project, its commands as they are
written there, after the 5.0 and the 5.2 bundle: the tree equals the 6.0 tree. python3 -I -B tests/test_k008.py. Exit 1 if a
check fails."""
import hashlib
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
sys.path.append(str(HERE))
import _pyshim as PY  # noqa: E402   5.5 (I3): `bash swarmer.sh` runs the interpreter under test
sys.dont_write_bytecode = True
sys.path.insert(0, str(SOURCE / "engine"))
import compat as C  # noqa: E402
C.engine_path(SOURCE / "engine")
results = []


def check(row, name, fn):
    try:
        ok, detail = fn()
    except Exception as e:
        ok, detail = False, f"{type(e).__name__}: {e}"
    results.append((row, name, bool(ok)))
    print(("ok   " if ok else "FAIL ") + f"{row} {name}" + ("" if ok or not detail else f"\n     {str(detail)[:600]}"))


def env(base: Path):
    e = PY.env({k: v for k, v in os.environ.items() if not k.startswith(("SWARMER_", "SCIAME_"))})   # 5.5 (I3)
    e.update(HOME=str(base), TMPDIR=str(base), GIT_CEILING_DIRECTORIES=str(base), PYTHONDONTWRITEBYTECODE="1")
    return e


def manifest(folder: Path) -> dict:
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


DECLARED_M = 11   # S5.4: the M this suite declares before it runs; a different count is a FAIL on the last line
SKIPPED = []   # checks not runnable here (an installed copy has no repository files): counted, never a pass


def skip(name, why, n=1):
    """n checks that cannot run here: one SKIP line each, counted in the summary (a skip is never a pass)."""
    cid = "".join(ch if ch.isascii() and (ch.isalnum() or ch in "_.-") else "_" for ch in name)   # §3 id form
    for i in range(n):
        SKIPPED.append(name)
        print(f"{cid}{'' if n == 1 else f'.{i + 1}'} SKIP {name}: {why}", flush=True)


def declared_end(passed, failed, errors=0):
    """The last line «N/M checks passed; FAIL f, ERROR e, SKIP k» with M the declared one, and the exit code."""
    counted = passed + failed + errors + len(SKIPPED)
    if counted != DECLARED_M:
        print(f"M.declared FAIL declared {DECLARED_M}, counted {counted}", flush=True)
        failed += 1
    print(f"{passed}/{DECLARED_M} checks passed; FAIL {failed}, ERROR {errors}, SKIP {len(SKIPPED)}", flush=True)
    return 1 if failed or errors else 0


# K-002: the commands of the README's repair, the 6.0 swarmer.sh being in the root of the project
REPAIR = {"en": ("bash swarmer.sh update", "bash swarmer/swarmer.sh check", "rm swarmer.sh"),
          "it": ("bash swarmer.sh aggiorna", "bash sciame/sciame.sh controlla", "rm swarmer.sh")}


def bundle_of(version: str, base: Path) -> "Path | None":
    """The swarmer.sh of an older release: a fixture, or a tag of this repository; None where there is neither."""
    p = HERE / "fixtures" / f"swarmer-{version}.sh"
    if p.is_file():
        return p
    if not (SOURCE / ".git").exists() or shutil.which("git") is None:
        return None
    q = subprocess.run(["git", "-C", str(SOURCE), "show", f"v{version}.0:swarmer.sh"], stdout=subprocess.PIPE,
                       stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    out = base / f"swarmer-{version}.sh"
    if q.returncode == 0:
        out.write_bytes(q.stdout)
    return out if q.returncode == 0 else None


def repair(base: Path, version: str, old_sh: Path, lang: str):
    root = base / f"k002-{version}-{lang}"
    root.mkdir()

    def sh(line):
        return subprocess.run(["bash", "-c", line], cwd=root, env=env(base), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=240)
    first = sh(f"bash '{SOURCE / 'swarmer.sh'}' install --language {lang} --targets claude,codex")
    want = manifest(root)
    old = sh(f"bash '{old_sh}' update")   # it exits 1 after it wrote: the accident
    hurt = manifest(root) != want
    shutil.copy(SOURCE / "swarmer.sh", root / "swarmer.sh")
    runs = [sh(line) for line in REPAIR[lang]]
    got = manifest(root)
    diff = sorted(k for k in set(got) | set(want) if got.get(k) != want.get(k))
    return (first.returncode == 0 and hurt and all(x.returncode == 0 for x in runs) and not diff,
            f"rc {first.returncode}, old {old.returncode} hurt {hurt}, {[x.returncode for x in runs]}, differ {diff[:6]} "
            f"{runs[0].stdout.decode('utf-8', 'replace')[-300:]}")


def main():
    P = importlib.import_module("professionals")
    check("E-6", "db/*.json end with a final newline", lambda: (
        all((SOURCE / "db" / n).read_bytes().endswith(b"}\n") for n in ("professionals.json", "cores.json")), ""))
    check("E-6", "db_text(load()) == the shipped bytes of db/professionals.json (one serializer)", lambda: (
        P.db_text(P.load(SOURCE / "db")) == (SOURCE / "db/professionals.json").read_text(encoding="utf-8"), ""))
    with tempfile.TemporaryDirectory() as b:
        base = Path(b)

        def roundtrip():
            d = base / "db"
            shutil.copytree(SOURCE / "db", d)
            before = (d / "professionals.json").read_bytes()
            P.save(P.load(d), d)
            return (d / "professionals.json").read_bytes() == before and before.endswith(b"\n"), ""
        check("E-6", "save(load(db)) is byte-identical (the repair route's write)", roundtrip)
        for lang, folder, sh in (("en", "swarmer", "swarmer.sh"), ("it", "sciame", "sciame.sh")):
            def tbtf(lang=lang, folder=folder, sh=sh):
                tf, tb = base / f"tf-{lang}", base / f"tb-{lang}"
                tf.mkdir(), tb.mkdir()
                L = ["--language", lang]
                a = subprocess.run([sys.executable, "-I", "-B", str(SOURCE / "engine/swarmer.py"), "install", "--from",
                                    str(SOURCE), "--root", str(tf), "--targets", "claude", *L], capture_output=True,
                                   text=True, cwd=tf, env=env(base), stdin=subprocess.DEVNULL, timeout=240)
                z = subprocess.run(["bash", str(SOURCE / sh), "-C", str(tb), "install", "--targets", "claude", *L],
                                   capture_output=True, text=True, cwd=tb, env=env(base), stdin=subprocess.DEVNULL,
                                   timeout=240)
                if a.returncode or z.returncode:
                    return False, f"rc {a.returncode}/{z.returncode} {a.stderr[-300:]} {z.stderr[-300:]}"
                mf, mb = manifest(tf / folder), manifest(tb / folder)
                diff = sorted(k for k in set(mf) | set(mb) if mf.get(k) != mb.get(k))
                nl = [k for k in ("db/professionals.json", "db/cores.json")
                      if not (tf / folder / k).read_bytes().endswith(b"\n")]
                return not diff and not nl, f"differ {diff[:8]} no-newline {nl}"
            if not (SOURCE / sh).is_file():   # S5.4 (D2): sciame.sh is a repository file, absent in an installation
                skip(f"E-6.[{lang}].tbtf", f"{sh} absent (an installation): install from the bundle not checked")
                continue
            check("E-6", f"[{lang}] install from source == install from the bundle (TB = TF)", tbtf)
        for version in ("5.0", "5.2"):
            old_sh = bundle_of(version, base) if (SOURCE / "swarmer.sh").is_file() else None
            for lang in ("en", "it"):
                if old_sh is None:
                    skip(f"K-002.{version}.{lang}", f"no swarmer.sh of {version} here (a fixture or a tag of the repository)")
                    continue
                check("K-002", f"[{lang}] the documented repair after the {version} swarmer.sh: the tree is the 6.0 tree",
                      lambda version=version, lang=lang, old_sh=old_sh: repair(base, version, old_sh, lang))
        for lang, name in (("en", "README.md"), ("it", "README.it.md")):
            text = (SOURCE / name).read_text(encoding="utf-8") if (SOURCE / name).is_file() else ""
            if REPAIR[lang][0] + "\n" + REPAIR[lang][1] not in text:
                skip(f"K-002.text.{lang}", f"{name} without the repair (an installation, or a tree before the merge)")
                continue
            check("K-002", f"{name} documents exactly the commands run here", lambda lang=lang, text=text: (
                "\n".join(REPAIR[lang]) + "\n```" in text, ""))
    failed = [r for r in results if not r[2]]
    print(f"\nfailing rows: {', '.join(sorted({r[0] for r in failed})) or 'none'}")
    sys.exit(declared_end(len(results) - len(failed), len(failed)))


if __name__ == "__main__":
    main()
