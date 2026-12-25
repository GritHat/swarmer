#!/usr/bin/env python3
"""The migration of a 5.x installation (`update`) and its way back (`restore`).

6.0 gives English ids to 99 roles and 7 cores, so the update of an older installation renames its agent files. It is
all or nothing, and it can be undone:
1. one lock of the project, shared by install, update, regenerate and restore;
2. every refusal, collected and printed together: a pending brief that names an agent of 5.x, a file or a card of the
   project named by a renamed id, a link, the agent's outbox, an earlier migration that did not finish;
3. the whole update in a private copy of the paths it may touch: what fails there leaves the project as it was, and
   the journal knows the old and the new sha256 of every path before the first write;
4. the restore point <folder>.before-6.0/, made as .partial and renamed when its hashes equal the project's;
5. the script of 6.0 beside the journal, as <folder>/MIGRATION_6.0.swarmer.sh; the journal <folder>/MIGRATION_6.0.json,
   «started», with the sha256 of that script (another file of that name is the user's); the writes, one file at a time,
   each after a look at what is there; the journal, «done».
A stop before 5 leaves the project untouched (run `update` again); after it, `restore` gives back the project as it
was, byte for byte. While the journal says «started», in `update` as in `restore`, that second script is there and is
the one that the messages name: the installed swarmer.sh may be the one of 5.x, which does not know `restore`. What the
user wrote meanwhile in a path of the migration is saved in <folder>.saved-6.0/ before `restore` puts the path back.
The restore point holds no convening, jury or record, and no file under a name that a coding agent would load. Whoever can write both the journal and the restore point can forge them: the hashes find damage, they
are not an authentication.
Standard library only, Python 3.8. It is called by swarmer.py, which hands itself over as `SW`.
"""
from __future__ import annotations

import contextlib
import datetime
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import compat as C
import extensions as E
import generate as G
import paths as S
import professionals as P

JOURNAL = "MIGRATION_6.0.json"
SCRIPT = "MIGRATION_6.0.swarmer.sh"               # 6.0's swarmer.sh, there as long as the journal says «started»
HIDDEN = "HIDDEN.json"
TO = "6.0"
TMP = S.TMP_PREFIX + "flip-"                     # one name per path: a write that was killed leaves a file we can find
LOADED = ("claude.md", "claude.local.md", "agents.md", "gemini.md", "skill.md", ".mcp.json", "settings.json")
SCRIPTS = ("swarmer.sh", C.OLD_MARKS["script"])  # first of the update, last of the restore: both know `restore`
LAST = (C.STATE_NAMES["FACTORY.json"], "FACTORY.json", "VERSION")
NAME_MAX = 255                                    # bytes of a file name
KNOWS = b"'restore'|'ripristina')"                # in a swarmer.sh that has `restore` (head.sh)
SHA = re.compile(r"[0-9a-f]{64}")
PHASE = re.compile(r"f([0-9]+)(?:_[0-9]+)?c?")
ROUND = re.compile(r"(f[45])_([0-9]+)")
BRANCH = re.compile(r"H-[0-9]+")
FANOUT = re.compile(r"agente?-[0-9]+")
CITES = re.compile(r"^(?:EVIDENCE|EVIDENZA)[ \t]+(.+)$", re.M)
RECORDS = ("crossroads", "incroci")               # the folder of the records in the state folder, by language
ASKED = "update to 6.0 with this brief pending?"  # the question of the command that pending_lines() prints
ASKS = re.compile(r"^(?:QUESTION|DOMANDA)[ \t]+(.+?)[ \t]*$", re.M)
OFFERS = re.compile(r"^(?:OPTIONS|OPZIONI)[ \t]+(.+)$", re.M)
CHOSE = re.compile(r"^(?:CHOSE|SCELTA)[ \t]+(.+)$", re.M)
SUPERSEDES = re.compile(r"^(?:SUPERSEDES|SOSTITUISCE)[ \t]+(.+)$", re.M)
YES = ("yes", "y", "si", "sì")
AGENT = re.compile(r"^- \*\*(?:Agent|Agente):\*\* `([a-z][a-z0-9-]*)`", re.M)
OUTPUT = re.compile(r"^- \*\*(?:Output|Uscita):\*\* `([^`\n]+)`", re.M)
MANIFESTS = ("MANIFEST.json", "MANIFESTO.json")
EARLY = ("EARLY_CLOSURE.json", "CHIUSURA_ANTICIPATA.json")
NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)


class Error(C.Error):
    pass


class Texts:
    """The messages of i18n/<lang>.json, read once: `restore` replaces those files while it runs."""

    def __init__(self, swarm, lang):
        self.t = G.i18n(Path(swarm), lang)

    def __call__(self, key, **kw):   # a path that is not UTF-8 is shown escaped: print would stop at it
        return G.fmt(self.t.get(key, key), **kw).encode("utf-8", "backslashreplace").decode("utf-8")


# --- the lock ---

_HELD = set()


@contextlib.contextmanager
def lock(root, busy: str):
    """One writer per project: an exclusive flock on the project folder itself, refused at once when it is taken and
    released by the system when the process ends. Nested calls of the same process share it. Without fcntl there is
    no lock."""
    root = os.path.realpath(root)
    try:
        import fcntl
    except ImportError:
        fcntl = None
    if fcntl is None or root in _HELD or not os.path.isdir(root):
        yield
        return
    fd = os.open(root, os.O_RDONLY | NOFOLLOW | getattr(os, "O_DIRECTORY", 0))
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Error(busy)
        _HELD.add(root)
        try:
            yield
        finally:
            _HELD.discard(root)
    finally:
        os.close(fd)


# --- the set: the paths a migration may write ---

def set_of(root: Path, folder: str, targets=tuple(G.TARGETS)) -> list:
    """The swarm folder, the agent and skill folders of the targets (an inactive target is neither touched nor
    examined), the instruction files, the configuration."""
    agents, skills = G.scanned(targets)
    states = S.all_names(None, ".swarmer")
    now = [x for x in states if os.path.lexists(Path(root) / x)] or states
    return [folder] + [d for d, _e in agents] + skills + list(G.INSTRUCTION_FILES) \
        + [f"{x}/config.json" for x in now]


