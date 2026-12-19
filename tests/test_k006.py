#!/usr/bin/env python3
"""5.4 suite (PLAN_54 E-1, K-006): the backup/retire destination is unique before any rename or copy. Two backups of
the same folder in the same second (frozen clock, cases A and B) and back to back with the real clock both keep their
content, with no exception. python3 -I -B tests/test_k006.py. Exit 1 if a check fails."""
import datetime as _dt
import importlib
import io
import os
import shutil
import sys
import tempfile
import contextlib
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


class Frozen(_dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 10, 25, 2, 30, 0)


FROZEN = type("M", (), {"datetime": Frozen, "date": _dt.date, "timedelta": _dt.timedelta, "timezone": _dt.timezone})


def run(SW, argv):
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            SW.main(argv)
        return 0, out.getvalue()
    except SystemExit as e:
        return (e.code if isinstance(e.code, int) else 1), out.getvalue()


def case(base: Path, clock: str, letter: str):
    """Twice: a non-swarm folder `swarmer` holding journal-n is installed over with --force (which backs it up). Case B
    also leaves an older backup folder in place before the first run."""
    SW = importlib.import_module("swarmer")
    saved = SW.datetime
    root = base / f"{clock}-{letter}"
    root.mkdir()
    if letter == "B":
        (root / "swarmer.before-older").mkdir()
        (root / "swarmer.before-older" / "f0").write_text("older", encoding="utf-8")
    calls = []
    try:
        if clock == "frozen":
            SW.datetime = FROZEN
        for n in (1, 2):
            sw = root / "swarmer"
            if sw.exists():
                shutil.rmtree(sw)
            sw.mkdir()
            (sw / "MIGRATION_6.0.json").write_text(f"journal-{n}", encoding="utf-8")
            try:
                rc, out = run(SW, ["install", "--from", str(SOURCE), "--root", str(root), "--folder", "swarmer",
                                   "--force", "--targets", "claude", "--language", "en"])
                calls.append((n, rc, out[-200:] if rc else ""))
            except Exception as e:
                calls.append((n, type(e).__name__, str(e)[:200]))
    finally:
        SW.datetime = saved
    kept = sorted(p.read_text(encoding="utf-8") for p in root.glob("*/MIGRATION_6.0.json")
                  if p.parent.name != "swarmer")
    ok = kept == ["journal-1", "journal-2"] and all(c[1] == 0 for c in calls)
    return ok, f"calls {calls} kept {kept}"


DECLARED_M = 4   # S5.4: the M this suite declares before it runs; a different count is a FAIL on the last line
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


def main():
    old = os.getcwd()
    with tempfile.TemporaryDirectory() as b:
        base = Path(b)
        os.environ["GIT_CEILING_DIRECTORIES"] = str(base)
        os.chdir(base)
        try:
            for clock in ("frozen", "real"):
                for letter in ("A", "B"):
                    check("E-1", f"{clock} clock, case {letter}: both backups kept, no exception",
                          lambda clock=clock, letter=letter: case(base, clock, letter))
        finally:
            os.chdir(old)
    failed = [r for r in results if not r[2]]
    print(f"\nfailing rows: {', '.join(sorted({r[0] for r in failed})) or 'none'}")
    sys.exit(declared_end(len(results) - len(failed), len(failed)))


if __name__ == "__main__":
    main()
