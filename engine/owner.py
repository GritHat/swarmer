"""The owner side of the agent uid (PLAN_56 O-1, O-2, O-3 local part, O-5, O-9; INTERFACES §0, §6, §7).

`swarmer.sh owner <sub-command>`, run by the owner at their own terminal:
  setup [--dry-run]       the plan, and the one root step the owner runs (/usr/bin/sudo, typed by the owner: never here)
  uninstall [--dry-run]   the undo plan, fragment first (T7), and its one root step
  launch                  the daily launch: the project handed to the agent as a bundle, then the agent session
                          under `swarmer-agent` through the one NOPASSWD rule (its lanes run under bwrap, no network)
  import                  the agent's outbox bundle as ONE owner commit, tree only (git >= 2.38); paths off the
                          owner's allowlist, and every control path, wait for the owner at their terminal
  approve <U-id>          shows the record (O-5), asks for a typed challenge at /dev/tty, writes it in the owner store
  page <U-id>             shows the record as approve would, writes nothing
Every sub-command but `setup --dry-run` and `uninstall --dry-run` refuses, before its first write, under any uid but
the one the root step recorded in /var/lib/swarmer/<user>/setup.json (INTERFACES §7): the agent uid never approves.
No path or setting is ever read from the environment except HOME and XDG_CACHE_HOME (the owner's own session), for
the owner's own state and cache.
No network code (D1, U-bc53821bae90). Python 3.8, standard library only. Nothing here runs a privileged command: the
root steps are printed, and written to a file only by the non-dry `setup`/`uninstall`, for the owner to run."""
from __future__ import annotations

import argparse
import datetime
import fnmatch
import hashlib
import json
import os
import pwd
import re
import secrets
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

if not hasattr(sys.modules.get("compat"), "Error"):   # run from its source (5.3.2, K-100), as swarmer.py does
    import types as _t
    _c = _t.ModuleType("compat")
    _c.__file__ = str(Path(__file__).resolve().parent / "compat.py")
    exec(compile(Path(_c.__file__).read_bytes(), _c.__file__, "exec", dont_inherit=True), _c.__dict__)
    sys.modules["compat"] = _c
import compat as C  # noqa: E402

ID = re.compile(r"U-[0-9a-f]{12}", re.ASCII)
USER = re.compile(r"[a-z_][a-z0-9_-]{0,31}", re.ASCII)
# the fixed places (INTERFACES §6, §7); tests change these attributes in-process, the command line never does
OWNER_BASE = "/var/lib/swarmer"
AGENT = "swarmer-agent"
AGENT_VAR = "/var/lib/swarmer-agent"
LIBEXEC = "/usr/local/libexec/swarmer"
FRAGMENT = "/etc/sudoers.d/swarmer-agent"
SUDO = "/usr/bin/sudo"
BWRAP = "/usr/bin/bwrap"
GIT_PATH = "/usr/bin:/bin"
ROOT_PATH = "/usr/sbin:/usr/bin:/sbin:/bin"
TRUSTED_SETUP_UIDS = (0,)          # who may own setup.json: root (the root step wrote it)
TTY = "/dev/tty"
RECORD_MAX = 1 << 20
BUNDLE_CAP = 64 << 20
INFLATE_CAP = 64 << 20
GIT_MIN = (2, 38)                  # merge-tree --write-tree (U-1050bee154ef)
AA_SYSCTL = "/proc/sys/kernel/apparmor_restrict_unprivileged_userns"
# T19, K-011: always waits for the owner, whatever the allowlist says
CONTROL_TOP = (".swarmer", ".sciame", ".claude", ".codex", ".agents", ".gemini", "swarmer", "sciame")
CONTROL_ANY_DIR = (".claude", ".github", ".husky", ".vscode", ".idea", ".devcontainer", ".gitlab", ".circleci")
CONTROL_NAMES = (".envrc", ".lfsconfig", "claude.md", "claude.local.md", "agents.md", "gemini.md", "preamble.md",
                 ".mcp.json", ".pre-commit-config.yaml", ".pre-commit-hooks.yaml", "lefthook.yml", "lefthook.yaml",
                 ".lefthook.yml", ".lefthook.yaml", ".lefthookrc", ".gitlab-ci.yml", ".tool-versions", ".mise.toml",
                 "mise.toml", ".direnvrc")
ALLOW_FILE = "owner_allow.txt"     # in the project's state folder (.swarmer/), itself a control path

EN = {   # the owner_ messages (INTERFACES §0: prefix owner_); i18n/*.json, when it has the key, wins
    "owner_refused": "owner: refused: {why}",
    "owner_not_set_up": "no setup record for {user} at {path}: run `owner setup --dry-run`, then its one root step",
    "owner_wrong_uid": "this uid ({uid}) is not the owner uid the setup recorded ({owner})",
    "owner_bad_setup": "the setup record {path} is not a root-owned regular file that only root can write",
    "owner_bad_id": "not a record id: {id}",
    "owner_not_tty": "stdin is not a terminal: approvals are typed at the owner's terminal",
    "owner_no_record": "cannot read the record {path}: {why}",
    "owner_bad_store": "the owner store {path} is missing or not the owner's (0700)",
    "owner_approved": "approved {id}: sha256 {sha}; the owner store has it",
    "owner_not_approved": "not approved: nothing written",
    "owner_written": "written: {path} (sha256 {sha}); run the one line below yourself",
    "owner_git_old": "git {version} is older than 2.38 (merge-tree --write-tree): import refused",
    "owner_waits": "{n} path(s) wait for your approval at your terminal; nothing imported",
    "owner_imported": "imported as one owner commit {commit} (tree {tree})",
    "owner_nothing": "nothing to import: the agent's tree equals yours",
    "owner_lane_refused": "bwrap cannot make a network namespace ({why}): the lane does not start",
}
T = {}


def m(key: str, **kw) -> str:
    t = T.get(key) or EN.get(key, key)
    try:
        return t.format(**kw)
    except (KeyError, IndexError, ValueError):
        return t


class Refused(C.Error):
    """A refusal: rc 1, one line, and no file changed (the check comes before the first write)."""


# ---- who runs this: the setup record (INTERFACES §7) ------------------------------------------------------------------
def me() -> tuple:
    uid = os.geteuid()
    try:
        name = pwd.getpwuid(uid).pw_name
    except KeyError:
        raise Refused(m("owner_not_set_up", user=uid, path=OWNER_BASE))
    if not USER.fullmatch(name):
        raise Refused(m("owner_not_set_up", user=name, path=OWNER_BASE))
    return name, uid


def setup_path(user: str, base: str = None) -> str:
    return os.path.join(base or OWNER_BASE, user, "setup.json")