def read_file(base: Path, rel: str, single: bool = False) -> tuple:
    """(bytes, mode) of a regular file under `base`, reached without a link; `single`: with one hard link."""
    p = S.no_links(base, Path(base) / rel)
    fd = os.open(p, os.O_RDONLY | NOFOLLOW | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or (single and st.st_nlink != 1):
            raise Error(f"{p} is not a regular file")
        return f.read(), st.st_mode & 0o777


def digest(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def own_entry(base: Path):
    """rel -> False for an entry of an agent or skill folder whose name swarmer never writes: the user's own. An agent
    of the swarm has one of its prefixes, a skill one of its names. Case is not looked at: some file systems do not."""
    try:
        pre = tuple(f"{p}-".lower() for p in prefixes_of(base))
    except C.Error:   # the prefix cannot be read: nothing is taken for the user's
        return lambda rel: True
    skills = {n.lower() for n in G.all_skill_names()}
    tops = [(d, lambda n: n.startswith(pre)) for d, _e in G.agent_dirs()] + [(d, skills.__contains__) for d in G.skill_dirs()]

    def own(rel):
        return not any(rel.startswith(d + "/") and not test(rel[len(d) + 1:].split("/")[0].lower()) for d, test in tops)
    return own


def scan(base: Path, rels, links=None) -> tuple:
    """({path: (sha256, size, mode)}, {folder: mode}, [links and special files]) of the set under `base`. Compiled
    caches, the journal, its script and the temporary files of this module are left out. A link that is the user's own
    (own_entry) is never followed; it goes into `links` and stops nothing."""
    base = Path(base)
    files, folders, odd = {}, {}, []
    own = own_entry(base)

    def link(rel):
        if own(rel):
            odd.append(rel)
        elif links is not None:
            links.append(rel)

    def one(rel):
        if (base / rel).is_symlink():
            link(rel)
            return
        try:
            b, mode = read_file(base, rel)
        except (C.Error, OSError):
            odd.append(rel)
            return
        files[rel] = (digest(b), len(b), mode)
    for top in rels:
        q, up = base, []
        for part in Path(top).parts:
            q = q / part
            up.append(q)
            if q.is_symlink():
                break
        if q.is_symlink():
            odd.append(q.relative_to(base).as_posix())
            continue
        for d in up:
            if d.is_dir():
                folders[d.relative_to(base).as_posix()] = stat.S_IMODE(d.stat().st_mode)
        if q.is_dir():
            for dp, dns, fns in os.walk(q):
                here = Path(dp)
                dns[:] = sorted(d for d in dns if d != "__pycache__")
                for d in list(dns):
                    rel = (here / d).relative_to(base).as_posix()
                    if (here / d).is_symlink():
                        link(rel)
                        dns.remove(d)
                    else:
                        folders[rel] = stat.S_IMODE((here / d).stat().st_mode)
                for f in sorted(fns):
                    if f not in (JOURNAL, SCRIPT) and not f.startswith(TMP):
                        one((here / f).relative_to(base).as_posix())
        elif os.path.lexists(q):
            one(top)
    return files, folders, sorted(set(odd))


# --- writes: every change of the project goes through these ---

def put(base: Path, rel: str, data: bytes, mode: int, sync: bool = False) -> None:
    """Writes `rel` whole or not at all, without following a link."""
    p = S.no_links(base, Path(base) / rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    S.no_links(base, p)
    tmp = p.with_name(TMP + digest(rel.encode("utf-8"))[:12])
    if os.path.lexists(tmp):
        os.unlink(tmp)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fchmod(f.fileno(), mode)
            if sync:
                os.fsync(f.fileno())
        os.replace(tmp, p)
    except OSError:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def drop(base: Path, rel: str) -> None:
    p = S.no_links(base, Path(base) / rel)
    if os.path.lexists(p):
        os.unlink(p)


def bytes_at(base: Path, rel: str) -> "bytes | None":
    """The bytes of `rel` now, None when nothing is there."""
    p = S.no_links(base, Path(base) / rel)
    if p.is_dir():
        raise Error(f"{rel} is a folder")
    return read_file(base, rel)[0] if os.path.lexists(p) else None


def not_ours(root: Path, folder: str, want: str) -> bool:
    """Whether something else than the script of sha256 `want` has the name of the script beside the journal: a file of
    the user, which is never written over or removed."""
    try:
        now = bytes_at(root, f"{folder}/{SCRIPT}")
    except (C.Error, OSError):   # a folder, a link
        return True
    return now is not None and digest(now) != want


def script_sha(root: Path, folder: str, src: Path) -> str:
    """The sha256 of the script beside the journal: the one the journal records, else that of this source."""
    return _journal_now(Path(root) / folder).get("script") or digest((Path(src) / "swarmer.sh").read_bytes())


def same(root: Path, rel: str, before: dict, texts: Texts) -> None:
    """`update` stops at a path that is no longer what the restore point holds: the user wrote there meanwhile."""
    now = bytes_at(root, rel)
    if (None if now is None else digest(now)) != before.get(rel, (None,))[0]:
        raise Error(texts("flip_moved", path=rel))


def saved_of(root: Path, folder: str) -> Path:
    return Path(root) / f"{folder.replace('/', '_')}.saved-6.0"


def save(root: Path, folder: str, rel: str, data: bytes, texts: Texts) -> None:
    """The user's bytes of `rel`, in a file that no later run writes over, and where they are. The folder is not one a
    coding agent reads, the names are those of the restore point (esc) with a piece of the sha256 after them: no
    .claude, no SKILL.md, no agent that ends in .md or .toml."""
    top = saved_of(root, folder)
    if not os.path.lexists(top):
        top.mkdir(mode=0o700)
    up, _, last = f"{top.name}/{esc(rel)}".rpartition("/")
    dst, n = None, 1
    while dst is None or bytes_at(root, dst) not in (None, data):   # not a saved copy that the user changed
        end = f".{digest(data)[:12]}" + (f"-{n}" if n > 1 else "")
        dst = f"{up}/{last.encode('utf-8')[:NAME_MAX - len(end)].decode('utf-8', 'ignore')}{end}"
        n += 1
    if bytes_at(root, dst) is None:
        put(root, dst, data, 0o600, sync=True)
    print(texts("restore_saved", path=rel, copy=dst), flush=True)


def sync_folder(p: Path) -> None:
    fd = os.open(p, os.O_RDONLY)
    try:
        os.fsync(fd)
    except OSError:   # a file system that does not sync folders
        pass
    finally:
        os.close(fd)


def sweep(base: Path, rels) -> None:
    """The temporary file of a write that was killed."""
    for d in sorted({(Path(base) / r).parent for r in rels}):
        if d.is_dir() and not d.is_symlink():
            for n in sorted(os.listdir(d)):
                if n.startswith(TMP):
                    os.unlink(d / n)


def fold(base: Path, want: dict, known) -> None:
    """The folders of `want` exist, with their modes; those of `known` that `want` does not name go, if empty."""
    base = Path(base)
    for rel in sorted(want):
        p = S.no_links(base, base / rel)
        if not p.is_dir():
            p.mkdir()
        if stat.S_IMODE(p.stat().st_mode) != want[rel]:
            os.chmod(p, want[rel])
    for rel in sorted(set(known) - set(want), reverse=True):
        p = base / rel
        if p.is_dir() and not p.is_symlink() and not os.listdir(p):
            p.rmdir()


def order(paths) -> list:
    """The scripts first, FACTORY.json and VERSION last."""
    def rank(rel):
        n = rel.rsplit("/", 1)[-1]
        return (0 if n in SCRIPTS else 1 + (LAST.index(n) + 1 if n in LAST else 0), rel)
    return sorted(paths, key=rank)


# --- the restore point and its journal ---

def loaded(name: str) -> bool:
    """Whether a coding agent loads a file with this name, or the name is one of those with .bak after it."""
    name = name.lower()
    while name.endswith(".bak"):
        name = name[:-len(".bak")]
    return name in LOADED


def esc(rel: str) -> str:
    """The name of a path inside the restore point: .claude → dot.claude, CLAUDE.md → CLAUDE.md.bak. Two paths never
    share a name (dot.claude → dotdot.claude, CLAUDE.md.bak → CLAUDE.md.bak.bak)."""
    parts = []
    for x in rel.split("/"):
        parts.append(("dot" if re.match(r"(?:dot)*\.", x) else "") + x + (".bak" if loaded(x) else ""))
    return "/".join(parts)


def unkept(rel: str) -> bool:
    """Whether the restore point cannot hold this path: a name that is not UTF-8, or too long once esc has changed it."""
    try:
        return max(map(len, esc(rel).encode("utf-8").split(b"/"))) > NAME_MAX
    except UnicodeEncodeError:
        return True


def point_of(root: Path, folder: str) -> Path:
    return Path(root) / f"{folder.replace('/', '_')}.before-6.0"


def partial_of(bak: Path) -> Path:
    return bak.with_name(bak.name + ".partial")


def hidden_text(before: dict) -> bytes:
    return (json.dumps(sorted(esc(r) for r in before if loaded(r.rsplit("/", 1)[-1])), indent=1, ensure_ascii=False)
            + "\n").encode("utf-8")


def stored(before: dict) -> dict:
    """{name in the restore point: (sha256, size)} for the files `before`."""
    out = {esc(r): (v[0], v[1]) for r, v in before.items()}
    h = hidden_text(before)
    out[HIDDEN] = (digest(h), len(h))
    return out


def point_sha(names: dict) -> str:
    return digest(json.dumps(sorted([n, s, z] for n, (s, z) in names.items()), ensure_ascii=False).encode("utf-8"))


def point_problems(bak: Path, want: dict) -> list:
    """What is not as the migration wrote it: a file missing, extra, changed, reached through a link or with a second
    hard link."""
    if bak.is_symlink() or not bak.is_dir():
        return [bak.name]
    bad, seen = [], set()
    for dp, dns, fns in os.walk(bak):
        for d in dns:
            if (Path(dp) / d).is_symlink():
                bad.append((Path(dp) / d).relative_to(bak).as_posix())
        for f in fns:
            rel = (Path(dp) / f).relative_to(bak).as_posix()
            seen.add(rel)
            try:
                b = read_file(bak, rel, single=True)[0]
            except (C.Error, OSError):
                b = None
            if b is None or want.get(rel) != (digest(b), len(b)):
                bad.append(rel)
    return sorted(set(bad) | (set(want) - seen))


def held(bak: Path, files: dict) -> dict:
    """Those of `files` that have a copy in the restore point. A point is compared with these when there is no journal:
    a file the user added after it was made is not in it, one of another installation has files that are not here."""
    return {r: v for r, v in files.items() if (bak / esc(r)).is_file()}


def make_point(root: Path, bak: Path, before: dict) -> None:
    part = partial_of(bak)
    if os.path.lexists(part):          # an interrupted backup: the project was not touched yet
        shutil.rmtree(part)
    if bak.is_dir():                   # complete, without a journal: refusals() found it equal to the project
        if not point_problems(bak, stored(before)):
            return
        os.rename(bak, part)           # equal in all it holds, but the user added files since: made again
        shutil.rmtree(part)
    part.mkdir(mode=0o700)
    for rel in sorted(before):
        dst = part
        for x in esc(rel).split("/")[:-1]:
            dst = dst / x
            if not dst.is_dir():
                dst.mkdir(mode=0o700)
        put(part, esc(rel), read_file(root, rel)[0], 0o600, sync=True)
    put(part, HIDDEN, hidden_text(before), 0o600, sync=True)
    for dp, _dns, _fns in os.walk(part):
        sync_folder(Path(dp))
    bad = point_problems(part, stored(before))
    if bad:
        shutil.rmtree(part)
        raise Error(f"the backup differs from the installation, nothing was written: {', '.join(bad[:8])}")
    os.rename(part, bak)
    sync_folder(bak.parent)


def entries_of(before: dict, after: dict) -> dict:
    """One entry per path: the old and the new sha256 (null: absent), the size and mode of the old file, the state."""
    out = {}
    for rel in sorted(set(before) | set(after)):
        o, n = before.get(rel), after.get(rel)
        state = "added" if o is None else "removed" if n is None else "kept" if o[0] == n[0] else "changed"
        out[rel] = {"old": o and o[0], "new": n and n[0], "size": o and o[1], "mode": o and o[2], "state": state}
    return out


def journal_of(state: str, came: str, rels, entries: dict, folders: tuple, point: dict, script: "str | None" = None) -> dict:
    return {"format": 1, "state": state, "from": came, "to": TO,
            "time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "set": list(rels),
            "before": {r: e["old"] for r, e in entries.items() if e["old"]},
            "removed": [r for r, e in entries.items() if e["state"] == "removed"],
            "added": {r: e["new"] for r, e in entries.items() if e["state"] == "added"},
            "after": {r: e["new"] for r, e in entries.items() if e["new"]},
            "entries": entries, "folders": {"before": folders[0], "after": folders[1]}, "point": point,
            "script": script}


def write_journal(root: Path, folder: str, j: dict) -> None:
    put(root, f"{folder}/{JOURNAL}", (json.dumps(j, ensure_ascii=False, indent=1) + "\n").encode("utf-8"), 0o644, sync=True)
    sync_folder(Path(root) / folder)


def read_journal(root: Path, folder: str) -> "dict | None":
    """The journal, checked in every field: it says what `restore` writes, and where. None when there is none."""
    rel = f"{folder}/{JOURNAL}"
    if not os.path.lexists(Path(root) / rel):
        return None
    try:
        j = json.loads(read_file(root, rel)[0].decode("utf-8"))
        bad = _journal_problem(root, folder, j)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        bad = f"{type(e).__name__}: {e}"
    if bad:
        raise Error(f"{rel} is not a journal of this migration ({bad}): nothing was written")
    return j


def _journal_problem(root: Path, folder: str, j: dict) -> "str | None":
    if j["format"] != 1 or j["state"] not in ("started", "done") or j["to"] != TO:
        return "format, state or version"
    if j.get("script") is not None and not SHA.fullmatch(j["script"]):
        return "script"
    configs = {f"{x}/config.json" for x in S.all_names(None, ".swarmer")}
    if not {folder, *G.INSTRUCTION_FILES} <= set(j["set"]) <= set(set_of(root, folder)) | configs or not set(j["set"]) & configs:
        return "set"

    def inside(rel):
        parts = rel.split("/")
        return (not os.path.isabs(rel) and not any(x in ("", ".", "..") for x in parts) and "\0" not in rel
                and any(rel == t or rel.startswith(t + "/") for t in j["set"]))
    for rel, e in j["entries"].items():
        if not inside(rel):
            return f"path {rel!r}"
        if rel.rsplit("/", 1)[-1] in (JOURNAL, SCRIPT) or any(x is not None and not SHA.fullmatch(x) for x in (e["old"], e["new"])):
            return f"entry {rel!r}"
        if e["old"] and not (isinstance(e["size"], int) and isinstance(e["mode"], int) and 0 <= e["mode"] <= 0o777):
            return f"entry {rel!r}"
    ups = {"/".join(t.split("/")[:n]) for t in j["set"] for n in range(1, len(t.split("/")))}
    for part in ("before", "after"):
        for rel, mode in j["folders"][part].items():
            if not (inside(rel) or rel in ups) or not isinstance(mode, int) or not 0 <= mode <= 0o7777:
                return f"folder {rel!r}"
    again = journal_of(j["state"], j["from"], j["set"], entries_of(
        {r: (e["old"], e["size"], e["mode"]) for r, e in j["entries"].items() if e["old"]},
        {r: (e["new"], None, None) for r, e in j["entries"].items() if e["new"]}), (0, 0), j["point"])
    diff = [k for k in ("before", "removed", "added", "after", "entries") if again[k] != j[k]]
    if diff:
        return f"{diff[0]} does not agree with the entries"
    if j["point"]["path"] != point_of(root, folder).name or j["point"]["sha256"] != point_sha(stored(old_of(j))):
        return "point"
    return None


def old_of(j: dict) -> dict:
    return {r: (e["old"], e["size"], e["mode"]) for r, e in j["entries"].items() if e["old"]}


# --- what 6.0 renames ---

class Names:
    """The renamed ids of the database of a source: {5.x id: 6.0 id} of the roles and of the cores."""

    def __init__(self, src: Path):
        d = P.load(Path(src) / "db")
        self.roles, self.cores = P.former_ids(d), P.former_ids(d, "cores")
        self.new = set(self.roles.values())
        self.was = {v: k for k, v in self.roles.items()}


def installed_entries(swarm: Path) -> list:
    out = []
    for n in (C.OLD_DB[P.DB_FILE], P.DB_FILE):
        p = Path(swarm) / "db" / n
        if p.is_file():
            d = json.loads(p.read_text(encoding="utf-8"))
            out += (C.db_from_v1(d) if C.is_v1(d) else d).get("entries", [])
    return [v for v in out if isinstance(v, dict)]


def crossing(src: Path, swarm: Path) -> bool:
    """Whether an update of `swarm` goes from 5.x ids to 6.0's. The database says it: one entry with its 6.0 id and
    `former` was written by 6.0, also after an older swarmer.sh ran over the project (K-002). A database that does not
    say leaves the word to VERSION."""
    swarm = Path(swarm)
    if not any((swarm / n).is_file() for n in ("FACTORY.json", C.STATE_NAMES["FACTORY.json"])):
        return False
    try:
        inst = installed_entries(swarm)
    except (OSError, ValueError, C.Error):
        inst = []
    names = Names(src)
    if any(names.was.get(v.get("id")) in (v.get("former") or []) for v in inst if v.get("id") in names.was):
        return False
    if any(v.get("id") in names.roles for v in inst):
        return True
    return not version_of(swarm).startswith(("6.", "?"))


def version_of(swarm: Path) -> str:
    for n in ("VERSION", C.STATE_NAMES["VERSION"]):
        p = Path(swarm) / n
        if p.is_file():
            w = p.read_text(encoding="utf-8").split()
            return w[0] if w else "?"
    return "?"


# --- the refusals ---

def split_agent(stem: str, prefixes) -> "tuple | None":
    """(prefix, id) of an agent name, with the longest known prefix."""
    for p in sorted(prefixes, key=len, reverse=True):
        if stem.startswith(p + "-") and len(stem) > len(p) + 1:
            return p, stem[len(p) + 1:]
    return None


def prefixes_of(root: Path) -> tuple:
    p = S.config(root).get("prefix")
    return tuple(dict.fromkeys(([str(p)] if p else []) + list(C.AGENT_PREFIXES)))


def named_files(root: Path, targets, names: Names, texts: Texts, flip: bool, replaceable=frozenset(), kept=None) -> list:
    """The agent files the swarm did not write whose name is a 5.x id (they would leave the role with two agents) and,
    at the migration, those whose name is an id that 6.0 gives to a role (they would silently take its place). One that
    was renamed as the refusal says stands where the swarm wrote no agent for the 5.x id: it is an override, and
    goes into `kept`."""
    out = []
    for folder, ext in G.scanned(targets)[0]:
        d = Path(root) / folder
        for p in sorted(d.iterdir()) if d.is_dir() and not d.is_symlink() else []:
            hit = split_agent(p.name[:-len(ext)], prefixes_of(root)) if p.name.endswith(ext) else None
            if hit is None or S.is_generated(p):
                continue
            pre, rid = hit
            rel = p.relative_to(root).as_posix()
            if rel in replaceable:   # an agent of a 3.x installation
                continue
            if rid in names.roles:
                out.append(texts("flip_agent", path=rel, old=f"{pre}-{rid}", new=names.roles[rid], prefix=pre))
            elif flip and rid in names.new:
                if any(S.is_generated(d / f"{x}-{names.was[rid]}{ext}") for x in prefixes_of(root)):
                    out.append(texts("flip_new", path=rel, old=names.was[rid], id=rid))
                elif kept is not None:
                    kept.append(texts("flip_kept", path=rel, id=rid))
    return out


def named_cards(root: Path, swarm: Path, names: Names, texts: Texts, flip: bool, kept: list) -> list:
    """The same for the local cards and, at the migration, for the project's entries of the database. A card renamed as
    the refusal says is an override: the installed catalog.json, older than the rename, still has the 5.x role from it."""
    out = []
    try:
        cat = json.loads((swarm / "catalog.json").read_text(encoding="utf-8")) if flip else {}
        was_local = {r["id"] for r in cat.get("roles", []) if r.get("origin") == "local"}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        was_local = set()
    f = S.local_agents_file(root, swarm)
    pre = G.prefix_of(root, S.installed_language(swarm))
    for cid in sorted(P.local_cards(f)):
        path = f"{f.relative_to(root).as_posix()} («{pre}-{cid}»)"
        if cid in names.roles:
            out.append(texts("flip_card", path=path, old=f"{pre}-{cid}", new=names.roles[cid], prefix=pre))
        elif flip and cid in names.new:
            if names.was[cid] in was_local:
                kept.append(texts("flip_kept", path=path, id=cid))
            else:
                out.append(texts("flip_new", path=path, old=names.was[cid], id=cid))
    if flip:
        for v in installed_entries(swarm):
            if v.get("id") in names.new:
                out.append(texts("flip_new", path=f"db/{P.DB_FILE} («{v['id']}»)", old=names.was[v["id"]], id=v["id"]))
    return out


def pending(root: Path, state: Path, names: Names) -> list:
    """[(path in the state folder, agent or what is wrong, folder of the convening, branch or None)] of the briefs
    that stop the migration, in the order of their paths. A brief is a TASK.md in f<N>[_<r>]/<folder>/ or
    f<N>[_<r>]/<H-n>/<folder>/ of a convening. It is pending unless 1. its output exists; 2. its branch was closed
    early, or a later round of the branch or of the closure exists; 3. the G5 of its round holds; 4. the EVIDENCE of a
    record of the user names its path, unless it answers the question of pending_lines() and is not clearly a yes, or is
    a yes to it that such an answer supersedes (U-7bbf4805fef9); 5. the gate of its phase holds and lists its role, or the
    `agent-<n>` of its folder in a fan-out, as not delivered. A pending brief stops the migration when it names a 5.x id;
    one that cannot be read, or is reached through a link, counts as pending."""
    out = []
    if not state.is_dir():
        return out
    known = prefixes_of(root)
    cited = set()   # the paths in the EVIDENCE of the records, whole and without their sha
    clears, withdrawn = {}, set()
    for p in sorted(q for n in RECORDS for q in (state / n / "records").glob("U-*.md")):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if not may_clear(text):
            withdrawn.update(ref for x in SUPERSEDES.findall(text) for ref in x.split())
        else:
            clears[p] = text
    for p, text in clears.items():
        if p.stem in withdrawn and ASKED in map(str.casefold, ASKS.findall(text)):
            continue
        for x in CITES.findall(text):
            cited |= {re.sub(r"@[0-9a-f]{12,64}$", "", ref) for ref in x.split()}
    for conv in sorted(state.iterdir()):
        man = next((conv / n for n in MANIFESTS if (conv / n).is_file()), None)
        if man is None:
            continue
        if conv.is_symlink():
            out.append((conv.name, "link", conv.name, None))
            continue
        gates = Gates(conv)
        try:
            m = C.to_canonical(json.loads(man.read_text(encoding="utf-8")), C.MANIFEST_SCHEMA, man.name, [])
            anchor = f"{m.get('name')}@{m.get('created')}/"
        except (OSError, ValueError, C.Error, AttributeError, RecursionError):
            anchor = None
        tops = [x.name for x in conv.iterdir() if PHASE.fullmatch(x.name)]
        for parts, linked in briefs(conv, sorted(tops)):
            rel = "/".join((conv.name,) + parts)
            inner = "/".join(parts)
            top, h = parts[0], (parts[1] if len(parts) > 2 and BRANCH.fullmatch(parts[1]) else None)
            a = o = None
            if not linked:
                try:
                    text = (conv / inner).read_text(encoding="utf-8", errors="replace")
                    a, o = AGENT.search(text), OUTPUT.search(text)
                except OSError:
                    pass
            hit = split_agent(a.group(1), known) if a else None
            if a and hit is None:
                hit = tuple(a.group(1).split("-", 1)) if "-" in a.group(1) else ("", a.group(1))
            if a and o and hit[1] not in names.roles:
                continue                                   # an agent 6.0 still has
            if a and o and output_path(o.group(1).strip(), state, conv).exists():
                continue                                   # 1
            if h and any((conv / "f3" / h / n).is_file() for n in EARLY):
                continue                                   # 2
            r = ROUND.fullmatch(top)
            kind, rnd = (r.group(1), int(r.group(2))) if r else (top, 1)
            if kind in ("f4", "f5") and any(
                    x and x.group(1) == kind and int(x.group(2)) > rnd and (kind == "f5" or not h or (conv / t / h).is_dir())
                    for t, x in ((t, ROUND.fullmatch(t)) for t in tops)):
                continue                                   # 2
            if rel in cited or (anchor and anchor + inner in cited):
                continue                                   # 4
            if int(PHASE.fullmatch(top).group(1)) <= 5 and gates.closed("f5" if rnd == 1 else f"f5_{rnd}"):
                continue                                   # 3
            if hit and gates.undelivered(f"{top}/{h}" if h else top, a.group(1), hit[1], parts[-2]):
                continue                                   # 5
            out.append((rel, "link" if linked else a.group(1) if a and o else "unparsed", conv.name, h))
    return out


def may_clear(text: str) -> bool:
    """Whether a record may clear the briefs it names. One on another question does. An answer to the question that
    pending_lines() prints does only when the option chosen is clearly a yes (U-aac3114e47e3), signs and case apart: a yes
    word alone, after its label if it has one, or a label that is a yes word and has no text. A label before a yes is one
    letter other than n, a number or a yes word. Any other answer waits: what is not known to be a yes is no yes."""
    q, chose, offers = ASKS.search(text), CHOSE.search(text), OFFERS.search(text)
    if not q or q.group(1).casefold() != ASKED:
        return True

    def parts(s):   # «(a) yes», «a) yes», «yes»: (label, text)
        label, _, said = s.strip().lstrip("(").partition(")")
        return label.strip(), said.strip()

    def words(s):   # a sign ends a word: «yes/no» is two
        return " ".join("".join(c if c.isalnum() else " " for c in s.casefold()).split())

    def yes(label, said):
        if not said:
            return words(label) in YES
        return words(said) in YES and bool(words(label) in YES or re.fullmatch(r"[a-mo-z]|[0-9]+", words(label)))
    options = [parts(x) for x in offers.group(1).split("|")] if chose and offers else []
    same = [x for x in options if x[0] == parts(chose.group(1))[0]]   # a label used twice: each must be a yes
    return bool(same) and all(yes(*x) for x in same)


def briefs(conv: Path, tops):
    """((phase, [branch,] folder, "TASK.md"), reached through a link) of every brief; a link is not followed."""
    def sub(d):
        try:
            return sorted(os.scandir(d), key=lambda x: x.name)
        except OSError:
            return []
    for top in tops:
        if (conv / top).is_symlink():
            yield (top,), True
            continue
        for a in sub(conv / top):
            level = [((top, a.name), a)]
            if BRANCH.fullmatch(a.name) and not a.is_symlink():
                level = [((top, a.name, b.name), b) for b in sub(a.path)]
            for parts, x in level:
                task = os.path.join(x.path, "TASK.md")
                if x.is_symlink():
                    if os.path.isdir(x.path):
                        yield parts, True
                elif x.is_dir() and os.path.lexists(task):
                    yield parts + ("TASK.md",), os.path.islink(task) or not os.path.isfile(task)


def output_path(p: str, state: Path, conv: Path) -> Path:
    """The Output of a brief, read inside this state folder: a copied project keeps the paths of its origin."""
    q = Path(p)
    if not q.is_absolute():
        return conv / q
    for i in range(len(q.parts) - 1, -1, -1):
        if q.parts[i] in S.all_names(None, ".swarmer"):
            return state.joinpath(*q.parts[i + 1:])
    return q


class Gates:
    """The gates of a convening, recomputed by the engine, each at most once and only when asked. What cannot be read
    does not hold."""

    def __init__(self, conv: Path):
        self.conv, self.seen = conv, {}

    def holds(self, label: str) -> "dict | None":
        if label not in self.seen:
            self.seen[label] = None
            if (self.conv / f"GATE_{label.replace('/', '_')}.json").is_file():
                try:
                    import convene as V
                    c = V.Convening.load(self.conv)
                    g = V.read_gate(c, label)
                    self.seen[label] = g if g is not None and V.valid(c, label) else None
                except (C.Error, OSError, ValueError, KeyError, TypeError, AttributeError):
                    pass
        return self.seen[label]

    def closes_branches(self) -> bool:
        """Whether close-branch can read the manifest: it takes no key it does not know, `crossroads decide` does."""
        try:
            import convene as V
            c = V.Convening.load(self.conv)
            return isinstance(V.all_branches(c), list) and bool(c.m.get("strategy"))
        except (C.Error, OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
            return False

    def closed(self, label: str) -> bool:
        g = self.holds(label)
        return g is not None and g.get("closed") is not False

    def undelivered(self, label: str, agent: str, rid: str, folder: str) -> bool:
        """A gate names a role in either spelling, with or without its prefix; in a fan-out, whose briefs may share one
        role, it names the folder: agent-<n>, agente-<n> in Italian."""
        g = self.holds(label)
        if g is None:
            return False
        if FANOUT.fullmatch(folder):
            return folder.rsplit("-", 1)[1] in {x.rsplit("-", 1)[1] for x in map(str, g.get("not_delivered") or []) if FANOUT.fullmatch(x)}
        import resolver as RS
        known = tuple(dict.fromkeys((agent[:-len(rid) - 1],) + C.AGENT_PREFIXES))

        def role(x):
            hit = split_agent(str(x), known)
            try:
                return RS.canon("role", hit[1] if hit else str(x))
            except C.Error:   # the id of a core
                return None
        want = role(rid)
        return want is not None and want in {role(x) for x in g.get("not_delivered") or []}


def manifest_of(conv: Path) -> "dict | None":
    """The manifest of a convening; None when it is damaged: not JSON, not an object, without its name or its date."""
    try:
        raw = next(conv / n for n in MANIFESTS if (conv / n).is_file())
        m = C.to_canonical(json.loads(raw.read_text(encoding="utf-8")), C.MANIFEST_SCHEMA, raw.name, [])
        return m if m["name"] and m["created"] else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError, StopIteration, C.Error):
        return None


def citable(ref: str, inner: str) -> bool:
    """Whether `crossroads decide` can take `ref`, which ends in the path `inner`, as one reference: it splits them on
    spaces, and reads «@» and «#» in the path as the start of something else."""
    return len(ref.split()) == 1 and ref.isprintable() and not ref.startswith("-") and not set("@#") & set(inner)


def one_line(cmd: str) -> bool:
    """Whether the terminal can show `cmd` as it must be typed: one line, all of it UTF-8."""
    return len(cmd.splitlines()) == 1 and cmd.encode("utf-8", "replace").decode("utf-8") == cmd


def pending_lines(root: Path, swarm: Path, state: Path, found: list, texts: Texts) -> list:
    """Each path with the command that clears it, as this installation runs it from the project folder, each path in it
    quoted where the shell needs it; a command that clears several is printed once, at the first of them, and the others
    follow it. `crossroads decide` only where crossroads is enabled (R-3). Where no command can work (a damaged manifest,
    a reference that `decide` does not take) the line gives the advice, with the convening, and no command."""
    q = shlex.quote
    folder = swarm.relative_to(root).as_posix()
    script = next((n for n in reversed(SCRIPTS) if (swarm / n).is_file()), "swarmer.sh")
    out = [texts("flip_pending", n=len(found))]
    engine = swarm / "engine/convene.py"             # since 5.2 a funded branch closes only with its deciding test
    test = ' --deciding-test "…"' if engine.is_file() and b'"--deciding-test"' in engine.read_bytes() else ""
    lines = {}   # a command: its briefs; the advice without a command stays one for each
    for rel, what, conv, h in found:
        cmd, m = "", None if what == "link" else manifest_of(state / conv)
        if m and m.get("ids") is None:   # one born on 6.0: the engine installed here refuses it
            gates, inner = Gates(state / conv), rel.split("/", 1)[1]
            ref = f"{m['name']}@{m['created']}/{inner}"
            if (h and inner.startswith(("f3", "f4")) and (swarm / "convene.py").is_file()
                    and gates.closes_branches() and gates.holds(f"f3/{h}") is None):   # after its G3 close-branch refuses
                cmd = f"python3 -I {q(f'{folder}/convene.py')} close-branch {q(f'{state.name}/{conv}')} {h} --reason \"…\"{test}"
            elif "crossroads" in E.enabled(root) and citable(ref, inner):
                cmd = (f"bash {q(f'{folder}/{script}')} crossroads decide --question \"{ASKED}\" --options \"(a) yes | (b) no\" "
                       f"--chose \"(a)\" --rationale \"…\" --evidence " + (f'"{ref}"' if q(ref) == ref else q(ref)))
        advice = not (cmd and one_line(cmd))
        if advice:
            cmd = f"{texts('flip_deliver')}, {state.name}/{conv}" + ("" if m or what == "link" else f" ({texts('flip_damaged')})")
        why = texts("flip_link", path=rel) if what == "link" else texts("flip_unparsed") if what == "unparsed" else what
        lines.setdefault((cmd, rel if advice else ""), []).append(f"  {state.name}/{rel} ({why}): ")
    for (cmd, _), at in lines.items():
        out += [at[0] + cmd] + [x + texts("flip_same") for x in at[1:]]
    return out


def agent_uid(SW) -> bool:
    """Whether this process runs under the separate uid of the agent (owner.py). The name is enough: the owner's store
    is not read."""
    try:
        import pwd
        return pwd.getpwuid(os.getuid()).pw_name == SW.engine_owner().AGENT
    except (ImportError, KeyError, OSError):
        return False


def waiting_outbox(SW, root: Path) -> "str | None":
    """The agent's outbox, when it holds work of this project that was never imported: `owner launch` handed this
    project over (its bundle is in the exchange) and the outbox is newer than the last `owner import`, which leaves
    its name in the reflog. Only lstat and git: the owner's store and setup record are not opened."""
    OWN = SW.engine_owner()
    box = os.path.join(OWN.AGENT_VAR, "outbox", "out.bundle")
    try:
        when = os.lstat(box).st_mtime
    except OSError:
        return None
    top = OWN.git_top(root)
    if top is None:
        return None
    name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(top).name) or "project"
    if not os.path.lexists(os.path.join(OWN.AGENT_VAR, "exchange", name + ".bundle")):
        return None
    r = OWN.git(top, ["log", "-g", "--format=%ct %gs", "HEAD"], str(OWN.home()), check=False)
    done = [int(x.split(" ", 1)[0]) for x in r.stdout.decode("utf-8", "replace").splitlines()
            if x.endswith(" swarmer import")]
    return None if done and max(done) >= int(when) else box


def refusals(SW, src: Path, root: Path, folder: str, targets, texts: Texts, flip: bool) -> tuple:
    """Everything that stops an install or an update, together: (the lines of the pending briefs, the others), and the
    overrides that stay. Nothing is written before it. `flip`: the update is the migration from 5.x."""
    swarm = root / folder
    briefs_, out, kept = [], [], []
    names = Names(src)
    cards = S.config(root).get("local")
    rels = set_of(root, folder, targets)
    links = []
    before, dirs, odd = scan(root, rels, links) if flip else ({}, {}, [])
    if links:
        kept.append(texts("flip_links", n=len(links), paths=", ".join(sorted(links))))
    if flip and cards:   # read, never written: but not through a link
        odd += scan(root, [cards])[2]
    if odd:
        return [], [texts("flip_link", path=p) for p in odd], []   # nothing else is read through a link
    odd = sorted(r for r in {*before, *dirs} if unkept(r))
    if odd:
        return [], [texts("flip_name", path=p) for p in odd], []
    if flip:
        bak = point_of(root, folder)
        if os.path.lexists(swarm / JOURNAL):
            out.append(texts("flip_leftover", path=f"{folder}/{JOURNAL}"))
        elif not_ours(root, folder, script_sha(root, folder, src)):
            out.append(texts("flip_leftover", path=f"{folder}/{SCRIPT}"))
        if partial_of(bak).is_symlink():
            out.append(texts("flip_link", path=partial_of(bak).name))
        if os.path.lexists(bak) and point_problems(bak, stored(held(bak, before))):
            out.append(texts("flip_leftover", path=bak.name))
        if agent_uid(SW):
            out.append(texts("flip_owner"))
        box = waiting_outbox(SW, root)
        if box:
            out.append(f"{texts('flip_outbox')}: {box}")
        state = S.state_dir(root)
        found = pending(root, state, names)
        if found:
            briefs_ = pending_lines(root, swarm, state, found, texts)
    if (swarm / "db").is_dir():
        out += named_cards(root, swarm, names, texts, flip, kept)
    return briefs_, out + named_files(root, targets, names, texts, flip, G.replaceable_31(swarm, root), kept), kept


# --- the update in a private copy ---

class Plan:
    """What an install or an update would do: the files and folders before and after, the bytes to write, its output."""


def edited(swarm: Path, root: Path) -> list:
    """The generated files that differ from what the installed version writes (M8): asked to its own generator, on the
    copy. [] when it cannot say."""
    code = ("import json, runpy, sys; from pathlib import Path; s, r = map(Path, sys.argv[1:3]); "
            "g = runpy.run_path(str(s / 'engine' / 'swarmer.py'), run_name='swarmer_edited'); G = g['G']; "
            "print(json.dumps(G.check(s, r, G.catalog(s, r, g['language'](s)))))")
    if not (swarm / "engine" / "swarmer.py").is_file():
        return []
    try:
        q = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(swarm), str(root)], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=120)
        lines = json.loads(q.stdout.decode("utf-8").splitlines()[-1]) if q.returncode == 0 else []
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return []
    return [x.split(" ", 1)[1] for x in lines if x.startswith("different ")]


