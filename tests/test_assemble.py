#!/usr/bin/env python3
"""Test battery of H-042's brief assembler in the core (swarmer 5.5, rows X-1..X-4, lane L3a; 5.6, row A-2, lane L8):
python3 -I -B tests/test_assemble.py

Installs the swarm from this source in a temporary folder and drives `<swarm>/convene.py` and
`<swarm>/engine/ecc_core/assemble.py` by subprocess, with the interpreter running this file:
- X-1: a classic convening whose f0/ASSEMBLY_LOCK.json is bound by G0 gets, for every brief written after G0 (select's
  f3 briefs), INPUTS.md and ASSEMBLY.json beside TASK.md and the launch line in TASK.md; `assemble verify-brief` gives
  the same line and `check-launch` accepts it; the role in INPUTS.md is the id resolver.R gives;
- X-2: the two ECC states. Off (no lock): no INPUTS.md and no launch line anywhere (5.4's briefs). On (an ECC pack and
  the contract as candidates): the pack, with `hooks:` front matter, is refused (not admitted) and no front matter or
  hook key reaches INPUTS.md (R-D7); nothing is written under the swarm folder (R-agensi);
- X-3: engine/ecc_core/ is its own folder with MANIFEST.tsv; the pyc a launch without -B writes for assemble.py is
  accepted; a planted extra .py, or a pyc of an unlisted name, refuses the brief (exit 1, the convening unchanged);
- X-4: a 200 000-deep JSON line and a 2-million-digit number, in SEALS.jsonl, in a gate and in MANIFEST.json, are a
  named refusal within 1 s (never exit 139, never a traceback), for convene's readers and for assemble's lock.
- AT-042-6 (K-004, U-028d031017e2): the regressions of H-042's APPENDIX §E, in both ECC states (off: the convening
  without a lock and no extension enabled; on: the ECC extension enabled through the bridge, `extensions --add ecc`
  (5.6, A-2), an ECC pack and a lock bound by G0), as §E designs them:
  R-close: `close-branch` on a branch whose briefs carry INPUTS.md (on) or not (off): every brief folder the engine
  wrote compares equal and is removed (TASK.md byte-equal; INPUTS.md and ASSEMBLY.json are derived views);
  R-jury: `jury.py count` on the same jury gives byte-equal output and outcome file in the two states;
  R-check: `swarmer.py check` exits 0 and the role files' front-matter keys (name, description, model) are unchanged,
  their whole front matter byte-equal in the two states (5.6, A-2);
  R-ext: every extension manifest validates (extensions.validate, the interface the code has: the CLI has no `validate`
  verb; `extensions` exits 0), and validate names the problem of two planted manifests (an unknown key, a missing
  document: the negative controls that give the check a bite of its own, 5.6, A-2); `extensions --add crossroads` then
  `--remove crossroads` leaves every project file equal but the project config, whose one change is the key
  `extensions` (H-031's 198/199);
  R-block: the assembler's share of the coordinator text the generator copies into the skills (the lines naming
  assembl*, INPUTS.md or ecc_core in COORDINATOR_INSTRUCTIONS.md's blocks and, 5.6, in the coordinator block of every
  enabled extension) is at most 460 bytes in en and it, the same in both states;
  R-agensi: nothing is written under the swarm folder (the package's file list): R-agensi.off; x2.on.agensi (the
  select); R-agensi.on (5.6, A-2), measured directly: the swarm folder at the end of the on state equals the one the
  ECC state began with, but for assemble's own pyc (X-3).
- LOCK and N-1 (swarmer 6.0, lane LE), in-process on a copy of the installed swarm, with a fixture owner store set through
  the harness hook of checks.py (U2_OWNER_DIR, which sets owner.py's OWNER_DIR; the real store is never opened):
  lock.approved: a record the store vouches for, with a valid CERT.json, admits its source; one change each withholds it:
  not approved, the project's file changed by one byte, superseded (in the project; by a vouched record the project no
  longer holds), no store, an extra file in owner.py's folder; lock.hand.*: an admission written by hand in
  ASSEMBLY_LOCK.json, G0 bound to it, is not served (emit, verify-brief), for an id that is not approved, for an approved
  id with another item, and for a served row that names no record; lock.reask: an admission is served while the store
  vouches for it and no longer after; lock.inputs: no option and no environment variable supplies the channel; lock.pin:
  checks.py changed by one byte is refused; lock.floor: Python below 3.10 withholds and says so. Below 3.10 the checks
  that need an admission are SKIP. n1.mirror: assemble's copy of MANIFEST_SCHEMA has `ids`/`sigle`.
Output: one line per check `<id> PASS|FAIL|ERROR|SKIP <detail>`; the last line
`N/M checks passed; FAIL f, ERROR e, SKIP k` (INTERFACES §3). Exits with 1 if a check fails or errs.
"""
import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
sys.dont_write_bytecode = True
RESULTS = []
POLICY = {"default": {"cap": 2048, "class": "U", "kind": "other", "render": "verbatim", "tier": "T3"},
          "format": "swarmer-assembly-policy/2",
          "rules": [
              {"cap": 65536, "class": "L", "kind": "owner_record", "re": "{state}/{crossroads}/records/U-[0-9a-f]{12}\\.md",
               "render": "pointer", "tier": "T0"},
              {"cap": 65536, "class": "L", "kind": "contract", "re": "{state}/[0-9]{8}-[^/]+/(?:{contract}|<AMEND>)",
               "render": "pointer", "tier": "T1"},
              {"cap": 8192, "class": "U", "kind": "ecc_pack", "re": "{state}/{ecc}/packs/[A-Za-z0-9_.-]+\\.md",
               "render": "verbatim", "tier": "T3"}]}


def check(cid, ok, detail=""):
    state = "PASS" if ok is True else ("SKIP" if ok == "skip" else ("ERROR" if ok == "error" else "FAIL"))
    RESULTS.append(state)
    print(f"{cid} {state} {str(detail).replace(chr(10), ' | ')[:600]}".rstrip())


def env():
    e = {k: v for k, v in os.environ.items() if not k.startswith(("SWARMER_", "SCIAME_"))}
    e["PYTHONDONTWRITEBYTECODE"] = "1"
    return e


