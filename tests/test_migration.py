#!/usr/bin/env python3
"""Test battery of the migration from the 4.0 swarm to swarmer 5.0: python3 -I -B tests/test_migration.py

The checks M1–M3, M6–M10, M14, M15 of the specification (M4, M5, M11–M13 are in tests/test_jury.py), the four checks
K.4 of the translations (English public database, local overlay) and the check of the Italian words left in the code. The 4.0 installations are made with tests/fixtures/sciame-4.0.sh (the sciame.sh
of the 4.0, byte for byte); the 4.0 convening comes from tests/fixtures/convening-4.0/. An installed copy does not
carry the fixtures: the checks that need them are skipped, saying so. The Italian strings of this file are test data
(the names a 4.0 project has on disk). Exits with 1 if a check fails.
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tokenize
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
sys.path.append(str(HERE))
import _pyshim as PY  # noqa: E402   5.5 (I3): `bash swarmer.sh` runs the interpreter under test
ENGINE = SOURCE / "engine" / "swarmer.py"
FIXTURES = HERE / "fixtures"
OLD_SH = FIXTURES / "sciame-4.0.sh"
COPY_IGNORE = shutil.ignore_patterns(".git", "_work", "_lavoro", "_v31", "__pycache__")
results = []
sys.dont_write_bytecode = True
sys.path.insert(0, str(SOURCE / "engine"))
import compat as C  # noqa: E402
import paths as S  # noqa: E402
import professionals as P  # noqa: E402


def i18n(lang):
    out = json.loads((SOURCE / "i18n" / "en.json").read_text(encoding="utf-8"))
    p = SOURCE / "i18n" / f"{lang}.json"
    if p.is_file():
        out.update(json.loads(p.read_text(encoding="utf-8")))
    return out


EN, IT = i18n("en"), i18n("it")


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("ok   " if ok else "FAILED ") + name + ("" if ok or not detail else f"\n     {str(detail)[:700]}"))


def clean_env(**extra):
    """The environment without the variables of the swarm and without claude on the PATH: no check of this battery
    may open a Claude session."""
    e = PY.env({k: v for k, v in os.environ.items() if not k.startswith(("SWARMER_", "SCIAME_"))})   # 5.5 (I3)
    e["PATH"] = os.pathsep.join(d for d in e.get("PATH", "").split(os.pathsep)
                                if d and not os.path.exists(os.path.join(d, "claude")))
    e.update(extra)
    return e


def py(*arg, cwd=None, env=None):
    p = subprocess.run([sys.executable, "-I", "-B", *map(str, arg)], capture_output=True, text=True, cwd=cwd,
                       stdin=subprocess.DEVNULL, env=env or clean_env())
    return p.returncode, p.stdout + p.stderr


def bash(*arg, cwd=None, env=None):
    p = subprocess.run(["bash", *map(str, arg)], capture_output=True, text=True, cwd=cwd, stdin=subprocess.DEVNULL,
                       env=env or clean_env())
    return p.returncode, p.stdout + p.stderr


def tree(root: Path, skip_dir: str | None = None) -> dict[str, bytes]:
    root = Path(root)
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*"))
            if p.is_file() and not p.is_symlink() and (skip_dir is None or p.relative_to(root).parts[0] != skip_dir)}


def whole(root: Path) -> dict[str, bytes]:
    """tree() without the journal of the migration (it carries its time) and its restore point."""
    return {k: v for k, v in tree(root).items() if not k.endswith("/MIGRATION_6.0.json") and ".before-6.0/" not in k}


NOW = P.former_ids(P.load(SOURCE / "db"))   # 5.x id → 6.0 id


def names(d: Path) -> set[str]:
    return {p.name for p in Path(d).iterdir()} if Path(d).is_dir() else set()


def aligned(out):
    return any(t["cli_aligned"].split("{profiles}")[1].strip() in out for t in (EN, IT))


def text_part(template: str) -> str:
    """The longest literal part of an i18n template (between the placeholders)."""
    return max(re.split(r"\{[a-z_]+\}", template), key=len).strip()


def install5(root: Path, *extra):
    root.mkdir(parents=True, exist_ok=True)
    return py(ENGINE, "install", "--from", SOURCE, "--root", root, *extra)


def update5(root: Path, *extra):
    return bash(SOURCE / "swarmer.sh", "-C", root, "update", *extra)


def install40(root: Path, *extra):
    root.mkdir(parents=True, exist_ok=True)
    return bash(OLD_SH, "-C", root, "installa", *extra)


def entry40(rid):
    """An entry in the format 1 of the 4.0 (Italian keys), as the 4.0 approva wanted it."""
    return {"sigla": rid, "tipo": "professionista", "nucleo": "critico",
            "testi": {l: {"nome": f"Voce {l}", "breve": "una voce di prova.", "parole": ["prova"],
                          "corpo": "**Missione.** Provare.\n"} for l in ("it", "en")}}


def project40(base: Path, name: str) -> Path:
    """An Italian 4.0 installation as a real project has it: .sciame/config.json with the three 4.0 keys, a local
    override, an agent of the project without the note, the expert request register with rows, locale/VIETATE.txt,
    an entry approved in the database and the 4.0 paragraph in CLAUDE.md."""
    r = base / name
    rc, out = install40(r)
    assert rc == 0, out
    s = r / "sciame"
    (r / ".sciame").mkdir(exist_ok=True)
    (r / ".sciame" / "config.json").write_text(json.dumps({"cartella": "sciame", "locale": "sciame/locale",
                                                           "gestiti_dal_progetto": False}, ensure_ascii=False) + "\n")
    (s / "locale").mkdir(exist_ok=True)
    (s / "locale" / "AGENTI.md").write_text("# schede locali\n\n### 1. Garante del progetto — `sciame-garante-progetto`\n\n"
                                            "- **In breve:** garante con i dettagli del progetto.\n- **Nucleo:** decisione.\n\n"
                                            "Scheda locale del progetto.\n", encoding="utf-8")
    (s / "locale" / "VIETATE.txt").write_text("parolafinta\n", encoding="utf-8")
    (r / ".claude" / "agents" / "sciame-proprio.md").write_text("---\nname: sciame-proprio\ndescription: x\n---\n"
                                                               "agente scritto a mano dal progetto\n", encoding="utf-8")
    reg = s / "RICHIESTE_ESPERTI.md"
    reg.write_text(reg.read_text(encoding="utf-8") + "| 2026-11-16 | G1 | logico | `alfa` | x | nessuno dei ruoli la copre |\n",
                   encoding="utf-8")
    f = base / f"{name}_entry.json"
    f.write_text(json.dumps(entry40("voce-approvata"), ensure_ascii=False))
    rc, out = py(s / "motore" / "sciame.py", "--sciame", s, "approva", f)
    assert rc == 0, out
    rc, out = py(s / "motore" / "sciame.py", "--sciame", s, "rigenera")
    assert rc == 0, out
    (r / "CLAUDE.md").write_text("# Il progetto\n\nRegole del progetto.\n", encoding="utf-8")
    rc, out = py(s / "motore" / "sciame.py", "--sciame", s, "istruzioni")
    assert rc == 0, out
    return r


def migration(base: Path):
    if not OLD_SH.is_file():
        skip("M1, M2, M6 (part), M7, M14, M15", "tests/fixtures/sciame-4.0.sh is not here", 42)   # S5.4 (D2): the 42 checks of the block, counted
        return
    # M1: an Italian 4.0 installation updated with swarmer.sh update
    r = project40(base, "m1")
    s = r / "sciame"
    keep = [".sciame/config.json", "sciame/locale/AGENTI.md", "sciame/RICHIESTE_ESPERTI.md", "sciame/locale/VIETATE.txt",
            ".claude/agents/sciame-proprio.md", "CLAUDE.md"]
    before_bytes = {k: (r / k).read_bytes() for k in keep}
    before_agents, before_skills = names(r / ".claude" / "agents"), names(r / ".claude" / "skills")
    before_outside = tree(r, skip_dir="sciame")
    shutil.copytree(r, base / "m2", symlinks=True)
    shutil.copytree(r, base / "m14_before", symlinks=True)
    shutil.copytree(r, base / "m15", symlinks=True)
    rc, out = update5(r)
    update_out = out
    check("M1: swarmer.sh update of an Italian 4.0", rc == 0, out)
    # 5.4 (C-1) adds one card, the generalist; every 4.0 name stays
    # 6.0: 99 names are the ones of the renamed roles, by the database's own map
    want = {f"sciame-{NOW.get(n[len('sciame-'):-3], n[len('sciame-'):-3])}.md" for n in before_agents} | {"sciame-generalist.md"}
    check("M1: the names in .claude/agents are the same after the map of the ids, plus the 5.4 generalist card",
          names(r / ".claude" / "agents") == want and len(want - before_agents) == 100, names(r / ".claude" / "agents") ^ want)
    check("M1: the names in .claude/skills are the same", names(r / ".claude" / "skills") == before_skills,
          names(r / ".claude" / "skills") ^ before_skills)
    changed = [k for k in keep if (r / k).read_bytes() != before_bytes[k]]
    check("M1: config, override, register, VIETATE.txt, agent of the project and CLAUDE.md byte for byte", not changed,
          changed)
    after_outside = tree(r, skip_dir="sciame")
    # 6.0: beside them, the restore point and the agent files of the 5.x ids, all with the note
    outside = sorted(k for k in set(before_outside) | set(after_outside)
                     if before_outside.get(k) != after_outside.get(k) and not S.is_generated(r / k)
                     and not k.startswith("sciame.before-6.0/") and not (k not in after_outside
                                                                          and S.is_generated(base / "m14_before" / k)))
    check("M1: no file outside the swarm folder changes, except the generated ones with the note", not outside, outside)
    db = json.loads((s / "db" / "professionals.json").read_text(encoding="utf-8"))
    check("M1: the approved entry is in the database, format 2", db.get("format") == 2
          and any(v["id"] == "voce-approvata" for v in db["entries"]) and not (s / "db" / "professionisti.json").exists())
    rc, out = bash(s / "swarmer.sh", "check", cwd=r)
    check("M1: check aligned after the update", rc == 0 and aligned(out), out)
    rc, out = bash(s / "sciame.sh", "controlla", cwd=r)
    check("M1: the 4.0 command bash sciame/sciame.sh controlla still works", rc == 0 and aligned(out), out)
    check("M1: no unretouched motore/ left", not (s / "motore").exists() and not (s / "prove").exists()
          and not (s / "documenti").exists())
    check("M1: the internal state has the 5.0 names", all((s / n).is_file() for n in ("ROOT", "LANGUAGE", "FACTORY.json",
                                                                                      "VERSION"))
          and not any((s / n).exists() for n in C.STATE_NAMES.values()) and not (s / C.MIGRATING).exists())
    check("M1: the Italian documents keep their 4.0 names", (s / "PREAMBOLO.md").is_file() and (s / "GIURIA.md").is_file()
          and not (s / "PREAMBLE.md").exists())
    check("M1: the migration is announced (cli_migrated)", text_part(IT["cli_migrated"]) in update_out
          or text_part(EN["cli_migrated"]) in update_out, update_out)
    rc, out = py(s / "convoca.py", "ruoli", "--domanda", "un filtro di Kalman")
    check("M1: the 4.0 wrapper convoca.py still works", rc == 0 and "sciame-kalman" in out, out)
    after = tree(r)
    rc, out = update5(r)
    check("M1: a second update changes nothing", rc == 0 and tree(r) == after, out)

    # M2: a retouched file of motore/ stays and is listed
    r2 = base / "m2"
    j = r2 / "sciame" / "motore" / "giuria.py"
    j.write_text(j.read_text(encoding="utf-8") + "\n# ritocco del progetto\n", encoding="utf-8")
    rc, out = update5(r2)
    left = text_part(IT["cli_left_modified"])
    check("M2: a retouched motore/giuria.py stays and is listed in cli_left_modified",
          rc == 0 and j.is_file() and left in out and "motore/giuria.py" in out
          and not (r2 / "sciame" / "motore" / "sciame.py").exists(), out)

    # M15: a reserved id already in a 4.0 local card → warning; new with approve → error
    r15 = base / "m15"
    (r15 / "sciame" / "locale" / "AGENTI.md").write_text(
        "### 1. Esperto del progetto — `sciame-expert`\n\n- **In breve:** una sigla che la 5.0 riserva.\n\nTesto.\n",
        encoding="utf-8")
    rc, out = update5(r15)
    warn = IT["cli_reserved_warning"].split("{")[0].strip()
    check("M15: a reserved id (expert) in a 4.0 local card gives a warning, not an error",
          rc == 0 and warn in out and (r15 / ".claude" / "agents" / "sciame-expert.md").is_file(), out)
    f = base / "m15.json"
    f.write_text(json.dumps(entry40("plenary"), ensure_ascii=False))
    rc, out = py(r15 / "sciame" / "engine" / "swarmer.py", "--swarm", r15 / "sciame", "approve", f)
    check("M15: a new entry with a reserved id is refused by approve", rc == 1, out)

    # M14: a migration interrupted after each step of §E; update completes it
    m14(base)

    # M7: an English 4.0 installation moves to swarmer-* and to the English names
    r7 = base / "m7"
    rc, out = install40(r7, "--lingua", "en")
    check("M7: the 4.0 installs in English", rc == 0, out)
    s7 = r7 / "sciame"
    old_docs = [n for n in ("PREAMBOLO.md", "GIURIA.md", "AMBIENTE.md") if (s7 / n).is_file()]
    shutil.copytree(r7, base / "m7b", symlinks=True)
    shutil.copytree(r7, base / "m7c", symlinks=True)
    shutil.copytree(r7, base / "m7d", symlinks=True)
    rc, out = update5(r7)
    check("M7: update of an English 4.0", rc == 0, out)
    agents = names(r7 / ".claude" / "agents")
    skills = names(r7 / ".claude" / "skills")
    check("M7: the agents become swarmer-*", agents and all(a.startswith("swarmer-") for a in agents), sorted(agents)[:5])
    check("M7: the skills become swarmer-*", skills == {"swarmer"} | {f"swarmer-{x}" for x in
                                                                     ("single", "fan-out", "classic", "jury", "light-jury",
                                                                      "full", "plenary", "expert")}, skills)
    check("M7: the documents take the English names, the 4.0 ones with the note are removed",
          (s7 / "PREAMBLE.md").is_file() and (s7 / "JURY.md").is_file() and not any((s7 / n).exists() for n in old_docs),
          old_docs)
    check("M7: the Italian stubs are there", all((s7 / n).is_file() for n in ("sciame.sh", "convoca.py", "giuria.py")))
    rc, out = bash(s7 / "sciame.sh", "check", cwd=r7)
    check("M7: the sciame.sh stub works", rc == 0 and aligned(out), out)
    rc, out = py(s7 / "convoca.py", "roles", "--question", "a Kalman filter")
    check("M7: the convoca.py stub works", rc == 0 and "swarmer-kalman" in out, out)
    rc, out = py(s7 / "giuria.py", "requests")
    check("M7: the giuria.py stub works", rc == 0, out)
    for name, cfg in (("m7b", {"prefisso": "sciame"}), ("m7c", {"prefix": "sciame"})):
        rr = base / name
        (rr / ".sciame").mkdir(exist_ok=True)
        (rr / ".sciame" / "config.json").write_text(json.dumps(cfg) + "\n")
        rc, out = update5(rr)
        agents = names(rr / ".claude" / "agents")
        skills = names(rr / ".claude" / "skills")
        check(f"M7: with {list(cfg)[0]}: \"sciame\" the agents stay sciame-*, the strategy names English",
              rc == 0 and agents and all(a.startswith("sciame-") for a in agents) and "sciame-single" in skills, out)
    # B6: an agent of the project with the other prefix and without the note stands for the role: swarmer-<id> is not
    # written next to it (two definitions of the same juror)
    rd = base / "m7d"
    own = rd / ".claude" / "agents" / "sciame-garante.md"
    own.write_text("---\nname: sciame-garante\ndescription: x\n---\nthe guarantor of the project\n", encoding="utf-8")
    snap = tree(rd)
    rc, out = update5(rd)
    check("M7 (B6, K1): update stops at the project's sciame-garante without the note, prints the rename, 0 files",
          rc == 1 and "«sciame-guarantor»" in out and tree(rd) == snap, out)
    own = own.rename(own.with_name("sciame-guarantor.md"))
    rc, out = update5(rd)
    check("M7 (B6): update does not write swarmer-guarantor next to the project's sciame-guarantor without the note",
          rc == 0 and own.is_file() and not (rd / ".claude" / "agents" / "swarmer-guarantor.md").exists(), out)
    rc, out = bash(rd / "sciame" / "swarmer.sh", "check", cwd=rd)
    check("M7 (B6): and check is aligned", rc == 0 and aligned(out), out)


def m14(base: Path):
    """The states of §E built from the 4.0 tree (before) and the migrated one (after): each one, given to update,
    must end in the same tree as an uninterrupted migration."""
    before = base / "m14_before"
    done = base / "m14_done"
    shutil.copytree(before, done, symlinks=True)
    rc, out = update5(done)
    if rc != 0:
        check("M14: the reference migration", False, out)
        return
    ref = whole(done)
    b, a = tree(before), ref
    old_dirs = tuple(f"sciame/{x}/" for x in C.OLD_TREE.values()) + ("sciame/db/professionisti.json",
                                                                     "sciame/db/nuclei.json")
    new_state = {f"sciame/{n}" for n in C.STATE_NAMES}
    old_state = {f"sciame/{n}" for n in C.STATE_NAMES.values()}
    mig = f"sciame/{C.MIGRATING}"

    factory_dirs = tuple(f"sciame/{x}/" for x in (*C.OLD_TREE, "db", "i18n")) + ("sciame/swarmer.sh", "sciame/UPSTREAM")
    stubs = {f"sciame/{x}" for x in ("convene.py", "jury.py", "generate_agents.py", *C.ALIAS_STUBS)}
    s1 = dict(b)
    s1[mig] = b"4.0\n"
    s2 = dict(s1)   # step 2: the 5.0 factory files written over and beside the 4.0 ones
    s2.update({k: v for k, v in a.items() if k.startswith(factory_dirs)})
    s3 = {k: v for k, v in s2.items() if not k.startswith(old_dirs)}   # step 3: the 4.0 factory files removed
    s4 = dict(s3)   # step 4: wrappers, alias stubs, swarmer.sh
    s4.update({k: v for k, v in a.items() if k in stubs})
    s5 = dict(a)    # step 5 and the first half of 6: regenerated files and the new state, the old state still there
    s5.update({k: v for k, v in b.items() if k in old_state})
    s5[mig] = b"4.0\n"
    s6 = dict(a)    # the old state removed, MIGRATING left
    s6[mig] = b"4.0\n"
    for label, files in (("after step 1 (MIGRATING written)", s1), ("after step 2 (new factory files)", s2),
                         ("after step 3 (old factory files removed)", s3), ("after step 4 (wrappers and stubs)", s4),
                         ("after step 5 (new state, old state too)", s5),
                         ("after step 6 (old state removed, MIGRATING left)", s6)):
        r = base / ("m14_" + re.sub(r"\W+", "_", label)[:30])
        shutil.copytree(before, r, symlinks=True)
        for p in sorted(r.rglob("*"), reverse=True):
            if p.is_file() and p.relative_to(r).as_posix() not in files:
                p.unlink()
        for k, v in files.items():
            (r / k).parent.mkdir(parents=True, exist_ok=True)
            (r / k).write_bytes(v)
        sh = r / "sciame" / "swarmer.sh"
        if sh.is_file():
            sh.chmod(0o755)
            rc, out = bash(sh, "help", cwd=r)
            check(f"M14: head.sh of the installed copy recognizes the state {label}", rc == 0 and "install" in out, out)
        rc, out = update5(r)
        got = whole(r)
        diff = sorted(k for k in set(got) | set(ref) if got.get(k) != ref.get(k))
        check(f"M14: update completes the migration interrupted {label}", rc == 0 and not diff, (out, diff[:8]))


def commands(base: Path):
    """M3: every command and every option of i18n, canonical and alias, with the same effect in an English and an
    Italian installation; abbreviations refused."""
    al_it = IT.get("commands", {})
    opt_it = IT.get("options", {})
    used_cmd, used_opt = USED_CMD, USED_OPT
    vals = {}
    for cat, m in IT.get("values", {}).items():
        for canon, alias in m.items():
            for a in ([alias] if isinstance(alias, str) else alias):
                vals[canon] = a
                break

    def alias_args(args):
        out = []
        for i, t in enumerate(args):
            if i == 0 and t in al_it and al_it[t]:
                out.append(al_it[t][0])
                used_cmd.add(t)
            elif t in opt_it and opt_it[t]:
                out.append(opt_it[t][0])
                used_opt.add(t)
            elif t in vals and i > 0 and args[i - 1] in ("--profile", "--strategy", "--form", "--rule"):
                out.append(vals[t])
            else:
                out.append(t)
        return out

    def norm(out, *roots):
        for x in roots:
            out = out.replace(str(x), "<R>")
        return out

    for lang in ("en", "it"):
        ra, rb = base / f"m3_{lang}_a", base / f"m3_{lang}_b"
        for r in (ra, rb):
            rc, out = install5(r, "--language", lang)
            assert rc == 0, out
        folder = "swarmer" if lang == "en" else "sciame"
        sa, sb = ra / folder, rb / folder

        def same(label, args, extra_a=(), extra_b=(), program="swarmer", compare_trees=False, cwd=False, env=None):
            args = [str(x) for x in args]
            if program == "swarmer":
                ca = [sa / "engine" / "swarmer.py", "--swarm", sa, *args]
                cb = [sb / "engine" / "swarmer.py", "--sciame", sb, *alias_args(args)]
                used_opt.add("--swarm")
            else:
                ca = [sa / program, *args]
                cb = [sb / program, *alias_args(args)]
            x = py(*ca, *extra_a, cwd=ra if cwd else None, env=env)
            y = py(*cb, *extra_b, cwd=rb if cwd else None, env=env)
            ok = x[0] == y[0] and norm(x[1], sa, ra) == norm(y[1], sb, rb)
            if compare_trees:
                ta, tb = tree(ra), tree(rb)
                ok = ok and set(ta) == set(tb)
            check(f"M3 [{lang}]: {label}: canonical and alias give the same effect", ok, (x, y))
            return x
        for a in (["help"], ["language"], ["roles", "a Kalman filter"], ["professionals"], ["check"], ["regenerate"],
                  ["models"], ["requests"], ["extensions"]):
            same(" ".join(a[:1]), a, compare_trees=a[0] == "regenerate")
        for s in ("single", "fan-out", "classic", "jury", "light-jury", "full", "plenary", "expert"):
            same(f"{s} --show", [s, "--show", "--profile", "code", "--roles", "logician", "--language", "en", "x"])
        same("single --show --print --model", ["single", "--show", "--print", "--model", "opus", "x"])
        req = base / f"m3_request_{lang}.txt"
        req.write_text("a request from a file\n")
        same("single --from-file", ["single", "--show", "--from-file", req])
        same("models --all", ["models", "--all", "inherit"], compare_trees=True)
        same("instructions", ["instructions"], compare_trees=True)
        same("instructions --remove", ["instructions", "--remove"], compare_trees=True)
        same("targets", ["targets"])
        same("targets --remove", ["targets", "--remove", "codex"], compare_trees=True)
        same("targets --add", ["targets", "--add", "codex"], compare_trees=True)
        same("targets LIST", ["targets", "claude,codex,agents"], compare_trees=True)
        same("single --show --cli", ["single", "--show", "--cli", "codex", "x"])
        same("regenerate --targets", ["regenerate", "--targets", "claude,codex,antigravity,gemini,agents"],
             compare_trees=True)
        entry = base / f"m3_entry_{lang}.json"
        entry.write_text(json.dumps({"id": "m3-entry", "type": "professional", "core": "critical",
                                     "texts": {l: {"name": "M3", "short": "an entry.", "keywords": ["m3"],
                                                   "body": "**Mission.** x.\n"} for l in ("en", "it")}}))
        same("approve --without-script", ["approve", entry, "--without-script"], compare_trees=True)
        entry2 = base / f"m3_entry2_{lang}.json"
        (sa / ("locale" if lang == "it" else "local") / ("AGENTI.md" if lang == "it" else "AGENTS.md")).write_text(
            "### 1. Local — `swarmer-m3-local`\n\n- **In short:** local.\n\nLocal text.\n")
        (sb / ("locale" if lang == "it" else "local") / ("AGENTI.md" if lang == "it" else "AGENTS.md")).write_text(
            "### 1. Local — `swarmer-m3-local`\n\n- **In short:** local.\n\nLocal text.\n")
        entry2.write_text(json.dumps({"id": "m3-local", "type": "professional", "core": "critical",
                                      "texts": {l: {"name": "M3 generic", "short": "generic.", "keywords": ["m3"],
                                                    "body": "**Mission.** generic.\n"} for l in ("en", "it")}}))
        same("approve --generic-from-local", ["approve", entry2, "--generic-from-local"], compare_trees=True)
        same("propose", ["propose", "m3-entry"], compare_trees=True)
        same("propose --send --language", ["propose", "m3-entry", "--send", "--language", "it"])
        cards = base / f"m3_cards_{lang}.md"
        cards.write_text("### 9. Private — `swarmer-m3-private`\n\n- **In short:** of the project.\n")
        same("import-cards", ["import-cards", cards], compare_trees=True)
        tr = base / f"m3_translation_{lang}.json"
        tr.write_text(json.dumps({"name": "M3", "short": "an entry.", "keywords": ["m3"], "body": "**Mission.** x.\n"}))
        same("translate --language", ["translate", "m3-entry", tr, "--language", lang], compare_trees=True)
        same("build --output", ["build", "--output", base / f"m3_{lang}.sh"])
        same("build --check", ["build", "--check"])
        same("verify", ["verify"])
        same("verify --publication", ["verify", "--publication"])
        # count, on a 5.0 jury in the dialect of the installation
        jdir = make_jury(base / f"m3_jury_{lang}", lang)
        same("count", ["count", jdir, "0"])
        # the convene and jury programs and generate_agents
        same("convene roles --question", ["roles", "--question", "a Kalman filter"], program="convene.py")
        same("generate_agents --check", ["--check"], program="generate_agents.py")
        same("generate_agents --list", ["--list"], program="generate_agents.py")
        same("generate_agents --instructions", ["--instructions"], program="generate_agents.py", compare_trees=True)
        same("generate_agents --remove-instructions", ["--remove-instructions"], program="generate_agents.py",
             compare_trees=True)
        same("jury count", ["count", jdir, "0"], program="jury.py")
        same("jury requests", ["requests"], program="jury.py")
        convening(base, lang, sa, sb, same)
        # tests (on a copy whose tests are a single trivial file), remove, install, update
        for s in (sa, sb):
            for t in (s / "tests").glob("test_*.py"):
                t.unlink()
            (s / "tests" / "test_trivial.py").write_text("print('trivial ok')\n")
        same("tests", ["tests"])
        same("generate_agents --remove", ["--remove"], program="generate_agents.py", compare_trees=True)
        same("generate_agents --install", ["--install"], program="generate_agents.py", compare_trees=True)
        same("restore --dry-run", ["restore", "--dry-run"])   # 6.0: nothing to restore here, said alike
        same("remove", ["remove"], compare_trees=True)
        x = py(ENGINE, "install", "--from", SOURCE, "--root", base / f"m3i_{lang}_a", "--folder", "sw", "--language",
               lang, "--local", "sw/loc", "--project-managed", "--instructions", "--force", "--targets", "claude,gemini")
        y = py(ENGINE, *alias_args(["install", "--from", SOURCE, "--root", base / f"m3i_{lang}_b", "--folder", "sw",
                                    "--language", lang, "--local", "sw/loc", "--project-managed", "--instructions",
                                    "--force", "--targets", "claude,gemini"]))
        ta, tb = tree(base / f"m3i_{lang}_a"), tree(base / f"m3i_{lang}_b")
        diff = sorted(k for k in set(ta) | set(tb) if ta.get(k) != tb.get(k))
        check(f"M3 [{lang}]: install and all its options: canonical and alias give the same tree",
              x[0] == 0 and y[0] == 0 and not diff, (x, y, diff[:5]))
        x = py(ENGINE, "update", "--from", SOURCE, "--root", base / f"m3i_{lang}_a")
        y = py(ENGINE, *alias_args(["update", "--from", SOURCE, "--root", base / f"m3i_{lang}_b"]))
        ta, tb = tree(base / f"m3i_{lang}_a"), tree(base / f"m3i_{lang}_b")
        check(f"M3 [{lang}]: update and its alias give the same tree", x[0] == 0 and y[0] == 0 and set(ta) == set(tb)
              and all(ta[k] == tb[k] for k in ta), (x, y))
        rc, out = bash(sa.parent / folder / "swarmer.sh", "help") if (sa / "swarmer.sh").is_file() else (0, "")
        rc1, out1 = bash(base / f"m3i_{lang}_a" / "sw" / "swarmer.sh", "help")
        rc2, out2 = bash(base / f"m3i_{lang}_b" / "sw" / "swarmer.sh", "aiuto")
        check(f"M3 [{lang}]: bash swarmer.sh help and aiuto", rc1 == 0 and rc2 == 0 and out1 == out2, (out1[:200], out2[:200]))
        rc, out = py(ENGINE, "--swarm", base / f"m3i_{lang}_a" / "sw", "check", "--ist")
        rc2, out2 = py(ENGINE, "install", "--fro", SOURCE, "--root", base / "m3_abbrev")
        check(f"M3 [{lang}]: an abbreviation (--ist, --fro) is refused", rc != 0 and rc2 != 0, (out, out2))
    # --yes is never executed (it would open a pull request): the parser must give the same namespace
    import swarmer as W
    import aliases as A
    p = W.build_parser(A.load(SOURCE))
    a = p.parse_args(["propose", "x", "--send", "--yes", "--language", "it"])
    for yes in opt_it.get("--yes", []):
        b = p.parse_args(["proponi", "x", "--invia", yes, "--lingua", "it"])
        check(f"M3: propose --yes and {yes} parse the same", vars(a) == {**vars(b), "_command": a._command}, (a, b))
        used_opt.add("--yes")
    missing_c = sorted(c for c, v in al_it.items() if v and c not in used_cmd)
    missing_o = sorted(o for o, v in opt_it.items() if v and o not in used_opt)
    check("M3: every command with an alias was exercised", not missing_c, missing_c)
    check("M3: every option with an alias was exercised", not missing_o, missing_o)


def make_jury(c: Path, lang: str) -> Path:
    """A G2 recommendation jury of five, all yes, in the dialect of the language, with the roles of the swarm."""
    import hashlib
    it = lang == "it"
    c.mkdir()
    roles = ["guarantor", "adversary", "logician", "debugger", "statistician"]
    g = ({"oggetto": "x", "relatore": "formalist", "cancelliere": "arbiter", "tocca_codice": True, "tocca_numeri": True,
          "autorita": "raccomandazione", "delega": "-", "classificazione": "ordinaria",
          "giurati": [{"ruolo": r, "nuovo_sull_oggetto": True} for r in roles]} if it else
         {"subject": "x", "rapporteur": "formalist", "clerk": "arbiter", "touches_code": True, "touches_numbers": True,
          "authority": "recommendation", "delegation": "-", "classification": "ordinary",
          "jurors": [{"role": r, "fresh_on_subject": True} for r in roles]})
    jf, sf, rd, pf, vf, sw = (("giuria.json", "SIGILLI.md", "giro_0", "PROPOSTA.md", "VOTO_{}.md", "SIGILLO") if it else
                              ("jury.json", "SEALS.md", "round_0", "PROPOSAL.md", "VOTE_{}.md", "SEAL"))
    tail = "sha256 dei byte che precedono questa riga: " if it else "sha256 of the bytes before this line: "

    def sealed(t):
        return t + tail + hashlib.sha256(t.encode()).hexdigest() + "\n"
    (c / jf).write_text(json.dumps(g))
    lines = [f"{sw} {jf} {hashlib.sha256((c / jf).read_bytes()).hexdigest()}"]
    (c / rd).mkdir()
    (c / rd / pf).write_text(sealed("OPTION D1 (a)\nOPTIONS D1 (a) | (b)\nOPERATIVE D1 do (a)\n"))
    lines.append(f"{sw} {rd}/{pf} {(c / rd / pf).read_text().rstrip().rsplit(' ', 1)[1]}")
    for r in roles:
        (c / rd / vf.format(r)).write_text(sealed("VOTE D1 yes\nCONDITION D1 none\nCLASS D1 ordinary\n"))
        lines.append(f"{sw} {rd}/{vf.format(r)} {(c / rd / vf.format(r)).read_text().rstrip().rsplit(' ', 1)[1]}")
    (c / sf).write_text("\n".join(lines) + "\n")
    return c


USED_CMD, USED_OPT = set(), set()   # the commands and options of i18n exercised by M3 through an alias


def mark(args):
    for i, t in enumerate(args):
        t = str(t)
        if i == 0 and not t.startswith("-"):
            USED_CMD.add(t)
        elif t.startswith("--"):
            USED_OPT.add(t)


def shape(c: Path) -> set[str]:
    """The relative names of a convening, with the random folder names of the blind lanes masked."""
    return {re.sub(r"(?<![0-9a-f])[0-9a-f]{12}(?![0-9a-f])", "<lane>", k) for k in tree(c)}


def convening(base: Path, lang: str, sa: Path, sb: Path, same):
    """A classic convening in lockstep up to f3, canonical commands on one side and aliases on the other."""
    da, db = base / f"m3_conv_{lang}_a", base / f"m3_conv_{lang}_b"
    x = py(sa / "convene.py", "prepare", "--name", "k", "--strategy", "classic", "--profile", "code", "--question", "q",
           "--roles", "logician,architect", "--seed", "3", "--dest", da)
    y = py(sb / "convene.py", "prepara", "--nome", "k", "--strategia", "classica", "--profilo", "codice", "--domanda", "q",
           "--ruoli", "logician,architect", "--seme", "3", "--dest", db)
    mark(["prepare", "--name", "--strategy", "--profile", "--question", "--roles", "--seed", "--n", "--form", "--rule"])
    check(f"M3 [{lang}]: convene prepare and prepara", x[0] == 0 and y[0] == 0, (x, y))
    if x[0] or y[0]:
        return
    ca = next(p for p in da.iterdir() if not p.name.startswith("."))
    cb = next(p for p in db.iterdir() if not p.name.startswith("."))
    check(f"M3 [{lang}]: prepare and prepara write the same names", shape(ca) == shape(cb))
    it = lang == "it"
    N = (lambda a, b: a if it else b)
    contract = N("CONTRATTO.md", "CONTRACT.md")
    hole = N("<da compilare>", "<to fill in>")
    for c in (ca, cb):
        (c / contract).write_text((c / contract).read_text().replace(hole, "filled"))

    def both(label, canon, alias, expect=0):
        mark(canon)
        x = py(sa / "convene.py", *canon)
        y = py(sb / "convene.py", *alias)
        check(f"M3 [{lang}]: convene {label}: canonical and alias give the same effect (exit {expect})",
              x[0] == y[0] == expect, (x, y))
    both("gate --notes", ["gate", ca, "f0", "--notes", "ok"], ["cancello", cb, "f0", "--note", "ok"])
    both("status", ["status", ca], ["stato", cb])
    # 5.4 (C-1, C-2): the two new commands and their Italian aliases (criteri, corsia; INTERFACES §8)
    both("criteria", ["criteria", ca], ["criteri", cb])
    # 5.5 (S5.4): the Italian aliases of the 5.5 options and command (--alla-data, --verifiche, unisci-arbitro)
    import datetime
    t55 = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    both("criteria --as-of", ["criteria", ca, "--as-of", t55], ["criteri", cb, "--alla-data", t55])
    both("gate --checks", ["gate", ca, "f0", "--notes", "ok", "--verify", "--checks", ""],
         ["cancello", cb, "f0", "--note", "ok", "--verifica", "--verifiche", ""],
         expect=0 if sys.version_info >= (3, 10) else 1)   # below 3.10 --checks refuses with checks.py's floor
    both("merge-arbiter (no f4 yet: refused alike)", ["merge-arbiter", ca, "H-001"], ["unisci-arbitro", cb, "H-001"],
         expect=1)
    lane_diff = base / f"m3_lane_{lang}.diff"
    lane_diff.write_text("diff --git a/docs/en/GUIDE.md b/docs/en/GUIDE.md\n--- a/docs/en/GUIDE.md\n"
                         "+++ b/docs/en/GUIDE.md\n@@ -1,1 +1,1 @@\n-a\n+b\n", encoding="utf-8")
    both("lane check", ["lane", "check", lane_diff], ["corsia", "check", lane_diff])
    for d in (da, db):
        lanes = next(p for p in d.iterdir() if p.name.startswith("."))
        mp = json.loads(next(lanes.glob("*.json")).read_text())
        for role, v in mp.items():
            folder = v.get("folder") or v.get("cartella")
            canary = v.get("canary") or v.get("canarino")
            Path(folder, N("CONSEGNA.md", "DELIVERABLE.md")).write_text(f"{N('Canarino', 'Canary')}: {canary}\n"
                                                                        f"{N('FATTO', 'DONE')}\nidea of {role}\n")
    both("gate before the snapshot", ["gate", ca, "f1", "--notes", "x"], ["cancello", cb, "f1", "--note", "x"], expect=1)
    both("snapshot", ["snapshot", ca], ["fotografa", cb])
    both("gate --verify", ["gate", ca, "f1", "--notes", "x", "--verify"], ["cancello", cb, "f1", "--note", "x", "--verifica"])
    both("gate --not-delivered", ["gate", ca, "f1", "--notes", "x", "--not-delivered", "nobody"],
         ["cancello", cb, "f1", "--note", "x", "--non-consegnati", "nobody"])
    for c in (ca, cb):
        f2 = c / "f2"
        (f2 / N("01-traduzione", "01-translation") / N("SCHEDE.md", "CARDS.md")).write_text("cards\n")
        (f2 / "03-triage" / "TRIAGE.md").write_text("H-001 TEST\nH-002 TEST\n")
    both("seal", ["seal", ca, ca / "f2" / "03-triage" / "TRIAGE.md"],
         ["sigilla", cb, cb / "f2" / "03-triage" / "TRIAGE.md"])
    for c in (ca, cb):
        f2 = c / "f2"
        sig = f2 / N("02-firme", "02-signatures") / "logician.md"
        sig.write_text("faithful\n")
        os.utime(sig, (1, 1))
        (f2 / N("04-torneo", "04-tournament") / N("TORNEO.md", "TOURNAMENT.md")).write_text("H-001 ok\n")
        (f2 / N("05-selezione", "05-selection") / N("SELEZIONE.md", "SELECTION.md")).write_text(
            f"H-001 H-002\n{N('Controfirma', 'Countersign')}: arbiter\n")
        # 5.3: the sentinel of f2 that prepare briefs delivers before G2 (gate rules 3)
        sent = f2 / N("00-sentinella", "00-sentinel")
        (sent / N("SENTINELLA.md", "SENTINEL.md")).write_text("checked\n")
    both("gate f2", ["gate", ca, "f2", "--notes", "x"], ["cancello", cb, "f2", "--note", "x"])
    # 5.3: contradiction allocates the K# of the convening (CONTRADICTIONS.jsonl)
    both("contradiction --question", ["contradiction", ca, ca / N("CONTRATTO.md", "CONTRACT.md"), "--question", "x?"],
         ["contraddizione", cb, cb / N("CONTRATTO.md", "CONTRACT.md"), "--domanda", "x?"])
    both("select --radical --owner", ["select", ca, "H-001", "--radical", "H-002", "--owner", "architect"],
         ["seleziona", cb, "H-001", "--radicale", "H-002", "--responsabile", "architect"])
    check(f"M3 [{lang}]: select and seleziona write the same names", shape(ca) == shape(cb))
    both("gate --rules", ["gate", ca, "f2", "--notes", "x", "--rules", "2", "--verify"],
         ["cancello", cb, "f2", "--note", "x", "--regole", "2", "--verifica"])
    # gate rules 2: select records the radical, fund briefs it, a funded branch closes only with its deciding test
    both("fund", ["fund", ca, "H-002"], ["finanzia", cb, "H-002"])
    check(f"M3 [{lang}]: fund and finanzia write the same names", shape(ca) == shape(cb))
    # 5.3: repin opens round 2 of the f4 of a funded branch (f4_2/H-001/)
    both("repin --owner", ["repin", ca, "H-001", "--owner", "architect"],
         ["rifissa", cb, "H-001", "--responsabile", "architect"])
    check(f"M3 [{lang}]: repin and rifissa write the same names", shape(ca) == shape(cb))
    both("close-branch --reason of a funded branch, without the test", ["close-branch", ca, "H-002", "--reason", "x"],
         ["chiudi-ramo", cb, "H-002", "--motivo", "x"], expect=1)
    both("close-branch --reason --deciding-test", ["close-branch", ca, "H-002", "--reason", "no time",
                                                   "--deciding-test", "the oracle on 10 cases"],
         ["chiudi-ramo", cb, "H-002", "--motivo", "no time", "--prova-decisiva", "the oracle on 10 cases"])
    both("status at the end", ["status", ca], ["stato", cb])
    # prepare of a fan-out with --n, --form and --rule
    x = py(sa / "convene.py", "prepare", "--name", "f", "--strategy", "fan-out", "--profile", "code", "--question", "q",
           "--n", "2", "--form", "race", "--rule", "first", "--dest", da / "f")
    y = py(sb / "convene.py", "prepara", "--nome", "f", "--strategia", "ventaglio", "--profilo", "codice", "--domanda", "q",
           "--n", "2", "--forma", "gara", "--regola", "primo", "--dest", db / "f")
    check(f"M3 [{lang}]: convene prepare of a fan-out with --form and --rule, and its aliases", x[0] == 0 and y[0] == 0,
          (x, y))


def without_54(db: dict) -> dict:
    """The loaded database without what 5.4 adds to it (R-1: «former» per entry and core; C-1: the generalist), and with
    the ids, cores and parents of 5.x that 6.0 renames."""
    was = {k: {v["id"]: v["former"][0] for v in db[k] if v.get("former")} for k in ("entries", "cores")}
    back = {"id": None, "parent": was["entries"], "core": was["cores"]}

    def strip(xs):
        xs = list(xs)
        own = was["entries"] if any("core" in x for x in xs) else was["cores"]
        return [{k: (back[k] or own).get(v, v) if k in back else v for k, v in x.items() if k != "former"} for x in xs]
    return dict(db, entries=strip(e for e in db["entries"] if e["id"] != "generalist"), cores=strip(db["cores"]))


def dialects_m6():
    """M6: the 4.0 database (format 1, from the 4.0 sciame.sh) and the tables of compat."""
    if not OLD_SH.is_file():
        skip("M6 (format 1 database)", "tests/fixtures/sciame-4.0.sh is not here", 3)   # S5.4 (D2): the 3 checks of the block, counted
    else:
        text = OLD_SH.read_text(encoding="utf-8")
        found = {}
        for name in ("professionisti.json", "nuclei.json"):
            mark = f"#==== sciame.sh: file db/{name} ====\n"
            found[name] = json.loads(text.split(mark)[1].split("\n#==== sciame.sh:")[0])
        with tempfile.TemporaryDirectory() as t:
            for name, d in found.items():
                (Path(t) / name).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            check("M6: load of the 4.0 database = db/professionals.json and db/cores.json of 5.0 (without the 5.4 "
                  "additions: the «former» key and the generalist entry)",
                  P.load(t) == without_54(P.load(SOURCE / "db")))
        for name, d in found.items():
            check(f"M6: db_to_v1(db_from_v1(x)) == x for the 4.0 {name}", C.db_to_v1(C.db_from_v1(d)) == d)
    for name, tab in C.VALUES.items():
        check(f"M6: the table of values {name} is injective", len(set(tab.values())) == len(tab))
    check("M6: the states are injective", len(set(C.STATES.values())) == len(C.STATES))
    e = {"giro": 0, "giurati": ["round", "motivo"], "decisioni": {"D1": {"opzione": "APPROVATA", "stato": "APPROVATA",
                                                                      "si": ["round"], "no": ["motivo"]}}}
    can = C.to_canonical(e, C.OUTCOME_SCHEMA)
    check("M6: to_canonical leaves the roles «round» and «motivo» and the option text «APPROVATA» alone",
          can["jurors"] == ["round", "motivo"] and can["decisions"]["D1"]["option"] == "APPROVATA"
          and can["decisions"]["D1"]["state"] == "APPROVED" and can["decisions"]["D1"]["yes"] == ["round"])
    check("M6: to_dialect gives back the same outcome", C.to_dialect(can, C.OUTCOME_SCHEMA, "it") == e)
    try:
        C.to_canonical({"cartella": "a", "folder": "b"}, C.CONFIG_SCHEMA)
        check("M6: the same concept in two languages is an error", False)
    except C.Error:
        check("M6: the same concept in two languages is an error", True)
    try:
        C.to_canonical({"unknown_key": 1}, C.CONFIG_SCHEMA)
        check("M6: an unknown key is an error", False)
    except C.Error:
        check("M6: an unknown key is an error", True)


def variables_m8_m9(base: Path):
    """M8: SCIAME_VIETATE and SWARMER_FORBIDDEN stop build; SCIAME_LINGUA counts as SWARMER_LANGUAGE, after the
    LANGUAGE file (B.0). M9: a colliding alias makes verify fail."""
    rep = base / "m8_rep"
    shutil.copytree(SOURCE, rep, ignore=COPY_IGNORE)
    if (rep / "LANGUAGE").is_file():   # S5.4 (D2b): an installed copy carries LANGUAGE; M8 needs a swarm without one
        (rep / "LANGUAGE").unlink()
    fw = base / "m8_forbidden.txt"
    fw.write_text("kalman\n")
    for var in ("SWARMER_FORBIDDEN", "SCIAME_VIETATE"):
        rc, out = py(rep / "engine" / "swarmer.py", "--swarm", rep, "build", "--output", base / "m8.sh",
                     env=clean_env(**{var: str(fw)}))
        check(f"M8: {var} stops build", rc == 1 and "forbidden" in out, out)
    r = base / "m8_install"
    install5(r)
    current_it = IT["cli_language_current"].split("{")[0]
    for var in ("SWARMER_LANGUAGE", "SCIAME_LINGUA"):
        rc, out = py(rep / "engine" / "swarmer.py", "--swarm", rep, "language", env=clean_env(**{var: "it"}))
        check(f"M8: {var}=it sets the language where there is no LANGUAGE", rc == 0 and current_it in out, out)
        rc, out = py(r / "swarmer" / "engine" / "swarmer.py", "--swarm", r / "swarmer", "language",
                     env=clean_env(**{var: "it"}))
        check(f"M8: {var}=it does not win over LANGUAGE (en)", rc == 0 and current_it not in out
              and EN["cli_language_current"].split("{")[0] in out, out)
    # B1: the variable never renames: an it installation with SWARMER_LANGUAGE=en keeps sciame-* and stays aligned
    ri = base / "m8_install_it"
    ri.mkdir()
    rc, out = py(ENGINE, "install", "--from", SOURCE, "--root", ri, "--language", "it",
                 env=clean_env(SWARMER_LANGUAGE="en"))
    agents = names(ri / ".claude" / "agents")
    check("M8 (B1): SWARMER_LANGUAGE=en install --language it writes sciame-* agents",
          rc == 0 and agents and all(n.startswith("sciame-") for n in agents), out)
    eng = ri / "sciame" / "engine" / "swarmer.py"
    rc, out = py(eng, "--swarm", ri / "sciame", "check", env=clean_env(SWARMER_LANGUAGE="en"))
    check("M8 (B1): and check is aligned with the variable still set", rc == 0 and aligned(out), out)
    before = tree(ri)
    rc, out = py(eng, "--swarm", ri / "sciame", "regenerate", env=clean_env(SCIAME_LINGUA="en"))
    check("M8 (B1): SCIAME_LINGUA=en regenerate renames nothing", rc == 0 and tree(ri) == before,
          sorted(set(tree(ri)) ^ set(before))[:6] or out)
    t = json.loads((rep / "i18n" / "it.json").read_text(encoding="utf-8"))
    for label, change in (("an alias equal to another canonical", {"check": ["verify"]}),
                          ("the same alias for two commands", {"regenerate": ["controlla"]}),
                          ("an option alias equal to another canonical option", None)):
        tt = json.loads(json.dumps(t))
        if change:
            tt["commands"].update(change)
        else:
            tt["options"]["--folder"] = ["--local"]
        (rep / "i18n" / "it.json").write_text(json.dumps(tt, ensure_ascii=False), encoding="utf-8")
        rc, out = py(rep / "engine" / "swarmer.py", "--swarm", rep, "verify")
        check(f"M9: {label} (injected in a copy of it.json) makes verify fail, without a traceback",
              rc == 1 and "Traceback" not in out and ("the canonical name of another" in out or "is used for" in out),
              out)
    (rep / "i18n" / "it.json").write_text(json.dumps(t, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def unknown_config_b2(base: Path):
    """B2: a 4.0 config.json with a key the schema does not know (the 4.0 read a free dictionary) does not stop the
    migration: the key is kept, with a warning; a configuration that cannot be read stops update before any write."""
    if not OLD_SH.is_file():
        skip("B2", "tests/fixtures/sciame-4.0.sh is not here", 4)   # S5.4 (D2): the 4 checks of the block, counted
        return
    r = project40(base, "b2")
    cp = r / ".sciame" / "config.json"
    cfg = json.loads(cp.read_text(encoding="utf-8"))
    shutil.copytree(r, base / "b2_bad", symlinks=True)
    cp.write_text(json.dumps(dict(cfg, nota="mia"), ensure_ascii=False) + "\n", encoding="utf-8")
    before = cp.read_bytes()
    rc, out = update5(r)
    s = r / "sciame"
    check("B2: update of a 4.0 with a key more in config.json completes, with a warning",
          rc == 0 and "nota" in out and not (s / C.MIGRATING).exists() and (s / "LANGUAGE").is_file()
          and not any((s / n).exists() for n in C.STATE_NAMES.values()), out)
    check("B2: the configuration stays byte for byte, the key kept", cp.read_bytes() == before)
    rc, out = bash(s / "swarmer.sh", "check", cwd=r)
    check("B2: check aligned after the update", rc == 0 and aligned(out), out)
    rb = base / "b2_bad"
    cb = rb / ".sciame" / "config.json"
    cb.write_text(json.dumps(dict(cfg, folder="sciame"), ensure_ascii=False) + "\n", encoding="utf-8")
    snap = tree(rb)
    rc, out = update5(rb)
    check("B2: a configuration that cannot be read (cartella and folder) stops update with the tree byte for byte",
          rc == 1 and tree(rb) == snap, sorted(set(tree(rb)) ^ set(snap))[:6] or out)


def italian_messages_c3(base: Path):
    """C3: an Italian installation says in Italian what the 4.0 said in Italian (bash, models, the commands it
    suggests, the prefix of the errors of the first update)."""
    r = base / "c3_it"
    install5(r, "--language", "it")
    sh = r / "sciame" / "sciame.sh"
    rc, out = bash(sh, "modelli", cwd=r)
    check("C3: models with no assignment, in Italian (cli_models_none)", rc == 0 and IT["cli_models_none"] in out, out)
    rc, out = bash(sh, "installa", "--pippo", cwd=r)
    want = IT["sh_unknown_option"].format(command="installa", option="--pippo")
    check("C3: bash: an unknown option of installa in Italian, with the name typed", rc == 1 and want in out, out)
    rc, out = bash(sh, "installa", "--cartella", cwd=r)
    check("C3: bash: an option without its value in Italian", rc == 1
          and IT["sh_needs_value"].format(option="--cartella") in out, out)
    rc, out = bash(sh, "-C", cwd=r)
    check("C3: bash: -C without a folder in Italian", rc == 1 and IT["sh_needs_folder"] in out, out)
    if not OLD_SH.is_file():
        skip("C3 (4.0)", "tests/fixtures/sciame-4.0.sh is not here", 2)   # S5.4 (D2): the 2 checks of the block, counted
        return
    r4 = base / "c3_40"
    rc, out = install40(r4)
    broken = r4 / "sciame" / "locale" / "traduzioni" / "it" / "garante.json"
    broken.parent.mkdir(parents=True)
    broken.write_text("{ not json\n", encoding="utf-8")
    rc, out = update5(r4)
    check("C3: the first update of an Italian 4.0: the error has the prefix of the installation (sciame: )",
          rc == 1 and IT["cli_prefix"] + str(broken) in out and EN["cli_prefix"] not in out, out)
    broken.unlink()
    rc, out = update5(r4)
    check("C3: cli_migrated suggests the command of the installation (sciame.sh istruzioni)",
          rc == 0 and "bash sciame/sciame.sh istruzioni" in out, out)


def convening_m10(base: Path):
    """M10: the 4.0 fan-out of the fixtures, half way through f1, carried to f5 by 5.0 in the Italian dialect."""
    src = FIXTURES / "convening-4.0"
    if not src.is_dir():
        skip("M10", "tests/fixtures/convening-4.0/ is not here", 9)   # S5.4 (D2): the 9 checks of the block, counted
        return
    work = base / "m10"
    for p in sorted(src.rglob("*")):
        q = work / p.relative_to(src)
        if p.is_dir():
            q.mkdir(parents=True, exist_ok=True)
        else:
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_text(p.read_text(encoding="utf-8").replace("@FIXTURE_ROOT@", str(work)), encoding="utf-8")
    c = next(p for p in work.iterdir() if p.is_dir() and not p.name.startswith("."))
    r = base / "m10_install"
    install5(r, "--language", "it")
    conv = r / "sciame" / "convoca.py"
    rc, out = py(conv, "stato", c)
    check("M10: 5.0 reads the 4.0 manifest (stato)", rc == 0 and "f0" in out
          and IT["convene"]["status_approved"].format(phase="f0").strip() in out, out)
    rc, out = py(conv, "cancello", c, "f1", "--note", "x")
    check("M10: gate f1 refused while agente-2 has not delivered", rc == 1 and "agente-2" in out, out)
    (c / "f1" / "agente-2" / "CONSEGNA.md").write_text("FATTO\nconsegna della fetta 2\n", encoding="utf-8")
    rc, out = py(conv, "cancello", c, "f1", "--note", "x")
    check("M10: gate f1 with the two deliverables", rc == 0, out)
    (c / "f5").mkdir(exist_ok=True)
    (c / "f5" / "CHIUSURA.md").write_text("Esito: chiuso\n", encoding="utf-8")
    rc, out = py(conv, "sigilla", c, c / "f5" / "CHIUSURA.md")
    check("M10: seal in the Italian dialect (SIGILLI.jsonl, key «ora»)", rc == 0 and (c / "SIGILLI.jsonl").is_file()
          and '"ora"' in (c / "SIGILLI.jsonl").read_text(), out)
    rc, out = py(conv, "seleziona", c, "H-001")
    check("M10: select is refused for a fan-out (no f2)", rc != 0, out)
    rc, out = py(conv, "cancello", c, "f5", "--note", "fine")
    check("M10: gate f5 of a 4.0 convening", rc == 0, out)
    g = json.loads((c / "GATE_f5.json").read_text())
    check("M10: the gate is written in the Italian dialect", "impronte" in g and "fase" in g, g)
    m = json.loads((c / "MANIFESTO.json").read_text())
    check("M10: the manifest stays Italian", m.get("strategia") == "ventaglio" and not (c / "MANIFEST.json").exists(), m)
    rc, out = py(conv, "stato", c)
    check("M10: stato after f5 (a fan-out lists f0 and f1)", rc == 0 and IT["convene"]["status_approved"].format(phase="f1").strip() in out, out)


# --- K.4: the English public database and the local translations ---

CALIBRATOR = {"en": {"name": "Calibrator", "short": "calibrates the instruments and states the uncertainty.",
                     "keywords": ["calibration", "uncertainty"],
                     "body": "**Mission.** Calibrate the instruments and state the uncertainty of every reading.\n"},
              "it": {"name": "Calibratore pubblico", "short": "tara gli strumenti e dichiara l'incertezza.",
                     "keywords": ["taratura", "incertezza"],
                     "body": "**Missione.** Tarare gli strumenti e dichiarare l'incertezza di ogni lettura.\n"}}


def source_with(base: Path, name: str, langs: list[str]) -> Path:
    """A copy of the repository whose database has the entry «calibratore» with the texts in `langs`."""
    src = base / name
    if not src.exists():
        shutil.copytree(SOURCE, src, ignore=COPY_IGNORE)
    p = src / "db" / "professionals.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    e = next((v for v in d["entries"] if v["id"] == "calibratore"), None)
    if e is None:
        e = {"id": "calibratore", "type": "professional", "parent": None, "core": "experiments", "version": "5.0",
             "status": "active", "texts": {}}
        d["entries"].append(e)
    e["texts"] = {l: CALIBRATOR[l] for l in langs}
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return src


def translations_k4(base: Path):
    """K.4: (a) propose of an entry without English is refused, and the CI refuses it; (b) a public database with an
    English-only entry installed in Italian: generation succeeds, the agent carries translation-pending: it; (c)
    translate registers, regenerates, removes the sign, and an update does not lose the translation (the public one
    wins only over an unmodified local one); (d) the local translation enters neither swarmer.sh nor verify
    --publication."""
    src = source_with(base, "k4_src", ["en"])
    eng = src / "engine" / "swarmer.py"
    root = base / "k4_project"
    root.mkdir()
    rc, out = py(eng, "install", "--from", src, "--root", root, "--language", "it")
    s = root / "sciame"
    agent = root / ".claude" / "agents" / "sciame-calibratore.md"
    head = agent.read_text(encoding="utf-8")[:900] if agent.is_file() else ""
    cat = json.loads((s / "catalog.json").read_text(encoding="utf-8")) if (s / "catalog.json").is_file() else {}
    check("K.4b: an English-only entry installed in Italian: the generation succeeds", rc == 0 and agent.is_file(), out)
    check("K.4b: the agent is generated from the English text with translation-pending: it",
          f"{C.TRANSLATION_PENDING}: it -->" in head and "Calibrator:" in head, head)
    check("K.4b: the catalog lists the entries waiting for a translation", cat.get("translation_pending") == ["calibratore"]
          and any(r["id"] == "calibratore" and r.get("translation_pending") == "it" for r in cat.get("roles", [])),
          cat.get("translation_pending"))
    rc, out = py(eng, "--swarm", s, "check")
    check("K.4b: check lists the pending translations and does not fail",
          rc == 0 and text_part(IT["cli_translation_pending"]) in out and "calibratore" in out and aligned(out), out)
    rc, out = py(s / "convoca.py", "prepara", "--nome", "k4", "--strategia", "singolo", "--profilo", "generale",
                 "--domanda", "tarare il sensore", "--ruoli", "calibratore")
    check("K.4b: a convening with the role says that its translation is pending",
          rc == 0 and text_part(IT["convene"]["translation_pending"]) in out and "sciame-calibratore" in out, out)
    # (c) translate, with the Italian keys of the file
    tr = base / "k4_translation.json"
    tr.write_text(json.dumps({"sigla": "calibratore", "nome": "Calibratore locale", "breve": CALIBRATOR["it"]["short"],
                              "parole": CALIBRATOR["it"]["keywords"], "corpo": CALIBRATOR["it"]["body"]},
                             ensure_ascii=False), encoding="utf-8")
    bad = base / "k4_bad.json"
    bad.write_text(json.dumps({"nome": "Calibratore", "breve": "x", "parole": ["x"], "corpo": "# a heading\n"}))
    rc, out = py(eng, "--swarm", s, "traduci", "calibratore", bad)
    check("K.4c: an invalid translation is refused (the rules of the cards)", rc == 1 and not (s / "locale" / "traduzioni").exists(), out)
    rc, out = py(eng, "--swarm", s, "traduci", "calibratore", tr)
    over = s / "locale" / "traduzioni" / "it" / "calibratore.json"
    head = agent.read_text(encoding="utf-8")[:900]
    check("K.4c: translate registers the translation in <swarm>/locale/traduzioni/it/<id>.json",
          rc == 0 and over.is_file() and text_part(IT["cli_translated"]) in out, out)
    check("K.4c: translate regenerates the agent and removes the sign",
          C.TRANSLATION_PENDING not in head and "Calibratore locale:" in head, head)
    cat = json.loads((s / "catalog.json").read_text(encoding="utf-8"))
    rc, out = py(eng, "--swarm", s, "check")
    check("K.4c: catalog and check have nothing pending any more", cat.get("translation_pending") == [] and rc == 0
          and text_part(IT["cli_translation_pending"]) not in out, out)
    before_over, before_agent = over.read_bytes(), agent.read_bytes()
    rc, out = py(eng, "update", "--from", src, "--root", root)
    check("K.4c: an update does not lose the translation", rc == 0 and over.read_bytes() == before_over
          and agent.read_bytes() == before_agent, out)
    src2 = source_with(base, "k4_src", ["en", "it"])
    rc, out = py(eng, "update", "--from", src2, "--root", root)
    check("K.4c: the public translation arriving later wins over an unmodified local one",
          rc == 0 and "Calibratore pubblico:" in agent.read_text(encoding="utf-8")[:900] and over.is_file(), out)
    # built here, so that this file (distributed with swarmer.sh) does not contain it
    touched = " ".join(["Calibratore", "ritoccato", "a", "mano"])
    over.write_text(over.read_text(encoding="utf-8").replace("Calibratore locale", touched), encoding="utf-8")
    rc, out = py(eng, "--swarm", s, "regenerate")
    rc2, out2 = py(eng, "update", "--from", src2, "--root", root)
    check("K.4c: a local translation modified by hand wins over the public one, also after an update",
          rc == 0 and rc2 == 0 and f"{touched}:" in agent.read_text(encoding="utf-8")[:900], (out, out2))
    # (d) neither swarmer.sh nor verify --publication
    built = base / "k4_built.sh"
    rc, out = py(eng, "--swarm", s, "build", "--output", built)
    text = built.read_text(encoding="utf-8") if built.is_file() else ""
    sha = json.loads(over.read_text(encoding="utf-8"))["sha256_scritto"]
    check("K.4d: the local translation does not enter swarmer.sh", rc == 0 and text and touched not in text
          and sha not in text and touched not in (s / "swarmer.sh").read_text(encoding="utf-8"), out)
    rc, out = py(eng, "--swarm", s, "verify", "--publication")
    check("K.4d: verify --publication does not take the local translation as public material",
          "traduzioni" not in out and "calibratore.json" not in out, out)
    repo = base / "k4_repo"
    shutil.copytree(SOURCE, repo, ignore=COPY_IGNORE)
    loc = S.fixed_local(repo, "en")   # TMIG: an Italian installation has it already, as locale/
    over_repo = S.find_project_file(loc, "translations", "en", repo) / "it" / "logician.json"
    over_repo.parent.mkdir(parents=True)
    over_repo.write_text(over.read_text(encoding="utf-8"), encoding="utf-8")
    rc, out = py(repo / "engine" / "swarmer.py", "--swarm", repo, "verify", "--publication")
    rc2, out2 = py(repo / "engine" / "swarmer.py", "--swarm", repo, "build", "--output", base / "k4_repo.sh")
    check("K.4d: in the repository a local translation is a folder that must not be published, and build leaves it out",
          rc == 1 and f"{loc.name}: must not be in the tree to publish" in out and rc2 == 0
          and touched not in (base / "k4_repo.sh").read_text(encoding="utf-8"), (out, out2))
    # (a) an entry approved in Italian only stays local: propose refuses it until translate --language en
    entry = base / "k4_entry.json"
    entry.write_text(json.dumps({"sigla": "misuratore", "tipo": "professionista", "nucleo": "sperimentale",
                                 "testi": {"it": {"nome": "Misuratore", "breve": "misura.", "parole": ["misura"],
                                                  "corpo": "**Missione.** Misurare.\n"}}}, ensure_ascii=False))
    rc, out = py(eng, "--swarm", s, "approva", entry, "--senza-sciame-sh")
    check("K.1: a local approve in Italian only is accepted, and says the entry stays local",
          rc == 0 and text_part(IT["cli_local_until_english"]) in out, out)
    props = s / "proposte"
    rc, out = py(eng, "--swarm", s, "proponi", "misuratore")
    check("K.4a: propose of an entry without English is refused", rc == 1 and text_part(IT["cli_needs_english"]) in out
          and not list(props.glob("PR-*")), out)
    en = base / "k4_en.json"
    en.write_text(json.dumps({"name": "Measurer", "short": "measures.", "keywords": ["measurement"],
                              "body": "**Mission.** Measure.\n"}))
    rc, out = py(eng, "--swarm", s, "traduci", "misuratore", en, "--lingua", "en")
    prop = json.loads((props / "misuratore.json").read_text(encoding="utf-8"))
    check("K.1: translate --language en adds the English texts to the database and to the proposal",
          rc == 0 and prop.get("texts", {}).get("en", {}).get("name") == "Measurer"
          and not (s / "locale" / "traduzioni" / "en").exists(), out)
    rc, out = py(eng, "--swarm", s, "proponi", "misuratore", "--lingua", "it")
    pr = (props / "PR-misuratore.md").read_text(encoding="utf-8") if (props / "PR-misuratore.md").is_file() else ""
    en_tpl = (SOURCE / "docs" / "en" / "_PR_PROPOSAL.md").read_text(encoding="utf-8").split("{entries}")[0]
    check("K.1: with English the proposal is accepted, and its text is English whatever the language",
          rc == 0 and pr.startswith(en_tpl) and "Measurer" in pr, (out, pr[:300]))
    # the CI: a public database with an entry without English is refused
    d = json.loads((repo / "db" / "professionals.json").read_text(encoding="utf-8"))
    d["entries"].append({"id": "only-it", "type": "professional", "parent": None, "core": "experiments",
                         "version": "5.0", "status": "active", "texts": {"it": CALIBRATOR["it"]}})
    (repo / "db" / "professionals.json").write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    rc, out = py(repo / "engine" / "professionals.py", "validate", repo / "db")
    rc2, out2 = py(repo / "engine" / "swarmer.py", "--swarm", repo, "verify")
    check("K.1: the CI refuses a public entry without English (validate and verify)",
          rc == 1 and rc2 == 1 and "only-it" in out and "«en»" in out2, (out, out2[:400]))


# --- I.5: the Italian words in the code ---
WORDS = ["della", "delle", "degli", "dello", "nella", "nelle", "nello", "sono", "questo", "questa", "perché", "anche",
         "quando", "oppure", "deve", "viene", "ogni", "già", "più", "cioè", "senza", "alla", "alle", "agli", "sulla",
         "dalla", "manca", "mancano", "errore", "giuria", "convocazione", "consegna", "cartella", "voto", "esito",
         "sigillo", "scheda", "schede", "fabbrica", "radice", "motore", "lingua", "prove", "aggiorna", "installa"]
# a word that is part of a file name (giuria.json, motore/) or of an argument (lingua=) is a 4.0 name, not prose
# the Italian names of the commands and options (installa, prove, …) are aliases: data, not prose
ALIASES = {a.lstrip("-") for sec in ("commands", "options") for v in IT.get(sec, {}).values()
           for a in ([v] if isinstance(v, str) else v)}
WORD_RE = re.compile(r"(?i)(?<![\w/.-])(" + "|".join(re.escape(w) for w in WORDS if w not in ALIASES)
                     + r")(?![\w/=-])(?!\.\w)")
EXEMPT = ("engine/compat.py", "i18n/it.json", "docs/it/", "skills/sciame-installa/", "tests/fixtures/", "db/",
          ".github/PULL_REQUEST_TEMPLATE/nuova_lingua.md", ".github/PULL_REQUEST_TEMPLATE/nuovo_professionista.md",
          ".github/ISSUE_TEMPLATE/professional_request.yml",   # bilingual, as in 4.0
          "swarmer.sh", "sciame.sh", "LICENSE")


def italian_hits(rel: str, text: str) -> list[str]:
    if rel == "engine/head.sh":   # the generated block is exempt
        text = re.sub(r"# @aliases-begin\n.*?# @aliases-end\n", "", text, flags=re.S)
    if rel.startswith("tests/") and rel.endswith(".py"):
        # in the batteries only comments, docstrings and names count: the strings are test data
        out = []
        try:
            toks = list(tokenize.generate_tokens(io.StringIO(text).readline))
        except (tokenize.TokenError, SyntaxError):
            toks = []
        prev = None
        for t in toks:
            doc = t.type == tokenize.STRING and (prev is None or prev in (tokenize.INDENT, tokenize.NEWLINE,
                                                                          tokenize.DEDENT))
            if t.type in (tokenize.COMMENT, tokenize.NAME) or doc:
                for m in WORD_RE.finditer(t.string):
                    if not m.group(1).isupper():
                        out.append(f"{rel}:{t.start[0]}: «{m.group(1)}»")
            if t.type not in (tokenize.COMMENT, tokenize.NL):
                prev = t.type
        return out
    hits = []
    for n, line in enumerate(text.splitlines(), 1):
        if not rel.endswith((".py", ".sh", ".json")):
            line = re.sub(r"`[^`]*`", "", line)   # in prose, a code span quotes a name (an Italian line or file): data
        for m in WORD_RE.finditer(line):
            if not m.group(1).isupper():
                hits.append(f"{rel}:{n}: «{m.group(1)}»")
    return hits


def italian_words():
    files = []
    installed_it = set(C.FILE_NAMES["it"].values()) | {"catalog.json"} if (SOURCE / "ROOT").is_file() else set()
    for p in sorted(SOURCE.rglob("*")):
        rel = p.relative_to(SOURCE).as_posix()
        if not p.is_file() or ".git/" in rel or "__pycache__" in rel or rel.startswith(("_work", "_lavoro")):
            continue
        if installed_it and rel.split("/")[0] in installed_it:   # TMIG: the documents and folders of an Italian installation
            continue
        if rel.startswith(EXEMPT) or rel.endswith(".it.md") or rel == "UPSTREAM" \
                or re.match(r"extensions/[^/]+/(docs/it/|i18n/it\.json$)", rel):   # an extension's Italian material
            continue
        if p.suffix not in (".py", ".sh", ".json", ".md", ".txt", ".yml", ".yaml", "") or p.name.startswith(".") and \
                p.name != ".gitignore":
            continue
        files.append((rel, p))
    hits = []
    for rel, p in files:
        try:
            hits += italian_hits(rel, p.read_text(encoding="utf-8"))
        except UnicodeDecodeError:
            continue
    check(f"I.5: no frequent Italian word in the code and the English material ({len(files)} files)", not hits,
          "; ".join(hits[:15]))


# --- 6.0: the migration from 5.x and the way back (engine/migrate.py) ---
OLD5 = FIXTURES / "swarmer-5.0.sh"
FIVE = "claude,codex,antigravity,gemini,agents"
CARD = "# Cards\n\n### 1. Mine — `{}`\n\n- **In short:** of the project.\n\nCARD-OF-THE-PROJECT.\n"
OWN_AGENT = "---\nname: x\ndescription: mine\n---\nAGENT-OF-THE-PROJECT\n"


def snap(root: Path, times: bool = False) -> dict:
    """Every file, folder and link under root: bytes and modes, and with `times` the inode and the time of writing."""
    import hashlib
    out = {}
    for top, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for n in dirs + files:
            q = Path(top) / n
            st = os.lstat(q)
            if q.is_symlink():
                v = "->" + os.readlink(q)
            elif q.is_dir():
                v = "dir"
            else:
                v = hashlib.sha256(q.read_bytes()).hexdigest() + (f" {st.st_ino} {st.st_mtime_ns}" if times else "")
            out[q.relative_to(root).as_posix()] = (v, st.st_mode & 0o777)
    return out


def moved(a: dict, b: dict) -> list:
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def up(root: Path, *extra):
    return py(ENGINE, "update", "--from", SOURCE, "--root", root, *extra)


def back(root: Path, *extra):
    return py(ENGINE, "restore", "--from", SOURCE, "--root", root, *extra)


class Old:
    """5.0 installations, made once per language with the real 5.0 bundle and copied."""

    def __init__(self, base: Path):
        self.base, self.made = base, {}

    def __call__(self, name: str, lang: str = "en") -> Path:
        if lang not in self.made:
            r = self.base / f"old5_{lang}"
            r.mkdir()
            rc, out = bash(OLD5, "-C", r, "install", "--language", lang, "--instructions")
            assert rc == 0, out
            self.made[lang] = r
        shutil.copytree(self.made[lang], self.base / name, symlinks=True)
        return self.base / name


def edit_json(p: Path, f) -> None:
    d = json.loads(p.read_text(encoding="utf-8"))
    f(d)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def put_file(root: Path, rel: str, text: str) -> Path:
    q = root / rel
    q.parent.mkdir(parents=True, exist_ok=True)
    q.write_text(text, encoding="utf-8")
    return q


def flip_round_trip(old: Old):
    for lang, folder in (("en", "swarmer"), ("it", "sciame")):
        r = old(f"f_rt_{lang}", lang)
        tag = f"[{lang}]"
        own = {"id": "voce-mia", "type": "professional", "parent": None, "core": "critico", "version": "5.0", "status": "active",
               "texts": {l: {"name": "Mine", "short": "mine.", "keywords": ["mine"], "body": "**Mission.** Mine.\n"}
                         for l in ("en", "it")}}
        sub = dict(own, id="voce-figlia", type="subprofessional", parent="statistico", core="sperimentale")
        edit_json(r / folder / "db/professionals.json", lambda d: d["entries"].extend([own, sub]))
        put_file(r, folder + "/local/note.txt" if lang == "en" else folder + "/locale/nota.txt", "mine\n")
        pre = "swarmer" if lang == "en" else "sciame"
        edited = r / ".claude/agents" / f"{pre}-logico.md"
        edited.write_text(edited.read_text(encoding="utf-8") + "a line of the project\n", encoding="utf-8")
        t0 = snap(r)
        rc, out = up(r, "--dry-run")
        check(f"6.0 {tag} update --dry-run: rc 0, the plan, 0 files", rc == 0 and snap(r) == t0
              and f"removed: .claude/agents/{pre}-arbitro.md" in out and f"added: .claude/agents/{pre}-arbiter.md" in out, out[-500:])
        rc, out = up(r, *(["--targets", FIVE] if lang == "en" else []))
        t1 = snap(r)
        names60 = names(r / ".claude/agents")
        check(f"6.0 {tag} update from 5.0: rc 0, English ids, no 5.x agent left", rc == 0 and f"{pre}-arbiter.md" in names60
              and not {f"{pre}-{x}.md" for x in NOW} & names60, out)
        T = EN if lang == "en" else IT
        check(f"6.0 {tag} the notice names 99 roles, 7 cores and the command that goes back", T["flip_done"].format(
            n=99, m=7, command="bash swarmer/swarmer.sh restore" if lang == "en" else "bash sciame/sciame.sh ripristina") in out, out)
        check(f"M8 {tag} a generated file changed by hand is listed", f".claude/agents/{pre}-logico.md" in out, out)
        db = json.loads((r / folder / "db/professionals.json").read_text(encoding="utf-8"))["entries"]
        cores = {c["id"] for c in json.loads((r / folder / "db/cores.json").read_text(encoding="utf-8"))["cores"]}
        ids = {v["id"] for v in db}
        mine = {v["id"]: (v["core"], v["parent"]) for v in db if v["id"].startswith("voce-")}
        check(f"M10 {tag} on disk every core and parent has the 6.0 id, those of the project's entries too",
              {v["core"] for v in db} <= cores and {v["parent"] for v in db} - {None} <= ids
              and mine == {"voce-mia": ("critical", None), "voce-figlia": ("experiments", "statistician")}, mine)
        point = r / f"{folder}.before-6.0"
        found = [q.relative_to(point).as_posix() for q in point.rglob("*") if q.name.lower() in (
            "claude.md", "claude.local.md", "agents.md", "gemini.md", "skill.md", ".mcp.json", "settings.json")
            or (q.is_dir() and q.name in ("agents", "skills") and q.parent.name.startswith("."))]
        modes = {q.stat().st_mode & 0o777 for q in point.rglob("*") if q.is_file()}
        check(f"M9 {tag} the restore point has 0 names a coding agent loads, folder 0700, files 0600",
              point.is_dir() and not found and modes == {0o600} and point.stat().st_mode & 0o777 == 0o700, (found[:5], modes))
        before = snap(r, times=True)
        rc, out = up(r)
        check(f"6.0 {tag} a second update writes 0 files", rc == 0 and snap(r, times=True) == before,
              moved(snap(r, times=True), before)[:6] or out)
        rc, out = py(r / folder / "engine/swarmer.py", "--swarm", r / folder, "check")
        check(f"6.0 {tag} check: aligned", rc == 0 and aligned(out), out)
        rc, out = back(r, "--dry-run")
        check(f"6.0 {tag} restore --dry-run: rc 0, 0 files", rc == 0 and snap(r) == t1, out[-300:])
        rc, out = bash(r / folder / "swarmer.sh", "restore")
        check(f"J4 {tag} restore from the installed swarmer.sh: T = T0, bytes, modes and folders", rc == 0 and snap(r) == t0,
              (out, moved(snap(r), t0)[:6]))
        rc, out = back(r)
        check(f"6.0 {tag} a second restore: nothing to restore, 0 files", rc == 1 and snap(r) == t0
              and text_part(T["restore_nothing"]) in out, out)


def refused(name: str, r: Path, *texts, run=up, extra=()):
    """The command refuses with every text of `texts`, and changes nothing."""
    before = snap(r)
    rc, out = run(r, *extra)
    after = snap(r)
    check(name + ": refused by name, 0 files", rc == 1 and after == before and all(x in out for x in texts),
          (rc, moved(before, after)[:5], out[-600:]))
    return out


def flip_refusals(old: Old, base: Path):
    r = old("f_k1")
    kept = [put_file(r, ".claude/agents/swarmer-arbitro.md", OWN_AGENT), put_file(r, ".claude/agents/sciame-logico.md", OWN_AGENT)]
    put_file(r, "swarmer/local/AGENTS.md", CARD.format("swarmer-architetto"))   # 5.0 generates the two overrides
    py(r / "swarmer/engine/swarmer.py", "--swarm", r / "swarmer", "regenerate")
    put_file(r, ".claude/agents/swarmer-planner.md", OWN_AGENT)
    put_file(r, "swarmer/local/AGENTS.md", CARD.format("swarmer-critico-dati") + CARD.format("swarmer-architetto")[9:]
             + CARD.format("swarmer-developer")[9:])
    want = ("«swarmer-arbiter»", "«sciame-logician»", ".claude/agents/swarmer-planner.md", "«planner-local»", "«swarmer-architect»",
            "«developer-local»")
    refused("K1, M7, M9 every file and card named by a former or a new id, all together", r, *want)
    refused("K1 update --dry-run", r, *want, extra=["--dry-run"])
    kept = [q.rename(q.with_name(n)) for q, n in zip(kept, ("swarmer-arbiter.md", "sciame-logician.md"))]
    (r / ".claude/agents/swarmer-planner.md").rename(r / ".claude/agents/swarmer-planner-local.md")
    put_file(r, "swarmer/local/AGENTS.md", CARD.format("swarmer-architect") + CARD.format("swarmer-developer")[9:])
    refused("M9 a renamed card is an override, one with a new id that 5.x did not know is not", r, "«developer-local»")
    put_file(r, "swarmer/local/AGENTS.md", CARD.format("swarmer-architect"))
    rc, out = up(r)
    check("R-1 renamed as printed, the files and the card are the overrides of the new ids", rc == 0 and out.count("«architect»") == 1
          and out.count("«arbiter»") == 1 and all(q.read_text(encoding="utf-8") == OWN_AGENT for q in kept)
          and not (r / ".claude/agents/swarmer-logician.md").exists()
          and "CARD-OF-THE-PROJECT" in (r / ".claude/agents/swarmer-architect.md").read_text(encoding="utf-8"), out)
    put_file(r, ".claude/agents/swarmer-creativo.md", OWN_AGENT)
    refused("K1 regenerate on 6.0 stops at an agent file named by a 5.x id", r, "«swarmer-creative»",
            run=lambda q: py(q / "swarmer/engine/swarmer.py", "--swarm", q / "swarmer", "regenerate"))
    refused("K1 and so does models, before it writes config.json", r, "«swarmer-creative»",
            run=lambda q: py(q / "swarmer/engine/swarmer.py", "--swarm", q / "swarmer", "models", "arbiter=opus"))
    # links
    canary = put_file(base, "canary.txt", "CANARY-OUTSIDE\n")
    for label, make in (("CLAUDE.md", lambda q: ((q / "CLAUDE.md").unlink(), (q / "CLAUDE.md").symlink_to(canary))),
                        (".claude/agents/swarmer-mine.md", lambda q: (q / ".claude/agents/swarmer-mine.md").symlink_to(canary)),
                        (".claude/skills/swarmer-full", lambda q: (shutil.rmtree(q / ".claude/skills/swarmer-full"),
                                                                    (q / ".claude/skills/swarmer-full").symlink_to(base))),
                        ("swarmer/local", lambda q: (shutil.rmtree(q / "swarmer/local"), (base / "empty").mkdir(exist_ok=True),
                                                     (q / "swarmer/local").symlink_to(base / "empty")))):
        r = old("f_link_" + re.sub(r"\W", "_", label))
        make(r)
        refused(f"M12 a link at {label}", r, label)
    check("M12 nothing was written through a link", canary.read_text(encoding="utf-8") == "CANARY-OUTSIDE\n"
          and not list((base / "empty").iterdir()))
    r = base / "f_fresh_link"
    install5(r)
    shutil.rmtree(r / "swarmer/local")
    (r / "swarmer/local").symlink_to(base / "empty")
    refused("6.0 to 6.0 with swarmer/local a link to an empty folder", r, "local")
    # what another run left, or an agent made
    r = old("f_left")
    put_file(r, "swarmer.before-6.0/swarmer/engine/convene.py", "print('planted')\n")
    refused("M2 a restore point this installation did not make", r, "swarmer.before-6.0")
    shutil.rmtree(r / "swarmer.before-6.0")
    put_file(r, "swarmer/MIGRATION_6.0.json", '{"format": 1, "state": "done"}\n')
    refused("M2 a journal over a 5.x installation", r, "swarmer/MIGRATION_6.0.json")
    put_file(r, "swarmer/MIGRATION_6.0.json", '{"format": 1, "state": "started"}\n')
    refused("M3 a migration that did not finish: update names restore", r, f"-C {r} restore")   # no script of 6.0 is there
    # on 6.0, with the journal «started», every command that writes stops first
    r = base / "f_started"
    install5(r)
    put_file(r, "swarmer/MIGRATION_6.0.json", '{"format": 1, "state": "started"}\n')
    e = put_file(base, "f_started.json", json.dumps({"id": "one-more", "type": "professional", "core": "critical", "texts": {l: {
        "name": "M", "short": "m.", "keywords": ["m"], "body": "**Mission.** M.\n"} for l in ("en", "it")}}))
    c = put_file(base, "f_started.md", CARD.format("swarmer-one-more"))
    for a in (["regenerate"], ["approve", e, "--without-script"], ["import-cards", c], ["models", "arbiter=opus"], ["language", "it"],
              ["targets", "--remove", "codex"], ["instructions"], ["remove"]):
        refused(f"M3 «started»: {a[0]}", r, "bash swarmer/swarmer.sh restore",
                run=lambda q: py(q / "swarmer/engine/swarmer.py", "--swarm", q / "swarmer", *a))
    # M13: a changed file of crossroads' engine would get a .new beside owner.py
    r = old("f_m13")
    put_file(r, "swarmer/extensions/crossroads/engine/crossroads.py", "# changed by the project\n")
    refused("M13 a changed crossroads engine file", r, "swarmer/extensions/crossroads/engine/crossroads.py")
    # M4: the lock
    import fcntl
    r = old("f_lock")
    fd = os.open(r, os.O_RDONLY)
    fcntl.flock(fd, fcntl.LOCK_EX)
    refused("M4 the lock is held by another process", r, EN["flip_running"])
    os.close(fd)
    rc, out = up(r)
    check("M4 released, the update goes on", rc == 0, out)


def brief(conv: Path, where: str, agent: str, out_name: str = "DELIVERABLE.md", lang: str = "en", raw: str = "") -> Path:
    d = conv / where
    a, o = ("Agent", "Output") if lang == "en" else ("Agente", "Uscita")
    return put_file(d, "TASK.md", raw or f"# Brief\n\n- **{a}:** `{agent}`\n- **{o}:** `{d / out_name}`, two pages at most\n")


def flip_pending(old: Old, base: Path):
    import convene as V
    r = old("f_m5")
    st = r / ".swarmer"

    def conv(name, lang="en", **m):
        c = st / name
        d = {"version": "5.0", "name": name, "strategy": "classic", "created": "2026-11-20T10:00:00+01:00", "profile": "code",
             "question": "q", "selected": [], "radical": None, "f1": {"arbitro": {"folder": str(c / "f1/a")}}}
        d.update(m)
        put_file(c, "MANIFEST.json" if lang == "en" else "MANIFESTO.json",
                 json.dumps(d if lang == "en" else C.to_dialect(d, C.MANIFEST_SCHEMA, "it")))
        return c

    def gate(c, label, **k):
        V._FP.clear()
        g = {"phase": label, "time": "2026-11-20T11:00:00+01:00", "notes": "x", "rules": 1, "not_delivered": [],
             "fingerprints": V.fingerprints(V.Convening.load(c), label, 1)}
        g.update(k)
        put_file(c, f"GATE_{label.replace('/', '_')}.json", json.dumps(g))
    want = []
    c = conv("c1-plain")
    brief(c, "f1/a", "swarmer-arbitro")
    brief(c, "f1/b", "swarmer-tester")                        # an id that does not change
    brief(c, "f1/work/copy", "swarmer-arbitro")               # not where a brief is
    want.append("c1-plain/f1/a/TASK.md")
    put_file(brief(conv("c2-delivered"), "f1/a", "swarmer-arbitro").parent, "DELIVERABLE.md", "DONE\n")
    c = conv("c3-branches")
    brief(c, "f4/H-001/09-arbitro", "swarmer-arbitro")
    put_file(c, "f3/H-001/EARLY_CLOSURE.json", "{}")
    brief(c, "f4/H-002/01-avversario", "swarmer-avversario")
    brief(c, "f4_2/H-002/01-avversario", "swarmer-avversario")
    want.append("c3-branches/f4_2/H-002/01-avversario/TASK.md")
    c = conv("c4-closed")
    brief(c, "f1/a", "swarmer-arbitro")
    put_file(c, "f5/CLOSURE.md", "Outcome: closed\n")
    gate(c, "f5", closed=True)
    for name, k, touch in (("c5-not-closed", {"closed": False}, False), ("c6-g5-broken", {"closed": True}, True)):
        c = conv(name)
        brief(c, "f1/a", "swarmer-arbitro")
        put_file(c, "f5/CLOSURE.md", "Outcome: closed\n")
        gate(c, "f5", **k)
        if touch:
            put_file(c, "f5/CLOSURE.md", "Outcome: changed after the gate\n")
        want.append(f"{name}/f1/a/TASK.md")
    for name, nd, touch in (("c7-undelivered", ["arbitro"], False), ("c8-gate-broken", ["arbitro"], True), ("c9-other-role", ["logico"], False),
                            ("c7b-undelivered", ["sciame-logico", "swarmer-arbiter"], False)):
        c = conv(name)
        t_ = brief(c, "f1/a", "swarmer-arbitro")
        gate(c, "f1", not_delivered=nd)
        if touch:
            t_.write_text(t_.read_text(encoding="utf-8") + "\nchanged after the gate\n", encoding="utf-8")
        if not name.endswith("-undelivered"):
            want.append(f"{name}/f1/a/TASK.md")
    brief(conv("ca-italian", "it"), "f1/a", "sciame-arbitro", "CONSEGNA.md", "it")
    want.append("ca-italian/f1/a/TASK.md")
    brief(conv("cb-unparsed"), "f5/01-arbitro", "", raw="# Brief\n\n- Agent: swarmer-tester\n")
    want.append("cb-unparsed/f5/01-arbitro/TASK.md")
    brief(conv("cd-record"), "f1/a", "swarmer-arbitro")
    put_file(st, "crossroads/records/U-000000000000.md",
             "KIND user\nEVIDENCE cd-record@2026-11-20T10:00:00+01:00/f1/a/TASK.md@000000000000\n")
    c = conv("ce-link")
    (c / "f1").mkdir()
    (c / "f1/a").symlink_to(st / "c1-plain/f1/a")
    want.append("ce-link/f1/a")
    out = refused("M5, R-4, M10 the pending briefs", r, EN["flip_pending"].format(n=len(want)))
    got = sorted(x.split(" ", 3)[2].split("/", 1)[1] for x in out.splitlines() if x.startswith("  .swarmer/"))
    check("M5 exactly the pending paths are listed, by the five clauses", got == sorted(want), (sorted(set(got) ^ set(want)), out))
    line = next((x for x in out.splitlines() if "/f4_2/H-002/" in x), "")
    check("M5 a branch is cleared by close-branch", line.endswith('python3 -I swarmer/convene.py close-branch .swarmer/c3-branches H-002 --reason "…"'), line)
    check("R-3 with crossroads off no line says crossroads decide", "crossroads decide" not in out and EN["flip_deliver"] in out, out)
    put_file(st, "config.json", '{"extensions": ["crossroads"]}\n')
    out = refused("R-3 with crossroads on", r, "crossroads decide")
    import shlex
    bad = []
    for x in out.splitlines():
        if " crossroads decide " in x:
            args = shlex.split(x.split(".sh crossroads ", 1)[1])
            # with the owner store of an absent fixture folder: the host's own is never looked at (K-007)
            rc, o = py(*PY.boot(base / "no-owner")[3:], ENGINE, "--swarm", SOURCE, "crossroads", *args, cwd=r)
            if rc != 0:
                bad.append(o)
        elif " close-branch " in x:
            put_file(st, "c3-branches/f3/H-002/EARLY_CLOSURE.json", "{}")
    check("R-3 crossroads takes every command as printed", not bad, bad[:2])
    out = refused("M10 a brief behind a link still waits when the others are cleared", r, "ce-link/f1/a", EN["flip_pending"].format(n=1))
    (c / "f1/a").unlink()
    keep = {k: v for k, v in snap(st).items() if k != "config.json"}
    rc, out = up(r)
    now = {k: v for k, v in snap(st).items() if k != "config.json"}
    check("M5, M16 with every brief cleared the update goes on, and no convening or record changes", rc == 0 and now == keep, (out, moved(now, keep)[:5]))
    # M6: work made on 6.0
    conv("born60", ids=2)
    brief(st / "c1-plain", "f1/later", "swarmer-arbiter")
    keep = {k: v for k, v in snap(st).items() if k != "config.json"}
    rc, out = back(r)
    now = {k: v for k, v in snap(st).items() if k != "config.json"}
    check("M6 restore names the convening born on 6.0 and the brief of an agent that is gone", rc == 0
          and EN["restore_born60"].format(path=".swarmer/born60") in out
          and EN["restore_brief"].format(path=".swarmer/c1-plain/f1/later/TASK.md") in out, out)
    check("M5 restore leaves every convening and record as it is", now == keep, moved(now, keep)[:5])


def flip_restore_refusals(old: Old, base: Path):
    ref = old("f_rr")
    up(ref)
    n = [0]

    def case(label, make, *texts, **k):
        n[0] += 1
        r = base / f"f_rr{n[0]}"
        shutil.copytree(ref, r, symlinks=True)
        make(r)
        refused(label, r, *texts, run=back, **k)
    j = "swarmer/MIGRATION_6.0.json"

    def entry(rel):
        def f(r):
            def g(d):
                e = {"old": "0" * 64, "new": None, "size": 1, "mode": 420, "state": "removed"}
                d["entries"][rel] = e
                d["before"][rel] = e["old"]
                d["removed"] = sorted(d["removed"] + [rel])
            edit_json(r / j, g)
        return f
    for rel in ("../x", "/abs", ".git/hooks/post-checkout", "swarmer/../../y"):
        case(f"M1 a journal entry {rel}", entry(rel), rel)
    point = "swarmer.before-6.0/swarmer/engine/convene.py"
    case("M1 a link in the restore point", lambda r: ((r / point).unlink(), (r / point).symlink_to("/etc/hostname")), "swarmer/engine/convene.py")
    case("M1 a second hard link in the restore point", lambda r: os.link(r / point, r / "second"), "swarmer/engine/convene.py")
    case("M1 a target folder that became a link", lambda r: ((r / ".claude/agents").rename(r / "elsewhere"),
                                                          (r / ".claude/agents").symlink_to(r / "elsewhere")), ".claude/agents")
    case("M2 one byte changed in the restore point", lambda r: (r / point).write_bytes((r / point).read_bytes() + b"#"), "swarmer/engine/convene.py")
    case("M2 a file added to the restore point", lambda r: put_file(r, "swarmer.before-6.0/swarmer/engine/more.py", "x\n"), "swarmer/engine/more.py")
    case("M2 a file missing from the restore point", lambda r: (r / point).unlink(), "swarmer/engine/convene.py")
    case("M6 an agent changed after the migration", lambda r: put_file(r, ".claude/agents/swarmer-arbiter.md", "changed\n"),
         ".claude/agents/swarmer-arbiter.md", EN["restore_changed"].split("{")[0])
    # M2: the engine files the project had changed before 6.0 come back only with --yes
    r = old("f_alt")
    q = r / "swarmer/engine/convene.py"
    q.write_text(q.read_text(encoding="utf-8") + "# of the project\n", encoding="utf-8")
    t0 = snap(r)
    up(r)
    refused("M2 an engine file changed before 6.0", r, "swarmer/engine/convene.py", EN["restore_confirm"], run=back)
    rc, out = back(r, "--yes")
    check("M2 with --yes it comes back as it was", rc == 0 and snap(r) == t0, (out, moved(snap(r), t0)[:5]))
    # M6 (interface 5): an interrupted migration is put back also over a path that is neither
    r = base / "f_third"
    shutil.copytree(ref, r, symlinks=True)
    edit_json(r / j, lambda d: d.update(state="started"))
    put_file(r, ".claude/agents/swarmer-arbiter.md", "neither\n")
    rc, out = back(r)
    check("M3 «started»: restore puts everything back, names what was neither version and saves it", rc == 0
          and ".claude/agents/swarmer-arbiter.md" in out and moved({k: v for k, v in snap(r).items() if ".saved-6.0" not in k}, snap(old.made["en"])) == []
          and [q.read_text(encoding="utf-8") for q in (r / "swarmer.saved-6.0").rglob("*") if q.is_file()] == ["neither\n"], out)


def inside(argv):
    """The command in this process: (rc, output)."""
    import contextlib
    import swarmer as W
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            W.main([str(a) for a in argv])
        return 0, out.getvalue()
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 1, out.getvalue()


def flip_owner(old: Old, base: Path):
    """M14, M15: fixture folders in place of the owner's; the real ones are never looked at."""
    import pwd
    import swarmer as W
    OWN = W.engine_owner()
    saved = OWN.AGENT, OWN.AGENT_VAR
    run = lambda r: inside(["update", "--from", SOURCE, "--root", r])
    try:
        r = old("f_owner")
        OWN.AGENT_VAR = str(base / "agentvar")
        OWN.AGENT = pwd.getpwuid(os.getuid()).pw_name
        refused("M14 under the agent's uid", r, EN["flip_owner"], run=run)
        OWN.AGENT = "nobody-here"
        git = lambda *a: subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x", *a], cwd=r, check=True,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        box = put_file(base, "agentvar/outbox/out.bundle", "# v2 git bundle\n")
        git("init", "-q")
        git("commit", "-q", "--allow-empty", "-m", "one")
        import migrate as MG
        check("M15 the outbox of another project is not this one's", MG.waiting_outbox(W, r) is None)
        put_file(base, f"agentvar/exchange/{r.name}.bundle", "x")
        refused("M15 the agent's outbox waits", r, EN["flip_outbox"], str(box), run=run)
        os.utime(box, (1, 1))
        git("commit", "-q", "--allow-empty", "-m", "two")
        git("update-ref", "-m", "swarmer import", "HEAD", "HEAD~1")
        rc, out = run(r)
        check("M15 once imported (the reflog says so) the update goes on", rc == 0, out)
    finally:
        OWN.AGENT, OWN.AGENT_VAR = saved


