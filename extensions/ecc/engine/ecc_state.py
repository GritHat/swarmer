"""swarmer-ecc: the snapshot before an ECC install and the byte-for-byte restore after ECC's own uninstall.

Four states per path: pre (before the install), post (right after it), u0 (right before ECC's own uninstall) and now
(after it). Only ECC's installer runs between pre and post, and only ECC's uninstaller between u0 and now, so: a path
with u0 in {pre, post} is put back to pre (written, recreated or removed); a path with u0 outside {pre, post} was
changed by someone after the install and is DRIFTED: reported with its four sha256, never touched.
Store: <state>/ecc/state/<id>/ (<state> = swarmer's state folder, .swarmer or .sciame)/{SNAPSHOT.tsv, POST.tsv, objects/<sha256>}; ids are content addresses.
"""
from __future__ import annotations
import codecs, hashlib, json, os, re, stat
from pathlib import Path
import ecc_util as U


class StateRefused(Exception):
    """A snapshot that cannot be stored faithfully: refused, naming the path, before any write."""


def name_ok(p: str) -> None:
    """f4_2 AT-035-4 (H-C): a name that is not UTF-8 (a surrogate escape) or that holds TAB, LF, CR or NUL is refused
    by name before any write; the TSV of the store could not hold it (FORMATS_2 A.3)."""
    try:
        p.encode("utf-8")
    except UnicodeEncodeError:
        raise StateRefused(f"a file name that is not UTF-8: {p.encode('utf-8', 'backslashreplace').decode('ascii', 'backslashreplace')}; "
                           "rename it or move it out of the write set, then run the snapshot again")
    for ch, what in (("\t", "TAB"), ("\n", "LF"), ("\r", "CR"), ("\x00", "NUL")):
        if ch in p:
            raise StateRefused(f"a file name holding {what}: {p!r}")


# f4_2 AT-035-5 (avversario N1): the values of `env` (at any depth) and of `apiKeyHelper` in a JSON file never enter
# the store; each is replaced by its sha256, and the restore rebuilds the file only from the values present now.
STR = re.compile(r'"(?:[^"\\\x00-\x1f]|\\.)*"')
MARK = "swarmer-ecc-redacted:sha256:"


# f4_3 K-010 (arbiter A11, V2 Q3-Q5): the secret subtrees are named by key at any depth: env, headers (MCP HTTP
# servers), apiKeyHelper, mcpServers (every string of a server: args and urls carry tokens), and any key whose name
# says token, secret, password, api key, authorization, credential, bearer, cookie or private key. Every string value under one is redacted.
SECRET_TREE = {"env", "headers", "apiKeyHelper", "mcpServers"}
SECRET_NAME = re.compile(r"token|secret|passw|api[_-]?key|authorization|credential|bearer|cookie|private[_-]?key", re.I)


class Pairs(list):
    """A JSON object as its (key, value) pairs, every duplicate kept (object_pairs_hook): json.loads keeps only the
    last duplicate, and the first env of `{"env":{…},"env":{}}` would then escape the redaction (K-010)."""


def _loads_pairs(text: str):
    return json.loads(text, object_pairs_hook=Pairs, parse_int=Num, parse_float=Num)


def _secrets(o, under=False) -> set:
    out = set()
    if isinstance(o, Pairs):
        for k, v in o:
            out |= _secrets(v, under or k in SECRET_TREE or bool(SECRET_NAME.search(k)))
    elif isinstance(o, dict):
        for k, v in o.items():
            out |= _secrets(v, under or k in SECRET_TREE or bool(SECRET_NAME.search(k)))
    elif isinstance(o, list):
        for v in o:
            out |= _secrets(v, under)
    elif isinstance(o, (str, Num)) and under:     # debugger f4_3 D2 (R02 d): a number under a secret key is a secret
        out.add(o)
    return out


class Num(str):
    """A JSON number kept as its literal text (parse_int/parse_float), so that a numeric secret can be found and
    replaced in the text like a string (debugger f4_3 D2)."""


# a JSON string token, or a number token outside any string (finditer goes left to right, so a string is consumed
# whole before its digits could match)
TOK = re.compile(r'"(?:[^"\\\x00-\x1f]|\\.)*"|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?')


