"""swarmer-ecc: verify the user's ECC clone at a pinned commit, in pure Python, and write MANIFEST.tsv + PIN.json.

Never runs git and never runs, sources or imports anything of the clone: .git and the working tree are read as bytes.
Pack reading (idx v2, ofs/ref deltas) is copied from f1/7003a987647a/intake.py (C-09), with loose objects added
(as the tournament's h035_verify.py showed is needed) and fail-closed refusal: a clone that is refused admits 0 files.
"""
from __future__ import annotations
import hashlib, os, re, stat, struct, zlib
from pathlib import Path
import ecc_util as U

CONFIG_OK = re.compile(r"^(core\.(repositoryformatversion|filemode|bare|logallrefupdates|ignorecase|precomposeunicode)|"
                       r"remote\.origin\.(url|fetch|promisor|partialclonefilter)|branch\.[A-Za-z0-9._/-]+\.(remote|merge)|"
                       r"extensions\.(objectformat|partialclone|refstorage))$")   # f4_2 must-fix 9: verify reads no ref
TEXT_EXT = {".md", ".markdown", ".txt", ".json", ".yaml", ".yml", ".toml"}
# f4 C18: every bidi mark and embedding, zero-width joiners, ALM, ESC and the other C0/C1 controls except TAB LF CR
CTRL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u061c\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\U000e0000-\U000e007f]")
CONFIG_KEYS = re.compile(r"[\"']?(hooks|mcpServers|mcp_servers)[\"']?\s*[:=]|^\s*\[\s*(hooks|mcp_servers)\b", re.M)
TYPES = {1: b"commit", 2: b"tree", 3: b"blob", 4: b"tag"}
MANIFEST_HEADER = ["path", "mode", "blob_sha1", "sha256", "bytes", "text", "reason"]


class Refused(Exception):
    pass


def git_config_keys(text):
    keys, sec = [], None
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s[0] in "#;":
            continue
        m = re.match(r'^\[([A-Za-z0-9.-]+)(?:\s+"([^"]*)")?\]$', s)
        if m:
            sec = m.group(1).lower() + ("." + m.group(2) if m.group(2) is not None else ""); continue
        keys.append(f"{sec}.{s.split('=', 1)[0].strip().lower()}")
    return keys


def apply_delta(base, d):
    def varint(i):
        v = s = 0
        while True:
            c = d[i]; i += 1; v |= (c & 0x7F) << s; s += 7
            if not c & 0x80:
                return v, i
    src, i = varint(0); dst, i = varint(i)
    if src != len(base):
        raise Refused("delta base size")
    out = bytearray()
    while i < len(d):
        c = d[i]; i += 1
        if c & 0x80:
            off = size = 0
            for k in range(4):
                if c & (1 << k):
                    off |= d[i] << (8 * k); i += 1
            for k in range(3):
                if c & (1 << (4 + k)):
                    size |= d[i] << (8 * k); i += 1
            out += base[off:off + (size or 0x10000)]
        elif c:
            out += d[i:i + c]; i += c
        else:
            raise Refused("delta opcode 0")
    if len(out) != dst:
        raise Refused("delta result size")
    return bytes(out)


CACHE_BYTES = 32 << 20   # f4_2 AT-035-8: a bounded cache of inflated pack objects (memory O(1) in the clone size)
CHUNK = 1 << 16
TEXT_MAX = 4 << 20