def every_write(old: Old, base: Path, which: str, stride: int):
    """M3: the project as a kill at the nth write leaves it, for the writes that change its state and one in `stride` of the
    others; then what the next `update` prints, run as printed, or that `update` itself when it goes on. The audit hook sees every write of Python before it happens; it cannot be
    removed, so it lives in a child process. Returns (writes, points tried, the points that fail, how each recovered)."""
    ref = old(f"f_kill_{which}")
    t0 = snap(ref)
    done = base / f"f_kill_{which}_done"
    shutil.copytree(ref, done, symlinks=True)
    up(done)
    t1 = {k: v for k, v in snap(done).items() if not k.endswith("MIGRATION_6.0.json")}
    work = ref if which == "update" else done
    result = base / f"f_kill_{which}.json"
    pid = os.fork()
    if pid:
        os.waitpid(pid, 0)
        return json.loads(result.read_text(encoding="utf-8")) if result.is_file() else [0, 0, ["the child died"], {}]
    state = {"n": 0, "busy": False, "tried": 0, "bad": [], "how": {}}
    top = str(work)
    marks = ("MIGRATION_6.0", "before-6.0", "swarmer.sh", "FACTORY.json", "VERSION", "config.json")

    def recover(n):
        k = base / f"kill_{which}_{n}"
        shutil.copytree(work, k, symlinks=True)
        rc, out = inside(["update", "--from", SOURCE, "--root", k])
        printed = re.search(r"bash \S*(?:swarmer|sciame)\.sh (?:restore|ripristina)", out)
        if rc != 0 and printed:
            how = "the printed command"
            rc, out = bash("-c", printed.group(0), cwd=k)
            ok = rc == 0 and snap(k) == t0
        else:
            how = "update again"
            now = {x: v for x, v in snap(k).items() if not x.endswith("MIGRATION_6.0.json")}
            ok = rc == 0 and now == t1
            if ok:
                rc, out2 = inside(["restore", "--from", SOURCE, "--root", k])
                ok = rc == 0 and snap(k) == t0
                out += out2
        state["how"][how] = state["how"].get(how, 0) + 1
        if not ok:
            state["bad"].append([n, out[-300:]])
        shutil.rmtree(k)

    def hook(event, args):
        if state["busy"]:
            return
        if event == "open":
            if not isinstance(args[2], int) or not args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT):
                return
            paths = [args[0]]
        elif event in ("os.rename", "os.remove", "os.mkdir", "os.rmdir", "os.chmod"):
            paths = list(args[:2]) if event == "os.rename" else [args[0]]
            if event in ("os.remove", "os.rmdir", "os.mkdir") and isinstance(args[-1], int) and args[-1] >= 0:
                paths = [os.path.join(os.readlink(f"/proc/self/fd/{args[-1]}"), str(args[0]))]
            elif event == "os.chmod" and isinstance(args[0], int):
                paths = [os.readlink(f"/proc/self/fd/{args[0]}")]
        else:
            return
        if not any(str(p).startswith(top + "/") for p in paths):
            return
        state["n"] += 1
        edge = any(os.path.basename(str(p)).startswith(m) or str(p).endswith(marks[1:2]) for p in paths for m in marks) \
            and "before-6.0/" not in str(paths[0]) and "before-6.0.partial/" not in str(paths[0])
        if edge or state["n"] % stride == 0:
            state["busy"] = True
            state["tried"] += 1
            try:
                recover(state["n"])
            finally:
                state["busy"] = False
    code = 1
    try:
        import migrate
        sys.addaudithook(hook)
        held = migrate._HELD
        migrate_lock = migrate.lock
        rc, out = inside([which, "--from", SOURCE, "--root", work])
        del held, migrate_lock
        state["busy"] = True
        if rc != 0:
            state["bad"].append(["the run itself", out[-300:]])
        result.write_text(json.dumps([state["n"], state["tried"], state["bad"], state["how"]]), encoding="utf-8")
        code = 0
    finally:
        os._exit(code)