def _tokens(text: str):
    """debugger f4_3 D2 (R02 a-c): every string token, key or value, and every number token, with its decoded value
    (a Num for a number)."""
    for m in TOK.finditer(text):
        g = m.group(0)
        if g[0] != '"':
            yield m, Num(g); continue
        try:
            yield m, json.loads(g)
        except ValueError:
            continue


def _value_tokens(text: str):
    """The JSON string tokens that are values (not keys), with their decoded value."""
    for m in STR.finditer(text):
        rest = text[m.end():m.end() + 64].lstrip()
        if rest.startswith(":"):
            continue
        try:
            yield m, json.loads(m.group(0))
        except ValueError:
            continue


# the bytes that make an unparsable or big JSON-shaped file a refusal: a secret key (any case, quoted or not) or any
# \u escape (a key spelled «\u0065nv» is env to the harness, and no byte regex sees it)
SECRET_KEY = re.compile(rb'(?i)(env|headers|apiKeyHelper|mcpServers|(token|secret|passw|api[_-]?key|authorization|credential|'
                        rb'bearer|cookie|private[_-]?key)[\w-]{0,64})["\']?\s*:|\\u[0-9a-fA-F]{4}')
# (no leading [\w-]*: on a long word run it backtracked quadratically, a 2 MiB file hung the scan; found at f4_3 run 3)
WIDE_BOMS = (b"\x00\x00\xfe\xff", b"\xff\xfe\x00\x00", b"\xfe\xff", b"\xff\xfe")


def wide(head: bytes) -> bool:
    """f4_3 K-010: UTF-16 or UTF-32 bytes (a BOM, or a NUL in the first two bytes, as JSON text in a wide encoding has)."""
    return head.startswith(WIDE_BOMS) or b"\x00" in head[:2]


def json_shaped(name: str, head: bytes) -> bool:
    """r2 (N06, N19): a .json/.jsonc name, or bytes whose first non-blank byte (after a BOM) opens an object or a list.
    f4_3 K-010: wide bytes are decoded first, so a UTF-16 settings file without the name is JSON-shaped too."""
    if name.endswith((".json", ".jsonc")):
        return True
    h = head[3:] if head.startswith(b"\xef\xbb\xbf") else head
    if wide(head):
        for enc in ("utf-32", "utf-16") if head.startswith(WIDE_BOMS[:2]) else ("utf-16", "utf-32") if head.startswith(WIDE_BOMS[2:]) \
                else ("utf-16-le", "utf-16-be", "utf-32-le", "utf-32-be"):
            try:
                t = head[:len(head) - len(head) % 4].decode(enc)
            except UnicodeDecodeError:
                continue
            if t.lstrip("\ufeff \t\r\n")[:1] in ("{", "["):
                return True
        return False
    return h.lstrip()[:1] in (b"{", b"[")


def redact(b: bytes, name: str = ""):
    """(stored bytes, redacted?) for one file: a JSON file with env or apiKeyHelper values gets each value token
    replaced by «MARK + sha256(value)»; any other file is stored as is."""
    shaped = json_shaped(name, b[:4096])
    if shaped and wide(b[:4]):      # f4_3 K-010 (A11 utf16): never parsed in a guessed encoding, never stored
        raise StateRefused("a JSON-shaped file that is not UTF-8 (UTF-16 or UTF-32)")
    try:
        text = b.decode("utf-8")
    except UnicodeDecodeError:
        if shaped:                  # f4_3 K-010: a JSON-shaped file must be UTF-8 to be redacted, else it is refused
            raise StateRefused("a JSON-shaped file that does not decode as UTF-8")
        return b, False
    try:
        sec = _secrets(_loads_pairs(text))      # f4_3 K-010 (A11 dup_env): every duplicate key is kept
    except (ValueError, RecursionError):      # debugger F2 (N06): an unparsable JSON that may hold secrets is never stored as is
        if shaped and SECRET_KEY.search(b):     # r2: also an extensionless JSON-shaped file
            raise StateRefused("a file holding a secret key (env, headers, apiKeyHelper, mcpServers, a token…) or a "
                               "\\u escape that does not parse as JSON")
        return b, False
    sec = {v for v in sec if v}
    if not sec:
        return b, False
    out, last = [], 0
    for m, v in _tokens(text):      # debugger f4_3 D2: a key or value that holds a secret anywhere, and the numbers
        hit = v in sec if isinstance(v, Num) else isinstance(v, str) and any(x in v for x in sec)
        if hit:
            out += [text[last:m.start()], '"' + MARK + hashlib.sha256(v.encode("utf-8")).hexdigest() + '"']; last = m.end()
    out.append(text[last:])
    return "".join(out).encode("utf-8"), True


