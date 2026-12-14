"""swarmer-ecc: shared helpers (standard library only). Frozen JSON form of SELECTION Appendix A."""
from __future__ import annotations
import hashlib, json, os, re
from pathlib import Path

SAFE_NAME = re.compile(r"^[^\x00-\x1f\x7f\t\n\r]+$")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p) -> str:
    return sha256_bytes(Path(p).read_bytes())


def jdump(o) -> str:
    """FORMATS_2 A.1 (FMT-2): a NaN or an infinity raises ValueError at write time."""
    return json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"


def write_bytes(p, b: bytes) -> str:
    """f4_19 (AMENDMENT_29 item 10, f4_18 §6 item 7): a state file is written by rename. The bytes go to a new file
    beside p (O_EXCL, never through a link), then os.replace puts it at p: a reader sees the old file or the new one, never
    a cut one, and a symlink or a hard link at p is replaced, never written through. Returns the sha256 of the bytes."""
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.parent / f".{p.name}.{os.getpid()}.tmp"
    try:
        os.unlink(tmp)          # a stale temporary of this pid (a crash): ours by name, removed, never followed
    except FileNotFoundError:
        pass
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o666)
    except OSError as e:    # 1.0.1 (I3): the folder that takes no new file is named, never the temporary that was not made
        raise type(e)(e.errno, f"{e.strerror} (no new file can be made in the folder {p.parent}, so {p.name} cannot be "
                               "written)", str(p.parent)) from None
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(b); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, p)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return sha256_bytes(b)


def write_text(p, s: str) -> str:
    """Write UTF-8 with LF line ends, by rename (write_bytes); return the sha256 of the bytes written."""
    return write_bytes(p, s.encode("utf-8"))


TSV_MAX = 131072     # FORMATS_2 A.3 with the xcheck's correction 1: a field holds at most 131 072 characters


class TSVRefused(ValueError):
    """FORMATS_2 A.3 (FMT-3): no quoting, no escaping; a bad field or file is refused, naming it."""


def tsv_cell(v, field: str = "", n: int = 0) -> str:
    s = "" if v is None else str(v)
    for ch, what in (("\t", "TAB"), ("\n", "LF"), ("\r", "CR"), ("\x00", "NUL")):
        if ch in s:
            raise TSVRefused(f"row {n} field {field}: holds {what}")
    if s.startswith('"'):
        raise TSVRefused(f"row {n} field {field}: begins with a quote")
    if len(s) > TSV_MAX:
        raise TSVRefused(f"row {n} field {field}: {len(s)} characters > {TSV_MAX}")
    return s


def write_tsv(p, header: list, rows: list) -> str:
    """Every cell is checked before anything is written: a refusal leaves no file."""
    out = ["\t".join(tsv_cell(h, "header", 0) for h in header)]
    out += ["\t".join(tsv_cell(r.get(h), h, i) for h in header) for i, r in enumerate(rows, 1)]
    return write_text(p, "\n".join(out) + "\n")


def read_tsv(p) -> list[dict]:
    """FORMATS_2 A.3: the bytes split on LF only and each line on TAB only; refused, naming the line, on a BOM, a CR
    before an LF, a last line without an LF, a row with another field count than the header, a field beginning
    with a quote."""
    return parse_tsv(Path(p).read_bytes(), p)


def parse_tsv(b: bytes, p) -> list[dict]:
    """read_tsv on bytes already read (1.0.1, §3 E: the ledger is read once, hashed and parsed from the same bytes)."""
    if b.startswith(b"\xef\xbb\xbf"):
        raise TSVRefused(f"{p}: line 1: BOM")
    if b and not b.endswith(b"\n"):
        raise TSVRefused(f"{p}: last line without LF")
    lines = b.decode("utf-8").split("\n")[:-1] if b else []
    if not lines:
        raise TSVRefused(f"{p}: no header")
    head = lines[0].split("\t"); out = []
    for n, l in enumerate(lines, 1):
        if l.endswith("\r"):
            raise TSVRefused(f"{p}: line {n}: CR before LF")
        c = l.split("\t")
        if len(c) != len(head):
            raise TSVRefused(f"{p}: line {n}: {len(c)} fields, the header has {len(head)}")
        if any(x.startswith('"') for x in c):
            raise TSVRefused(f"{p}: line {n}: a field begins with a quote")
        if n > 1:
            out.append(dict(zip(head, c)))
    return out


def safe_regular(p, root) -> bool:
    """The path clause of SELECTION «At the top»: realpath under root, no symlink component, one link, regular."""
    p, root = Path(p), Path(root).resolve()
    try:
        rp = Path(os.path.realpath(p))
        rp.relative_to(root)
    except ValueError:
        return False
    cur = Path(root)
    for part in Path(os.path.relpath(os.path.abspath(p), root)).parts:
        cur = cur / part
        if cur.is_symlink():
            return False
    st = os.lstat(p)
    import stat
    return stat.S_ISREG(st.st_mode) and st.st_nlink == 1
