"""swarmer-ecc: the pack producer of the JT-1 channel (architetto f4_9, U-d38154353c66, AMENDMENT_10).

`ecc pack ITEM --from DIR` writes one ECC item of the families E02 (language agents) and E14 (path rules) to
<state>/ecc/packs/<id>.md, and of E09 (knowledge skills) to <state>/ecc/references/<id>.md, the paths H-042's policy
classes as ecc_pack and ecc_reference (class U, tier T3, cap 8192 B, rendered verbatim as data). Data only: the bytes
are the item's at the active pin, after the stored pin verifies and the file's sha256 equals its MANIFEST row; nothing
of ECC is run, and no ECC text is ever written in the repository (the pack lives in the project's state folder). A pack
reaches a brief only through H-042's gate: a CERT.json that admits its sha256 and the owner's U record.
Refusals, by name (exit 2): an item the ledger does not dispose «as E02», «as E09» or «as E14» (pack-family), bytes that
differ from the pin (pack-sha), a C0/C1 control, a bidi control or text that is not UTF-8 (pack-control), a pack over
the cap (pack-cap), an id another item already holds (pack-collision), a packs/ or references/ that is not a plain
folder or cannot be written, any OSError of the write included (pack-layout, arbitro f4_9 K-068).
"""
from __future__ import annotations
import hashlib, os, re, stat, tempfile
from pathlib import Path

FAMILIES = {"as E02": ("E02", "packs"), "as E14": ("E14", "packs"), "as E09": ("E09", "references")}
CAP = 8192          # H-042 policy.json: «cap» of ecc_pack and ecc_reference
ID = re.compile(r"[A-Za-z0-9_.-]+\.md")         # H-042 policy.json: the file name its «re» accepts
# debugger f4_9 PK-CF: every format (Cf), line/paragraph separator and private-use code point, as fixed ranges (the same
# on every interpreter, unlike unicodedata, whose tables follow the Unicode version of each Python)
CONTROL = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\xad\u0600-\u0605\u061c\u06dd\u070f\u0890\u0891\u08e2\u180e"
                     "\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufeff\ufff9-\ufffb\ue000-\uf8ff\U000110bd\U000110cd"
                     "\U00013430-\U0001343f\U0001bca0-\U0001bca3\U0001d173-\U0001d17a\U000e0000-\U000e007f\U000f0000-\U0010ffff]")
HEAD = "<!-- swarmer-ecc pack {fam} {item} pin {pin} sha256 {sha} -->\n"
HEAD_RE = re.compile(r"<!-- swarmer-ecc pack (E\d\d) (\S+) pin ([0-9a-f]{40}) sha256 ([0-9a-f]{64}) -->\n")


class PackRefused(ValueError):
    def __init__(self, code, why):
        super().__init__(why); self.code = code


def pack_id(fam: str, item: str) -> str:
    """E02 agents/x.md -> E02-x.md; E14 rules/go/testing.md -> E14-go-testing.md; E09 skills/s/references/r.md ->
    E09-s-references-r.md (the top folder dropped, «/» as «-»)."""
    parts = item.split("/")
    if len(parts) < 2 or not parts[-1].lower().endswith(".md"):
        raise PackRefused("pack-family", f"{item} is not a .md item below a family folder")
    parts[-1] = parts[-1][:-3]
    pid = fam + "-" + "-".join(parts[1:]) + ".md"
    if len(pid.encode()) > 200:        # debugger f4_9 A2: NAME_MAX is 255 bytes; the temporary name no longer carries the id
        raise PackRefused("pack-family", f"{item} gives an id of {len(pid.encode())} bytes, over 200")
    if not ID.fullmatch(pid):
        raise PackRefused("pack-family", f"{item} gives the id {pid!r}, outside H-042's [A-Za-z0-9_.-]+\\.md")
    return pid


def render(fam: str, item: str, pin: str, data: bytes) -> bytes:
    sha = hashlib.sha256(data).hexdigest()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as e:
        raise PackRefused("pack-control", f"{item}: not UTF-8 at byte {e.start}") from None
    m = CONTROL.search(text.replace("\r\n", "\n"))
    if m:
        raise PackRefused("pack-control", f"{item}: control or bidi character U+{ord(m.group()):04X} at offset {m.start()}")
    body = text.replace("\r\n", "\n")
    out = (HEAD.format(fam=fam, item=item, pin=pin, sha=sha) + body + ("" if body.endswith("\n") else "\n")).encode()
    if len(out) > CAP:
        raise PackRefused("pack-cap", f"{item}: {len(out)} bytes with the header, H-042's cap is {CAP}")
    return out


def _plain_dir(d: Path, under: Path):
    """packs/ or references/ (and ecc/ above it) must be plain folders, never a link (a write through a link would land
    outside the state folder)."""
    for p in (under, d):
        if os.path.lexists(p):
            st = os.lstat(p)
            if not stat.S_ISDIR(st.st_mode):
                raise PackRefused("pack-layout", f"{p} is not a plain folder (a link or a file)")
    d.mkdir(parents=True, exist_ok=True)


def write(state: Path, fam: str, folder: str, pid: str, item: str, out: bytes) -> Path:
    d = state / folder; _plain_dir(d, state)
    p = d / pid
    if os.path.lexists(p):
        st = os.lstat(p)
        if not stat.S_ISREG(st.st_mode):
            raise PackRefused("pack-layout", f"{p} exists and is not a regular file")
        with open(p, "rb") as fh:      # debugger f4_10 DB-1: the header only, never the whole file (K68-BIG)
            head = fh.read(400)
        m = HEAD_RE.match(head.decode("utf-8", "replace"))
        if not m or m.group(2) != item:
            raise PackRefused("pack-collision", f"{p} holds {m.group(2) if m else 'another file'}, not {item}")
    # arbitro f4_9 K-068: a fresh name from mkstemp (O_EXCL, random, retried), never the pid alone, so a stale
    # `.pack.<pid>.tmp` left by a killed run (a container's fixed pid) neither blocks the write nor is overwritten
    fd, tmp = tempfile.mkstemp(dir=str(d), prefix=".pack.", suffix=".tmp")
    try:
        os.fchmod(fd, 0o644)
        with os.fdopen(fd, "wb") as fh:
            fh.write(out)
        os.replace(tmp, p)
    finally:
        if os.path.lexists(tmp):
            os.unlink(tmp)
    return p


def stale_temps(state: Path, folder: str) -> list:
    """arbitro f4_9 K-068: the `.pack.*.tmp` files left in packs/ or references/, named in `ecc pack`'s output (never
    removed: another run may still be writing one)."""
    d = state / folder
    try:
        return sorted(n for n in os.listdir(d) if n.startswith(".pack.") and n.endswith(".tmp"))
    except OSError:
        return []