def unredact(stored: bytes, live: bytes | None, want_sha256: str):
    """The original bytes, rebuilt from the redacted copy and the values the live file holds now; None when the
    values are gone (the restore then refuses that path: the values were never stored)."""
    vals = {}
    if live is not None:
        try:
            lt = live.decode("utf-8")
        except UnicodeDecodeError:
            lt = ""
        for m, v in _tokens(lt):        # debugger f4_3 D2: keys and numbers too (a number's value is its literal)
            vals.setdefault(hashlib.sha256(v.encode("utf-8")).hexdigest(), m.group(0))
    text = stored.decode("utf-8"); out, last, missing = [], 0, 0
    for m in STR.finditer(text):
        tok = m.group(0)
        if tok.startswith('"' + MARK):
            h = tok[1 + len(MARK):-1]
            if h not in vals:
                missing += 1; continue
            out += [text[last:m.start()], vals[h]]; last = m.end()
    out.append(text[last:])
    b = "".join(out).encode("utf-8")
    return b if not missing and U.sha256_bytes(b) == want_sha256 else None

HEAD = ["path", "kind", "sha256", "mode"]
# f4 C11a, C13: the harness's own runtime and secrets are never snapshotted (and so never removed or copied).
# Kept as the documented list of what Claude Code writes at run time; since f4_4 it decides nothing (KEEP does).
RUNTIME = {".credentials.json", "todos", "projects", "sessions", "shell-snapshots", "statsig", "history.jsonl", "ide",
           "logs", "file-history", "session-env"}
# f4_4 K-027 (V2 Q3): an allowlist, not a skip list. Under the harness folder only these top-level names are stored:
# the configuration Claude Code reads and ECC's installer writes (claude-home.js and install-modules.json at
# 4adeee67, read as text: agents, commands, skills, rules, hooks, scripts, docs, mcp-configs, .claude-plugin,
# the-security-guide.md, ecc/install-state.json, settings.json merged), plus the names the disclosure's write set
# gives (`keep=`, ecc.py _keep). Anything else (uploads, backups, cache, .claude.json, plugins, a new runtime folder of
# a later Claude Code) never enters the store, so it is never copied, never removed and never restored.
KEEP = {"agents", "commands", "skills", "rules", "hooks", "scripts", "docs", "mcp-configs", "output-styles",
        ".claude-plugin", "ecc", "settings.json", "settings.local.json", "CLAUDE.md", "AGENTS.md",
        "the-security-guide.md"}


def _skip(root: Path, p: Path, harness=None, keep=()) -> bool:
    """debugger f4_3 D5 (A2): the rule applies under the harness folder whatever its name (CLAUDE_CONFIG_DIR).
    f4_4 K-027: under it, a top-level name outside KEEP ∪ keep is skipped (an allowlist)."""
    rel = os.path.relpath(p, root).split(os.sep)
    is_h = root.name == ".claude" or (harness is not None and os.path.abspath(root) == os.path.abspath(harness))
    return p.name == ".credentials.json" or (is_h and rel[0] not in (KEEP | set(keep)))


BIG = 1 << 20


class Big(str):
    """A file over BIG bytes: its path, copied to the store in chunks at save time. `secret` is set at scan when the
    file is JSON-shaped and names env or apiKeyHelper (r2: such a file is refused at save, never stored, never parsed)."""
    secret = False