def flip_kill(old: Old, base: Path, stride: int = 97):
    for which in ("update", "restore"):
        n, tried, bad, how = every_write(old, base, which, stride)
        print(f"     {which}: {n} writes, {tried} points tried, recovered by {how}")
        check(f"M3 {which} killed at a write: the printed command gives T0, or a rerun completes and restore gives T0", n > 300 and tried > 15
              and not bad, bad[:3])


def flip_commands(base: Path):
    """R-2, N-4, M2, J8 and the profile lanes, on a new 6.0 installation."""
    r = base / "f_new"
    rc, out = install5(r)
    s = r / "swarmer"
    e = lambda *a: py(s / "engine/swarmer.py", "--swarm", s, *a)
    fab = json.loads((s / "FACTORY.json").read_text(encoding="utf-8"))
    check("M2 FACTORY.json requires swarmer 6.0", rc == 0 and fab.get("requires") == ">=6.0", fab.get("requires"))
    cat = json.loads((s / "catalog.json").read_text(encoding="utf-8"))
    check("J8 catalog.json: former of 99 roles, former_cores of 7", len(cat.get("former", {})) == 99 and len(cat.get("former_cores", {})) == 7
          and cat["former"]["arbiter"] == ["arbitro"], (len(cat.get("former", {})), len(cat.get("former_cores", {}))))
    cards = put_file(base, "f_cards.md", CARD.format("swarmer-arbitro"))
    refused("R-2 import-cards of a card named by a former", r, "«arbiter»", run=lambda q: e("import-cards", cards))
    entry = {"id": "arbitro", "type": "professional", "core": "critical", "texts": {l: {
        "name": "Mine", "short": "mine.", "keywords": ["mine"], "body": "**Mission.** Mine.\n"} for l in ("en", "it")}}
    f = put_file(base, "f_entry.json", json.dumps(entry))
    refused("R-2 approve of an entry named by a former", r, "«arbiter»", run=lambda q: e("approve", f, "--without-script"))
    put_file(base, "f_entry.json", json.dumps(dict(entry, id="mine-too", core="critico")))
    rc, out = e("approve", f, "--without-script")
    db = {v["id"]: v for v in json.loads((s / "db/professionals.json").read_text(encoding="utf-8"))["entries"]}
    check("M10 approve takes a 5.x core and writes the 6.0 one", rc == 0 and db.get("mine-too", {}).get("core") == "critical", out)
    rc, out = e("models", "arbitro=opus", "critico=haiku", "arbiter=sonnet")
    m = json.loads((r / ".swarmer/config.json").read_text(encoding="utf-8")).get("models")
    check("N-4 models: a 5.x role and core are written with the 6.0 ids, one note each", rc == 0
          and m == {"arbiter": "sonnet", "critical": "haiku"} and out.count("«arbitro»") == 1 and out.count("«critico»") == 1, (m, out))
    tr = put_file(base, "f_tr.json", json.dumps(dict(entry["texts"]["en"], id="arbitro")))
    rc, out = e("translate", "arbitro", tr, "--language", "it")
    check("N-4 translate: the 5.x id is taken, with the note", "«arbitro»" in out and "«arbiter»" in out
          and text_part(EN["cli_unknown_role"]) not in out, out)
    rc, out = e("propose", "arbitro")
    check("N-4 propose: the 5.x id is taken, with the note", "«arbitro»" in out and "arbiter.json" in out, out)
    import generate as G
    row = "| `general` | all | {} | tester | llm | {} | {} |\n"
    for lane in range(3):
        cells = ["tester"] * 3
        cells[lane] = "arbitro"
        try:
            G.profiles(row.format(*cells), {"tester", "llm"})
            ok = False
        except C.Error as x:
            ok = ("A", "f3", "f4")[lane] in str(x)
        check(f"6.0 a profile with an empty {('A', 'f3', 'f4')[lane]} is an error", ok)