def rehearse(root: Path, folder: str, run, flip: bool, targets) -> Plan:
    """Runs `run(copy of the project)` on a private copy of the set, and returns the Plan."""
    root = Path(root)
    rels = set_of(root, folder, targets)
    pl = Plan()
    pl.links = []
    pl.before, pl.dirs_before, odd = scan(root, rels, pl.links)
    if odd:
        raise Error(f"{odd[0]} is a symbolic link")
    top = Path(tempfile.mkdtemp(prefix="swarmer-flip-")).resolve()
    try:
        stage = top / "project"
        stage.mkdir()
        for rel in sorted(pl.dirs_before):
            (stage / rel).mkdir(parents=True, exist_ok=True)
        for rel in pl.before:
            b, mode = read_file(root, rel)
            (stage / rel).write_bytes(b)
            os.chmod(stage / rel, mode)
        for rel in (".codex", ".gemini", ".agents", ".agents/rules", *S.all_names(None, ".swarmer")):   # detect_targets
            if (root / rel).is_dir():
                (stage / rel).mkdir(parents=True, exist_ok=True)
        if S.config(root).get("local"):   # cards outside the swarm folder: read, never written
            f = S.local_agents_file(root, root / folder)
            S.local_folder(stage, stage / folder).mkdir(parents=True, exist_ok=True)
            if f.is_file():
                (stage / f.relative_to(root)).write_bytes(read_file(root, f.relative_to(root).as_posix())[0])
        pl.edited = edited(stage / folder, stage) if flip else []
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                run(stage)
        except (C.Error, OSError) as e:
            raise Error(str(e).replace(str(stage), str(root)))
        pl.out, pl.err = (x.getvalue().replace(str(stage), str(root)) for x in (out, err))
        pl.after, pl.dirs_after, odd = scan(stage, rels)
        if odd:
            raise Error(f"{odd[0]} is a symbolic link")
        pl.entries = entries_of(pl.before, pl.after)
        pl.data = {r: read_file(stage, r)[0] for r, e in pl.entries.items() if e["state"] in ("added", "changed")}
        for rel in pl.dirs_after:                      # a folder that stays keeps its mode
            pl.dirs_after[rel] = pl.dirs_before.get(rel, pl.dirs_after[rel])
    finally:
        shutil.rmtree(top, ignore_errors=True)
    pl.rels = rels
    return pl