def scan(roots: list[Path], harness=None, keep=()) -> dict:
    """path → (kind, sha256, mode, bytes) for every regular file, symlink and folder under the roots (files or folders)."""
    out = {}
    for r in roots:
        r = Path(r)
        if r.is_symlink() or r.is_file():
            items = [r]
        elif r.is_dir():
            items = []
            for dp, dns, fns in os.walk(r, followlinks=False):
                dns[:] = [d for d in dns if not _skip(r, Path(dp) / d, harness, keep)]
                items += [Path(dp) / f for f in fns if not _skip(r, Path(dp) / f, harness, keep)] + \
                    [Path(dp) / d for d in dns if os.path.islink(os.path.join(dp, d))]
                if Path(dp) != r:   # f4 C31: a folder keeps its mode
                    name_ok(str(dp)); out[str(dp)] = ("dir", "", oct(os.lstat(dp).st_mode & 0o777), None)
        else:
            out[str(r)] = ("absent", "", "", None)
            # f4_6 sicurezza-difensiva-3 (M13): the absent folders above an absent root are recorded too, so restore can
            # remove the ones ECC's installer created (an empty ~/.claude left after the restore)
            up = r.parent
            while up != up.parent and not os.path.lexists(up):
                out[str(up)] = ("absent", "", "", None); up = up.parent
            continue
        for p in items:
            name_ok(str(p))
            st = os.lstat(p)
            if stat.S_ISLNK(st.st_mode):
                b = os.fsencode(os.readlink(p)); out[str(p)] = ("symlink", U.sha256_bytes(b), "", b)
            elif stat.S_ISREG(st.st_mode):
                if st.st_size > BIG:     # debugger F8b (N19), r2: every big file (.json and .jsonc too) is streamed
                    h = hashlib.sha256(); bg = Big(str(p)); tail = b""; shaped = None
                    dec = codecs.getincrementaldecoder("utf-8")()
                    with open(p, "rb") as f:
                        for c in iter(lambda: f.read(1 << 16), b""):
                            h.update(c)
                            if shaped is None:
                                shaped = json_shaped(p.name, c[:4096])
                                if shaped and wide(c[:4]):      # f4_3 K-010: a wide JSON-shaped file is refused
                                    bg.secret = True
                            if shaped and not bg.secret:
                                try:
                                    dec.decode(c)
                                except UnicodeDecodeError:      # f4_3 K-010: not UTF-8: refused, never stored
                                    bg.secret = True
                            if shaped and not bg.secret and SECRET_KEY.search(tail + c):
                                bg.secret = True
                            tail = c[-64:]
                    out[str(p)] = ("file", h.hexdigest(), oct(st.st_mode & 0o777), bg)
                else:
                    b = p.read_bytes(); out[str(p)] = ("file", U.sha256_bytes(b), oct(st.st_mode & 0o777), b)
    return out


def save(store: Path, name: str, snap: dict) -> str:
    red = {}
    for p in snap:              # f4_2 AT-035-4: every name is checked before the first write
        name_ok(p)
        k, h, m, b = snap[p]
        if k == "file" and isinstance(b, Big):
            if b.secret:        # r2: the PATCH_B path stored a big .jsonc holding env in clear
                raise StateRefused(f"{p}: over 1 MiB, JSON-shaped, and naming a secret key or not UTF-8: not parsed, not stored; "
                                   "move it out of the write set, then snapshot again")
            continue
        if k == "file" and b is not None and len(b) <= (1 << 20):     # F2 + F8a: refused before any write
            try:
                red[p] = redact(b, p)
            except StateRefused as e:
                raise StateRefused(f"{p}: {e}; fix its syntax or move it out of the write set, then snapshot again")
        elif k == "file" and b is not None and json_shaped(p, b[:4096]) and SECRET_KEY.search(b):
            raise StateRefused(f"{p}: over 1 MiB and naming a secret key: not parsed, not stored")
    objs = store / "objects"; objs.mkdir(parents=True, exist_ok=True)
    for d in (store, objs):     # f4 C13: the store holds copies of the user's settings: owner only
        os.chmod(d, 0o700)
    rows = []
    for p in sorted(snap, key=lambda x: x.encode()):
        k, h, m, b = snap[p]
        if b is not None:
            data, rd = red.get(p, (b, False))       # F8a (N19): only files <= 1 MiB are parsed for secrets
            obj = objs / (h + ".redacted" if rd else h)     # a redacted copy never carries the original's name alone
            if not obj.exists() and isinstance(b, Big):     # F8b: streamed copy, checked against the scan's sha256
                fd = os.open(obj, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600); hh = hashlib.sha256()
                with os.fdopen(fd, "wb") as f, open(b, "rb") as s:
                    for c in iter(lambda: s.read(1 << 16), b""):
                        hh.update(c); f.write(c)
                if hh.hexdigest() != h:
                    os.unlink(obj); raise StateRefused(f"{p} changed during the snapshot; run it again")
            elif not obj.exists():
                fd = os.open(obj, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "wb") as f:
                    f.write(data)
        rows.append({"path": p, "kind": k, "sha256": h, "mode": m})
    return U.write_tsv(store / name, HEAD, rows)