def run(*args, cwd=None, bytecode=False, timeout=300):
    cmd = [sys.executable, "-I"] + ([] if bytecode else ["-B"]) + [str(a) for a in args]
    e = env()
    if bytecode:
        e.pop("PYTHONDONTWRITEBYTECODE", None)
    t0 = time.monotonic()
    p = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL, env=e, cwd=cwd,
                       timeout=timeout)
    return p.returncode, p.stdout + p.stderr, time.monotonic() - t0


def tree(p: Path) -> dict:
    return {str(q.relative_to(p)): hashlib.sha256(q.read_bytes()).hexdigest()
            for q in sorted(p.rglob("*")) if q.is_file() and not q.is_symlink()}


def classic(root: Path, sw: Path, tag: str) -> Path:
    """A classic convening under <root>/.swarmer, up to an approved G2 (the steps of tests/test_convene.py)."""
    cv = sw / "convene.py"
    rc, out, _ = run(cv, "prepare", "--name", tag, "--strategy", "classic", "--profile", "data", "--question", "q",
                     "--seed", "3", "--dest", root / ".swarmer")
    assert rc == 0, out
    c = sorted(p for p in (root / ".swarmer").iterdir() if p.name[:8].isdigit() and p.name.endswith(tag))[-1]
    ct = c / "CONTRACT.md"
    ct.write_text(ct.read_text(encoding="utf-8").replace("<to fill in>", "filled"), encoding="utf-8")
    return c


def to_g2(c: Path, sw: Path):
    cv = sw / "convene.py"
    sys.path.insert(0, str(sw / "engine"))
    import compat as C  # noqa: E402
    for p in sorted(c.parent.glob(".*/*.json")):           # the lane map prepare wrote beside the convening
        m = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(m, dict) or not all(isinstance(v, dict) and str(v.get("folder", "")).startswith(str(c))
                                              for v in m.values()):
            continue
        for role, v in m.items():
            Path(v["folder"], "DELIVERABLE.md").write_text(
                f"{C.CONVENE_LINES['canary']['en']} {v.get('canary')}\nDONE\nidea of {role}\n", encoding="utf-8")
    assert run(cv, "snapshot", c)[0] == 0
    rc, out, _ = run(cv, "gate", c, "f1", "--notes", "x")
    assert rc == 0, out
    f2 = c / "f2"
    (f2 / "01-translation" / "CARDS.md").write_text("cards\n", encoding="utf-8")
    tp = f2 / "03-triage" / "TRIAGE.md"
    tp.write_text("H-001 TEST\nH-002 TEST\n", encoding="utf-8")
    assert run(cv, "seal", c, tp)[0] == 0
    sig = f2 / "02-signatures" / "logico.md"
    sig.write_text("faithful\n", encoding="utf-8")
    os.utime(sig, (1, 1))
    (f2 / "04-tournament" / "TOURNAMENT.md").write_text("ok\n", encoding="utf-8")
    (f2 / "05-selection" / "SELECTION.md").write_text(f"H-001 H-002\n{C.CONVENE_LINES['countersign']['en']}\n",
                                                      encoding="utf-8")
    if (f2 / "00-sentinel" / "TASK.md").is_file():
        (f2 / "00-sentinel" / "SENTINEL.md").write_text("checked\n", encoding="utf-8")
    rc, out, _ = run(cv, "gate", c, "f2", "--notes", "x")
    assert rc == 0, out


def role_of(task: Path) -> str:
    """The role a brief is written for, from its «Agent» line (`swarmer-<role>`)."""
    for ln in task.read_text(encoding="utf-8").split("\n"):
        if ln.startswith("- **Agent:** `swarmer-"):
            return ln.split("`swarmer-", 1)[1].split("`", 1)[0]
    return "?"


def inputs_lines(c: Path) -> list:
    return [(p, ln) for p in sorted(c.rglob("TASK.md")) for ln in p.read_text(encoding="utf-8").split("\n")
            if ln.startswith("- Inputs:")]