def count(pl: Plan) -> dict:
    n = {s: sum(e["state"] == s for e in pl.entries.values()) for s in ("added", "changed", "removed")}
    return n


# --- update ---

def update(SW, src: Path, root: Path, folder: str, run, texts: Texts, dry: bool, targets) -> bool:
    """The update of `folder` by `run(root)`: the migration when it crosses to 6.0, else `run` itself, with every
    refusal before it. Returns whether it migrated."""
    swarm = root / folder
    flip = crossing(src, swarm)
    refuse_started(root, folder, texts)
    waiting, bad, kept = refusals(SW, src, root, folder, targets, texts, flip)
    if waiting or bad:
        raise Error("\n".join((waiting or [texts("flip_refused")]) + bad))
    if not flip and not dry:
        run(root)
        sweep(root, [f"{folder}/{JOURNAL}"])   # what a `restore` killed before its first change left on a finished 6.0
        end_script(root, folder, src)
        return False
    pl = rehearse(root, folder, run, flip, targets)
    late = [r for r in pl.data if r.startswith(f"{folder}/{E.FOLDER}/crossroads/engine/") and r not in pl.before
            and r.endswith(tuple(S.all_names(src, ".new")))]
    if flip and late:   # M13: a .new beside owner.py closes the owner channel
        raise Error("\n".join([texts("flip_refused")] + [texts("flip_edited_engine", path=os.path.splitext(r)[0]) for r in late]))
    if flip:
        bad = [texts("flip_link", path=x) for x in sorted(pl.links) if any(r == x or r.startswith(x + "/") for r in pl.entries)]
        bad += [texts("flip_unwritable", path=x) for x in unwritable(root, folder, pl)]
        if bad:
            raise Error("\n".join([texts("flip_refused")] + bad))
    if pl.err:
        print(pl.err, end="", file=sys.stderr)
    for line in kept:
        print(line)
    if pl.edited:
        print(texts("flip_edited", n=len(pl.edited), paths=", ".join(pl.edited)))
    if dry:
        print(texts("flip_plan", **count(pl)))
        for r, e in pl.entries.items():
            if e["state"] != "kept":
                print(f"  {e['state']}: {r}")
        return flip
    bak = point_of(root, folder)
    came = version_of(swarm)
    point = {"path": bak.name, "sha256": point_sha(stored(pl.before))}
    folders = (pl.dirs_before, pl.dirs_after)
    it = speaks_it(swarm)                            # asked now: half of the way the language file may be missing
    script = (src / "swarmer.sh").read_bytes()
    sha = digest(script)
    try:
        sweep(root, [*pl.entries, f"{folder}/{JOURNAL}"])   # of a run killed before its journal
        make_point(root, bak, pl.before)
        if not_ours(root, folder, sha):                      # the user wrote it since refusals()
            raise Error(texts("flip_moved", path=f"{folder}/{SCRIPT}"))
        put(root, f"{folder}/{SCRIPT}", script, 0o644, sync=True)
        write_journal(root, folder, journal_of("started", came, pl.rels, pl.entries, folders, point, sha))
    except (OSError, C.Error) as e:
        if not os.path.lexists(swarm / JOURNAL):
            for undo in (lambda: drop_script(root, folder, sha), lambda: shutil.rmtree(bak), lambda: shutil.rmtree(partial_of(bak))):
                with contextlib.suppress(OSError, C.Error):
                    undo()
            raise Error(texts("flip_not_started", why=e))
        raise Error(texts("flip_stopped", why=e, command=restore_command(texts, folder, swarm, it)))
    todo = order(pl.entries)
    try:
        for rel in todo:
            if rel in pl.data:
                same(root, rel, pl.before, texts)
                put(root, rel, pl.data[rel], pl.after[rel][2])
        for rel in todo:
            if pl.entries[rel]["state"] == "removed":
                same(root, rel, pl.before, texts)
                drop(root, rel)
        fold(root, pl.dirs_after, pl.dirs_before)
        now = scan(root, pl.rels)[0]
        off = sorted(r for r in set(now) | set(pl.after) if now.get(r, ("",))[0] != pl.after.get(r, ("",))[0])
        if not off:
            end_script(root, folder, src)
            write_journal(root, folder, journal_of("done", came, pl.rels, pl.entries, folders, point, sha))
    except (OSError, C.Error) as e:   # a full disk, a folder closed or a link made meanwhile
        raise Error(texts("flip_stopped", why=e, command=restore_command(texts, folder, swarm, it)))
    if off:
        raise Error(texts("flip_differs", paths=", ".join(off[:8]), command=restore_command(texts, folder, swarm, it)))
    print(pl.out, end="")
    names = Names(src)
    print(texts("flip_done", n=len(names.roles), m=len(names.cores), command=restore_command(texts, folder, swarm)))
    print(texts("flip_point", path=bak.name))
    if "crossroads" in E.enabled(root):
        print_unpinned(swarm, texts)
    return True