def load(store: Path, name: str) -> dict:
    try:
        rows = U.read_tsv(store / name)
        for i, r in enumerate(rows, 2):     # f4_20 revision RV5 (debugger D5, avversario N11b): a path the scan refuses
            try:                            # (a NUL, TAB, CR, LF or non-UTF-8 name) is a cut store file, never restored
                name_ok(r["path"])
            except StateRefused as e:
                raise ValueError(f"{name}: line {i}: {str(e).split(':')[0]}") from None
        return {r["path"]: (r["kind"], r["sha256"], r["mode"]) for r in rows}
    except KeyError as e:       # f4_19 revision RV4 (debugger D4, avversario I1): a header edited is a cut store file
        raise ValueError(f"{name}: the column {e} is missing from its header") from None


def links_out(snap: dict, roots) -> list:
    """debugger f4_4 F5 (A01): the symlinks of a scan whose resolved target lies outside every resolved root (a link
    agents → ~/dot/agents, settings.json → ~/dot/settings.json, AGENTS.md → elsewhere); a link inside a root is seen."""
    rr = [os.path.join(os.path.realpath(os.path.dirname(r)), os.path.basename(r)) for r in roots]   # a root's own link is not its target
    def under(t):
        return any(t == r or t.startswith(r.rstrip(os.sep) + os.sep) for r in rr)
    return sorted(p for p, v in snap.items() if v[0] == "symlink" and not under(os.path.realpath(p)))


def hard_links(snap: dict) -> list:
    """f4_5 K-032 (AMENDMENT_6 H-035 D2, V2 Q1): the regular files of a scan that share their inode with another name
    (st_nlink > 1). ECC's installer (fs.copyFileSync) writes through the shared inode, so the twin outside the roots
    keeps ECC's bytes after any restore: refused by name at snapshot and at restore, as F5 refuses symlinks."""
    out = []
    for p, v in snap.items():
        if v[0] != "file":
            continue
        try:
            n = os.lstat(p).st_nlink
        except OSError:
            continue        # gone since the scan: the next scan sees it
        if n > 1:
            out.append((p, n))
    return sorted(out, key=lambda x: x[0].encode())


def hard_link_refusal(hl, step: str) -> "StateRefused":
    p, n = hl[0]
    return StateRefused(f"{p} is a hard link (st_nlink {n}): ECC's installer would write through the shared inode into "
                        f"a file outside the write set, and restore could not put it back; {step} refused before any "
                        "write: replace it by a plain copy of its own (or move it out of the write set), then snapshot again"
                        + (f" ({len(hl) - 1} more)" if len(hl) > 1 else ""))


def _inside(p: str, roots) -> bool:
    """f4 C12, C19: p is under a root and no component between the root and p is a symlink."""
    for r in roots:
        r = os.path.abspath(r)
        ap = os.path.abspath(p)
        if ap != r and not ap.startswith(r + os.sep):
            continue
        cur = r
        if os.path.islink(cur):
            return False
        for part in os.path.relpath(ap, r).split(os.sep)[:-1] if ap != r else []:
            cur = os.path.join(cur, part)
            if os.path.islink(cur):
                return False
        return True
    return False


# debugger f4_6 D4 (C02): the files ECC's own uninstall rewrites (M13 sicurezza-difensiva-3; state-store/index.js
# resolveStateStorePath = HOME/.claude/ecc/state.db). Any other pre-absent file rewritten after u0 is the user's: DRIFTED
UNINSTALLER_REWRITES = (os.sep + os.path.join(".claude", "ecc", "state.db"),)


