"""swarmer-ecc: updates (criterion 10). Detect a new upstream pin in the user's clone, diff the features and what
executes, rerun the compatibility checks, move the pin only on the user's yes, roll back.

Pins live content-addressed: <state>/pins/<commit>/{MANIFEST.tsv, PIN.json}; ACTIVE holds one commit id. Moving or
rolling back rewrites ACTIVE only; nothing is deleted, so a rollback restores the previous ACTIVE byte for byte.
The U record is printed for `crossroads decide` (the owner runs it); its SUPERSEDES names the record of the old pin.
"""
from __future__ import annotations
import os, re
from pathlib import Path
import ecc_util as U


HEX40 = re.compile(r"[0-9a-f]{40}")


class UpdateRefused(Exception):
    """A clone whose HEAD cannot be read as a 40-hex commit id: refused, naming the cause and the remedy."""


def detect_upstream(clone: Path, active_commit: str) -> dict:
    """The clone's HEAD (read as text, no git run) against the active pin. No network: the user fetches.
    f4_2 AT-035-2 (K-035-4, Q6): a reftable clone is refused naming `extensions.refstorage`, and the head must be a
    full 40-hex id that names a commit; anything else is refused, never reported as «new»."""
    from ecc_pin import git_config_keys, Store, Refused
    clone = Path(clone); g = clone / ".git"
    if not g.is_dir() or g.is_symlink():
        raise UpdateRefused(".git is not a plain folder")
    cfg = (g / "config").read_text(encoding="utf-8") if (g / "config").is_file() else ""
    if "extensions.refstorage" in git_config_keys(cfg) and not re.search(r"(?im)^\s*refstorage\s*=\s*files\s*$", cfg):
        raise UpdateRefused("extensions.refstorage: the refs are in reftable, which is not read as text; remedy: "
                            "pass the commit yourself: ecc sync --from DIR --commit C; or clone with --ref-format=files")
    head = (g / "HEAD").read_text(encoding="utf-8").strip()
    if head.startswith("ref: "):
        ref = head[5:]; p = g / ref
        if ".." in ref.split("/") or not ref.startswith("refs/"):
            raise UpdateRefused(f"HEAD names {ref!r}, not a ref under refs/")
        if p.is_file():
            head = p.read_text(encoding="utf-8").strip()
        else:
            for line in (g / "packed-refs").read_text(encoding="utf-8").splitlines() if (g / "packed-refs").is_file() else []:
                if line.endswith(" " + ref):
                    head = line.split(" ", 1)[0]
    if not HEX40.fullmatch(head):
        raise UpdateRefused(f"HEAD does not resolve to a full 40-hex commit id (found {head[:60]!r})")
    try:
        st = Store(g)
        try:
            t, _ = st.get(head)
        finally:
            st.close()
    except (Refused, OSError, ValueError) as e:
        raise UpdateRefused(f"HEAD {head} is not a readable object: {e}")
    if t != b"commit":
        raise UpdateRefused(f"HEAD {head} is a {t.decode()}, not a commit")
    # f4 C15a: packed tags with their peeled «^» line (annotated tags), and loose tags, annotated or not
    tags = set()
    pr = g / "packed-refs"
    last = None
    for line in pr.read_text(encoding="utf-8").splitlines() if pr.is_file() else []:
        if line.startswith("#"):
            continue
        if line.startswith("^"):
            if last and line[1:].strip() == head:
                tags.add(last)
            continue
        s, r = line.split(" ", 1); last = r[10:] if r.startswith("refs/tags/") else None
        if last and s == head:
            tags.add(last)
    td = g / "refs" / "tags"
    if td.is_dir():
        from ecc_pin import Store
        store = None
        for f in sorted(td.rglob("*")):
            if not f.is_file():
                continue
            s = f.read_text(encoding="utf-8").strip(); name = f.relative_to(td).as_posix()
            if s == head:
                tags.add(name); continue
            try:
                store = store or Store(g); t, body = store.get(s)
                if t == b"tag" and body.split(b"\n", 1)[0] == b"object " + head.encode():
                    tags.add(name)
            except Exception:
                pass
    tags = sorted(tags)
    return {"head": head, "active": active_commit, "new": head != active_commit, "tags_at_head": tags}