def main() -> int:
    base = Path(tempfile.mkdtemp(prefix="t_assemble_"))
    try:
        root = base / "root"
        root.mkdir()
        rc, out, _ = run(SOURCE / "engine" / "swarmer.py", "install", "--from", SOURCE, "--root", root,
                         "--language", "en")
        if rc != 0:
            check("setup.install", False, out)
            return finish()
        sw = root / "swarmer"
        asm = sw / "engine" / "ecc_core" / "assemble.py"
        swarm_installed = tree(sw)
        have = asm.is_file()
        check("x1.module", have, f"{asm} {'present' if have else 'absent'} in the install")
        check("x3.manifest", (asm.parent / "MANIFEST.tsv").is_file() and have and
              hashlib.sha256((asm.parent / "MANIFEST.tsv").read_bytes()).hexdigest() in asm.read_text(encoding="utf-8"),
              "engine/ecc_core/MANIFEST.tsv installed, its sha256 pinned in assemble.py")

        # --- X-2, ECC off: a convening without a lock ---
        c0 = classic(root, sw, "off")
        rc, out, _ = run(sw / "convene.py", "gate", c0, "f0", "--notes", "ok")
        to_g2(c0, sw)
        rc, out, _ = run(sw / "convene.py", "select", c0, "H-001")
        check("x2.off.select", rc == 0, out[-300:])
        got = inputs_lines(c0) + [(p, "file") for p in c0.rglob("INPUTS.md")]
        check("x2.off.no_inputs", not got, f"{len(got)} launch lines or INPUTS.md without a lock")
        # AT-042-6, ECC off
        check("R-agensi.off", tree(sw) == swarm_installed,
              f"{sorted({k for k, _ in set(tree(sw).items()) ^ set(swarm_installed.items())})[:4]} changed under swarm/")
        keys_off = r_check(root, sw, "off", None)
        r_ext(root, sw, "off", base)
        jury_off = jury_count(root, sw, base / "jury")
        check("R-jury.off", jury_off[0] == 0 and bool(jury_off[2]), f"rc {jury_off[0]} {jury_off[1].strip()[:160]}")
        block_off = block_bytes(sw, root)

        # --- X-1 and X-2, ECC on (5.6, A-2: the ECC state is entered for real, through the bridge) ---
        rc, out, _ = run(sw / "engine" / "swarmer.py", "extensions", "--add", "ecc", cwd=root)
        on_exts = json.loads((root / ".swarmer" / "config.json").read_text(encoding="utf-8")).get("extensions")
        check("x2.on.ecc_enabled", rc == 0 and on_exts == ["ecc"],
              f"extensions --add ecc rc {rc}; enabled {on_exts}; {out.strip()[-160:] if rc else ''}")
        swarm_on = tree(sw)                                # the package as the ECC state begins (R-agensi.on)
        c = classic(root, sw, "on")
        rel = f".swarmer/{c.name}"
        (root / ".swarmer" / "ecc" / "packs").mkdir(parents=True)
        pack = root / ".swarmer" / "ecc" / "packs" / "p1.md"
        pack.write_text("---\nname: p1\nhooks:\n  PreToolUse: run-me\n---\nUse the pack.\n", encoding="utf-8")
        pol = root / ".swarmer" / "assemble" / "policy.json"
        pol.parent.mkdir(parents=True)
        pol.write_text(json.dumps(POLICY, sort_keys=True) + "\n", encoding="utf-8")
        cands = base / "cands.tsv"
        cands.write_text(f"{rel}/CONTRACT.md\t*\t*\n.swarmer/ecc/packs/p1.md\t*\t*\n", encoding="utf-8")
        rc, out, _ = run(sw / "convene.py", "seal", c, c / "CONTRACT.md")   # T1: a sealed contract is servable
        check("x1.seal_contract", rc == 0, out[-200:])
        swarm_before = tree(sw)
        if have:
            rc, out, _ = run(asm, "lock", root, rel, ".swarmer/assemble/policy.json", cands)
        else:
            rc, out = 2, "no assembler"
        check("x1.lock", rc == 0 and (c / "f0" / "ASSEMBLY_LOCK.json").is_file(), out[-400:])
        lk = {}
        try:
            lk = json.loads((c / "f0" / "ASSEMBLY_LOCK.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        st = {s.get("path"): s.get("status") for s in lk.get("sources", [])}
        check("x2.on.pack_refused", st.get(".swarmer/ecc/packs/p1.md") == "refused" and
              st.get(f"{rel}/CONTRACT.md") == "data", f"statuses {st}")
        rc, out, _ = run(sw / "convene.py", "gate", c, "f0", "--notes", "ok")
        check("x1.g0", rc == 0, out[-300:])
        to_g2(c, sw)

        # X-3: the pyc of a launch without -B is accepted; a plant refuses the brief with 0 files changed
        if have:
            run("-c", f"import sys; sys.path.insert(0, {str(asm.parent)!r}); import assemble", bytecode=True)
        pyc = list((asm.parent / "__pycache__").glob("assemble.*.pyc")) if have else []
        check("x3.pyc_written", bool(pyc), f"{[p.name for p in pyc]}")
        plants = [asm.parent / "tokenize.py", asm.parent / "__pycache__" / "tokenize.cpython-38.pyc"]
        mpath = c / "MANIFEST.json"
        m_before = hashlib.sha256(mpath.read_bytes()).hexdigest() if mpath.is_file() else None
        for i, plant in enumerate(plants):
            plant.parent.mkdir(exist_ok=True)
            plant.write_text("raise SystemExit('PLANT RAN')\n", encoding="utf-8")
            before = tree(c)
            rc, out, _ = run(sw / "convene.py", "select", c, "H-001")
            after = tree(c)
            plant.unlink()
            check(f"x3.plant{i + 1}.refused", rc == 1 and "PLANT RAN" not in out and "ecc_core" in out,
                  f"rc {rc}: {out.strip()[-300:]}")
            check(f"x3.plant{i + 1}.unchanged", before == after,
                  f"{sorted({k for k, _ in set(before.items()) ^ set(after.items())})[:4]} changed")
            if before != after:                            # put the convening back for the next steps
                for q in sorted(set(after) - set(before), reverse=True):
                    (c / q).unlink()
                for d in sorted((p for p in c.rglob("*") if p.is_dir()), reverse=True):
                    if not any(d.iterdir()) and str(d.relative_to(c)) not in {str(Path(k).parent) for k in before}:
                        d.rmdir()
        # S5.4: counted always (it was a check only on failure, so M depended on the engine): after the two refused
        # selects (and the put-back), MANIFEST.json is the one before the plants
        m_after = hashlib.sha256(mpath.read_bytes()).hexdigest() if mpath.is_file() else None
        check("x3.restore", True if m_after == m_before else "error",
              "MANIFEST.json unchanged by the refused selects" if m_after == m_before
              else "MANIFEST.json changed by a refused select")
        rc, out, _ = run(sw / "convene.py", "select", c, "H-001")
        check("x3.pyc_accepted.select", rc == 0, out[-300:])
        briefs = sorted((c / "f3" / "H-001").rglob("TASK.md"))
        lines = inputs_lines(c / "f3")
        check("x1.launch_lines", bool(briefs) and len(lines) == len(briefs),
              f"{len(lines)} launch lines in {len(briefs)} f3 briefs")
        served = [(p, ln) for p, ln in lines if " sha12 " in ln]
        pairs = [p.parent for p, _ in served if (p.parent / "INPUTS.md").is_file() and
                 (p.parent / "ASSEMBLY.json").is_file()]
        check("x1.pairs_written", bool(served) and len(pairs) == len(served),
              f"{len(pairs)} INPUTS.md+ASSEMBLY.json pairs for {len(served)} served briefs")
        ok_v, ok_l, det = bool(served), bool(served), []
        for p, ln in served:
            b = p.relative_to(c).as_posix()
            rc, out, _ = run(asm, "verify-brief", root, rel, b, role_of(p), b.split("/")[0])
            if rc != 0 or out.strip() != ln[2:]:
                ok_v = False
                det.append(f"{b}: rc {rc} {out.strip()[:160]}")
            rc, out, _ = run(asm, "check-launch", root, rel, b, ln[2:])
            if rc != 0:
                ok_l = False
                det.append(f"{b}: check-launch rc {rc} {out.strip()[:120]}")
        check("x1.verify_brief", ok_v, "; ".join(det[:3]) or f"{len(served)} briefs rebuilt byte for byte")
        check("x1.check_launch", ok_l, "; ".join(det[:3]) or f"{len(served)} launch lines accepted")
        text = "".join((p / "INPUTS.md").read_text(encoding="utf-8") for p in pairs)
        check("x1.data_fenced", "--- data " in text and "--- end " in text and f"decision {rel}/CONTRACT.md" in text,
              "the contract is served as an L pointer inside the fence")
        check("x2.on.d7", bool(pairs) and "hooks:" not in text and "run-me" not in text and
              not any(ln.strip() == "---" for ln in text.split("\n")),
              "no front matter, hook key or bare --- line reaches INPUTS.md")
        sys.path.insert(0, str(sw / "engine"))
        try:
            import resolver as RS                          # noqa: E402  the ids through R (INTERFACES §5)
            want = {RS.R_or_none("role", role_of(p / "TASK.md")) for p in pairs}
            heads = {ln.split(": ", 1)[1].split(",")[0] for p in pairs
                     for ln in (p / "INPUTS.md").read_text(encoding="utf-8").split("\n") if ln.startswith("# Inputs: ")}
            check("x1.ids_through_R", bool(pairs) and heads == want and None not in want, f"{sorted(heads)}")
        except Exception as e:  # noqa: BLE001
            check("x1.ids_through_R", "error", f"{type(e).__name__}: {e}")
        check("x2.on.agensi", tree(sw) == swarm_before or set(tree(sw)) - set(swarm_before) <= {
            str(q.relative_to(sw)) for q in (asm.parent / "__pycache__").glob("*.pyc")},
            "nothing written under the swarm folder but assemble's own pyc (X-3)")
        alls = [(p, ln) for p, ln in inputs_lines(c) if " sha12 " in ln]
        rc, out, _ = run(asm, "verify", root, rel, write_briefs(base, c, alls))
        check("x1.verify_all", rc == 0 and "0 findings" in out, out.strip()[-300:])
        # AT-042-6, ECC on (the pack and the lock in place, the f3 briefs served)
        r_check(root, sw, "on", keys_off)
        r_ext(root, sw, "on", base)
        jury_on = jury_count(root, sw, base / "jury")
        check("R-jury.on", jury_on[0] == 0 and jury_on == jury_off,
              f"rc {jury_on[0]}; stdout equal {jury_on[1] == jury_off[1]}, outcome equal {jury_on[2] == jury_off[2]}")
        block_on = block_bytes(sw, root)
        for lang in ("en", "it"):
            check(f"R-block.{lang}", block_off.get(lang) is not None and block_off.get(lang) == block_on.get(lang)
                  and block_on[lang] <= 460, f"assembler lines in the coordinator blocks: off {block_off.get(lang)} B, "
                                             f"on {block_on.get(lang)} B (budget 460); blocks read: off "
                                             f"{block_off.get('read')}, on {block_on.get('read')}")

        # --- X-4: the bombs, each answered within 1 s by a named refusal ---
        deep = "[" * 200000 + "]" * 200000
        digits = '{"file": "x", "sha256": "' + "0" * 64 + '", "bytes": ' + "7" * 2000000 + "}"
        x4 = base / "x4"
        for name, bomb in (("deep", deep), ("digits", digits)):
            for where in ("seals", "gate", "manifest"):
                d = x4 / f"{name}_{where}" / ".swarmer"
                shutil.copytree(c, d / c.name, symlinks=True)
                cd = d / c.name
                if where == "seals":
                    with open(cd / "SEALS.jsonl", "a", encoding="utf-8") as f:
                        f.write(bomb + "\n")
                    code = "import convene as V; V.seals(V.Convening.load(sys.argv[1]))"
                elif where == "gate":
                    (cd / "GATE_f2.json").write_text(bomb, encoding="utf-8")
                    code = "import convene as V; c = V.Convening.load(sys.argv[1]); V.read_gate(c, 'f2')"
                else:
                    (cd / "MANIFEST.json").write_text(bomb, encoding="utf-8")
                    code = "import convene as V; V.Convening.load(sys.argv[1])"
                prog = (f"import sys; sys.path.insert(0, {str(sw / 'engine')!r})\ntry:\n    {code}\n"
                        f"except Exception as e:\n    import convene as V\n"
                        f"    print('REFUSED' if isinstance(e, V.Error) else 'RAW', type(e).__name__, str(e)[:100])\n"
                        f"    sys.exit(1)\nprint('READ')")
                rc, out, dt = run("-c", prog, cd)
                check(f"x4.convene.{name}.{where}", rc == 1 and out.startswith("REFUSED") and dt < 1.0,
                      f"rc {rc} {dt:.2f} s {out.strip()[:160]}")
                if where != "manifest" and have:
                    rc, out, dt = run(asm, "lock", d.parent, f".swarmer/{c.name}", ".swarmer/assemble/policy.json",
                                      cands_for(d.parent, c.name, pol), timeout=60)
                    check(f"x4.lock.{name}.{where}", rc in (0, 2) and rc != -11 and dt < 1.0 and
                          "Traceback" not in out, f"rc {rc} {dt:.2f} s {out.strip()[-160:]}")
                elif where != "manifest":
                    check(f"x4.lock.{name}.{where}", False, "no assembler")
        lock_tests(sw, base)
        # AT-042-6 R-close, last (it removes the briefs of H-001): off, then on
        for state, cv_ in (("off", c0), ("on", c)):
            r_close(sw, cv_, state)
        # AT-042-6 R-agensi.on (5.6, A-2), last: every on step has run; the swarm folder is compared with itself as the
        # ECC state began, directly (not through the select's window); X-3's pyc of assemble is the one exemption
        now = tree(sw)
        own_pyc = {str(q.relative_to(sw)) for q in (asm.parent / "__pycache__").glob("assemble.*.pyc")}
        moved = sorted(k for k in set(now) | set(swarm_on)
                       if now.get(k) != swarm_on.get(k) and not (k in own_pyc and k not in swarm_on))
        check("R-agensi.on", not moved, f"{len(moved)} paths written, changed or removed under swarm/ in the on state "
                                        f"{moved[:4]}")
    except Exception as e:  # noqa: BLE001
        import traceback
        check("suite", "error", f"{type(e).__name__}: {e} {traceback.format_exc()[-400:]}")
    finally:
        shutil.rmtree(base, ignore_errors=True)
    return finish()


FLOOR = sys.version_info >= (3, 10)     # checks.py's floor: below it no record is admitted
SKIP_FLOOR = "checks.py needs Python 3.10: below it the lock admits nothing (lock.floor)"


def load(asm: Path):
    """assemble.py as convene.py loads it: compiled from its source, a new module each time (so a new checks.py too)."""
    m = type(sys)("assemble_lock_test")
    m.__file__ = str(asm)
    exec(compile(asm.read_bytes(), str(asm), "exec", dont_inherit=True), m.__dict__)
    return m


class LockCase:
    """One project with one convening, one pack (class U), its CERT.json, the user record that cites it, and a fixture
    owner store beside the project. The argument names the one thing that differs from an approved record."""
    ITEM = b"Use the pack.\n"
    OTHER = b"Another text, never admitted.\n"

    def __init__(self, base: Path, tag: str, approve=True, store=True):
        self.root, self.store = base / "lock" / tag / "p", base / "lock" / tag / "store" / "owner"
        self.rel = ".swarmer/20261222-0900-c1"
        self.c = self.root / self.rel
        self.recs = self.root / ".swarmer" / "crossroads" / "records"
        for d in (self.c / "f1" / "a", self.recs, self.root / ".swarmer" / "ecc" / "packs"):
            d.mkdir(parents=True)
        self.pack, self.other = (self.root / ".swarmer" / "ecc" / "packs" / n for n in ("p1.md", "p2.md"))
        self.pack.write_bytes(self.ITEM)
        self.other.write_bytes(self.OTHER)
        when = "2026-12-22T09:00:00+01:00"
        (self.c / "MANIFEST.json").write_text(json.dumps({"name": "c1", "created": when, "ids": 2}), encoding="utf-8")
        (self.c / "CONTRACT.md").write_text("# Contract\n", encoding="utf-8")
        (self.c / "f1" / "a" / "TASK.md").write_text("task\n", encoding="utf-8")
        cert = json.dumps({"verdict": "admit", "admits": [hashlib.sha256(self.ITEM).hexdigest()], "section": "data",
                           "rests_on": []}).encode()
        (self.c / "CERT.json").write_bytes(cert)
        self.cert_sha = hashlib.sha256(cert).hexdigest()
        self.cert = f"c1@{when}/CERT.json@{self.cert_sha[:12]}"
        self.rid = self.record(f"EVIDENCE {self.cert}\n")
        (self.root / ".swarmer" / "policy.json").write_text(json.dumps(POLICY), encoding="utf-8")
        self.cands = self.root.parent / "cands.tsv"
        self.cands.write_text(".swarmer/ecc/packs/p1.md\t*\t*\n", encoding="utf-8")
        if store:
            (self.store / "records").mkdir(parents=True)
            for d in (self.store.parent, self.store, self.store / "records"):
                d.chmod(0o700)
            self.approve(*([self.rid] if approve else []))

    def record(self, extra: str) -> str:
        b = ("KIND user\nTIME 2026-12-22T09:00:00+01:00\nBY user\nAUTHORITY owner\nQUESTION admit\n"
             "OPTIONS (a) x | (b) y\nCHOSE (a)\n" + extra).encode()
        rid = "U-" + hashlib.sha256(b).hexdigest()[:12]
        (self.recs / f"{rid}.md").write_bytes(b)
        return rid

    def approve(self, *rids):
        """The store as `owner approve` leaves it after approving exactly these records of the project."""
        log = self.store / "approved.jsonl"
        lines = ""
        for rid in rids:
            b = (self.recs / f"{rid}.md").read_bytes()
            q = self.store / "records" / f"{rid}.md"
            q.write_bytes(b)
            q.chmod(0o600)
            lines += json.dumps({"id": rid, "sha256": hashlib.sha256(b).hexdigest(), "time": "t"}) + "\n"
        log.write_text(lines, encoding="utf-8")
        log.chmod(0o600)

    def module(self, asm: Path):
        A = load(asm)
        if FLOOR and hasattr(A, "_checks"):               # 5.6 has no channel to hook: its lock withholds everything
            A._checks().U2_OWNER_DIR = str(self.store)
        return A

    def lock(self, asm: Path, A=None):
        """(rc, admitted, the owner line's state, all the output) of `assemble.py lock` through main()."""
        A = A or self.module(asm)
        find = self.root.parent / "findings.txt"
        find.write_text("", encoding="utf-8")
        o = io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(o):
            rc = A.main(["lock", str(self.root), self.rel, ".swarmer/policy.json", str(self.cands), "--findings",
                         str(find), "--findings-rc", "0", "--records-digest", A.records_digest(str(self.root), A.NAMES)])
        rows = [ln.split("\t") for ln in o.getvalue().split("\n")]
        why = "".join(r[4] for r in rows if r[0] == "owner" and r[1] == self.rid)
        return rc, sum(r[0] == "admit" for r in rows), why, o.getvalue()

    def bind(self):
        """GATE_f0.json binds the lock as it is on disk, as `gate C f0` does."""
        p = self.c / "f0" / "ASSEMBLY_LOCK.json"
        (self.c / "GATE_f0.json").write_text(json.dumps(
            {"fingerprints": {str(p): hashlib.sha256(p.read_bytes()).hexdigest()}}), encoding="utf-8")

    def forge(self, item: bytes, **over):
        """The lock's one pack row rewritten by hand as admitted, with its blob, then bound by G0."""
        p = self.c / "f0" / "ASSEMBLY_LOCK.json"
        lk = json.loads(p.read_text(encoding="utf-8"))
        sh = hashlib.sha256(item).hexdigest()
        row = next(s for s in lk["sources"] if s["path"].endswith("/p1.md"))
        row.update(dict(sha256=sh, bytes=len(item), status="data", reason="admitted", admitted_by=self.rid,
                        cert=self.cert, cert_sha256=self.cert_sha), **over)
        lk["admission"] = "ok"
        p.write_text(json.dumps(lk), encoding="utf-8")
        (self.c / "f0" / "blobs").mkdir(exist_ok=True)
        (self.c / "f0" / "blobs" / sh).write_bytes(item)
        self.bind()

    def serve(self, A):
        """(the text of INPUTS.md or «», verify-brief's findings) after `emit` of the one brief."""
        q = self.c / "f1" / "a" / "INPUTS.md"
        A.emit(str(self.root), self.rel, "f1/a/TASK.md", "arbiter", "f1")
        finds, _ = A.verify_brief(str(self.root), self.rel, "f1/a/TASK.md", "arbiter", "f1")
        return q.read_text(encoding="utf-8") if q.is_file() else "", finds


def lock_tests(sw: Path, base: Path):
    """LOCK and N-1 of 6.0 (the head of this file). A check that raises is an ERROR, and the others still run."""
    lsw = base / "lock_sw"
    shutil.copytree(sw, lsw, symlinks=True)
    asm = lsw / "engine" / "ecc_core" / "assemble.py"
    text = LockCase.ITEM.decode().strip()

    def one(cid, fn, needs_admission=False):
        if needs_admission and not FLOOR:
            check(cid, "skip", SKIP_FLOOR)
            return
        try:
            check(cid, *fn())
        except Exception as e:  # noqa: BLE001
            check(cid, "error", f"{type(e).__name__}: {e}")

    def mirror():
        A = load(asm)
        return A._MFIELDS.get(("ids",)) == ("ids", "sigle"), f"{A._MFIELDS.get(('ids',))}"
    one("n1.mirror", mirror)

    def approved():
        rc, n, why, out = LockCase(base, "approved").lock(asm)
        return rc == 0 and n == 1 and why == "live" and "admission: ok" in out, f"rc {rc}, {n} admitted, {why}"
    one("lock.approved", approved, True)

    def withheld(tag, change=None, say="withheld: ", **kw):
        def fn():
            k = LockCase(base, tag, **kw)
            if change:
                change(k)
            rc, n, why, out = k.lock(asm)
            return rc == 0 and n == 0 and "0 admitted" in out and say in why, f"rc {rc}, {n} admitted, {why}"
        return fn

    def one_byte(k):
        q = k.recs / f"{k.rid}.md"
        q.write_bytes(q.read_bytes().replace(b"QUESTION admit", b"QUESTION admiT"))

    def gone_from_project(k):                              # the withdrawal is approved, then its project file removed
        w = k.record(f"SUPERSEDES {k.rid}\n")
        k.approve(k.rid, w)
        (k.recs / f"{w}.md").unlink()

    def extra_file(k):
        (lsw / "extensions" / "crossroads" / "engine" / "json.py").write_text("raise SystemExit('PLANT RAN')\n",
                                                                              encoding="utf-8")
    one("lock.not_approved", withheld("not_approved", approve=False))
    one("lock.one_byte", withheld("one_byte", one_byte))
    one("lock.superseded", withheld("superseded", lambda k: k.record(f"SUPERSEDES {k.rid}\n"), "superseded"))
    one("lock.superseded_in_store", withheld("superseded_in_store", gone_from_project))
    one("lock.no_store", withheld("no_store", store=False,
                                  say="this uid has no owner store" if FLOOR else "withheld: owner records fail closed"))
    try:
        one("lock.extra_file", withheld("extra_file", extra_file, "engine-unpinned"), True)
    finally:
        (lsw / "extensions" / "crossroads" / "engine" / "json.py").unlink(missing_ok=True)   # absent when skipped

    def hand(tag, item, approve, **over):
        def fn():
            k = LockCase(base, tag, approve=approve)
            A = k.module(asm)
            k.lock(asm, A)
            k.forge(item, **over)
            got, finds = k.serve(A)                       # the record itself is still named by its pointer, as in 5.6
            hit = item.decode().strip() in got
            asm_ = json.loads((k.c / "f1" / "a" / "ASSEMBLY.json").read_text(encoding="utf-8")) if got else {}
            st = [(x["status"], x["reason"]) for x in asm_.get("sources", []) if x["path"].endswith("/p1.md")]
            return not hit and not finds, f"the item is in INPUTS.md: {hit}; its row {st}; findings {finds[:2]}"
        return fn
    one("lock.hand.not_approved", hand("hand1", LockCase.ITEM, False))
    one("lock.hand.other_item", hand("hand2", LockCase.OTHER, True))
    one("lock.hand.no_record", hand("hand3", LockCase.OTHER, True, status="served", admitted_by=None, cert=None,
                                    cert_sha256=None))
    one("lock.hand.as_instructions", hand("hand4", LockCase.ITEM, True, status="served"))

    def reask():
        k = LockCase(base, "reask")
        A = k.module(asm)
        k.lock(asm, A)
        k.bind()
        got, finds = k.serve(A)
        k.approve()                                        # the store no longer vouches for the record
        stale = A.verify_brief(str(k.root), k.rel, "f1/a/TASK.md", "arbiter", "f1")[0]
        after, _ = k.serve(A)
        return (text in got and not finds and any(x.startswith("INPUTS-CHANGED") for x in stale) and text not in after,
                f"served {text in got}, findings {finds}; then {[x[:40] for x in stale]}, served {text in after}")
    one("lock.reask", reask, True)

    def inputs():
        import argparse
        A = load(asm)
        sub_ = next(a for a in A._parser()._actions if isinstance(a, argparse._SubParsersAction))
        opts = sorted(x for a in sub_.choices["lock"]._actions for x in a.option_strings if x not in ("-h", "--help"))
        want = sorted(["--findings", "--findings-rc", "--records-digest", "--lang", "--names", "--engine"])
        k = LockCase(base, "inputs")
        empty = k.root.parent / "empty"
        empty.mkdir()
        reads = [ln.strip() for f in ("assemble.py", "checks.py") for ln in
                 (asm.parent / f).read_text(encoding="utf-8").split("\n") if "os.environ" in ln or "getenv" in ln]
        names = ("OWNER_DIR", "OWNER_BASE", "OWNER_CHANNEL", "U2_OWNER_DIR", "U2_OWNER_BASE")
        names = [p + n for p in ("", "SWARMER_", "SCIAME_") for n in names]
        os.environ.update({n: str(k.store) for n in names})
        try:
            A = load(asm)
            if FLOOR:                                      # the default place, moved off /var/lib/swarmer: empty
                A._checks().U2_OWNER_BASE = str(empty)
            rc, n, why, _ = k.lock(asm, A)
        finally:
            for x in names:
                os.environ.pop(x, None)
        env_ok = len(reads) == 1 and "SWARMER_ENGINE" in reads[0]   # the engine whose schema check_engine compares
        return (opts == want and env_ok and rc == 0 and n == 0 and why.startswith("withheld: "),
                f"options {opts}; environment reads {[x[:60] for x in reads]}; {n} admitted, {why[-60:]}")
    one("lock.inputs", inputs)

    def pin():
        q = asm.parent / "checks.py"
        b = q.read_bytes()
        q.write_bytes(b.replace(b"OWNER_CHANNEL = None ", b"OWNER_CHANNEL = 'x'  ", 1)[:len(b)])
        rc, out, _ = run(asm, "digest", base)
        q.write_bytes(b)
        rc2, _, _ = run(asm, "digest", base)
        return rc == 2 and "engine-unpinned" in out and "checks.py" in out and rc2 == 0, f"rc {rc}, restored rc {rc2}"
    one("lock.pin", pin)

    def floor():
        old = [sys.executable] if not FLOOR else [x for x in os.environ.get("SWARMER_TEST_PYTHONS", "").split(os.pathsep)
                                                  if x and os.access(x, os.X_OK)]
        old = [x for x in old if subprocess.run([x, "-I", "-c", "import sys; sys.exit(sys.version_info >= (3, 10))"],
                                                stdin=subprocess.DEVNULL).returncode == 0]
        if not old:
            return "skip", "no Python below 3.10 in SWARMER_TEST_PYTHONS"
        k = LockCase(base, "floor")
        dig = load(asm).records_digest(str(k.root))
        (k.root.parent / "f.txt").write_text("", encoding="utf-8")
        p = subprocess.run([old[0], "-I", "-B", str(asm), "lock", str(k.root), k.rel, ".swarmer/policy.json",
                            str(k.cands), "--findings", str(k.root.parent / "f.txt"), "--findings-rc", "0",
                            "--records-digest", dig], capture_output=True, text=True, stdin=subprocess.DEVNULL, env=env(),
                           timeout=300)
        return (p.returncode == 0 and "0 admitted" in p.stdout and "needs Python 3.10" in p.stdout,
                (p.stdout + p.stderr)[-300:])
    one("lock.floor", floor)


def r_check(root: Path, sw: Path, state: str, keys_before):
    """R-check: `swarmer.py check` exits 0; the role files keep the D7 front-matter keys; on, every role file's front
    matter is byte-equal to the off state's (`keys_before`: what the off call returned)."""
    rc, out, _ = run(sw / "engine" / "swarmer.py", "check", cwd=root)
    keys, fronts = {}, {}
    for p in sorted((root / ".claude" / "agents").glob("*.md")):
        t = p.read_text(encoding="utf-8").split("\n")
        front = t[1:t.index("---", 1)] if t[:1] == ["---"] and "---" in t[1:] else []
        keys[p.name] = tuple(sorted(ln.split(":", 1)[0] for ln in front if ln and not ln.startswith((" ", "\t"))))
        fronts[p.name] = tuple(front)
    bad = sorted(n for n, k in keys.items() if k != ("description", "model", "name"))
    diff = [] if keys_before is None else sorted(n for n in set(fronts) | set(keys_before)
                                                 if fronts.get(n) != keys_before.get(n))
    check(f"R-check.{state}", rc == 0 and bool(keys) and not bad and not diff,
          f"check rc {rc}; {len(keys)} role files, {len(bad)} with other keys {bad[:3]}; "
          f"{'' if keys_before is None else f'{len(diff)} front matters differ from off {diff[:3]}; '}"
          f"{out.strip()[-160:] if rc else ''}")
    return fronts


def r_ext(root: Path, sw: Path, state: str, base: Path):
    """R-ext: every manifest validates and `extensions` exits 0, and validate names the problem of two planted manifests
    (5.6, A-2: an unknown key; a document missing in one language), so the check bites on its own and not only through
    install; add then remove of crossroads changes no project file but the key «extensions» of the project config."""
    try:
        sys.path.insert(0, str(sw / "engine"))
        import extensions as E                             # noqa: E402
        probs = []
        for d in sorted(p for p in (sw / "extensions").iterdir() if p.is_dir()):
            probs += E.validate(sw, d, json.loads((d / "extension.json").read_text(encoding="utf-8")))
        rc, out, _ = run(sw / "engine" / "swarmer.py", "extensions", cwd=root)
        ctl = base / "r_ext_control"                       # outside the swarm and the project: never installed
        shutil.rmtree(ctl, ignore_errors=True)
        xd = ctl / "crossroads"
        shutil.copytree(sw / "extensions" / "crossroads", xd, symlinks=True)
        xm = json.loads((xd / "extension.json").read_text(encoding="utf-8"))
        unknown = E.validate(sw, xd, dict(xm, zzz_planted=1))
        (xd / "docs" / "it" / xm["documents"][0]).unlink()
        missing = E.validate(sw, xd, xm)
        shutil.rmtree(ctl, ignore_errors=True)
        bite = any("zzz_planted" in x for x in unknown) and any(f"docs/it/{xm['documents'][0]}" in x for x in missing)
        check(f"R-ext.{state}.validate", rc == 0 and not probs and "crossroads" in out and bite,
              f"extensions rc {rc}; problems {probs[:3]}; planted: unknown key {unknown[:1]}, missing document "
              f"{missing[:1]}")
    except Exception as e:  # noqa: BLE001
        check(f"R-ext.{state}.validate", "error", f"{type(e).__name__}: {e}")
    cfg = root / ".swarmer" / "config.json"
    before, cfg0 = tree(root), json.loads(cfg.read_text(encoding="utf-8"))
    rc1, o1, _ = run(sw / "engine" / "swarmer.py", "extensions", "--add", "crossroads", cwd=root)
    rc2, o2, _ = run(sw / "engine" / "swarmer.py", "extensions", "--remove", "crossroads", cwd=root)
    after, cfg1 = tree(root), json.loads(cfg.read_text(encoding="utf-8"))
    diff = sorted({k for k, _ in set(before.items()) ^ set(after.items())})
    rest = [k for k in diff if k != ".swarmer/config.json"]
    other = lambda d: {k: v for k, v in d.items() if k != "extensions"}  # noqa: E731
    cfg_ok = other(cfg1) == other(cfg0) \
        and cfg1.get("extensions") == [x for x in cfg0.get("extensions", []) if x != "crossroads"]
    check(f"R-ext.{state}.add_remove", rc1 == 0 and rc2 == 0 and not rest and cfg_ok,
          f"add rc {rc1}, remove rc {rc2}; {len(before) - len(rest)}/{len(before)} files equal, other than the config "
          f"{rest[:4]}; config's one change the key extensions {cfg_ok}; "
          f"{(o1 + o2).strip()[-160:] if rc1 or rc2 else ''}")


def jury_count(root: Path, sw: Path, j: Path):
    """R-jury: a G1.1 jury of five (the batteries' variable SWARMER_G11_TESTS, as tests/test_jury.py), built the same
    way at the same path each time, counted by `jury.py count`: (rc, stdout+stderr, the outcome file's bytes)."""
    shutil.rmtree(j, ignore_errors=True)
    j.mkdir()
    seal = "sha256 of the bytes before this line: "

    def sealed(p: Path, body: str) -> str:
        p.write_text(body + seal + hashlib.sha256(body.encode("utf-8")).hexdigest() + "\n", encoding="utf-8")
        return f"SEAL {p.relative_to(j).as_posix()} {hashlib.sha256(body.encode('utf-8')).hexdigest()}"

    roles = ["garante", "avversario", "logico", "debugger", "statistico"]
    (j / "jury.json").write_text(json.dumps({
        "protocol": "G1.1", "lexicon": 5, "subject": "r-jury", "rapporteur": "formalista", "clerk": "arbitro",
        "touches_code": True, "touches_numbers": True, "authority": "binding", "delegation": "test",
        "classification": "ordinary", "jurors": [{"role": r, "fresh_on_subject": True} for r in roles]}),
        encoding="utf-8")
    (j / "round_0").mkdir()
    lines = ["# reported seals", sealed(j / "round_0" / "PROPOSAL.md", "# proposal\nOPTION D1 (d1)\n"
                                        "OPTIONS D1 (d1) | (z)\nOPERATIVE D1 one does (d1)\n")]
    for i, r in enumerate(roles):
        yes = i < 4
        lines.append(sealed(j / "round_0" / f"VOTE_{r}.md", f"VOTE D1 {'yes' if yes else 'no'}\n"
                            + ("CONDITION D1 none\n" if yes else "REVISION D1 remove clause 2\n")
                            + "CLASS D1 ordinary\n"))
    (j / "SEALS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    e = env()
    e["SWARMER_G11_TESTS"] = "1"
    p = subprocess.run([sys.executable, "-I", "-B", str(sw / "engine" / "jury.py"), "count", str(j), "0"],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL, env=e, cwd=root, timeout=300)
    o = j / "OUTCOME_round_0.json"
    return p.returncode, p.stdout + p.stderr, o.read_bytes() if o.is_file() else b""


def block_bytes(sw: Path, root: Path) -> dict:
    """R-block: per language, the bytes of the lines that name the assembler in the coordinator text the generator copies
    into the skills: COORDINATOR_INSTRUCTIONS.md's blocks and (5.6, A-2) the coordinator block of every extension the
    project enables (generate.py's skill(): `x["coordinator"]` and each `e["coordinator"]`). out["read"]: the blocks."""
    sys.path.insert(0, str(sw / "engine"))
    import generate as G                                   # noqa: E402
    import extensions as E                                 # noqa: E402
    mans = E.available(sw)
    refs = [(x, mans[x]["coordinator"]) for x in E.enabled(root) if x in mans and mans[x].get("coordinator")]
    out = {"read": ["COORDINATOR_INSTRUCTIONS.md"] + [f"{x}:{ref}" for x, ref in refs]}
    for lang in ("en", "it"):
        p = sw / "docs" / lang / "COORDINATOR_INSTRUCTIONS.md"
        if p.is_file():
            texts = list(G.blocks(p.read_text(encoding="utf-8")).values())
            texts += [E.block(sw, x, lang, ref) for x, ref in refs]
            out[lang] = sum(len(ln.encode("utf-8")) + 1 for b in texts
                            for ln in b.split("\n") if "assembl" in ln.lower() or "INPUTS.md" in ln or "ecc_core" in ln)
    return out


def r_close(sw: Path, c: Path, state: str):
    """R-close: `close-branch H-001 --deciding-test` removes every brief folder of H-001 the engine wrote and nobody
    touched, the served ones (INPUTS.md, ASSEMBLY.json beside TASK.md) as the plain ones: TASK.md compares equal."""
    dirs = sorted({p.parent for ph in ("f3", "f4") for p in (c / ph / "H-001").rglob("TASK.md")})
    served = [d for d in dirs if (d / "INPUTS.md").is_file() and (d / "ASSEMBLY.json").is_file()]
    rc, out, _ = run(sw / "convene.py", "close-branch", c, "H-001", "--reason", "r-close", "--deciding-test", "t")
    left = [d.relative_to(c).as_posix() for d in dirs if d.exists()]
    want_served = bool(served) if state == "on" else not served
    check(f"R-close.{state}", rc == 0 and bool(dirs) and want_served and not left,
          f"rc {rc}; {len(dirs)} brief folders ({len(served)} with INPUTS.md), {len(left)} left {left[:3]}; "
          f"{out.strip()[-160:] if rc else ''}")


def write_briefs(base: Path, c: Path, served) -> Path:
    p = base / "briefs.tsv"
    p.write_text("".join(f"{q.relative_to(c).as_posix()}\t{role_of(q)}\t{q.relative_to(c).parts[0]}\n"
                         for q, _ in served),
                 encoding="utf-8")
    return p


def cands_for(root: Path, name: str, pol: Path) -> Path:
    (root / ".swarmer" / "assemble").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(pol, root / ".swarmer" / "assemble" / "policy.json")
    p = root.parent / f"{root.name}.cands.tsv"
    p.write_text(f".swarmer/{name}/CONTRACT.md\t*\t*\n", encoding="utf-8")
    return p


DECLARED_M = 65   # 6.0: +16, LOCK and N-1. S5.4: the M this suite declares before it runs (round 2: +13, the R-* of AT-042-6; 5.6, A-2: +2,
#                 x2.on.ecc_enabled and R-agensi.on); else a FAIL


def finish() -> int:
    n, m = RESULTS.count("PASS"), len(RESULTS)
    f, e, k = RESULTS.count("FAIL"), RESULTS.count("ERROR"), RESULTS.count("SKIP")
    if m != DECLARED_M:
        print(f"M.declared FAIL declared {DECLARED_M}, counted {m}")
        f += 1
    print(f"{n}/{DECLARED_M} checks passed; FAIL {f}, ERROR {e}, SKIP {k}")
    return 1 if f or e else 0


if __name__ == "__main__":
    sys.exit(main())