def guard(base: str = None) -> dict:
    """The setup record of this uid's user, if this uid is the owner it names; else Refused (before any write)."""
    user, uid = me()
    p = setup_path(user, base)
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except OSError:
        raise Refused(m("owner_not_set_up", user=user, path=p))
    try:
        st = os.fstat(fd)
        if (not stat.S_ISREG(st.st_mode) or st.st_uid not in TRUSTED_SETUP_UIDS or st.st_mode & 0o022
                or st.st_size > 65536):
            raise Refused(m("owner_bad_setup", path=p))
        rec = json.loads(os.read(fd, 65536).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise Refused(m("owner_bad_setup", path=p))
    finally:
        os.close(fd)
    if not isinstance(rec, dict) or rec.get("owner_uid") != uid or rec.get("owner") != user:
        raise Refused(m("owner_wrong_uid", uid=uid, owner=rec.get("owner_uid") if isinstance(rec, dict) else "?"))
    rec["_base"] = base or OWNER_BASE
    return rec


def store_dir(rec: dict) -> str:
    return os.path.join(rec["_base"], rec["owner"], "owner")


# ---- O-5, T13: the record as the owner sees it ------------------------------------------------------------------------
_INVISIBLE = ((0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x115F, 0x1160), (0x17B4, 0x17B5),
              (0x180B, 0x180F), (0x200B, 0x200F), (0x2028, 0x202E), (0x2060, 0x206F), (0x3164, 0x3164),
              (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF), (0xFFA0, 0xFFA0), (0xFFF0, 0xFFFB), (0xE0000, 0xE0FFF))


def _hidden(ch: str) -> bool:
    o = ord(ch)
    if ch == "\n":
        return False
    if o < 0x20 or 0x7F <= o <= 0x9F:
        return True
    if any(a <= o <= b for a, b in _INVISIBLE):
        return True
    cat = unicodedata.category(ch)
    return cat in ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp") or (cat == "Zs" and ch != " ")


def _script(ch: str) -> str:
    try:
        return unicodedata.name(ch).split(" ")[0]
    except ValueError:
        return "?"


def _code(ch: str) -> str:
    o = ord(ch)
    if 0xDC80 <= o <= 0xDCFF:   # a byte that is not UTF-8 (surrogateescape)
        return "\\x{%02X}" % (o - 0xDC00)
    return "\\u{%04X}" % o


def shown(text: str) -> tuple:
    """(text, k): every hidden code point (C0 but newline, DEL, C1, bidi and zero-width controls, other spaces) as
    \\u{XXXX}, and every word that mixes scripts (U-34cc49c78480) as code points, whole; k = code points escaped."""
    out, k, i, n = [], 0, 0, len(text)
    while i < n:
        ch = text[i]
        if unicodedata.category(ch)[0] in "LM" and not _hidden(ch):
            j = i
            while j < n and unicodedata.category(text[j])[0] in "LMN" and not _hidden(text[j]):
                j += 1
            word = text[i:j]
            scripts = {_script(c) for c in word if unicodedata.category(c)[0] == "L"} - {"?"}
            if len(scripts) > 1:
                out.append("".join(_code(c) for c in word))
                k += len(word)
            else:
                out.append(word)
            i = j
            continue
        if _hidden(ch) or 0xDC80 <= ord(ch) <= 0xDCFF:
            out.append(_code(ch))
            k += 1
        else:
            out.append(ch)
        i += 1
    return "".join(out), k


def page(rid: str, data: bytes) -> tuple:
    """(lines, sha256): the vertical page (K-012): every line numbered, a leading newline and a missing final newline
    marked, and the last line the count and the hash (nothing of the record comes after it)."""
    sha = hashlib.sha256(data).hexdigest()
    text, k = shown(data.decode("utf-8", "surrogateescape"))
    body = text.split("\n")
    if text.endswith("\n"):
        body = body[:-1]
    n = len(body)
    lines = ["record %s" % rid]
    if text.startswith("\n"):
        lines.append("[the record starts with a newline: line 1 is empty]")
    w = len(str(max(n, 1)))
    lines += ["%*d | %s" % (w, i + 1, s) for i, s in enumerate(body)]
    if data and not text.endswith("\n"):
        lines.append("[no newline at the end of the record]")
    lines.append("%s: %d lines, %d bytes, %d code points shown as \\u{...}, sha256 %s" % (rid, n, len(data), k, sha))
    return lines, sha


def record_path(root: Path, rid: str) -> Path:
    import paths as S   # the engine's own (swarmer.py put the engine folder on sys.path)
    st = S.state_dir(Path(root))
    return S.find_project_file(st, "crossroads", "en") / "records" / ("%s.md" % rid)


def read_record(path: Path) -> bytes:
    """The record's bytes, read once (O_NOFOLLOW, a regular file, at most 1 MiB): the bytes shown are the bytes kept."""
    try:
        fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError as e:
        raise Refused(m("owner_no_record", path=path, why=os.strerror(e.errno)))
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > RECORD_MAX:
            raise Refused(m("owner_no_record", path=path, why="not a regular file of at most 1 MiB"))
        chunks, size = [], 0
        while True:
            b = os.read(fd, 65536)
            if not b:
                break
            size += len(b)
            if size > RECORD_MAX:
                raise Refused(m("owner_no_record", path=path, why="grew over 1 MiB"))
            chunks.append(b)
    finally:
        os.close(fd)
    return b"".join(chunks)


def confirm(tty_fd: int, lines: list, what: str, sha: str, nlines: int) -> bool:
    """T13, T14: the page, then the prompt (after the last line, with the count and the hash), then one typed line from
    the terminal, which must be «yes» and 6 hex characters of the hash taken at a random place."""
    off = secrets.randbelow(len(sha) - 5)
    chal = sha[off:off + 6]
    out = "\n".join(lines) + "\n%s (%d lines, sha256 %s): type «yes %s» to approve, anything else refuses: " % (
        what, nlines, sha, chal)
    os.write(tty_fd, out.encode("utf-8", "surrogateescape"))
    got = b""
    while not got.endswith(b"\n") and len(got) < 256:
        b = os.read(tty_fd, 256)
        if not b:
            break
        got += b
    return got.decode("utf-8", "replace").strip() == "yes " + chal


def open_tty(tty: str = None) -> int:
    try:
        return os.open(tty or TTY, os.O_RDWR | os.O_NOCTTY | os.O_CLOEXEC)
    except OSError as e:
        raise Refused(m("owner_not_tty") + " (%s: %s)" % (tty or TTY, os.strerror(e.errno)))


def approve(root: Path, rid: str, base: str = None, stdin_fd: int = 0, tty: str = None) -> int:
    rec = guard(base)
    if not isinstance(rid, str) or not ID.fullmatch(rid):
        raise Refused(m("owner_bad_id", id=rid))
    if not os.isatty(stdin_fd):
        raise Refused(m("owner_not_tty"))
    sd = store_dir(rec)
    recs = os.path.join(sd, "records")
    for d in (sd, recs):
        try:
            st = os.lstat(d)
        except OSError:
            raise Refused(m("owner_bad_store", path=d))
        if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) != 0o700:
            raise Refused(m("owner_bad_store", path=d))
    data = read_record(record_path(root, rid))
    lines, sha = page(rid, data)
    nlines = len(data.decode("utf-8", "surrogateescape").split("\n")) - (1 if data.endswith(b"\n") else 0)
    fd = open_tty(tty)
    try:
        ok = confirm(fd, lines, "approve %s" % rid, sha, nlines)
        if not ok:
            os.write(fd, (m("owner_not_approved") + "\n").encode())
            return 1
        # record first, line last (INTERFACES §6): a crash between leaves an unlisted record that the reader refuses
        tmp = os.path.join(recs, ".%s.%s.tmp" % (rid, secrets.token_hex(4)))
        w = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        try:
            os.write(w, data)
            os.fsync(w)
        finally:
            os.close(w)
        os.replace(tmp, os.path.join(recs, "%s.md" % rid))
        line = json.dumps({"id": rid, "sha256": sha,
                           "time": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}) + "\n"
        a = os.open(os.path.join(sd, "approved.jsonl"),
                    os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        try:
            os.write(a, line.encode("utf-8"))
            os.fsync(a)
        finally:
            os.close(a)
        os.write(fd, (m("owner_approved", id=rid, sha=sha) + "\n").encode())
        return 0
    finally:
        os.close(fd)


def show_page(root: Path, rid: str, base: str = None) -> int:
    guard(base)
    if not isinstance(rid, str) or not ID.fullmatch(rid):
        raise Refused(m("owner_bad_id", id=rid))
    lines, _ = page(rid, read_record(record_path(root, rid)))
    sys.stdout.buffer.write(("\n".join(lines) + "\n").encode("utf-8", "surrogateescape"))
    return 0


# ---- O-1: the setup plan, the root step, the uninstall plan -----------------------------------------------------------
LANE_ARGS = ("--unshare-net", "--unshare-ipc", "--die-with-parent", "--new-session", "--ro-bind", "/", "/",
             "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp")


def lane_argv(cmd: list, work: str, home: str, bwrap: str = None) -> list:
    """One lane's code without network (K-115, U-86fb6c4ed3af): its own net, ipc and session, the system read-only, a
    private /tmp and HOME (T23), only its work folder writable."""
    return ([bwrap or BWRAP] + list(LANE_ARGS) + ["--tmpfs", home, "--bind", work, work, "--chdir", work, "--"]
            + list(cmd))


def userns_state() -> str:
    try:
        with open(AA_SYSCTL) as f:
            return "restricted" if f.read().strip() == "1" else "allowed"
    except OSError:
        return "unknown"


def bwrap_probe(bwrap: str = None) -> tuple:
    """(ok, why): can bwrap make the lane's network namespace here? Fail closed (T21)."""
    b = bwrap or BWRAP
    if not os.path.isfile(b):
        return False, "bwrap absent"
    try:
        p = subprocess.run([b, "--unshare-net", "--ro-bind", "/", "/", "--dev", "/dev", "true"],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return False, type(e).__name__
    if p.returncode == 0:
        return True, "ok"
    if userns_state() == "restricted":
        return False, "AppArmor userns restricted"
    return False, (p.stderr.decode("utf-8", "replace").strip().splitlines() or ["rc %d" % p.returncode])[-1][:200]


def run_lane(cmd: list, work: str, home: str, bwrap: str = None) -> int:
    """The lane, only if the probe holds (else Refused: no lane process is started), in its own session; its process
    group is killed when it returns (T22)."""
    ok, why = bwrap_probe(bwrap)
    if not ok:
        raise Refused(m("owner_lane_refused", why=why))
    p = subprocess.Popen(lane_argv(cmd, work, home, bwrap), start_new_session=True, stdin=subprocess.DEVNULL)
    try:
        return p.wait()
    finally:
        try:
            os.killpg(p.pid, 9)
        except OSError:
            pass


def launcher_text() -> str:
    return """#!/bin/bash
# swarmer 5.6: the agent session, run as %(a)s by the one NOPASSWD rule (`swarmer.sh owner launch`); no argument.
set -euo pipefail
[ "$#" = 0 ] || { echo "agent-launch: takes no argument" >&2; exit 2; }
[ "$(id -un)" = %(a)s ] || { echo "agent-launch: runs as %(a)s only" >&2; exit 2; }
export HOME=/home/%(a)s PATH=/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8
# the agents' own Chrome profile, without the owner's logins (U-8201961106c9)
export SWARMER_CHROME_PROFILE="$HOME/.config/swarmer-chrome"
# lane code goes through lane-run: bwrap --unshare-net, fail closed (K-115, U-86fb6c4ed3af)
export SWARMER_LANE_RUN=%(lib)s/lane-run
mkdir -p "$HOME/work" && cd "$HOME/work"
exec /bin/bash -l
""" % {"a": AGENT, "lib": LIBEXEC}


def lane_run_text() -> str:
    probe = " ".join(shlex.quote(x) for x in [BWRAP, "--unshare-net", "--ro-bind", "/", "/", "--dev", "/dev", "true"])
    run = " ".join(shlex.quote(x) for x in [BWRAP] + list(LANE_ARGS))
    return """#!/bin/bash
# swarmer 5.6: one lane's code without network (K-115): bwrap --unshare-net; when bwrap cannot make the namespace the
# lane does not start (T21), it never runs without one
set -u
[ "$#" -ge 1 ] || { echo "lane-run: a command is needed" >&2; exit 2; }
%(probe)s 2>/dev/null || { echo "lane-run: bwrap cannot make a network namespace (AppArmor userns restricted?): the lane does not start" >&2; exit 1; }
exec %(run)s --tmpfs "$HOME" --bind "$PWD" "$PWD" --chdir "$PWD" -- "$@"
""" % {"probe": probe, "run": run}


def fragment_text(user: str) -> str:
    """T2: one alias, the launcher with the literal empty argument only; no SETENV, no env_keep, no wildcard."""
    return ("Cmnd_Alias SWARMER_LAUNCH = %s/agent-launch \"\"\n"
            "Defaults!SWARMER_LAUNCH use_pty\n"
            "%s ALL=(%s) NOPASSWD: SWARMER_LAUNCH\n") % (LIBEXEC, user, AGENT)


def _heredoc(path: str, text: str, tag: str) -> str:
    assert ("\n%s\n" % tag) not in text
    return "cat > %s <<'%s' || die %s\n%s%s\n" % (path, tag, shlex.quote("write " + path), text, tag)


def root_block(user: str, uid: int, sysroot: str = "", path: str = None) -> str:
    """The one root step of the setup, as text (never run here). sysroot and path exist for the stubbed dry run of the
    tests only; the command line always passes neither."""
    if not USER.fullmatch(user) or not isinstance(uid, int) or uid <= 0:
        raise Refused("owner %r uid %r" % (user, uid))
    S = shlex.quote(sysroot)
    lib, frag, var = "$S" + LIBEXEC, "$S" + FRAGMENT, "$S" + AGENT_VAR
    ob = "$S" + OWNER_BASE
    return ("#!/bin/bash\n"
            "# swarmer 5.6 owner setup: the one root step (generated by `swarmer.sh owner setup`; read it, then run the\n"
            "# one line that `owner setup` printed). It stops at its first failure; `owner uninstall` undoes it.\n"
            "set -euo pipefail\numask 022\n"
            "export PATH=%(path)s\n"
            "O=%(user)s; OU=%(uid)d; A=%(agent)s; S=%(S)s\n"
            "die() { echo \"swarmer setup: $1: stopped\" >&2; exit 1; }\n"
            "[ \"$(id -u)\" = 0 ] || die \"not root\"\n"
            "[ \"$(id -u \"$O\")\" = \"$OU\" ] || die \"uid of $O\"\n"
            "getent passwd \"$A\" >/dev/null && die \"user $A exists\"\n"
            "getent group \"$A\" >/dev/null && die \"group $A exists\"\n"
            "for p in %(frag)s %(frag)s.tmp %(lib)s %(var)s; do { [ -e \"$p\" ] || [ -L \"$p\" ]; } && die \"$p exists\"; done\n"
            "# K-002 (U-9f3819fda12c): an existing %(ob)s/$O is reused only if root-owned, not a link, not group- or\n"
            "# other-writable, and empty, or the shape `owner uninstall` leaves (root 0700 holding only owner/, with owner/ and\n"
            "# owner/records folders of uid $OU at 0700, no link, no setup.json); refused by name otherwise. Checked before step 1.\n"
            "P=%(ob)s/\"$O\"; R=0\n"
            "if [ -e \"$P\" ] || [ -L \"$P\" ]; then\n"
            "  { [ -d %(ob)s ] && [ ! -L %(ob)s ] && [ \"$(stat -c %%u:%%a %(ob)s)\" = 0:755 ]; } || die \"%(ob)s is not root 0755\"\n"
            "  { [ -d \"$P\" ] && [ ! -L \"$P\" ]; } || die \"$P exists and is not a folder (or is a link)\"\n"
            "  M=$(stat -c %%u:%%a \"$P\") || die \"stat $P\"\n"
            "  case \"$M\" in 0:[0-7]*) ;; *) die \"$P exists and is not root-owned ($M); its records may be forged (the uid that owns it "
            "could write them): read owner/approved.jsonl and owner/records before you hand it to root\";; esac\n"
            "  [ $(( 8#${M#0:} & 8#022 )) = 0 ] || die \"$P exists and is group- or other-writable ($M)\"\n"
            "  [ $(( 8#${M#0:} & 8#7000 )) = 0 ] || die \"$P exists and has a set-id or sticky bit ($M)\"\n"
            "  LD=$(ls -ld \"$P\") || die \"ls -ld $P\"\n"
            "  case \"$LD\" in ??????????+*) die \"$P exists and has an ACL (ls -ld shows +): remove it (setfacl -b) first\";; esac\n"
            "  L=$(ls -A1b \"$P\") || die \"list $P\"\n"   # S6.4 (CC A3): -b escapes a newline in a name (owner\n is not owner)
            "  if [ -n \"$L\" ]; then\n"
            "    [ \"$L\" = owner ] || die \"$P exists and holds more than owner/\"\n"
            "    [ \"$M\" = 0:700 ] || die \"$P holds owner/ but is not root 0700 ($M)\"\n"
            "    for d in \"$P/owner\" \"$P/owner/records\"; do\n"
            "      { [ -d \"$d\" ] && [ ! -L \"$d\" ] && [ \"$(stat -c %%u:%%a \"$d\")\" = \"$OU:700\" ]; } || die \"$d is not a folder of uid $OU at 0700\"\n"
            "    done\n"
            "  fi\n"
            "  R=1; echo \"swarmer setup: reusing $P ($M)\"\n"
            "fi\n"
            "grep -qE '^[@#]includedir /etc/sudoers.d' \"$S/etc/sudoers\" || die \"/etc/sudoers has no @includedir /etc/sudoers.d\"\n"
            "# 1 the agent user, no supplementary group\n"
            "useradd -m -U -s /bin/bash \"$A\" || die useradd\n"
            "AU=$(id -u \"$A\") || die \"id -u $A\"\n"
            "# 2 the launcher and lane-run: root 0755 in a root 0755 folder\n"
            "install -d -o root -g root -m 0755 %(lib)s || die \"install %(lib)s\"\n"
            "%(launch)s"
            "%(lanerun)s"
            "chown root:root %(lib)s/agent-launch %(lib)s/lane-run || die chown\n"
            "chmod 0755 %(lib)s/agent-launch %(lib)s/lane-run || die chmod\n"
            "# 3 the exchange (the owner's project bundle, read by the agent) and the outbox (the agent's bundle)\n"
            "install -d -o root -g root -m 0755 %(var)s || die \"install %(var)s\"\n"
            "install -d -o \"$OU\" -g \"$(id -g \"$O\")\" -m 0755 %(var)s/exchange || die \"install exchange\"\n"
            "install -d -o \"$AU\" -g \"$(id -g \"$A\")\" -m 0755 %(var)s/outbox || die \"install outbox\"\n"
            "# 4 the owner store (INTERFACES §6) and the setup record (§7), made by root before the owner owns them\n"
            "[ -d %(ob)s ] || install -d -o root -g root -m 0755 %(ob)s || die \"install %(ob)s\"\n"
            "[ \"$(stat -c %%u:%%a %(ob)s)\" = 0:755 ] || die \"%(ob)s is not root 0755\"\n"
            "if [ \"$R\" = 1 ]; then chown root:root \"$P\" && chmod 0700 \"$P\" || die \"tighten $P\"; else install -d -o root -g root -m 0700 \"$P\" || die \"install $P\"; fi\n"
            "install -d -o \"$OU\" -g \"$(id -g \"$O\")\" -m 0700 %(ob)s/\"$O\"/owner %(ob)s/\"$O\"/owner/records || die \"install owner/\"\n"
            "printf '{\"owner\": \"%%s\", \"owner_uid\": %%s, \"agent\": \"%%s\", \"agent_uid\": %%s, \"outbox\": \"%%s\", \"exchange\": \"%%s\", \"time\": \"%%s\"}\\n' "
            "\"$O\" \"$OU\" \"$A\" \"$AU\" %(agvar)s/outbox/out.bundle %(agvar)s/exchange \"$(date -Is)\" > %(ob)s/\"$O\"/setup.json || die \"write setup.json\"\n"
            "chown root:root %(ob)s/\"$O\"/setup.json && chmod 0644 %(ob)s/\"$O\"/setup.json || die \"mode of setup.json\"\n"
            "chown \"$OU\":\"$(id -g \"$O\")\" %(ob)s/\"$O\" || die \"chown %(ob)s/$O\"\n"
            "# 5 the launch rule: checked by visudo first, then installed root 0440\n"
            "%(fragment)s"
            "visudo -c -f %(frag)s.tmp || { rm -f %(frag)s.tmp; die \"visudo refused the fragment\"; }\n"
            "install -o root -g root -m 0440 %(frag)s.tmp %(frag)s || die \"install the fragment\"\n"
            "rm -f %(frag)s.tmp\n"
            "echo \"swarmer setup: done (agent $A uid $AU). Undo: swarmer.sh owner uninstall --dry-run\"\n") % {
        "path": shlex.quote(path or ROOT_PATH), "user": user, "uid": uid, "agent": AGENT, "S": S, "lib": lib,
        "frag": frag, "var": var, "ob": ob, "agvar": AGENT_VAR,
        "launch": _heredoc(lib + "/agent-launch", launcher_text(), "SWARMER_LAUNCH_END"),
        "lanerun": _heredoc(lib + "/lane-run", lane_run_text(), "SWARMER_LANE_END"),
        "fragment": _heredoc(frag + ".tmp", fragment_text(user), "SWARMER_FRAGMENT_END")}


UNDO = ("1 rm %s (first: no launch rule outlives the user, T7)" % FRAGMENT,
        "2 rm -r %s (the launcher, lane-run)" % LIBEXEC,
        "3 pkill -KILL -u %s, then wait until pgrep -u finds none (by uid, never a pattern)" % AGENT,
        "4 crontab -r -u %s; rm its mail spool (/var/mail, /var/spool/mail)" % AGENT,
        "5 userdel -r %s; its /etc/subuid and /etc/subgid lines removed" % AGENT,
        "6 rm -r %s (exchange, outbox)" % AGENT_VAR,
        "7 list what is left: find / -xdev -user <agent uid> (printed, not removed: /tmp, /var/tmp, /dev/shm)",
        "8 rm %s/<user>/setup.json last; the owner store %s/<user>/owner is kept (your data), its folder %s/<user> "
        "handed back to root 0700 (no uid but root reaches the store until setup reuses it: K-002)" % (OWNER_BASE, OWNER_BASE, OWNER_BASE))


def undo_block(user: str, sysroot: str = "", path: str = None) -> str:
    if not USER.fullmatch(user):
        raise Refused("owner %r" % user)
    return ("#!/bin/bash\n"
            "# swarmer 5.6 owner uninstall: the one root step; the fragment goes first (T7)\n"
            "set -uo pipefail\numask 022\nexport PATH=%(path)s\n"
            "O=%(user)s; A=%(agent)s; S=%(S)s\n"
            "# S6.4 (K-004's class): every step is checked; the first failure stops here, named, rc 1, before the setup record goes\n"
            "# (so `owner uninstall` can be run again). Tolerated by design: pkill and crontab -r with nothing to do.\n"
            "die() { echo \"swarmer uninstall: $1: stopped (nothing after it ran; fix it, then run the step again)\" >&2; exit 1; }\n"
            "[ \"$(id -u)\" = 0 ] || die \"not root\"\n"
            "rm -f \"$S%(frag)s\" \"$S%(frag)s.tmp\" || die \"rm $S%(frag)s\"\n"
            "rm -rf \"${S}%(lib)s\" || die \"rm -r ${S}%(lib)s\"\n"
            "getent passwd \"$A\" >/dev/null; G=$?; [ $G = 0 ] || [ $G = 2 ] || die \"getent passwd $A (rc $G)\"\n"
            "if [ $G = 0 ]; then\n"
            "  AU=$(id -u \"$A\") || die \"id -u $A (the account exists)\"\n"
            "  pkill -KILL -u \"$A\"; for i in 1 2 3 4 5 6 7 8 9 10; do pgrep -u \"$A\" >/dev/null; r=$?; [ $r = 0 ] || break; sleep 0.5; done\n"
            "  [ $r = 0 ] && { pgrep -u \"$A\" >/dev/null; r=$?; }\n"
            "  [ $r = 0 ] && die \"processes of $A still run after pkill\"; [ $r = 1 ] || die \"pgrep -u $A (rc $r)\"\n"
            "fi\n"
            "# K2 (U-9b9b8a6e58af): the steps keyed on the name run whether or not the account exists (same order)\n"
            "crontab -r -u \"$A\" 2>/dev/null; rm -f \"$S/var/mail/$A\" \"$S/var/spool/mail/$A\" || die \"rm the mail spool of $A\"\n"
            "if [ $G = 0 ]; then userdel -r \"$A\" || die \"userdel -r $A\"; fi\n"
            "for f in \"$S/etc/subuid\" \"$S/etc/subgid\"; do [ -e \"$f\" ] || continue; sed -i \"/^$A:/d\" \"$f\" || die \"remove $A from $f\"; done\n"
            "if [ $G = 0 ]; then\n"
            "  echo \"left by uid $AU (not removed):\"; find \"$S/\" -xdev -user \"$AU\" -print 2>/dev/null | head -100\n"
            "fi\n"
            "rm -rf \"${S}%(var)s\" || die \"rm -r ${S}%(var)s\"\n"
            "rm -f \"$S%(ob)s/$O/setup.json\" || die \"rm $S%(ob)s/$O/setup.json\"\n"
            "if [ -d \"$S%(ob)s/$O\" ] && [ ! -L \"$S%(ob)s/$O\" ]; then\n"
            "  chown root:root \"$S%(ob)s/$O\" && chmod 00700 \"$S%(ob)s/$O\" || { echo \"swarmer uninstall: $S%(ob)s/$O NOT handed back "
            "to root 0700: setup will refuse it by name; fix it by hand (chown root:root, chmod 00700)\" >&2; exit 1; }\n"
            "fi\n"
            "echo \"swarmer uninstall: done; the owner store $S%(ob)s/$O/owner is kept, under a root 0700 folder that setup reuses\"\n") % {
        "path": shlex.quote(path or ROOT_PATH), "user": user, "agent": AGENT, "S": shlex.quote(sysroot),
        "frag": FRAGMENT, "lib": LIBEXEC, "var": AGENT_VAR, "ob": OWNER_BASE}


def sudo_line(script: str, sha: str) -> str:
    """The one line the owner types (T1: the hash of what they read is checked by root before it runs)."""
    inner = "printf '%%s  %%s\\n' %s %s | /usr/bin/sha256sum -c --strict --status - && exec /bin/bash %s" % (
        sha, shlex.quote(script), shlex.quote(script))
    return "%s /bin/sh -c %s" % (SUDO, shlex.quote(inner))


def _mode(p: Path) -> str:
    try:
        st = os.lstat(str(p))
    except OSError:
        return "absent"
    return "uid %d mode %04o" % (st.st_uid, stat.S_IMODE(st.st_mode))


def _private_group(gid: int, uid: int) -> bool:
    """A group only the owner is in (their own group, USERGROUPS_ENAB): its write bit gives the agent nothing."""
    import grp
    try:
        g = grp.getgrgid(gid)
    except KeyError:
        return False
    try:
        name = pwd.getpwuid(uid).pw_name
    except KeyError:
        return False
    if any(x != name for x in g.gr_mem):
        return False
    return all(p.pw_uid == uid for p in pwd.getpwall() if p.pw_gid == gid)


def engine_check(swarm: Path, uid: int) -> tuple:
    """O9-2 (a), T10: every file and folder of the engines (engine/, extensions/*/engine/): owned by the owner uid, not
    other-writable, group-writable only for a group of the owner alone, no link. (lines, bad)."""
    bad, n, private = [], 0, {}
    roots = [Path(swarm) / "engine"] + sorted(Path(swarm).glob("extensions/*/engine"))
    for r in roots:
        if not r.is_dir():
            continue
        for dp, dn, fn in os.walk(str(r)):
            for x in [dp] + [os.path.join(dp, f) for f in fn]:
                st = os.lstat(x)
                n += 1
                gw = bool(st.st_mode & 0o020) and not private.setdefault(st.st_gid, _private_group(st.st_gid, uid))
                if stat.S_ISLNK(st.st_mode) or st.st_uid != uid or st.st_mode & 0o002 or gw:
                    bad.append("%s (%s)" % (x, _mode(Path(x))))
    lines = ["engine folders (O9-2): %d entries under %s, owner uid %d, none writable by another uid: %s"
             % (n, ", ".join(str(r) for r in roots if r.is_dir()), uid, "ok" if not bad else "NO")]
    lines += ["  not the owner's or writable by others: %s" % b for b in bad[:20]]
    return lines, bad


def home() -> Path:
    return Path(os.path.expanduser("~"))


def git_version(path: str = None) -> tuple:
    try:
        p = subprocess.run(["git", "--version"], env={"PATH": path or GIT_PATH, "LC_ALL": "C"},
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=30)
        s = p.stdout.decode("ascii", "replace")
    except (OSError, subprocess.SubprocessError):
        return (), "absent"
    mo = re.search(r"([0-9]+)\.([0-9]+)(?:\.([0-9]+))?", s)
    return (tuple(int(x) for x in mo.groups() if x is not None) if mo else ()), (mo.group(0) if mo else "?")


def plan(swarm: Path, user: str, uid: int, h: Path, base: str = None) -> tuple:
    """(lines, block, script path, sha256) of `owner setup --dry-run`: reads only."""
    block = root_block(user, uid)
    sha = hashlib.sha256(block.encode("utf-8")).hexdigest()
    script = str(h / ".local" / "state" / "swarmer-owner" / ("setup-root-%s.sh" % sha[:12]))
    cache = Path(os.environ.get("XDG_CACHE_HOME") or (h / ".cache")) / "swarmer"
    lines = ["owner setup plan: owner %s (uid %d), agent user %s; nothing is written by this dry run" % (user, uid, AGENT),
             "checks (read only, as you):",
             "  home %s: %s (0750 or tighter keeps %s out: T4)" % (h, _mode(h), AGENT)]
    el, _ = engine_check(swarm, uid)
    lines += ["  " + x for x in el]
    lines += ["  your cache (O9-4): %s: %s (the engine uses it only when yours and 0700)" % (cache, _mode(cache)),
              "  the agent's cache (O9-4): /home/%s/.cache, under the agent's own HOME" % AGENT]
    ok, why = bwrap_probe()
    lines.append("  lanes (K-115, O-1): bwrap --unshare-net here: %s%s" % (
        "ok" if ok else "refused (%s)" % why, "" if ok else ": the launch will refuse lanes until bwrap may make a "
        "user namespace (an AppArmor profile for bwrap); a lane never runs with the network"))
    v, vs = git_version()
    lines.append("  git %s: %s" % (vs, "ok (>= 2.38)" if v >= GIT_MIN else "import refused below 2.38"))
    lines += ["  " + x for x in existing_lines(user, uid, base=base)]
    lines.append("the root step (sha256 %s, %d lines), written by `owner setup` to %s:" % (sha, block.count("\n"), script))
    lines += ["  | " + x for x in block.rstrip("\n").split("\n")]
    lines.append("the one line you type, after `owner setup` wrote the file (the only sudo; fish: command /usr/bin/sudo …):")
    lines.append(sudo_line(script, sha))
    lines.append("uninstall plan (`owner uninstall --dry-run` prints its root step):")
    lines += ["  " + x for x in UNDO]
    return lines, block, script, sha


def existing_lines(user: str, uid: int, sysroot: str = "", base: str = None) -> list:
    """K-002 (U-9f3819fda12c): one line per path the root step checks, by lstat only (no folder is opened or listed
    here; the root step decides)."""
    out = []
    for x in (sysroot + FRAGMENT, sysroot + FRAGMENT + ".tmp", sysroot + LIBEXEC, sysroot + AGENT_VAR):
        if os.path.lexists(x):
            out.append("exists: %s (%s): the root step stops on it" % (x, _mode(Path(x))))
    p = os.path.join(base or (sysroot + OWNER_BASE), user)
    try:
        st = os.lstat(p)
    except FileNotFoundError:
        return out + ["absent: %s: the root step makes it (root 0700)" % p]
    except OSError as e:
        return out + ["exists: %s (lstat: %s): the root step decides" % (p, type(e).__name__)]
    mode = stat.S_IMODE(st.st_mode)
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode) or st.st_uid != 0 or mode & 0o022:
        return out + ["exists: %s (%s): not a root-owned folder closed to others, or a link: the root step stops on it%s"
                      % (p, _mode(Path(p)), "" if st.st_uid == 0 or stat.S_ISLNK(st.st_mode) else
                         "; its records may be forged: read owner/approved.jsonl and owner/records before you hand it to root")]
    return out + ["exists: %s (%s): the root step reuses it, tightened to root 0700, only if it has no set-id bit or ACL and is empty or root 0700 "
                  "holding only owner/ and owner/records (uid %d, 0700, no link); else it stops on it by name"
                  % (p, _mode(Path(p)), uid)]


def write_private(path: str, text: str) -> None:
    d = os.path.dirname(path)
    os.makedirs(d, mode=0o700, exist_ok=True)
    st = os.lstat(d)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.geteuid() or st.st_mode & 0o077:
        raise Refused("%s is not a 0700 folder of yours" % d)
    if os.path.lexists(path):
        os.unlink(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        os.write(fd, text.encode("utf-8"))
    finally:
        os.close(fd)


def setup(swarm: Path, dry: bool, base: str = None, h: Path = None) -> int:
    user, uid = me()
    h = h or home()
    if os.path.lexists(setup_path(user, base)):
        guard(base)   # set up already: only its owner goes on, and nothing is redone
        print(m("owner_refused", why="already set up: %s" % setup_path(user, base)))
        return 1
    lines, block, script, sha = plan(swarm, user, uid, h, base)
    print("\n".join(lines))
    if dry:
        return 0
    write_private(script, block)
    print(m("owner_written", path=script, sha=sha))
    print(sudo_line(script, sha))
    return 0


def uninstall(dry: bool, base: str = None, h: Path = None) -> int:
    user, uid = me()
    h = h or home()
    if not dry:
        guard(base)
    block = undo_block(user)
    sha = hashlib.sha256(block.encode("utf-8")).hexdigest()
    script = str(h / ".local" / "state" / "swarmer-owner" / ("uninstall-root-%s.sh" % sha[:12]))
    print("owner uninstall plan for %s (uid %d); the order is fixed (T7):" % (user, uid))
    print("\n".join("  " + x for x in UNDO))
    print("the root step (sha256 %s), written by `owner uninstall` to %s:" % (sha, script))
    print("\n".join("  | " + x for x in block.rstrip("\n").split("\n")))
    print("the one line you type, after `owner uninstall` wrote the file:")
    print(sudo_line(script, sha))
    if dry:
        return 0
    write_private(script, block)
    print(m("owner_written", path=script, sha=sha))
    return 0


# ---- O-1: the daily launch --------------------------------------------------------------------------------------------
def launch(root: Path, base: str = None, run=None) -> int:
    rec = guard(base)
    ex = rec.get("exchange") or (AGENT_VAR + "/exchange")
    top = git_top(root)
    if top is not None:   # the project as a bundle the agent can read (the S6.0u R12 lesson: it cannot read your home)
        name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(top).name) or "project"
        dst = os.path.join(ex, name + ".bundle")
        tmp = dst + ".tmp"
        git(str(top), ["bundle", "create", "-q", tmp, "HEAD", "--branches"], str(home()))
        os.chmod(tmp, 0o644)
        os.replace(tmp, dst)
    argv = [SUDO, "-n", "-u", rec.get("agent") or AGENT, LIBEXEC + "/agent-launch"]
    return (run or subprocess.call)(argv)


# ---- O-2: the import, tree only, one owner commit ---------------------------------------------------------------------
HARD = ["-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-c", "transfer.fsckObjects=true",
        "-c", "fetch.fsckObjects=true", "-c", "core.pager=cat", "-c", "diff.external=", "-c", "core.sshCommand=false",
        "-c", "protocol.allow=never", "-c", "protocol.file.allow=always"]


def genv(h: str) -> dict:
    return {"PATH": GIT_PATH, "HOME": h, "LC_ALL": "C", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_ATTR_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1", "GIT_PAGER": "cat",
            "PAGER": "cat", "GIT_NO_REPLACE_OBJECTS": "1", "GIT_OPTIONAL_LOCKS": "0"}


def git(repo: str, args: list, h: str, check: bool = True, inp: bytes = None):
    r = subprocess.run(["git", "-C", repo] + HARD + list(args), env=genv(h), input=inp,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and r.returncode != 0:
        raise Refused("git %s rc %d: %s" % (args[0], r.returncode,
                                            r.stderr.decode("utf-8", "replace").strip()[:200]))
    return r


def git_top(root: Path):
    try:
        r = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], env=genv(str(home())),
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    except OSError:
        return None
    return r.stdout.decode().strip() or None if r.returncode == 0 else None


def is_control(path: str) -> bool:
    parts = path.lower().split("/")
    if parts[0] in CONTROL_TOP or any(p in CONTROL_ANY_DIR for p in parts[:-1]):
        return True
    base = parts[-1]
    return base.startswith(".git") or base in CONTROL_NAMES or ("/agents/" in "/" + path.lower() and base.endswith(".md"))


def allowlist(root: Path) -> list:
    import paths as S
    p = S.state_dir(Path(root)) / ALLOW_FILE
    try:
        text = read_record(p).decode("utf-8")
    except (Refused, UnicodeDecodeError):
        return []
    return [x.strip() for x in text.splitlines() if x.strip() and not x.strip().startswith("#")]


def intake(entry: str, agent_uid: int, scratch: str, human: str) -> str:
    """The agent's bundle: opened without following a link, a regular file of the agent uid with one link, under the
    cap; copied from that fd; git sees only the copy, in an owner scratch repo whose alternates are the owner's objects."""
    try:
        fd = os.open(entry, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError as e:
        raise Refused("outbox %s: %s" % (entry, os.strerror(e.errno)))
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != agent_uid or st.st_nlink != 1 or st.st_size > BUNDLE_CAP:
            raise Refused("outbox %s: not a regular file of uid %d, one link, at most %d bytes" % (entry, agent_uid, BUNDLE_CAP))
        chunks, n = [], 0
        while True:
            b = os.read(fd, 1 << 20)
            if not b:
                break
            n += len(b)
            if n > BUNDLE_CAP:
                raise Refused("outbox grew over the cap")
            chunks.append(b)
    finally:
        os.close(fd)
    data = b"".join(chunks)
    if not data.startswith((b"# v2 git bundle\n", b"# v3 git bundle\n")):
        raise Refused("outbox: not a git bundle")
    h = os.path.join(scratch, "home")
    os.mkdir(h, 0o700)
    copy = os.path.join(scratch, "in.bundle")
    w = os.open(copy, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(w, "wb") as f:
        f.write(data)
    repo = os.path.join(scratch, "repo")
    git(scratch, ["init", "-q", "--bare", repo], h)
    hobj = git(human, ["rev-parse", "--path-format=absolute", "--git-common-dir"], h).stdout.decode().strip()
    with open(os.path.join(repo, "objects", "info", "alternates"), "w") as f:
        f.write(os.path.join(hobj, "objects") + "\n")
    git(repo, ["bundle", "verify", "-q", copy], h)
    heads = [x.split(b" ", 1) for x in git(repo, ["bundle", "list-heads", copy], h).stdout.splitlines() if x]
    heads = [x for x in heads if x[1] != b"HEAD"] or heads
    if len(heads) != 1:
        raise Refused("the bundle must carry exactly one branch, it has %d" % len(heads))
    oid = heads[0][0].decode()
    git(repo, ["fetch", "-q", "--no-tags", "--no-recurse-submodules", copy,
               "+%s:refs/swarmer-import/tip" % heads[0][1].decode()], h)
    if git(repo, ["rev-parse", "refs/swarmer-import/tip"], h).stdout.decode().strip() != oid:
        raise Refused("tip mismatch")
    return oid


def gate(human: str, scratch: str, tip: str, allow: list) -> dict:
    """The change the import brings in: the merge of the agent's tip into HEAD (merge-tree --write-tree), as a diff
    HEAD -> merged tree. flags: control paths, links, gitlinks, executable-bit changes (always wait); waits: every
    other path off the owner's allowlist."""
    h, repo = os.path.join(scratch, "home"), os.path.join(scratch, "repo")
    head = git(human, ["rev-parse", "--verify", "HEAD^{commit}"], h).stdout.decode().strip()
    bases = git(repo, ["merge-base", "--all", head, tip], h, check=False).stdout.split()
    if len(bases) != 1:
        raise Refused("merge bases: %d (the agent's clone must come from your project)" % len(bases))
    r = git(repo, ["merge-tree", "--write-tree", "--no-messages", head, tip], h, check=False)
    if r.returncode == 1:
        raise Refused("conflict between your HEAD and the agent's tip")
    if r.returncode != 0:
        raise Refused("merge-tree rc %d" % r.returncode)
    tree = r.stdout.split()[0].decode()
    out = git(repo, ["diff-tree", "-r", "-z", "--raw", "--no-renames", "--full-index", head, tree], h).stdout
    f, ents, i = out.split(b"\0"), [], 0
    while i + 1 < len(f) and f[i]:
        meta = f[i].decode().split()
        ents.append((meta[0][1:], meta[1], meta[3], f[i + 1].decode("utf-8", "surrogateescape")))
        i += 2
    new = sorted({o for _, nm, o, _ in ents if nm != "160000" and set(o) != {"0"}})
    if new:   # T20: bound what the apply would write, before anything is written
        sizes = git(repo, ["cat-file", "--batch-check=%(objectsize)"], h, inp=("\n".join(new) + "\n").encode()).stdout.split()
        total = sum(int(x) for x in sizes if x.isdigit())
        if total > INFLATE_CAP:
            raise Refused("the new blobs are %d bytes, over the cap %d" % (total, INFLATE_CAP))
    flags, waits = [], []
    for om, nm, _, p in ents:
        if (is_control(p) or "120000" in (om, nm) or "160000" in (om, nm)
                or (om != "000000" and nm != "000000" and om != nm)):
            flags.append(p)
        elif not any(fnmatch.fnmatchcase(p, a) for a in allow):
            waits.append(p)
    full = git(repo, ["diff-tree", "-r", "-p", "--binary", "--full-index", "--no-renames", "--no-ext-diff",
                      "--no-textconv", head, tree], h).stdout
    return {"head": head, "tree": tree, "tip": tip, "flags": sorted(flags), "waits": sorted(waits),
            "paths": len(ents), "diff_sha256": hashlib.sha256(full).hexdigest()}


def apply_import(human: str, scratch: str, g: dict) -> str:
    """ONE owner commit, parent = HEAD, tree = the gated tree (U-1050bee154ef): the agent's history stays in its clone;
    only the objects of that commit travel; HEAD moves by compare-and-swap."""
    h, repo = os.path.join(scratch, "home"), os.path.join(scratch, "repo")
    if git(human, ["rev-parse", "HEAD"], h).stdout.decode().strip() != g["head"]:
        raise Refused("HEAD moved since the gate")
    c = git(repo, ["-c", "user.name=swarmer import", "-c", "user.email=swarmer-import", "commit-tree",
                   g["tree"], "-p", g["head"], "-m", "swarmer import (agent tip %s)" % g["tip"][:12]],
            h).stdout.decode().strip()
    git(repo, ["update-ref", "refs/swarmer-import/commit", c], h)
    git(human, ["fetch", "-q", "--no-tags", "--no-recurse-submodules", repo,
                "+refs/swarmer-import/commit:refs/swarmer-import/commit"], h)
    if git(human, ["rev-parse", "--verify", c + "^{tree}"], h).stdout.decode().strip() != g["tree"]:
        raise Refused("fetched tree differs from the gated tree")
    git(human, ["read-tree", "-m", "-u", g["head"], c], h)
    git(human, ["update-ref", "-m", "swarmer import", "HEAD", c, g["head"]], h)
    git(human, ["update-ref", "-d", "refs/swarmer-import/commit"], h)
    return c


def do_import(root: Path, base: str = None, outbox: str = None, agent_uid: int = None, stdin_fd: int = 0,
              tty: str = None) -> int:
    rec = guard(base)
    v, vs = git_version()
    if v < GIT_MIN:
        raise Refused(m("owner_git_old", version=vs))
    top = git_top(root)
    if top is None:
        raise Refused("%s is not a git repository" % root)
    entry = outbox or rec.get("outbox") or (AGENT_VAR + "/outbox/out.bundle")
    au = agent_uid if agent_uid is not None else rec.get("agent_uid")
    if not isinstance(au, int):
        raise Refused(m("owner_bad_setup", path=setup_path(rec["owner"], rec["_base"])))
    scratch = tempfile.mkdtemp(prefix="swarmer-import-")
    try:
        tip = intake(entry, au, scratch, top)
        g = gate(top, scratch, tip, allowlist(root))
        if g["paths"] == 0:
            print(m("owner_nothing"))
            return 0
        held = g["flags"] + g["waits"]
        if held:
            lines = ["import: %d path(s) changed; these wait for you (control paths first):" % g["paths"]]
            lines += ["  FLAG %s" % shown(p)[0] for p in g["flags"]] + ["  WAIT %s" % shown(p)[0] for p in g["waits"]]
            if not os.isatty(stdin_fd):
                print("\n".join(lines))
                raise Refused(m("owner_waits", n=len(held)))
            fd = open_tty(tty)
            try:
                ok = confirm(fd, lines, "import the diff", g["diff_sha256"], len(lines))
            finally:
                os.close(fd)
            if not ok:
                print(m("owner_not_approved"))
                return 1
        c = apply_import(top, scratch, g)
        print(m("owner_imported", commit=c, tree=g["tree"]))
        return 0
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


# ---- the command line -------------------------------------------------------------------------------------------------
def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="swarmer.sh owner")
    sub = p.add_subparsers(dest="sub")
    sub.required = True
    for s in ("setup", "uninstall"):
        sub.add_parser(s).add_argument("--dry-run", action="store_true")
    sub.add_parser("launch")
    sub.add_parser("import")
    for s in ("approve", "page"):
        sub.add_parser(s).add_argument("id")
    return p


def main(swarm: Path, argv: list, texts: dict = None, root: Path = None) -> int:
    T.clear()
    T.update({k: v for k, v in (texts or {}).items() if k.startswith("owner_")})
    try:
        ns = parser().parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    root = Path(root or Path(swarm).parent)
    try:
        if ns.sub == "setup":
            return setup(Path(swarm), ns.dry_run)
        if ns.sub == "uninstall":
            return uninstall(ns.dry_run)
        if ns.sub == "launch":
            return launch(root)
        if ns.sub == "import":
            return do_import(root)
        if ns.sub == "approve":
            return approve(root, ns.id)
        return show_page(root, ns.id)
    except Refused as e:
        print(m("owner_refused", why=e), file=sys.stderr)
        return 1