def _top_keys(b):
    """f4_19 (AMENDMENT_29 item 4): the top-level object of a settings file as {key: value}, or None when the bytes are
    not UTF-8 JSON holding one object with distinct keys (nested objects stay Pairs: compared in order)."""
    if b is None:
        return None
    try:
        o = _loads_pairs(b.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
    if not isinstance(o, Pairs) or len({k for k, _ in o}) != len(o):
        return None
    return dict(o)


def _json_keys(p: str):
    """The top-level key names of the JSON object at p (names only, never a value), or None."""
    try:
        o = _top_keys(Path(p).read_bytes()) if os.path.isfile(p) and not os.path.islink(p) else None
    except OSError:
        return None
    return sorted(o) if o is not None else None


def restore(store: Path, roots: list[Path], yes: bool = False, force=(), harness=None, keep=(), ecc_keys=None) -> dict:
    """Put back pre wherever u0 is pre or post and now is still one of pre, post, u0; report DRIFTED otherwise.
    Without yes, only the plan is returned. `force` names DRIFTED paths the user, having seen them, wants put back to
    pre anyway (an uninstaller that leaves a third form, e.g. «{}» for a settings file that did not exist).
    f4_19 (AMENDMENT_29 item 4, Q2 RUN §6.4): `ecc_keys` are the settings.json keys the disclosure names as ECC's. The
    harness's settings.json that did not exist before, that ECC's install wrote and nobody changed until u0, and that
    now holds only keys of ecc_keys, each with the value ECC wrote, is attributed to ECC's uninstaller (it rewrites the
    file, e.g. to {"includeCoAuthoredBy": false}, instead of removing it): put back to absent and listed under
    left_by_uninstaller with its keys. Any other DRIFTED settings.json names its top-level keys (names only).
    f4_19 (AMENDMENT_30 item 11, K-118): the folder sweeps skip every path already reported DRIFTED, so a folder the user
    made under a root after the install stays."""
    force = {str(x) for x in force}
    sett = os.path.join(str(harness), "settings.json") if harness is not None else None
    pre, post, u0 = (load(store, n) for n in ("SNAPSHOT.tsv", "POST.tsv", "U0.tsv"))
    now_full = scan(roots, harness, keep)
    hl = hard_links(now_full)
    if hl:      # f4_5 K-032: a file hard-linked now is refused before any write (the plan too), never written through
        raise hard_link_refusal(hl, "restore")
    now = {k: v[:3] for k, v in now_full.items()}
    A = ("absent", "", "")
    rep = {"ok": [], "written": [], "recreated": [], "removed": [], "drifted": [], "refused": [], "plan": [],
           "left_by_uninstaller": []}
    paths = sorted(set(pre) | set(post) | set(u0) | set(now), key=lambda x: (x.count(os.sep), x.encode()))   # f4_7 V6-5: os.sep
    same = lambda x, y: x[:2] == y[:2]
    for p in paths:
        a, b, c, n = pre.get(p, A), post.get(p, A), u0.get(p, A), now.get(p, A)
        if same(n, a) and (n[0] not in ("file", "dir") or n[2] == a[2]):
            rep["ok"].append(p); continue
        if not _inside(p, roots):      # f4 C12, C19: never a write outside the roots or through a symlink
            rep["refused"].append({"path": p, "why": "outside the roots or under a symlink"}); continue
        # f4_6 sicurezza-difensiva-3 (M13, U1 without --force): a file absent before the install, written by it and left
        # as it was until u0 (u0 = post), that ECC's uninstall then rewrote (ECC's own ~/.claude/ecc/state.db). Only
        # ECC's uninstaller runs between u0 and now (the module's premise), so it is put back to absent, named in its own
        # list with its four sha256, and never counted as removed or restored
        if a[0] == "absent" and b[0] == "file" and same(c, b) and n[0] == "file" and not same(n, c) and p not in force \
                and p.endswith(UNINSTALLER_REWRITES):     # debugger f4_6 D4 (C02): only the path ECC's uninstaller rewrites
            rep["left_by_uninstaller"].append({"path": p, "pre": a[1], "post": b[1], "u0": c[1], "now": n[1]})
            rep["plan"].append(p)
            if yes:
                Path(p).unlink()
            continue
        # f4_19 (AMENDMENT_29 item 4): ECC's own settings.json, rewritten by its uninstaller to a part of what its
        # install wrote, holding only keys the disclosure names as ECC's (Q2 core: {"includeCoAuthoredBy": false})
        if a[0] == "absent" and b[0] == "file" and same(c, b) and n[0] == "file" and not same(n, b) and p not in force \
                and p == sett and ecc_keys:
            ob = store / "objects" / b[1]
            postk = _top_keys(ob.read_bytes() if ob.is_file() else None)
            nowk = _top_keys(Path(p).read_bytes())
            if postk is not None and nowk and set(nowk) <= set(ecc_keys) and all(k in postk and postk[k] == nowk[k] for k in nowk):
                rep["left_by_uninstaller"].append({"path": p, "pre": a[1], "post": b[1], "u0": c[1], "now": n[1],
                                                   "keys": sorted(nowk)})
                rep["plan"].append(p)
                if yes:
                    Path(p).unlink()
                continue
        # f4 C10, C11b: someone else wrote it after u0 (now is none of pre, post, u0), or u0 itself was not ECC's
        if p not in force and (not (same(c, a) or same(c, b)) or
                               not (same(n, a) or same(n, b) or same(n, c) or n[0] == "absent")):
            dr = {"path": p, "pre": a[1], "post": b[1], "u0": c[1], "now": n[1]}
            if os.path.basename(p) == "settings.json" and n[0] == "file":     # f4_19 item 4: its keys, never a value
                ks = _json_keys(p)
                dr["keys"] = ks if ks is not None else "not a JSON object"
                dr["why"] = ("keys the disclosure names as ECC's: " + (", ".join(sorted(ecc_keys or ())) or "none") +
                             "; kept: the file is not only ECC's rewrite of its own install, so it is left as it is "
                             "; ecc restore --yes --force PATH puts it back to before the install, losing its content")
            rep["drifted"].append(dr); continue
        if n[0] == "dir" and a[0] in ("file", "symlink") or n[0] == "symlink" and a[0] == "dir":   # f4 C32, C12: a
            # type change is reported, never forced (a chmod or mkdir through a symlink would write outside the roots)
            rep["drifted"].append({"path": p, "pre": a[1], "post": b[1], "u0": c[1], "now": "dir"}); continue
        rep["plan"].append(p)
        if not yes:
            continue
        q = Path(p)
        if a[0] == "dir":
            q.mkdir(parents=True, exist_ok=True); os.chmod(q, int(a[2], 8) if a[2] else 0o755)
            rep["recreated" if n[0] == "absent" else "written"].append(p); continue
        if a[0] == "absent":
            if n[0] != "dir":
                rep["removed"].append(p); q.unlink()
            continue
        ob = store / "objects" / a[1]
        if ob.is_file():
            data = ob.read_bytes()
        elif (store / "objects" / (a[1] + ".redacted")).is_file():   # f4_2 AT-035-5: rebuilt from the live values
            live = Path(p).read_bytes() if n[0] == "file" else None
            data = unredact((store / "objects" / (a[1] + ".redacted")).read_bytes(), live, a[1])
            if data is None:
                rep["refused"].append({"path": p, "why": "its env/apiKeyHelper values were never stored and are not in "
                                                         "the file now: put them back by hand"}); continue
        else:
            rep["refused"].append({"path": p, "why": "store object missing"}); continue
        if U.sha256_bytes(data) != a[1]:    # f4 C19: an object is used only if it still hashes to its name
            rep["refused"].append({"path": p, "why": "store object does not match its sha256"}); continue
        q.parent.mkdir(parents=True, exist_ok=True)
        if q.is_symlink() or q.is_file():
            q.unlink()
        if a[0] == "symlink":
            os.symlink(os.fsdecode(data), q)
        else:
            fd = os.open(q, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), int(a[2], 8))
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            os.chmod(q, int(a[2], 8))
        (rep["recreated"] if n[0] == "absent" else rep["written"]).append(p)
    drifted = {d["path"] for d in rep["drifted"]}     # f4_19 K-118: a DRIFTED path is left as it is, by every sweep
    if yes:   # folders the install created, emptied by the above, deepest first
        for p in sorted((p for p in now if now[p][0] == "dir" and pre.get(p, A)[0] == "absent"), key=lambda x: -x.count(os.sep)):   # f4_7 V6-5: os.sep (VERDICT §6.4)
            if p not in drifted and u0.get(p, A)[0] in ("dir", "absent") and _inside(p, roots) and Path(p).is_dir() and not any(Path(p).iterdir()):
                Path(p).rmdir(); rep["removed"].append(p)
        # f4_6 sicurezza-difensiva-3 (M13): a root folder absent at the snapshot, and the absent folders above it, that
        # are empty real folders now are removed, deepest first (ECC's installer created them)
        for p in sorted((p for p in pre if pre[p][0] == "absent" and (p in {str(r) for r in roots} or any(
                str(r).startswith(p.rstrip(os.sep) + os.sep) for r in roots))), key=lambda x: -x.count(os.sep)):   # f4_7 V6-5: os.sep (VERDICT §6.4)
            q = Path(p)
            if p not in drifted and q.is_dir() and not q.is_symlink() and not any(q.iterdir()):
                q.rmdir(); rep["removed"].append(p)
    return rep