def end_script(root: Path, folder: str, src: Path) -> None:
    """The script beside the journal goes when the installed one can do its work: not when the project keeps a
    swarmer.sh of its own, made from the one of 5.x."""
    if (src / "swarmer.sh").is_file() and bytes_at(root, f"{folder}/swarmer.sh") == (src / "swarmer.sh").read_bytes():
        drop_script(root, folder, script_sha(root, folder, src))


def drop_script(root: Path, folder: str, want: str) -> None:
    if not not_ours(root, folder, want):
        drop(root, f"{folder}/{SCRIPT}")


def unwritable(root: Path, folder: str, pl: Plan) -> list:
    """The folders the migration must write in and cannot, asked before the first write: the project's own (the restore
    point), the swarm's (the journal), that of each path that changes; for a folder still to make, the one above it."""
    want = {Path(root), Path(root) / folder}
    for rel, e in pl.entries.items():
        if e["state"] != "kept":
            d = (Path(root) / rel).parent
            while not d.is_dir():
                d = d.parent
            want.add(d)
    return sorted(d.relative_to(root).as_posix() for d in want if not os.access(d, os.W_OK | os.X_OK))


def print_unpinned(swarm: Path, texts: Texts) -> None:
    """M13: the owner channel fails closed when crossroads' engine folder is not as pinned."""
    p = swarm / E.FOLDER / "crossroads" / "engine" / "owner.py"
    if not p.is_file():
        return
    m = type(sys)("swarmer_flip_checks")
    m.__file__ = str(swarm / "engine" / "ecc_core" / "checks.py")
    try:
        sys.modules[m.__name__] = m
        exec(compile(Path(m.__file__).read_bytes(), m.__file__, "exec", dont_inherit=True), m.__dict__)
        hits = m.unpinned(str(p))[0]
    except Exception as e:   # checks.py needs 3.10: the check is then left to its next run
        print(texts("flip_unpinned_unknown", why=f"{type(e).__name__}: {e}"))
        return
    finally:
        sys.modules.pop(m.__name__, None)
    if hits:
        print(texts("flip_unpinned", paths=", ".join(str(x) for x in hits)))


