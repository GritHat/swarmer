"""U-2, the user-only owner channel of crossroads 1.2: the reader of the owner store (swarmer 5.6, INTERFACES §4, §6).

The owner store is /var/lib/swarmer/<user>/owner/ (OWNER_BASE, the user of this real uid). Only `swarmer.sh owner approve
<U-id>`, run by the owner uid after a typed confirmation, writes it: records/<U-id>.md (the approved bytes, 0600) first,
then one line of approved.jsonl ({"id", "sha256", "time"}, append-only). This module only reads it, and writes nothing.

A record is the owner's (ok True, with its bytes) only when all of these hold; anything else, any read error included,
gives ok False and no bytes (fail closed):
- the id is `U-` and 12 hex digits, and it is the sha256 prefix of the stored bytes (the id binds the bytes);
- owner/, records/, the record file and approved.jsonl are owned by this real uid and not group- or other-writable,
  reached without a link (O_NOFOLLOW, from the opened folder); the record is a regular file with one link;
- the parent of owner/ is a folder owned by root or by this uid, not group- or other-writable;
- the last approved.jsonl line naming the id carries the sha256 of the stored bytes.
The path never comes from the environment (an agent sets it). An agent uid computes its own, absent, store: refused.
OWNER_DIR is a harness hook only (a fixture folder, set in-process by a test), like checks.U2_OWNER_DIR.
The keyword hooks of the 5.5 stub's signature are accepted and ignored.
"""
from __future__ import annotations   # the annotations below load on 3.8 and 3.9

import hashlib
import json
import os
import re
import stat
import sys

ID = re.compile(r"U-[0-9a-f]{12}", re.ASCII)
OWNER = "owner"
OWNER_BASE = "/var/lib/swarmer"
OWNER_DIR = None   # None = <OWNER_BASE>/<this user>/owner; a harness hook only
NAME_RX = re.compile(r"[a-z_][a-z0-9_-]{0,31}", re.ASCII)
SHA_RX = re.compile(r"[0-9a-f]{64}", re.ASCII)
RECORD_MAX = 1 << 20
LOG_MAX = 1 << 24
_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_DIR = getattr(os, "O_DIRECTORY", 0)


def owner_dir(user: str | None = None, base: str | None = None) -> str:
    """The owner folder of `user` (default: the user of this real uid) under `base` (default: OWNER_BASE, read now)."""
    import pwd
    u = user if user is not None else pwd.getpwuid(os.getuid()).pw_name
    if not NAME_RX.fullmatch(u or ""):
        raise ValueError("user name refused")
    return os.path.join(base or OWNER_BASE, u, OWNER)


class _No(Exception):
    pass


def _safe(st, uid, what, root_ok=False):
    if st.st_uid != uid and not (root_ok and st.st_uid == 0):
        raise _No(f"{what} is not owned by this uid")
    if st.st_mode & 0o022:
        raise _No(f"{what} is group- or other-writable")


def _read(dfd, name, uid, cap):
    fd = os.open(name, os.O_RDONLY | _NOFOLLOW | getattr(os, "O_NONBLOCK", 0), dir_fd=dfd)
    with os.fdopen(fd, "rb") as fh:
        st = os.fstat(fh.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
            raise _No(f"{name} is not a regular file with one link")
        _safe(st, uid, name)
        b = fh.read(cap + 1)
    if len(b) > cap:
        raise _No(f"{name} is too large")
    return b


def _opendir(name, uid, dfd=None):
    fd = os.open(name, os.O_RDONLY | _DIR | _NOFOLLOW, dir_fd=dfd)
    try:
        st = os.fstat(fd)
        if not stat.S_ISDIR(st.st_mode):
            raise _No(f"{name} is not a folder")
        _safe(st, uid, name)
    except BaseException:
        os.close(fd)
        raise
    return fd


def _approved_sha(log: bytes, record: str):
    """The sha256 of the last well-formed approved.jsonl line naming `record`, else None."""
    last = None
    for line in log.split(b"\n"):
        try:
            o = json.loads(line.decode("utf-8"))
        except ValueError:
            continue
        if (isinstance(o, dict) and o.get("id") == record and isinstance(o.get("sha256"), str)
                and SHA_RX.fullmatch(o["sha256"]) and isinstance(o.get("time"), str)):
            last = o["sha256"]
    return last


def verified_bytes(store: str, record: str, **_hooks) -> tuple:
    """({"ok": bool, "why": str}, bytes | None): the bytes only for a record the owner store vouches for."""
    if not isinstance(record, str) or not ID.fullmatch(record):
        return {"ok": False, "why": "not a user record id"}, None
    fds = []
    try:
        uid = os.getuid()
        d = OWNER_DIR if OWNER_DIR is not None else owner_dir()
        d = os.path.abspath(d)
        pst = os.stat(os.path.dirname(d))
        if not stat.S_ISDIR(pst.st_mode):
            raise _No("the owner folder's parent is not a folder")
        _safe(pst, uid, "the owner folder's parent", root_ok=True)
        if os.path.islink(os.path.dirname(d)):
            raise _No("the owner folder's parent is a link")
        fds.append(_opendir(d, uid))
        fds.append(_opendir("records", uid, fds[0]))
        b = _read(fds[1], record + ".md", uid, RECORD_MAX)
        h = hashlib.sha256(b).hexdigest()
        if "U-" + h[:12] != record:
            raise _No("the stored bytes are not the record's (id ≠ sha256)")
        if b"\0" in b:
            raise _No("NUL in the stored record")
        if _approved_sha(_read(fds[0], "approved.jsonl", uid, LOG_MAX), record) != h:
            raise _No("no approval line for these bytes")
    except _No as e:
        return {"ok": False, "why": f"not vouched by the owner store: {e}"}, None
    except Exception as e:   # absent store, a link, a permission error: fail closed, and say why
        return {"ok": False, "why": f"not vouched by the owner store: {type(e).__name__}"}, None
    finally:
        for fd in fds:
            os.close(fd)
    return {"ok": True, "why": "approved in the owner store"}, b


def verify(store: str, record: str, **_hooks) -> dict:
    """verified_bytes without the bytes."""
    return verified_bytes(store, record)[0]


def main(argv):
    if len(argv) == 3 and argv[0] == "verify":
        v = verify(argv[1], argv[2])
        print(("ok: " if v["ok"] else "refused: ") + v["why"])
        return 0 if v["ok"] else 1
    print("usage: owner.py verify STORE U-<12 hex> (the writer is `swarmer.sh owner approve`)", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