class Store:
    """Loose objects and every idx v2 pack of a .git folder; every object read is hash-checked.
    f4_2 AT-035-8: packs are read by seek from an open file, never whole, and the cache of inflated objects is an LRU
    bounded by CACHE_BYTES, so peak memory is the largest object (and its delta base) plus the bound, not the clone."""

    def __init__(self, g: Path):
        from collections import OrderedDict
        self.loose, self.packs, self.cache, self.cached = {}, [], OrderedDict(), 0
        self.stats = {"loose": 0, "ofs": 0, "ref": 0, "packed": 0}
        od = g / "objects"
        for d in sorted(od.iterdir()) if od.is_dir() else []:
            if len(d.name) == 2 and d.is_dir():
                for f in d.iterdir():
                    self.loose[d.name + f.name] = f
        for ip in sorted((od / "pack").glob("*.idx")) if (od / "pack").is_dir() else []:
            ix = ip.read_bytes()      # the index: 28 B per object, no content
            if ix[:8] != b"\xfftOc\x00\x00\x00\x02":
                raise Refused("pack idx is not v2")
            n = struct.unpack(">I", ix[8 + 255 * 4:8 + 256 * 4])[0]
            shas = ix[1032:1032 + 20 * n]; offs_at = 1032 + 24 * n; large_at = offs_at + 4 * n
            off = {}
            for i in range(n):
                o = struct.unpack(">I", ix[offs_at + 4 * i:offs_at + 4 * i + 4])[0]
                if o & 0x80000000:
                    j = o & 0x7FFFFFFF; o = struct.unpack(">Q", ix[large_at + 8 * j:large_at + 8 * j + 8])[0]
                off[shas[20 * i:20 * i + 20].hex()] = o
            del ix, shas
            fh = open(ip.with_suffix(".pack"), "rb")
            if fh.read(4) != b"PACK":
                fh.close(); raise Refused("pack header")
            self.packs.append((off, fh))

    def close(self):
        for _, fh in self.packs:
            fh.close()
        self.packs = []; self.cache.clear(); self.cached = 0

    @staticmethod
    def _inflate(fh, p):
        fh.seek(p); d = zlib.decompressobj(); out = []
        while not d.eof:
            chunk = fh.read(CHUNK)
            if not chunk:
                raise Refused("truncated pack")
            out.append(d.decompress(chunk))
        return b"".join(out)

    def _remember(self, key, res):
        size = len(res[1])
        if size > CACHE_BYTES // 4:
            return
        self.cache[key] = res; self.cached += size
        while self.cached > CACHE_BYTES:
            _, old = self.cache.popitem(last=False); self.cached -= len(old[1])

    def _at(self, pk, o):
        key = (id(pk[1]), o)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        off, fh = pk
        fh.seek(o); hd = fh.read(32); i = 0
        c = hd[i]; i += 1; t = (c >> 4) & 7
        while c & 0x80:
            c = hd[i]; i += 1
        if t == 6:
            c = hd[i]; i += 1; neg = c & 0x7F
            while c & 0x80:
                c = hd[i]; i += 1; neg = ((neg + 1) << 7) | (c & 0x7F)
            bt, base = self._at(pk, o - neg); res = (bt, apply_delta(base, self._inflate(fh, o + i))); self.stats["ofs"] += 1
        elif t == 7:
            ref = bytes(hd[i:i + 20]).hex(); i += 20
            bt, base = self.get(ref); res = (bt, apply_delta(base, self._inflate(fh, o + i))); self.stats["ref"] += 1
        elif t in TYPES:
            res = (TYPES[t], self._inflate(fh, o + i))
        else:
            raise Refused(f"pack object type {t}")
        self._remember(key, res)
        return res

    def get(self, sha):
        if sha in self.loose:
            raw = zlib.decompress(self.loose[sha].read_bytes()); hd, _, body = raw.partition(b"\x00")
            t = hd.split(b" ")[0]; self.stats["loose"] += 1
        else:
            for pk in self.packs:
                if sha in pk[0]:
                    t, body = self._at(pk, pk[0][sha]); self.stats["packed"] += 1
                    break
            else:
                raise Refused(f"object {sha} not found")
        if hashlib.sha1(t + b" %d\x00" % len(body) + body).hexdigest() != sha:
            raise Refused(f"object {sha} does not hash to its name")
        return t, body