def speaks_it(swarm: Path) -> bool:
    return S.installed_language(swarm) == "it" and (Path(swarm) / C.OLD_MARKS["script"]).is_file()


def knows(p: Path) -> bool:
    """Whether the script `p` has `restore`: one of 5.x has not."""
    try:
        return KNOWS in read_file(p.parent, p.name)[0]
    except (C.Error, OSError):
        return False


def restore_command(texts: Texts, folder: str, swarm: Path, it: "bool | None" = None, want: "str | None" = None) -> str:
    """The way back, as this project can run it now: the script beside the journal while it is there, else the installed
    one, each only if it has `restore`; else the swarmer.sh of 6.0 the user has. A file of the user with the name of the
    first is not named."""
    it = speaks_it(swarm) if it is None else it
    p, want = Path(swarm) / SCRIPT, _journal_now(swarm).get("script") or want
    names = [] if want and not_ours(p.parent.parent, p.parent.name, want) else [SCRIPT]
    script = next((n for n in names if knows(p.with_name(n))), None)
    if script is None and knows(p.with_name("swarmer.sh")):
        script = C.OLD_MARKS["script"] if it else "swarmer.sh"   # sciame.sh only calls it
    word = "ripristina" if it else "restore"
    if script is None:
        return texts("restore_bundle", root=shlex.quote(str(p.parents[len(Path(folder).parts)])), word=word, folder=folder)
    return f"bash {shlex.quote(f'{folder}/{script}')} {word}"