def diff(feats_a: list[dict], feats_b: list[dict]) -> dict:
    a = {f["item"]: f for f in feats_a}; b = {f["item"]: f for f in feats_b}
    added = sorted(set(b) - set(a)); removed = sorted(set(a) - set(b))
    # f4_2 C35 (K-035-4): a removed and an added item with the same sha256 is a rename, reported with both families
    by_sha = {}
    for i in removed:
        if a[i].get("sha256"):
            by_sha.setdefault(a[i]["sha256"], []).append(i)
    renamed = []
    for i in added:
        for j in by_sha.get(b[i].get("sha256") or "-", []):
            renamed.append({"from": j, "to": i, "family_from": a[j].get("family", ""), "family_to": b[i].get("family", ""),
                            "family_changed": a[j].get("family", "") != b[i].get("family", "")})
    changed = sorted(i for i in set(a) & set(b) if a[i].get("sha256") != b[i].get("sha256")
                     or {k: v for k, v in a[i].items() if k != "sha256"} != {k: v for k, v in b[i].items() if k != "sha256"})
    # f4 C33: a hook command and an MCP server execute by definition, whatever their «executes» cell says
    ex = lambda d, i: d[i].get("executes") == "y" or d[i].get("kind") in ("hook", "mcp")
    executes = {"added": [i for i in added if ex(b, i)], "removed": [i for i in removed if ex(a, i)],
                "changed": [i for i in changed if ex(a, i) or ex(b, i)]}
    hooks = {"added": [i for i in added if b[i]["kind"] == "hook"], "removed": [i for i in removed if a[i]["kind"] == "hook"]}
    mcp = {"added": [i for i in added if b[i]["kind"] == "mcp"],
           "unpinned_added": [i for i in added if b[i]["kind"] == "mcp" and b[i].get("pinned") == "n"],
           "pin_changed": [i for i in changed if b[i]["kind"] == "mcp" and a[i].get("spec") != b[i].get("spec")]}
    by_kind = {}
    for i in added:
        by_kind.setdefault(b[i]["kind"], {"added": 0, "removed": 0, "changed": 0})["added"] += 1
    for i in removed:
        by_kind.setdefault(a[i]["kind"], {"added": 0, "removed": 0, "changed": 0})["removed"] += 1
    for i in changed:
        by_kind.setdefault(b[i]["kind"], {"added": 0, "removed": 0, "changed": 0})["changed"] += 1
    return {"added": added, "removed": removed, "changed": changed, "renamed": renamed, "executes": executes, "hooks": hooks, "mcp": mcp,
            "by_kind": by_kind, "unclassified": [i for i in added if not b[i].get("family")]}


def store_pin(state: Path, manifest_tsv: Path, pin_json: Path) -> str:
    import json
    commit = json.loads(pin_json.read_text(encoding="utf-8"))["commit"]
    d = state / "pins" / commit; d.mkdir(parents=True, exist_ok=True)
    for src in (manifest_tsv, pin_json):
        tgt = d / src.name
        if not tgt.exists():
            U.write_bytes(tgt, src.read_bytes())        # f4_19 (AMENDMENT_29 item 10): by rename
        elif tgt.read_bytes() != src.read_bytes():
            raise ValueError(f"pin {commit}: {src.name} differs from the stored one")
    return commit


