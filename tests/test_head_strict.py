"""swarmer 5.5 (S5.4, D1): the installed entry `bash swarmer/swarmer.sh tests [--strict]` hands its arguments to the
engine's run_tests, so `--strict` reaches it. In an installation of this tree whose tests/ holds one passing suite and
one SKIP-only suite: `tests --strict` exits 1, `tests` exits 0, and both print the three `tests:` lines of run_tests.
Before 5.5 the entry looped over the suites itself, dropped "$@" and printed no `tests:` line (strict rc 0).
S5.4 round 3 (the recheck's c3_post repros): under `--strict` a suite whose last line is the old form («0/1 checks
passed» after a SKIP line, exit 0) or whose passed and skipped checks do not add up to its M («3/5 checks passed;
FAIL 0, ERROR 0, SKIP 0», exit 0) is a FAIL and the exit is 1; a well-formed passing suite alone exits 0 (control).
The bundle swarmer.sh is the one tested: it is built from engine/head.sh (`build`).
python3 -I -B tests/test_head_strict.py"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
sys.path.insert(0, str(HERE))
import _pyshim as PY  # noqa: E402   `bash swarmer.sh` runs the interpreter under test

DECLARED_M = 6   # S5.4 round 3: 3 -> 6; S5.4: the M this suite declares before it runs; a different count is a FAIL on the last line
RESULTS = []


def check(cid, ok, detail=""):
    RESULTS.append("PASS" if ok else "FAIL")
    print(f"{cid} {'PASS' if ok else 'FAIL'} {detail}".rstrip(), flush=True)


def skip(cid, why):
    RESULTS.append("SKIP")
    print(f"{cid} SKIP {why}", flush=True)


def finish():
    n, f, k = RESULTS.count("PASS"), RESULTS.count("FAIL"), RESULTS.count("SKIP")
    if len(RESULTS) != DECLARED_M:
        print(f"M.declared FAIL declared {DECLARED_M}, counted {len(RESULTS)}")
        f += 1
    print(f"{n}/{DECLARED_M} checks passed; FAIL {f}, ERROR 0, SKIP {k}")
    return 1 if f else 0


def main():
    ids = ("head.install", "head.tests--strict", "head.tests.plain", "head.strict.old-form", "head.strict.count",
           "head.strict.control")
    if not (SOURCE / "swarmer.sh").is_file() or shutil.which("bash") is None:
        for cid in ids:
            skip(cid, "no swarmer.sh or no bash here: not checked")
        return finish()
    with tempfile.TemporaryDirectory() as b:
        root = Path(b) / "root"
        root.mkdir()
        env = PY.env({"HOME": b, "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LC_ALL": "C.UTF-8",
                      "GIT_CEILING_DIRECTORIES": b})
        # the bundle installs itself: this is the entry a user runs (`bash swarmer.sh install`)
        q = subprocess.run(["bash", str(SOURCE / "swarmer.sh"), "-C", str(root), "install", "--targets", "claude",
                            "--language", "en"], capture_output=True, text=True, env=env, cwd=root,
                           stdin=subprocess.DEVNULL, timeout=300)
        sh = root / "swarmer" / "swarmer.sh"
        check(ids[0], q.returncode == 0 and sh.is_file(), f"rc {q.returncode} {(q.stdout + q.stderr)[-300:]}")
        if not sh.is_file():
            for cid in ids[1:]:
                check(cid, False, "no installation")
            return finish()
        tests = root / "swarmer" / "tests"
        shutil.rmtree(tests, ignore_errors=True)
        tests.mkdir(parents=True)
        (tests / "test_a_pass.py").write_text('print("a.one PASS")\nprint("1/1 checks passed; FAIL 0, ERROR 0, SKIP 0")\n',
                                              encoding="utf-8")
        (tests / "test_b_skip.py").write_text('print("b.one SKIP fixture")\nprint("0/1 checks passed; FAIL 0, ERROR 0, SKIP 1")\n',
                                              encoding="utf-8")
        for cid, args, want in ((ids[1], ["--strict"], 1), (ids[2], [], 0)):
            q = subprocess.run(["bash", str(sh), "tests", *args], cwd=root, capture_output=True, text=True, env=env,
                               stdin=subprocess.DEVNULL, timeout=300)
            lines = [x for x in q.stdout.splitlines() if x.startswith("tests: ")]
            ok = (q.returncode == want and len(lines) == 3 and "tests: test_b_skip.py SKIP 1" in lines
                  and "tests: test_a_pass.py PASS 0" in lines)
            check(cid, ok, f"rc {q.returncode} (want {want}), 'tests:' lines {lines}")
        # S5.4 round 3: --strict reads each suite's count; one suite at a time in tests/
        cases = ((ids[3], 'print("c.one SKIP no fixture")\nprint("0/1 checks passed")\n', "FAIL", 1),
                 (ids[4], 'print("d.one PASS")\nprint("3/5 checks passed; FAIL 0, ERROR 0, SKIP 0")\n', "FAIL", 1),
                 (ids[5], 'print("a.one PASS")\nprint("1/1 checks passed; FAIL 0, ERROR 0, SKIP 0")\n', "PASS", 0))
        for cid, body, state, want in cases:
            for old in tests.glob("test_*.py"):
                old.unlink()
            (tests / "test_x.py").write_text(body, encoding="utf-8")
            q = subprocess.run(["bash", str(sh), "tests", "--strict"], cwd=root, capture_output=True, text=True,
                               env=env, stdin=subprocess.DEVNULL, timeout=300)
            lines = [x for x in q.stdout.splitlines() if x.startswith("tests: ")]
            ok = q.returncode == want and f"tests: test_x.py {state} 0" in lines
            check(cid, ok, f"rc {q.returncode} (want {want}), 'tests:' lines {lines}")
    return finish()


if __name__ == "__main__":
    sys.exit(main())
