#!/usr/bin/env python3
"""5.4 suite (PLAN_54 E-6, K-008): the db JSON files end with a newline, db_text is the one serializer (the K-002 (a)
repair writes through it), and a fresh install from source equals a fresh install from the bundle (TB = TF), en and
it. python3 -I -B tests/test_k008.py. Exit 1 if a check fails."""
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
    e = {k: v for k, v in os.environ.items() if not k.startswith(("SWARMER_", "SCIAME_"))}
    e.update(HOME=str(base), TMPDIR=str(base), GIT_CEILING_DIRECTORIES=str(base), PYTHONDONTWRITEBYTECODE="1")
    return e


def manifest(folder: Path) -> dict:
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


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
            check("E-6", f"[{lang}] install from source == install from the bundle (TB = TF)", tbtf)
    failed = [r for r in results if not r[2]]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed; failing rows: "
          f"{', '.join(sorted({r[0] for r in failed})) or 'none'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