def u_record(old_commit: str, new_commit: str, manifest_sha: str, disclosure_sha: str, old_record: str | None,
             findings: list | None = None, question: str = "Move the ECC pin?") -> str:
    """f4 S3 (debugger's patch: option texts, --reject); f4 C25: the rerun's findings decide the text, and none is
    printed when the rerun was not given (None) or found something."""
    if findings is None:
        raise ValueError("u_record needs the compatibility rerun's findings (ecc check, ecc names)")
    if findings:
        raise ValueError(f"compatibility rerun has {len(findings)} findings: resolve them before the record")
    return (f"crossroads decide --question \"{question}\" "
            f"--options \"(a) move to {new_commit[:12]} | (b) keep {old_commit[:12]}\" --chose \"(a)\" "
            f"--reject \"(b) keep {old_commit[:12]}\" --rationale \"pin {new_commit} MANIFEST {manifest_sha[:12]} "
            f"disclosure {disclosure_sha[:12]}; compatibility rerun: 0 findings\" --impact extensions"
            + (f" --supersedes {old_record}" if old_record else ""))


def _append_history(state: Path, line: str) -> None:
    """f4_19 (AMENDMENT_29 item 10): HISTORY gets its new line by rename (the old bytes plus the line), never by an
    append through whatever is at that name; ecc.py refuses a HISTORY that is a link before any command runs."""
    h = state / "HISTORY"
    U.write_bytes(h, (h.read_bytes() if h.is_file() else b"") + line.encode("utf-8"))


def move(state: Path, new_commit: str, yes: bool) -> dict:
    act = state / "ACTIVE"
    if os.path.lexists(act) and not act.is_file():      # r2 (DEFECTS D1, same class)
        return {"moved": False, "why": "ACTIVE is not a regular file"}
    old = act.read_text(encoding="utf-8").strip() if act.is_file() else None
    ok, why = stored_ok(state, new_commit)
    if not ok:                        # f4 C34: only a pin stored whole, whose MANIFEST hashes to its PIN.json
        return {"moved": False, "why": why}
    if not yes:
        return {"moved": False, "why": "needs the user's yes", "active": old}
    _append_history(state, f"{old or '-'}\t{new_commit}\n")
    U.write_text(act, new_commit + "\n")
    return {"moved": True, "from": old, "to": new_commit}


def stored_ok(state: Path, commit: str):
    import json
    d = state / "pins" / commit
    if not (d / "PIN.json").is_file() or not (d / "MANIFEST.tsv").is_file():
        return False, "pin not stored"
    try:
        pj = json.loads((d / "PIN.json").read_text(encoding="utf-8"))
    except ValueError:
        return False, "PIN.json unreadable"
    if pj.get("commit") != commit or pj.get("manifest_sha256") != U.sha256_file(d / "MANIFEST.tsv"):
        return False, "stored pin does not verify (commit or MANIFEST sha256)"
    return True, ""


def stack(state: Path) -> list:
    """f4 C15b: HISTORY replayed as a stack: a move pushes, a rollback («R» line) pops."""
    st = []
    for line in (state / "HISTORY").read_text(encoding="utf-8").splitlines() if (state / "HISTORY").is_file() else []:
        f = line.split("\t")
        if f[0] == "R":
            st and st.pop()
        else:
            if not st and f[0] != "-":
                st.append(f[0])
            st.append(f[1])
    return st


def rollback(state: Path, yes: bool) -> dict:
    st = stack(state)
    if len(st) < 2:
        return {"rolled_back": False, "why": "no earlier pin"}
    cur, prev = st[-1], st[-2]
    if not yes:
        return {"rolled_back": False, "why": "needs the user's yes", "to": prev}
    _append_history(state, f"R\t{cur}\t{prev}\n")
    U.write_text(state / "ACTIVE", prev + "\n")
    # f4 C39: a rollback is a decision too; the record to file is printed (the owner runs it)
    return {"rolled_back": True, "to": prev, "record": f"crossroads decide --question \"Roll the ECC pin back?\" "
            f"--options \"(a) back to {prev[:12]} | (b) keep {cur[:12]}\" --chose \"(a)\" --reject \"(b) keep {cur[:12]}\" "
            f"--rationale \"rollback of pin {cur} to {prev}\" --impact extensions"}