def refuse_started(root: Path, folder: str, texts: Texts) -> None:
    """A migration, or a restore, that did not finish: only `restore` may write."""
    if started(Path(root) / folder):
        raise Error(texts("flip_started", command=restore_command(texts, folder, Path(root) / folder)))


def started(swarm: Path) -> bool:
    return _journal_now(swarm).get("state") == "started"


def _journal_now(swarm: Path) -> dict:
    """The journal as it is, not checked; {} when it is not there or cannot be read."""
    p = Path(swarm) / JOURNAL
    try:
        j = json.loads(p.read_text(encoding="utf-8")) if p.is_file() and not p.is_symlink() else {}
    except (OSError, ValueError):
        j = {}
    return j if isinstance(j, dict) else {}


# --- restore ---

def notices(root: Path, before: dict, names: Names, texts: Texts) -> list:
    """What the restored version will not be able to use: a convening born on 6.0, a brief that names a 6.0 agent."""
    out = []
    state = S.state_dir(root)
    had = {Path(r).stem for r in before if any(r.startswith(d + "/") for d, _e in G.agent_dirs())}
    for conv in sorted(state.iterdir()) if state.is_dir() else []:
        man = next((conv / n for n in MANIFESTS + ("jury.json", "giuria.json") if (conv / n).is_file()), None)
        if man is None or conv.is_symlink():
            continue
        try:
            m = json.loads(man.read_text(encoding="utf-8"))
            born60 = isinstance(m, dict) and (m.get("ids", m.get("sigle")) == 2)
        except (OSError, ValueError):
            born60 = False
        if born60:
            out.append(texts("restore_born60", path=f"{state.name}/{conv.name}"))
            continue
        for parts, linked in briefs(conv, sorted(x.name for x in conv.iterdir() if PHASE.fullmatch(x.name))):
            if linked:
                continue
            try:
                a = AGENT.search((conv / "/".join(parts)).read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            hit = split_agent(a.group(1), prefixes_of(root)) if a else None
            if hit and hit[1] in names.new and a.group(1) not in had:
                out.append(texts("restore_brief", path=f"{state.name}/{conv.name}/{'/'.join(parts)}"))
    return out


def altered(bak: Path, before: dict, folder: str) -> list:
    """The factory files of the restore point that the project had changed before the migration: their sha256 is not
    the one the old FACTORY.json records."""
    fab = {}
    for n in (C.STATE_NAMES["FACTORY.json"], "FACTORY.json"):
        rel = f"{folder}/{n}"
        if rel in before:
            fab.update(json.loads(read_file(bak, esc(rel), single=True)[0].decode("utf-8")))
    return sorted(f"{folder}/{r}" for r, h in fab.items() if f"{folder}/{r}" in before and before[f"{folder}/{r}"][0] != h)


def restore(SW, src: Path, root: Path, folder: str, texts: Texts, dry: bool, yes: bool) -> None:
    """Gives back the installation as it was before the migration: bytes, modes and folders. Every check comes before
    the first write. A restore that was stopped is run again: the restore point is read, never changed, until the
    project is whole. On a journal that says «started», and for what changes while it writes, the user's bytes are saved
    before the path is put back (U-3ed1fce62d6d); on a finished one a changed path refuses."""
    bak, part = point_of(root, folder), partial_of(point_of(root, folder))
    swarm = root / folder
    if agent_uid(SW):
        raise Error(texts("flip_owner"))
    S.no_links(root, swarm)
    j = read_journal(root, folder)
    sha = script_sha(root, folder, src)
    links = []
    now, dirs_now, odd = scan(root, j["set"] if j else set_of(root, folder, G.targets_of(root)), links)
    odd += [x for x in links if j and any(r == x or r.startswith(x + "/") for r in [*j["entries"], *j["folders"]["before"]])]
    second = f"{folder}/{SCRIPT}"
    odd += [p.relative_to(root).as_posix() for p in (saved_of(root, folder), root / second) if p.is_symlink()]
    if odd:
        raise Error("\n".join([texts("restore_refused")] + [texts("flip_link", path=p) for p in odd]))
    if j is None:
        # what a stop leaves when the project is whole: before the journal was written, or after it was removed
        left = [p for p in (part, bak) if p.is_dir() and not p.is_symlink()]
        if bak in left and point_problems(bak, stored(held(bak, now))):
            left = []
        elif (swarm / SCRIPT).is_file() and not not_ours(root, folder, sha) and (left or not list(root.glob(bak.name + ".retired-*"))):
            left.append(swarm / SCRIPT)     # alone it says so too, unless an older swarmer.sh retired the journal
        if not left:
            raise Error(texts("restore_nothing", path=f"{folder}/{JOURNAL}"))
        if not dry:
            it = speaks_it(swarm)
            try:
                sweep(root, [*now, f"{folder}/{JOURNAL}"])
                close_point(root, folder, bak, part, sha)
            except (OSError, C.Error) as e:
                raise Error(texts("restore_differs", paths=e, command=restore_command(texts, folder, swarm, it, sha)))
        print(texts("restore_whole", paths=", ".join(p.name for p in left)))
        return
    before, entries = old_of(j), j["entries"]
    if not os.path.lexists(bak):
        raise Error(texts("restore_nothing", path=bak.name))
    bad = point_problems(bak, stored(before))
    if bad:
        raise Error(texts("restore_damaged", n=len(bad), paths=", ".join(bad[:20])))
    dirs = [r for r in sorted([*before, second]) if (root / r).is_dir()]
    if dirs:
        raise Error("\n".join([texts("restore_refused")] + [texts("restore_folder", path=r) for r in dirs]))
    third = sorted(r for r, e in entries.items() if now.get(r, (None,))[0] not in (e["old"], e["new"]))
    taken = not_ours(root, folder, sha)
    if taken and j["state"] == "done":
        third.append(second)
    if third and j["state"] == "done":
        raise Error(texts("restore_changed", n=len(third), paths=", ".join(third[:20])))
    mine = altered(bak, before, folder)
    if mine:
        print(texts("restore_altered", n=len(mine), paths=", ".join(mine)))
        if not (yes or dry) and any(r.endswith((".py", ".sh")) for r in mine):
            raise Error(texts("restore_confirm"))
    names = Names(src)
    said = notices(root, before, names, texts)
    extra = sorted(set(now) - set(entries))
    put_back = [r for r in order(before) if now.get(r, (None,))[0] != before[r][0] or now[r][2] != before[r][2]]
    gone = [r for r in order(entries) if r not in before and r in now]
    if third or taken:
        over = third + [second] * taken
        print(texts("restore_overwritten", n=len(over), paths=", ".join(over[:20])))
    if extra:
        print(texts("restore_extra", n=len(extra), paths=", ".join(extra[:20])))
    if dry:
        print(texts("restore_plan", n=len(put_back), m=len(gone)))
        for r in put_back + gone:
            print(f"  {r}")
        for line in said:
            print(line)
        return
    it, script = speaks_it(swarm), (src / "swarmer.sh").read_bytes()
    new = not os.path.lexists(swarm / SCRIPT)
    try:
        if taken:
            save(root, folder, second, bytes_at(root, second), texts)
        if new or taken:   # else it stays as it is: the source may be the swarm folder, with a swarmer.sh of the project's own
            sha = digest(script)
            if j.get("script") != sha:
                j = dict(j, script=sha)
                write_journal(root, folder, j)
            put(root, second, script, 0o644, sync=True)
        if j["state"] == "done":
            write_journal(root, folder, dict(j, state="started"))   # from here on, only `restore` may go on
        print(texts("restore_way", command=restore_command(texts, folder, swarm, it)), flush=True)
        off = _give_back(root, folder, j, bak, before, entries, put_back, gone, dirs_now, third, texts)
        if not off:
            close_point(root, folder, bak, part, sha)
    except (OSError, C.Error) as e:
        if new and j["state"] == "done" and not started(swarm) and os.path.lexists(swarm / JOURNAL):   # nothing done yet
            with contextlib.suppress(OSError, C.Error):
                drop_script(root, folder, sha)
        raise Error(texts("restore_differs", paths=e, command=restore_command(texts, folder, swarm, it, sha)))
    if off:
        raise Error(texts("restore_differs", paths=", ".join(off[:8]), command=restore_command(texts, folder, swarm, it)))
    print(texts("restore_done", version=j["from"], n=len(put_back), m=len(gone)))
    if said:
        print("\n".join(said))


def _give_back(root, folder, j, bak, before, entries, put_back, gone, dirs_now, third, texts) -> list:
    """The writes of `restore`, and the check that the project is as it was: the paths that are not."""
    saved = saved_of(root, folder)
    sweep(root, list(entries) + [f"{folder}/{JOURNAL}"] + [(Path(d) / "x").relative_to(root) for d, _dns, _fns in os.walk(saved)])

    known = {(r, x) for r, e in entries.items() for x in (e["old"], e["new"])}   # what needs no copy

    def one(rel, only_save=False):
        now = bytes_at(root, rel)
        if now is not None and (rel, digest(now)) not in known:
            save(root, folder, rel, now, texts)
            known.add((rel, digest(now)))
        if only_save:
            return
        if rel in before:
            put(root, rel, read_file(bak, esc(rel), single=True)[0], before[rel][2])
        else:
            drop(root, rel)
    for rel in third:                # all of them before the first write
        one(rel, True)
    final = [r for r in put_back if r.rsplit("/", 1)[-1] in SCRIPTS]   # the script that knows `restore` goes last
    fold(root, dict(dirs_now, **j["folders"]["before"]), ())
    for rel in [r for r in put_back if r not in final]:
        one(rel)
    for rel in gone:
        if rel.rsplit("/", 1)[-1] not in SCRIPTS:
            one(rel)
    for rel in final:
        one(rel)
    for rel in gone:
        one(rel)

    def differ():
        now = scan(root, j["set"])[0]
        return sorted(r for r in entries if now.get(r, (None,))[0] != entries[r]["old"])
    for rel in differ():             # written by someone while this ran
        one(rel)
    fold(root, j["folders"]["before"], j["folders"]["after"])
    return differ()


def close_point(root: Path, folder: str, bak: Path, part: Path, sha: str) -> None:
    """The end of a restore: the journal, then the restore point, under its unfinished name while it goes, then the
    script that can finish this if it stops."""
    drop(root, f"{folder}/{JOURNAL}")
    if os.path.lexists(part):
        shutil.rmtree(part)
    if bak.is_dir():
        os.rename(bak, part)
        shutil.rmtree(part)
    drop_script(root, folder, sha)