def hash_file(fp, size: int):
    """f4_2 AT-035-8: the blob sha1 and the sha256 of a working file, streamed in chunks."""
    h1 = hashlib.sha1(b"blob %d\x00" % size); h2 = hashlib.sha256()
    with open(fp, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            h1.update(b); h2.update(b)
    return h1.hexdigest(), h2.hexdigest()


def mismatch_cause(fp, size: int, want_sha1: str, want_mode: str, have_mode: str) -> str:
    """f4_2 must-fix 9: why a working file differs (CRLF line ends, a lost exec bit, or its content)."""
    if have_mode != want_mode and hash_file(fp, size)[0] == want_sha1:
        return "mode (exec bits not kept: core.filemode, or a filesystem without exec bits)"
    if size <= CACHE_BYTES:
        b = Path(fp).read_bytes()
        if b"\r\n" in b:
            c = b.replace(b"\r\n", b"\n")
            if hashlib.sha1(b"blob %d\x00" % len(c) + c).hexdigest() == want_sha1:
                return "CRLF line ends (core.autocrlf or a global/system setting)"
    return "content"


def walk_tree(store, sha, prefix=b""):
    t, body = store.get(sha)
    if t != b"tree":
        raise Refused("tree expected")
    i = 0
    while i < len(body):
        sp = body.index(b" ", i); nul = body.index(b"\x00", sp)
        mode, name = body[i:sp], body[sp + 1:nul]; s = body[nul + 1:nul + 21].hex(); i = nul + 21
        if name in (b".", b"..", b".git") or b"/" in name:
            raise Refused("unsafe tree entry name")
        if mode == b"40000":
            yield from walk_tree(store, s, prefix + name + b"/")
        else:
            yield prefix + name, mode.decode(), s


def admit(path: str, mode: str, content: bytes):
    """The text-only rule (C-09): (admitted, reason)."""
    name = path.rsplit("/", 1)[-1].lower(); ext = os.path.splitext(name)[1]
    if mode != "100644":
        return False, "mode " + mode
    if ext not in TEXT_EXT:
        return False, "extension"
    if (name.startswith("hooks") or "hooks" in path.split("/")[:-1] and name.endswith("hooks.json")) and ext == ".json" \
            or "mcp" in name and ext == ".json":
        return False, "hooks or MCP config"
    if content.startswith(b"#!"):
        return False, "shebang"
    try:
        s = content.decode("utf-8")
    except UnicodeDecodeError:
        return False, "not UTF-8"
    if CTRL.search(s) or s.find("\ufeff", 1) != -1:
        return False, "hidden control"
    if ext in (".json", ".toml", ".yaml", ".yml") and CONFIG_KEYS.search(s):
        return False, "hooks or MCP config (content)"   # f4 C26: by content, not only by name
    return True, "ok"


def verify(clone, commit: str) -> dict:
    """Verify the working tree of `clone` against `commit`. Returns a report; report['entries'] is [] when refused."""
    clone = Path(clone); g = clone / ".git"; rep = {"commit": commit, "verdict": "refused", "entries": [], "problems": []}
    store = None
    try:
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise Refused("the pin is a full 40-hex commit id")
        if not g.is_dir() or g.is_symlink():
            raise Refused(".git is not a plain folder")
        bad = [k for k in git_config_keys((g / "config").read_text(encoding="utf-8")) if not CONFIG_OK.match(k)]
        if bad:
            raise Refused("git config keys outside the allowlist: " + ", ".join(sorted(set(bad))))
        hk = sorted(p.name for p in (g / "hooks").iterdir() if not p.name.endswith(".sample")) if (g / "hooks").is_dir() else []
        if hk:
            raise Refused("non-sample git hooks: " + ", ".join(hk))
        store = Store(g)
        t, body = store.get(commit)
        if t != b"commit":
            raise Refused("the pin is not a commit")
        tree = body.split(b"\n", 1)[0].split(b" ")[1].decode()
        want = {}
        for p, m, s in walk_tree(store, tree):
            try:
                ps = p.decode("utf-8")
            except UnicodeDecodeError:
                raise Refused("a non-UTF-8 path in the tree")
            if not U.SAFE_NAME.match(ps):
                raise Refused("a path with control characters in the tree")
            want[ps] = (m, s)
        have = {}
        for dp, dns, fns in os.walk(clone, followlinks=False):
            if Path(dp) == clone and ".git" in dns:
                dns.remove(".git")
            for d in list(dns):
                if os.path.islink(os.path.join(dp, d)):
                    fns.append(d); dns.remove(d)
            for fn in fns:
                fp = os.path.join(dp, fn); rel = os.path.relpath(fp, clone).replace(os.sep, "/")
                st = os.lstat(fp)
                if stat.S_ISLNK(st.st_mode):
                    ln = os.fsencode(os.readlink(fp)); have[rel] = ("120000", len(ln), ln)
                elif stat.S_ISREG(st.st_mode):     # f4_2 AT-035-8: the size only; the bytes are streamed below
                    have[rel] = ("100755" if st.st_mode & 0o111 else "100644", st.st_size, fp)
                else:
                    raise Refused(f"special file {rel}")
        entries, mism, missing, causes = [], [], [], {}
        for p, (m, s) in sorted(want.items(), key=lambda kv: kv[0].encode()):
            if m == "160000":
                rep["problems"].append(f"submodule {p} (not read)"); continue
            if p not in have:
                missing.append(p); continue
            wm, size, src = have[p]
            if wm == "120000":
                h1, h2 = hashlib.sha1(b"blob %d\x00" % size + src).hexdigest(), U.sha256_bytes(src)
            else:
                h1, h2 = hash_file(src, size)
            if h1 != s or wm != m:   # f4 C01: the mode too
                mism.append(p)
                if wm != "120000" and len(mism) <= 200:
                    causes.setdefault(mismatch_cause(src, size, s, m, wm), []).append(p)
                continue
            if m == "120000":
                ok, why = False, "symlink"
            elif m != "100644" or os.path.splitext(p.rsplit("/", 1)[-1].lower())[1] not in TEXT_EXT:
                ok, why = admit(p, m, b"")          # refused by mode or extension: the bytes are not needed
            elif size > TEXT_MAX:       # debugger F7b (N18): a bounded admission; the largest text at the pin is 160 KB
                ok, why = False, "size"
            else:
                ok, why = admit(p, m, Path(src).read_bytes())   # one text file at a time
            entries.append({"path": p, "mode": m, "blob_sha1": s, "sha256": h2,
                            "bytes": size, "text": "y" if ok else "n", "reason": why})
        extra = sorted(set(have) - set(want))
        rep.update(tree=tree, tree_entries=len(want), working_files=len(have), mismatch=mism, missing=missing,
                   extra=extra, objects=dict(store.stats))
        if mism or missing or extra:
            why = "; ".join(f"{k}: {len(v)}" for k, v in sorted(causes.items()))
            raise Refused(f"{len(mism)} mismatched, {len(missing)} missing, {len(extra)} extra" + (f" (cause {why})" if why else ""))
        rep["verdict"] = "verified"; rep["entries"] = entries
        rep["admitted_text"] = sum(e["text"] == "y" for e in entries)
        rep["admitted_exec"] = sum(e["text"] == "y" and e["mode"] == "100755" for e in entries)
        ver = clone / "VERSION"
        rep["version"] = ver.read_text(encoding="utf-8").strip() if "VERSION" in want else None
        lic = next((e for e in entries if e["path"] == "LICENSE"), None)
        rep["license_sha256"] = lic["sha256"] if lic else None
    except Refused as e:
        rep["problems"].append(str(e)); rep["entries"] = []
    except (OSError, ValueError, KeyError, IndexError, zlib.error, struct.error) as e:
        rep["problems"].append(f"unreadable: {type(e).__name__}: {e}"); rep["entries"] = []
    finally:
        if store is not None:
            store.close()
    return rep


def write_manifest(rep: dict, out_dir) -> dict:
    """MANIFEST.tsv (bytewise path order) and PIN.json; nothing is written for a refused clone."""
    if rep["verdict"] != "verified":
        raise Refused("refused clone: no MANIFEST is written")
    out_dir = Path(out_dir)
    msha = U.write_tsv(out_dir / "MANIFEST.tsv", MANIFEST_HEADER, rep["entries"])
    pin = {"format": "swarmer-ecc-pin/1", "commit": rep["commit"], "tree": rep["tree"], "version": rep["version"],
           "manifest_sha256": msha, "license_sha256": rep["license_sha256"], "entries": len(rep["entries"]),
           "upstream": "https://github.com/affaan-m/ECC", "licence": "MIT"}
    psha = U.write_text(out_dir / "PIN.json", U.jdump(pin))
    return {"manifest_sha256": msha, "pin_sha256": psha, **pin}