def flip_eth(old: Old):
    """J5: a project whose own generator wrote its agents (27, with another note), as in the project eth."""
    r = old("f_eth")
    note = "<!-- Generato da sciame/genera_agenti.py dalla scheda «{}» di sciame/AGENTI.md: non modificare a mano. -->"
    stems = [f"swarmer-{x}" for x in sorted(NOW)[:12]] + [f"swarmer-own-{i}" for i in range(15)]
    for x in stems:
        put_file(r, f".claude/agents/{x}.md", f"---\nname: {x}\n---\n{note.format(x)}\nof the project\n")
    put_file(r, ".swarmer/config.json", '{"project_managed": true}\n')
    out = refused("J5, K1 27 agents of the project, 12 of them named by a 5.x id", r, *[f".claude/agents/{x}.md" for x in stems[:12]])
    src = snap(SOURCE)
    renamed = 0
    for line in out.splitlines():
        hit = re.match(r"(\S+) overrides «\S+», .* rename it to «(\S+)»", line)
        if hit:
            q = r / hit.group(1)
            q.rename(q.with_name(hit.group(2) + ".md"))
            renamed += 1
    rc, out = up(r)
    mine = [q for q in (r / ".claude/agents").iterdir() if "of the project\n" in q.read_text(encoding="utf-8")]
    ids = [q.stem.split("-", 1)[1] for q in (r / ".claude/agents").iterdir()]
    twice = [x for x in ids if NOW.get(x) in ids or ids.count(x) > 1]
    check("J5 after the printed renames: 27 kept, 0 roles with two agents, 0 bytes to the source", rc == 0 and len(mine) == 27
          and renamed == 12 and not twice and snap(SOURCE) == src, (len(mine), renamed, twice, out))


def flip60(base: Path):
    if not OLD5.is_file():
        skip("6.0", "tests/fixtures/swarmer-5.0.sh is not here", FLIP_M)
        return
    n = len(results)
    old = Old(base)
    flip_round_trip(old)
    flip_refusals(old, base)
    flip_pending(old, base)
    flip_restore_refusals(old, base)
    flip_owner(old, base)
    flip_eth(old)
    flip_kill(old, base)
    flip_commands(base)
    if len(results) - n != FLIP_M:
        check("6.0 the declared count of the block", False, (len(results) - n, FLIP_M))


FLIP_M = 91   # the checks of flip60
DECLARED_M = 375   # S5.4: the M this suite declares before it runs (+6: slice 2's M3 aliases join); a different count is a FAIL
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
    with tempfile.TemporaryDirectory() as b:
        base = Path(b)
        dialects_m6()
        variables_m8_m9(base)
        convening_m10(base)
        migration(base)
        unknown_config_b2(base)
        italian_messages_c3(base)
        commands(base)
        translations_k4(base)
        flip60(base)
        italian_words()
    failed = [n for n, ok in results if not ok]
    print()
    sys.exit(declared_end(len(results) - len(failed), len(failed)))


if __name__ == "__main__":
    main()
