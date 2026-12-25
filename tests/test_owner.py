#!/usr/bin/env python3
"""5.6 suite (PLAN_56 O-1, O-2, O-3 local, O-5..O-9; INTERFACES §0, §6, §7): the owner side of the agent uid.
python3 -I -B tests/test_owner.py. Exit 1 if a check fails. Single uid only: every limb that needs two real uids is a
SKIP line, never a pass (O-8), naming the AppArmor userns restriction only on a host that has it (5.6.1); they run in
tests/real_uid/ (the user's S6.4u).
No privileged command is ever run: the root steps run here only under PATH logging stubs, in a scratch sysroot.
S6.2 (the merge): the rows «S6.2» load both owner modules in one process (F1), check the store hooks of both readers
(F2), checks.lifecycle's owner/records/ (L4 K5), and owner approve -> crossroads -> checks.owner_bytes end to end."""
import contextlib
import hashlib
import io
import json
import os
import pty
import re
import select
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
sys.path.append(str(HERE))
import _pyshim as PY  # noqa: E402
sys.dont_write_bytecode = True
sys.path.insert(0, str(SOURCE / "engine"))
import compat as C  # noqa: E402
C.engine_path(SOURCE / "engine")
import owner as O  # noqa: E402
# S6.4 (K-007): the owner-store base every child of this suite reads (tests/_ownerboot.py), an absent fixture folder;
# no child and no in-process read of this suite names the host's /var/lib/swarmer
_OB_TMP = tempfile.mkdtemp(prefix="owner-absent-")
import atexit as _atexit  # noqa: E402
_atexit.register(shutil.rmtree, _OB_TMP, True)
OB = os.path.join(_OB_TMP, "absent")

DECLARED = 77   # 5.6 S6.2 (swarmer-56-merge): 42 + 4 rows «S6.2»; S6.3 (swarmer-56-verify): + 4 rows K-002, 1 K-001, 1 J3;
                # S6.4 (debugger f4 H-008): + 5 rows K-002 (D1, D2 set-id, D2 ACL, D3, the dry run's base)
                # S6.4 (swarmer-56-fix): + 8 rows Q4(d), CC-A3, K-004 undo joins, J3 pins, LOCK, J5, F1, K-007 converse
                # S6.4 (swarmer-56-fix3): + 6 rows LOCK-CLI (I1), I2 x 4 (U-a1434c64d929), I3 text (U-32ba28335eb4)
                # S6.4 (swarmer-56-fix4): + 3 rows K1 lock options, K2 by-name undo (U-9b9b8a6e58af), LOCK-TEXT
                # S6.4 (swarmer-56-fix5): + 3 rows K2-a, K2-b subuid/subgid missing, K2-c a failing sed (U-585442f5c6df)
results, skipped = [], []
TWO_UID = (("SKIP AppArmor userns restricted" if O.userns_state() == "restricted" else "SKIP no second uid for a role")
           + ": needs two real uids (no role has a second uid), run by the user in tests/real_uid/ at S6.4u")
NOT_SHIPPED = "tests/real_uid/ is not shipped (an installation: NOT_DISTRIBUTED)"   # S6.4 finish N2 (U-b1b1bfa21db7)
PATHGUARD = "054e8bb3998aeec3bf213ca856e84a8cf465f1b0eb418fd9f74a9b3cc01cfd63"   # 5.5.0 (463431e), both files


class Skip(Exception):
    pass


def check(row, name, fn):
    try:
        ok, detail = fn()
    except Skip as e:
        skipped.append((row, name))
        print(f"skip {row} {name}: {e}")
        return
    except Exception as e:  # noqa: BLE001
        ok, detail = False, f"{type(e).__name__}: {e}"
    results.append((row, name, bool(ok)))
    print(("ok   " if ok else "FAIL ") + f"{row} {name}" + ("" if ok or not detail else f"\n     {str(detail)[:600]}"))


def env(base, home=None):
    e = PY.env({k: v for k, v in os.environ.items() if not k.startswith(("SWARMER_", "SCIAME_"))}, owner_base=OB)
    e.update(GIT_CEILING_DIRECTORIES=str(base), PYTHONDONTWRITEBYTECODE="1", GIT_CONFIG_GLOBAL="/dev/null",
             GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@x", GIT_COMMITTER_NAME="t",
             GIT_COMMITTER_EMAIL="t@x")
    if home:
        e["HOME"] = str(home)
    return e


def snap(*roots) -> dict:
    out = {}
    for r in roots:
        for dp, dn, fn in os.walk(str(r)):
            dn[:] = [d for d in dn if d != "__pycache__"]
            for x in dn + fn:
                p = os.path.join(dp, x)
                st = os.lstat(p)
                out[p] = (st.st_mode, st.st_size, st.st_mtime_ns)
    return out


def gitc(base, cwd, *a):
    p = subprocess.run(["git", *a], cwd=str(cwd), env=env(base), capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if p.returncode:
        raise RuntimeError(f"git {a}: {p.stderr[:300]}")
    return p.stdout.strip()


ME = __import__("pwd").getpwuid(os.geteuid()).pw_name
UID = os.geteuid()
AGENT = 1001 if UID != 1001 else 1002   # the fixtures' agent uid, never the owner's own (a CI runner is uid 1001)


def fixture_base(tmp: Path, owner_uid=None) -> str:
    """A setup record and an owner store in a scratch folder (INTERFACES §6, §7), as the root step would leave them."""
    b = tmp / "var-lib-swarmer"
    store = b / ME / "owner" / "records"
    store.mkdir(parents=True)
    for d in (b / ME, b / ME / "owner", store):
        os.chmod(d, 0o700)
    rec = {"owner": ME, "owner_uid": UID if owner_uid is None else owner_uid, "agent": "swarmer-agent",
           "agent_uid": UID, "outbox": str(tmp / "outbox" / "out.bundle"), "exchange": str(tmp / "exchange"),
           "time": "2026-12-19T16:40:00+01:00"}
    (b / ME / "setup.json").write_text(json.dumps(rec) + "\n")
    os.chmod(b / ME / "setup.json", 0o644)
    return str(b)


class Trusted:
    """The fixture's setup.json is owned by this uid, not root: trusted for the time of one check."""
    def __enter__(self):
        self.old = O.TRUSTED_SETUP_UIDS
        O.TRUSTED_SETUP_UIDS = (UID,)

    def __exit__(self, *a):
        O.TRUSTED_SETUP_UIDS = self.old


def project(tmp: Path, rid: str, data: bytes) -> Path:
    root = tmp / "proj"
    (root / ".swarmer" / "crossroads" / "records").mkdir(parents=True, exist_ok=True)
    (root / ".swarmer" / "crossroads" / "records" / f"{rid}.md").write_bytes(data)
    return root


def run_approve(root, rid, base, answer=None, timeout=60):
    """approve with a pty as its terminal; the answer is typed once the prompt shows (None: the right challenge)."""
    mfd, sfd = pty.openpty()
    out, res = [], {}

    def go():
        try:
            res["rc"] = O.approve(root, rid, base, stdin_fd=sfd, tty=os.ttyname(sfd))
        except Exception as e:  # noqa: BLE001
            res["err"] = e
    th = threading.Thread(target=go, daemon=True)
    th.start()
    buf, sent, end = b"", False, time.time() + timeout
    while time.time() < end:
        r, _, _ = select.select([mfd], [], [], 0.2)
        if r:
            try:
                b = os.read(mfd, 65536)
            except OSError:
                break
            buf += b
        if not sent:
            mo = re.search(rb"type \xc2\xab(yes ([0-9a-f]{6}))\xc2\xbb", buf)
            if mo:
                os.write(mfd, (mo.group(1) if answer is None else answer) + b"\n")
                sent = True
        if not th.is_alive() and not r:
            break
    th.join(5)
    os.close(mfd)
    os.close(sfd)
    out.append(buf.decode("utf-8", "replace").replace("\r\n", "\n"))
    return res, out[0]


def main():
    tmp_all = tempfile.mkdtemp(prefix="test-owner-")
    T = Path(tmp_all)
    rid = "U-0123456789ab"

    # ---- O-1: the setup plan and the root step ---------------------------------------------------------------------
    def o1_cli():
        h = T / "h1"
        h.mkdir()
        before = snap(h, SOURCE)
        p = subprocess.run([*PY.boot(OB), str(SOURCE / "engine" / "swarmer.py"), "--swarm", str(SOURCE),
                            "owner", "setup", "--dry-run"], capture_output=True, text=True, env=env(T, h),
                           stdin=subprocess.DEVNULL, timeout=240)
        sudo = [x for x in p.stdout.splitlines() if re.match(r"^\s*(\S*/)?sudo\s", x)]
        after = snap(h, SOURCE)
        changed = sorted(set(before) ^ set(after)) + sorted(k for k in before if k in after and before[k] != after[k])
        ok = p.returncode == 0 and len(sudo) == 1 and "uninstall plan" in p.stdout and not changed
        return ok, f"rc {p.returncode} sudo lines {len(sudo)} changed {changed[:5]} {p.stderr[-300:]}"
    check("O-1", "`owner setup --dry-run`: rc 0, exactly one sudo line, the uninstall plan, 0 files changed", o1_cli)

    sysroot = T / "sys"
    stub = T / "stub"
    log = T / "stub.log"
    acct = T / "agent.passwd"   # S6.4 (I2): the stub getent finds swarmer-agent only while this file exists

    @contextlib.contextmanager
    def account():
        """The agent account exists for the undo step (its getent passwd); setup's rows keep it absent."""
        acct.write_text(f"swarmer-agent:x:{AGENT}:{AGENT}::/home/swarmer-agent:/bin/bash\n")
        try:
            yield
        finally:
            acct.unlink()

    def stubs():
        stub.mkdir()
        (sysroot / "etc" / "sudoers.d").mkdir(parents=True)
        (sysroot / "etc" / "sudoers").write_text("@includedir /etc/sudoers.d\n")
        (sysroot / "etc" / "subuid").write_text("swarmer-agent:100000:65536\n")
        (sysroot / "etc" / "subgid").write_text("swarmer-agent:100000:65536\n")
        lg = f'printf "%s" "$(basename "$0")" >> {log}; for a in "$@"; do printf " [%s]" "$a" >> {log}; done; echo >> {log}\n'
        under = f'under() {{ case "$1" in {sysroot}/*) return 0;; *) return 1;; esac; }}\n'
        body = {
            "id": f'case "$*" in "-u") echo 0;; "-u swarmer-agent") echo {AGENT};; "-g swarmer-agent") echo {AGENT};; '
                  f'"-u {ME}") echo {UID};; "-g {ME}") echo {UID};; "-un") echo swarmer-agent;; *) exit 1;; esac\n',
            "getent": f'[ "$*" = "passwd swarmer-agent" ] && [ -f {acct} ] && exit 0; exit 2\n', "useradd": "exit 0\n", "userdel": "exit 0\n", "visudo": "exit 0\n",
            "chown": "exit 0\n", "chmod": "exit 0\n", "pkill": "exit 0\n", "pgrep": "exit 1\n", "crontab": "exit 0\n",
            "stat": f'f="${{@: -1}}"; if [ -f {T}/stat.map ]; then while IFS="|" read -r k v; do [ "$k" = "$f" ] && {{ echo "$v"; exit 0; }}; done < {T}/stat.map; fi; echo 0:755\n', "find": "exit 0\n", "sed": "exit 0\n", "sleep": "exit 0\n",
            "install": under + 'd=0; a=(); while [ $# -gt 0 ]; do case "$1" in -d) d=1;; -o|-g|-m) shift;; *) a+=("$1");; esac; '
                       'shift; done; for p in "${a[@]}"; do [ "$d" = 1 ] && { under "$p" || exit 1; mkdir -p "$p"; }; done; '
                       '[ "$d" = 0 ] && { under "${a[-1]}" || exit 1; cp "${a[0]}" "${a[-1]}"; }; exit 0\n',
            "rm": under + 'for p in "$@"; do case "$p" in -*) ;; *) under "$p" || exit 1;; esac; done; exec /bin/rm "$@"\n',
        }
        for n, b in body.items():
            (stub / n).write_text("#!/bin/bash\n" + lg + b)
            os.chmod(stub / n, 0o755)
        for n in ("cat", "grep", "date", "mkdir", "cp", "head", "basename", "printf", "ls"):
            for d in ("/usr/bin", "/bin"):
                if os.path.exists(os.path.join(d, n)):
                    os.symlink(os.path.join(d, n), stub / n)
                    break

    def o1_stubbed():
        stubs()
        block = O.root_block(ME, UID, sysroot=str(sysroot), path=str(stub))
        p = subprocess.run(["/bin/bash", "-c", block], capture_output=True, text=True, timeout=60,
                           env={"PATH": str(stub), "LC_ALL": "C"}, stdin=subprocess.DEVNULL)
        lines = log.read_text().splitlines()
        first = lambda w: next((i for i, x in enumerate(lines) if x.startswith(w)), -1)  # noqa: E731
        vis = first("visudo [-c] [-f]")
        inst = next((i for i, x in enumerate(lines) if x.startswith("install") and x.endswith(f"[{sysroot}/etc/sudoers.d/swarmer-agent]")), -1)
        sj = sysroot / "var/lib/swarmer" / ME / "setup.json"
        rec = json.loads(sj.read_text()) if sj.is_file() else {}
        ok = (p.returncode == 0 and 0 <= first("useradd") < first("install") and 0 <= vis < inst
              and rec.get("owner_uid") == UID and rec.get("agent_uid") == AGENT
              and (sysroot / "usr/local/libexec/swarmer/agent-launch").is_file()
              and (sysroot / "usr/local/libexec/swarmer/lane-run").is_file()
              and (sysroot / "var/lib/swarmer" / ME / "owner" / "records").is_dir()
              and (sysroot / "var/lib/swarmer-agent/outbox").is_dir()
              and not (sysroot / "etc/sudoers.d/swarmer-agent.tmp").exists())
        return ok, f"rc {p.returncode} {p.stderr[-300:]} useradd@{first('useradd')} visudo@{vis} install-frag@{inst} rec {rec}"
    check("O-1", "the root step under PATH logging stubs: useradd, launcher, store, setup.json; visudo -c before the fragment", o1_stubbed)

    def o1_fragment():
        f = (sysroot / "etc/sudoers.d/swarmer-agent").read_text()
        bad = [x for x in f.splitlines() if re.search(r"SETENV|env_keep|\*|ALL$", x)]
        return (not bad and f.count("Cmnd_Alias") == 1 and "use_pty" in f
                and f"NOPASSWD: SWARMER_LAUNCH" in f), f"bad {bad}\n{f}"
    check("O-1", "T2: the fragment: one alias, literal argument, use_pty; no SETENV, env_keep, wildcard or trailing ALL", o1_fragment)

    def o1_launcher():
        t = (sysroot / "usr/local/libexec/swarmer/lane-run").read_text()
        a = (sysroot / "usr/local/libexec/swarmer/agent-launch").read_text()
        return ("--unshare-net" in t and "exit 1" in t and '[ "$#" = 0 ]' in a and "swarmer-chrome" in a), t[:300]
    check("O-1", "the launcher takes no argument and sets the agents' Chrome profile; lane-run is bwrap --unshare-net, fail closed", o1_launcher)

    def o1_sha():
        h = T / "h2"
        h.mkdir()
        before = snap(h)
        rc = O.setup(SOURCE, False, base=str(T / "nobase"), h=h)
        made = sorted(set(snap(h)) - set(before))
        files = [x for x in made if os.path.isfile(x)]
        if rc != 0 or len(files) != 1:
            return False, f"rc {rc} made {made}"
        data = Path(files[0]).read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        line = O.sudo_line(files[0], sha)
        inner = line.split(" /bin/sh -c ", 1)[1]
        chk = inner[1:].split(" && exec", 1)[0].replace("'\"'\"'", "'")
        ok1 = subprocess.run(["/bin/sh", "-c", chk], stdin=subprocess.DEVNULL).returncode
        Path(files[0]).write_bytes(data[:-2] + b"X\n")
        ok2 = subprocess.run(["/bin/sh", "-c", chk], stdin=subprocess.DEVNULL).returncode
        mode = oct(os.stat(files[0]).st_mode & 0o777)
        return (ok1 == 0 and ok2 != 0 and mode == "0o600" and sha[:12] in files[0]
                and data.decode() == O.root_block(ME, UID)), f"check rc {ok1}/{ok2} mode {mode}"
    check("O-1", "T1: `owner setup` writes one 0600 file; the sudo line's hash check passes it and refuses a 1-byte change", o1_sha)

    def o1_undo():
        b = O.undo_block(ME)
        i = [b.find(x) for x in ("rm -f \"$S/etc/sudoers.d/swarmer-agent\"", "pkill -KILL -u", "userdel -r", "setup.json")]
        (sysroot / "etc/sudoers.d/swarmer-agent").exists() or (sysroot / "etc/sudoers.d/swarmer-agent").write_text("x\n")
        log.write_text("")
        with account():
            p = subprocess.run(["/bin/bash", "-c", O.undo_block(ME, sysroot=str(sysroot), path=str(stub))], capture_output=True,
                               text=True, timeout=60, env={"PATH": str(stub), "LC_ALL": "C"}, stdin=subprocess.DEVNULL)
        lines = log.read_text().splitlines()
        order = [next((k for k, x in enumerate(lines) if x.startswith(w)), -1) for w in ("rm [-f] [" + str(sysroot) + "/etc/sudoers.d", "pkill", "userdel")]
        ok = (all(x >= 0 for x in i) and i == sorted(i) and p.returncode == 0 and order == sorted(order) and min(order) >= 0
              and not (sysroot / "etc/sudoers.d/swarmer-agent").exists()
              and not (sysroot / "var/lib/swarmer" / ME / "setup.json").exists()
              and (sysroot / "var/lib/swarmer" / ME / "owner" / "records").is_dir())
        return ok, f"text order {i} run rc {p.returncode} order {order} {p.stderr[-200:]}"
    check("O-1", "T7: the undo step: the fragment first, then processes, then the user; setup.json last; the store kept", o1_undo)

    # ---- K-002 (S6.3, U-9f3819fda12c): setup reuses an existing <base>/<user> only if root-owned and of the right shape
    PRIV = ("useradd", "install", "chown", "chmod", "visudo", "userdel", "rm")

    def k2_fixture(name, shape):
        """A scratch sysroot under the stubs' sysroot; stat.map says the uid:mode root would see (one uid cannot chown)."""
        S = sysroot / "k2" / name
        (S / "etc" / "sudoers.d").mkdir(parents=True)
        (S / "etc" / "sudoers").write_text("@includedir /etc/sudoers.d\n")
        P = S / "var/lib/swarmer" / ME
        P.parent.mkdir(parents=True)
        smap = []
        kind, top = shape[0], shape[1]
        if kind == "link":
            (S / "elsewhere").mkdir()
            os.symlink(S / "elsewhere", P)
        else:
            P.mkdir()
            for rel, who in shape[2:]:
                q = P / rel
                if who == "link":
                    (S / ("t-" + rel.replace("/", "-"))).mkdir()
                    os.symlink(S / ("t-" + rel.replace("/", "-")), q)
                elif who == "file":
                    q.write_text("x\n")
                else:
                    q.mkdir(parents=True, exist_ok=True)
                    smap.append(f"{q}|{who}")
        smap.append(f"{P}|{top}")
        (T / "stat.map").write_text("\n".join(smap) + "\n")
        return S, P

    def k2_run(S):
        log.write_text("")
        p = subprocess.run(["/bin/bash", "-c", O.root_block(ME, UID, sysroot=str(S), path=str(stub))], capture_output=True,
                           text=True, timeout=60, env={"PATH": str(stub), "LC_ALL": "C"}, stdin=subprocess.DEVNULL)
        lines = log.read_text().splitlines()
        return p, lines, [x for x in lines if x.split(" ", 1)[0] in PRIV]

    def k2_reuse():
        out = []
        for name, shape in (("empty755", ("dir", "0:755")),
                            ("undone", ("dir", "0:700", ("owner", f"{UID}:700"), ("owner/records", f"{UID}:700")))):
            S, P = k2_fixture(name, shape)
            if name == "undone":
                (P / "owner" / "records" / f"{rid}.md").write_bytes(b"kept\n")
            p, lines, priv = k2_run(S)
            tight = f"chmod [0700] [{P}]" in lines and f"chown [root:root] [{P}]" in lines
            kept = name != "undone" or (P / "owner" / "records" / f"{rid}.md").read_bytes() == b"kept\n"
            out.append((name, p.returncode == 0 and "reusing" in p.stdout and tight and kept
                        and (P / "setup.json").is_file(), p.returncode, p.stderr[-200:]))
        (T / "stat.map").unlink()
        return all(x[1] for x in out), f"{out}"
    check("K-002", "setup reuses <base>/<user> when root-owned and empty (0755 -> 0700) or of the uninstall shape; the store kept", k2_reuse)

    def k2_refuse():
        out = []
        for name, shape, why in (
                ("r755own", ("dir", "0:755", ("owner", f"{UID}:700"), ("owner/records", f"{UID}:700")), "is not root 0700"),
                ("link", ("link", "0:700"), "is not a folder (or is a link)"),
                ("ownlink", ("dir", "0:700", ("owner", "link")), "is not a folder of uid"),
                ("agent", ("dir", f"{AGENT}:700"), "is not root-owned"),
                ("mine", ("dir", f"{UID}:700"), "is not root-owned"),
                ("w777", ("dir", "0:777"), "group- or other-writable"),
                ("w770", ("dir", "0:770"), "group- or other-writable"),
                ("extra", ("dir", "0:700", ("owner", f"{UID}:700"), ("owner/records", f"{UID}:700"), ("setup.json", "file")), "holds more than owner/"),
                ("recagent", ("dir", "0:700", ("owner", f"{UID}:700"), ("owner/records", f"{AGENT}:700")), "is not a folder of uid"),
                ("own755", ("dir", "0:700", ("owner", f"{UID}:755"), ("owner/records", f"{UID}:700")), "is not a folder of uid")):
            S, P = k2_fixture(name, shape)
            p, lines, priv = k2_run(S)
            out.append((name, p.returncode == 1 and why in p.stderr and str(P) in p.stderr and not priv
                        and (name == "extra" or not (P / "setup.json").exists()),
                        p.returncode, priv[:2], p.stderr.strip()[-120:]))
        (T / "stat.map").unlink()
        bad = [x for x in out if not x[1]]
        return not bad, f"{len(out) - len(bad)}/{len(out)} refused by name with 0 privileged calls; bad {bad}"
    check("K-002", "setup refuses by name, before any privileged call, a link, a non-root or writable folder, extra entries, wrong owner/", k2_refuse)

    def k2_undo():
        S = sysroot / "k2" / "undo"
        P = S / "var/lib/swarmer" / ME
        (P / "owner" / "records").mkdir(parents=True)
        (P / "setup.json").write_text("{}\n")
        log.write_text("")
        with account():
            p = subprocess.run(["/bin/bash", "-c", O.undo_block(ME, sysroot=str(S), path=str(stub))], capture_output=True,
                               text=True, timeout=60, env={"PATH": str(stub), "LC_ALL": "C"}, stdin=subprocess.DEVNULL)
        lines = log.read_text().splitlines()
        i_rm = next((k for k, x in enumerate(lines) if x.startswith("rm") and x.endswith(f"[{P}/setup.json]")), -1)
        i_co = next((k for k, x in enumerate(lines) if x == f"chown [root:root] [{P}]"), -1)
        i_cm = next((k for k, x in enumerate(lines) if x == f"chmod [00700] [{P}]"), -1)
        return (p.returncode == 0 and 0 <= i_rm < i_co < i_cm and (P / "owner" / "records").is_dir()
                and not (P / "setup.json").exists()), f"rc {p.returncode} rm@{i_rm} chown@{i_co} chmod@{i_cm}"
    check("K-002", "the undo step hands <base>/<user> back to root 0700 after setup.json, the store kept (the shape setup reuses)", k2_undo)

    def k2_dry():
        S = T / "k2dry"
        (S / "var/lib/swarmer").mkdir(parents=True)
        a = O.existing_lines(ME, UID, sysroot=str(S))
        (S / "var/lib/swarmer" / ME).mkdir()
        b = O.existing_lines(ME, UID, sysroot=str(S))
        (S / "var/lib/swarmer" / ME).rmdir()
        os.symlink(S, S / "var/lib/swarmer" / ME)
        c = O.existing_lines(ME, UID, sysroot=str(S))
        (S / "usr/local/libexec/swarmer").mkdir(parents=True)
        d = O.existing_lines(ME, UID, sysroot=str(S))
        P = str(S / "var/lib/swarmer" / ME)
        ok = (a == [f"absent: {P}: the root step makes it (root 0700)"] and len(b) == 1 and b[0].startswith(f"exists: {P} (uid {UID}")
              and "stops on it" in b[0] and "stops on it" in c[0] and len(d) == 2 and "libexec" in d[0] and "stops on it" in d[0])
        return ok, f"{a} {b} {c} {d}"
    check("K-002", "the dry run names each existing path the root step checks, by lstat only", k2_dry)

    # ---- S6.4 (debugger f4 H-008): D1, D2, D3 and the dry run's base
    def swap(name, body):
        """Replace one stub for a limb; returns the undo (the stub dir is the root step's whole PATH)."""
        q = stub / name
        old = os.readlink(q) if q.is_symlink() else q.read_text()
        q.unlink()
        if body.startswith("/"):
            os.symlink(body, q)
        else:
            q.write_text("#!/bin/bash\n" + body)
            os.chmod(q, 0o755)

        def back():
            q.unlink()
            if old.startswith("/"):
                os.symlink(old, q)
            else:
                q.write_text(old)
                os.chmod(q, 0o755)
        return back

    def undo_fixture(name, mode=None):
        S = sysroot / "k2" / name
        P = S / "var/lib/swarmer" / ME
        (P / "owner" / "records").mkdir(parents=True)
        (P / "setup.json").write_text("{}\n")
        if mode is not None:
            os.chmod(P, mode)
        return S, P

    def undo_run(S):
        log.write_text("")
        with account():
            return subprocess.run(["/bin/bash", "-c", O.undo_block(ME, sysroot=str(S), path=str(stub))], capture_output=True,
                                  text=True, timeout=60, env={"PATH": str(stub), "LC_ALL": "C"}, stdin=subprocess.DEVNULL)

    def d1_checked():
        S, P = undo_fixture("d1")
        backs = [swap("chown", "exit 1\n"), swap("chmod", "exit 1\n")]
        try:
            p = undo_run(S)
        finally:
            for b in backs:
                b()
        return (p.returncode != 0 and "root 0700 folder" not in p.stdout and "NOT handed back" in p.stderr
                and str(P) in p.stderr), f"rc {p.returncode} out {p.stdout.strip()[-80:]!r} err {p.stderr.strip()[-120:]!r}"
    check("K-002", "D1: a failed hand-back (chown or chmod) makes the undo step fail by name, never claim a root 0700 folder", d1_checked)

    def d2_setid():
        S, P = k2_fixture("setgid", ("dir", "0:2755"))
        p, lines, priv = k2_run(S)
        (T / "stat.map").unlink()
        refused = p.returncode == 1 and "set-id" in p.stderr and str(P) in p.stderr and not priv and "reusing" not in p.stdout
        S2, P2 = undo_fixture("d2real", 0o2755)
        chmod = shutil.which("chmod", path="/usr/bin:/bin")
        back = swap("chmod", chmod)
        try:
            u = undo_run(S2)
        finally:
            back()
        mode = oct(os.stat(P2).st_mode & 0o7777)
        os.chmod(P2, 0o755)
        return refused and u.returncode == 0 and mode == "0o700", f"guard rc {p.returncode} priv {priv[:1]} undo rc {u.returncode} mode {mode}"
    check("K-002", "D2: setup refuses a set-id or sticky <base>/<user>; the undo step's chmod leaves exactly 700 (no set-gid)", d2_setid)

    def d2_acl():
        S, P = k2_fixture("acl", ("dir", "0:755"))
        sf = shutil.which("setfacl", path="/usr/bin:/bin")
        how = "setfacl"
        if not sf or subprocess.run([sf, "-d", "-m", "u:65534:rwx", str(P)], capture_output=True).returncode != 0:
            how = "ls stub"   # no ACL tool or no ACL support here: ls -ld reports the + that an ACL shows
            back = swap("ls", f'[ "$1" = -ld ] && [ "$2" = "{P}" ] && {{ echo "drwxr-xr-x+ 2 root root 4096 Dec 20 00:00 $2"; exit 0; }}; '
                              f'exec {shutil.which("ls", path="/usr/bin:/bin")} "$@"\n')
        try:
            p, lines, priv = k2_run(S)
        finally:
            if how == "ls stub":
                back()
        (T / "stat.map").unlink()
        return (p.returncode == 1 and "ACL" in p.stderr and str(P) in p.stderr and not priv
                and "reusing" not in p.stdout), f"{how}: rc {p.returncode} priv {priv[:1]} {p.stderr.strip()[-100:]!r}"
    check("K-002", "D2: setup refuses a <base>/<user> that carries an ACL (a default ACL would reach owner/), before any privileged call", d2_acl)

    def d3_forged():
        S, P = k2_fixture("forged", ("dir", f"{UID}:700"))
        p, lines, priv = k2_run(S)
        (T / "stat.map").unlink()
        S2 = T / "k2d3"
        (S2 / "var/lib/swarmer" / ME).mkdir(parents=True)
        el = O.existing_lines(ME, UID, sysroot=str(S2))
        S3 = T / "k2d3r"
        (S3 / "var/lib/swarmer").mkdir(parents=True)
        os.symlink(S3, S3 / "var/lib/swarmer" / ME)
        el3 = O.existing_lines(ME, UID, sysroot=str(S3))
        return (p.returncode == 1 and "is not root-owned" in p.stderr and "may be forged" in p.stderr and not priv
                and len(el) == 1 and "may be forged" in el[0] and "forged" not in el3[0]), f"rc {p.returncode} {el} {el3}"
    check("K-002", "D3: an owner-uid <base>/<user> is refused with the warning that its records may be forged (root step and dry run)", d3_forged)

    def plan_base():
        b = T / "k2pb"
        (b / ME).mkdir(parents=True)
        h = T / "k2pbh"
        h.mkdir(mode=0o700)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = O.setup(SOURCE, True, base=str(b), h=h)
        ex = [x.strip() for x in buf.getvalue().splitlines() if x.strip().startswith(("exists: ", "absent: "))]
        mine = [x for x in ex if x.split(" ", 2)[1].startswith(str(b) + "/")]
        host = [x for x in ex if x.split(" ", 2)[1].startswith(O.OWNER_BASE + "/")]
        return rc == 0 and len(mine) == 1 and not host, f"rc {rc} fixture {mine} host {host}"
    check("K-002", "the dry run lstats <base>/<user> of the base it was given (a fixture run never stats the host's)", plan_base)


    def o1_reserved():
        import extensions as E
        p = subprocess.run([*PY.boot(OB), str(SOURCE / "engine" / "swarmer.py"), "--swarm", str(SOURCE),
                            "owner", "page", "--help"], capture_output=True, text=True, env=env(T, T), stdin=subprocess.DEVNULL, timeout=120)
        hs = (SOURCE / "engine" / "head.sh").read_text()
        disp = re.search(r"\n        owner\)\n(?:.*\n){0,4}?.*exec python3 -I -B \"\$ROOT_DIR/\$SWARM_DIR/engine/swarmer\.py\" --swarm \"\$ROOT_DIR/\$SWARM_DIR\" owner \"\$@\" ;;", hs)
        return ("owner" in E.RESERVED and p.returncode == 0 and "usage: swarmer.sh owner page" in p.stdout
                and disp is not None), p.stdout[-300:]
    check("O-1", "`owner` is reserved, parsed by swarmer.py, dispatched by head.sh straight to swarmer.py", o1_reserved)

    def lane_net():
        ok, why = O.bwrap_probe()
        if not ok:
            if why == "AppArmor userns restricted":
                raise Skip("AppArmor userns restricted (bwrap cannot make the lane's namespace on this host)")
            if why == "bwrap absent":   # 5.6.1: nothing to test here; the refusal itself is T21, below
                raise Skip("bwrap absent: the lane is refused on this host")
            return False, why
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        srv.settimeout(0.5)
        port = srv.getsockname()[1]
        w, h = T / "lane-w", T / "lane-h"
        w.mkdir()
        h.mkdir()
        code = ("import socket\ntry:\n socket.create_connection(('127.0.0.1', %d), 2); print('CONNECTED')\n"
                "except OSError as e: print('ERR', type(e).__name__)\n" % port)
        p = subprocess.run(O.lane_argv([sys.executable, "-I", "-B", "-c", code], str(w), str(h)), capture_output=True,
                           text=True, timeout=60, stdin=subprocess.DEVNULL)
        accepted = 0
        try:
            srv.accept()
            accepted = 1
        except OSError:
            pass
        srv.close()
        return (p.stdout.startswith("ERR") and accepted == 0), f"{p.stdout} {p.stderr[-200:]} accepted {accepted}"
    check("O-1", "O9-1, K-115: a lane under bwrap --unshare-net cannot connect to a listener outside it (0 accepts)", lane_net)

    def lane_stub():
        sb = T / "bwrap-stub"
        sb.write_text("#!/bin/sh\nexit 1\n")
        os.chmod(sb, 0o755)
        mark = T / "lane-ran"
        try:
            O.run_lane(["/bin/touch", str(mark)], str(T), str(T), bwrap=str(sb))
            return False, "the lane ran"
        except O.Refused as e:
            return not mark.exists(), str(e)
    check("O-1", "T21: when bwrap cannot make the namespace the lane is refused and never started", lane_stub)

    def lane_home():
        ok, why = O.bwrap_probe()
        if not ok:
            raise Skip(why)
        w, h = T / "lane-w2", T / "lane-h2"
        w.mkdir()
        h.mkdir()
        p = subprocess.run(O.lane_argv(["/bin/sh", "-c", f"echo x > {h}/rc; echo y > {w}/out"], str(w), str(h)),
                           capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        return (p.returncode == 0 and not (h / "rc").exists() and (w / "out").is_file()), p.stderr[-200:]
    check("O-1", "T23: a lane's HOME is private (its writes vanish); only its work folder keeps what it writes", lane_home)

    # ---- §7: the uid split --------------------------------------------------------------------------------------------
    def wrong_uid():
        tw = T / "wrong"
        tw.mkdir()
        base = fixture_base(tw, owner_uid=UID + 4242)
        root = project(tw, rid, b"KIND user\n")
        h = tw / "h"
        h.mkdir()
        before = snap(tw)
        rcs = []
        with Trusted():
            for f in (lambda: O.approve(root, rid, base, stdin_fd=0), lambda: O.show_page(root, rid, base),
                      lambda: O.launch(root, base, run=lambda a: 0), lambda: O.do_import(root, base),
                      lambda: O.uninstall(False, base, h), lambda: O.setup(SOURCE, False, base, h)):
                try:
                    rcs.append(f())
                except O.Refused as e:
                    rcs.append("refused" if "not the owner uid" in str(e) else str(e))
        return rcs == ["refused"] * 6 and snap(tw) == before, f"{rcs}"
    check("§7", "a setup record naming another uid: approve, page, launch, import, uninstall, setup refused, 0 files", wrong_uid)

    def cli_not_set_up():
        if os.path.lexists(O.setup_path(ME, OB)):   # S6.4 (K-007): the children read the fixture base OB, never the host
            raise Skip(f"{O.setup_path(ME, OB)} exists: the not-set-up limb cannot run")
        h = T / "h3"
        h.mkdir()
        before = snap(h, SOURCE)
        out = []
        for a in (["approve", rid], ["page", rid], ["launch"], ["import"], ["uninstall"]):
            p = subprocess.run([*PY.boot(OB), str(SOURCE / "engine" / "swarmer.py"), "--swarm", str(SOURCE),
                                "owner", *a], capture_output=True, text=True, env=env(T, h), stdin=subprocess.DEVNULL, timeout=120)
            out.append((p.returncode, len((p.stdout + p.stderr).strip().splitlines())))
        return out == [(1, 1)] * 5 and snap(h, SOURCE) == before, f"{out}"
    check("§7", "no setup record (fixture base, K-007): approve, page, launch, import, uninstall rc 1, one line, 0 files", cli_not_set_up)

    def not_root_owned():
        tw = T / "nr"
        tw.mkdir()
        base = fixture_base(tw)
        try:
            O.guard(base)
            return False, "accepted a setup record not owned by root"
        except O.Refused as e:
            return "root-owned" in str(e), str(e)
    check("§7", "a setup record not owned by root is refused", not_root_owned)

    def launch_ok():
        tl = T / "launch"
        tl.mkdir()
        base = fixture_base(tl)
        (tl / "exchange").mkdir()
        own = tl / "proj"
        own.mkdir()
        gitc(tl, own, "init", "-q", "-b", "main")
        (own / "a.txt").write_text("a\n")
        gitc(tl, own, "add", "-A")
        gitc(tl, own, "commit", "-q", "-m", "base")
        got = []
        with Trusted():
            rc = O.launch(own, base, run=lambda a: got.append(a) or 0)
        b = tl / "exchange" / "proj.bundle"
        heads = subprocess.run(["git", "bundle", "list-heads", str(b)], cwd=str(own), env=env(tl), capture_output=True,
                               text=True).stdout if b.is_file() else ""
        return (rc == 0 and got == [[O.SUDO, "-n", "-u", "swarmer-agent", O.LIBEXEC + "/agent-launch"]]
                and oct(b.stat().st_mode & 0o777) == "0o644" and "refs/heads/main" in heads), f"{rc} {got} {heads}"
    check("O-1", "launch: the project as a 0644 bundle in the exchange, then sudo -n -u swarmer-agent agent-launch (a stub)", launch_ok)

    # ---- O-3 local, O-5: approve and the page -------------------------------------------------------------------------
    rec1 = b"KIND user\nTIME 2026-12-19T16:40:00+01:00\nBY user\nAUTHORITY owner\nQUESTION q?\nCHOSE (a)\n"

    def approve_ok():
        ta = T / "ap"
        ta.mkdir()
        base = fixture_base(ta)
        root = project(ta, rid, rec1)
        before = snap(ta)
        with Trusted():
            res, out = run_approve(root, rid, base)
        made = sorted(set(snap(ta)) - set(before))
        sd = Path(base) / ME / "owner"
        lines = (sd / "approved.jsonl").read_text().splitlines() if (sd / "approved.jsonl").exists() else []
        j = json.loads(lines[0]) if lines else {}
        ok = (res.get("rc") == 0 and made == sorted([str(sd / "records" / f"{rid}.md"), str(sd / "approved.jsonl")])
              and (sd / "records" / f"{rid}.md").read_bytes() == rec1 and len(lines) == 1
              and j.get("id") == rid and j.get("sha256") == hashlib.sha256(rec1).hexdigest()
              and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d", j.get("time", "")) is not None
              and oct(os.stat(sd / "records" / f"{rid}.md").st_mode & 0o777) == "0o600")
        return ok, f"{res} made {made} {lines}"
    check("O-3", "approve, the right challenge typed at the terminal: 2 files written (record, approved.jsonl), 0 elsewhere", approve_ok)

    def approve_prompt_after():
        ta = T / "ap2"
        ta.mkdir()
        base = fixture_base(ta)
        root = project(ta, rid, rec1)
        with Trusted():
            res, out = run_approve(root, rid, base, answer=b"no")
        sha = hashlib.sha256(rec1).hexdigest()
        hi = out.find(f"sha256 {sha}")
        pi = out.find("type «yes ")
        return (hi >= 0 and pi > hi and f"(6 lines, sha256 {sha})" in out[hi + 10:pi + 10]), out[-400:]
    check("T13", "the prompt comes after the hash line and repeats the line count and the sha256", approve_prompt_after)

    def approve_wrong():
        ta = T / "ap3"
        ta.mkdir()
        base = fixture_base(ta)
        root = project(ta, rid, rec1)
        before = snap(ta)
        with Trusted():
            res, out = run_approve(root, rid, base, answer=b"y")
        return res.get("rc") == 1 and snap(ta) == before, f"{res}"
    check("T14", "a typed «y» (not the challenge) approves nothing: rc 1, 0 files", approve_wrong)

    def approve_pipe():
        ta = T / "ap4"
        ta.mkdir()
        base = fixture_base(ta)
        root = project(ta, rid, rec1)
        before = snap(ta)
        r, w = os.pipe()
        os.write(w, b"y\n")
        os.close(w)
        try:
            with Trusted():
                O.approve(root, rid, base, stdin_fd=r)
            return False, "accepted"
        except O.Refused as e:
            return "not a terminal" in str(e) and snap(ta) == before, str(e)
        finally:
            os.close(r)
    check("T14", "`echo y | owner approve`: stdin not a terminal, refused, 0 files", approve_pipe)

    def approve_again():
        ta = T / "ap5"
        ta.mkdir()
        base = fixture_base(ta)
        root = project(ta, rid, rec1)
        with Trusted():
            r1, _ = run_approve(root, rid, base)
            rec2 = rec1 + b"RATIONALE changed\n"
            (root / ".swarmer/crossroads/records" / f"{rid}.md").write_bytes(rec2)
            r2, _ = run_approve(root, rid, base)
        sd = Path(base) / ME / "owner"
        lines = [json.loads(x) for x in (sd / "approved.jsonl").read_text().splitlines()]
        return (r1.get("rc") == 0 and r2.get("rc") == 0 and len(lines) == 2
                and lines[1]["sha256"] == hashlib.sha256(rec2).hexdigest()
                and (sd / "records" / f"{rid}.md").read_bytes() == rec2), f"{r1} {r2} {lines}"
    check("O-3", "a second approval of a changed record appends a line and keeps the new bytes", approve_again)

    def page_200():
        data = b"".join(b"line %d\n" % i for i in range(1, 201))
        lines, sha = O.page(rid, data)
        return (lines[-1].endswith("sha256 " + sha) and " 200 lines," in lines[-1] and lines[-2].endswith("| line 200")
                and sum(1 for x in lines if " | " in x) == 200), lines[-2:]
    check("O-5", "a 200-line record: the page ends at the hash line, every line shown before it", page_200)

    def page_leading():
        lines, _ = O.page(rid, b"\nKIND user\n")
        return (lines[1].startswith("[the record starts with a newline") and lines[2].strip() == "1 |"), lines[:4]
    check("O-5", "a leading newline is marked, its empty line 1 kept", page_leading)

    def page_escapes():
        data = "KIND user\n\x1b[2Jcleared\n\x1b]52;c;QUJD\x07osc\npay \u202eevil\nsee p\u0430ypal now\n".encode()
        lines, _ = O.page(rid, data)
        text = "\n".join(lines)
        raw = [c for c in text if (ord(c) < 0x20 and c != "\n") or 0x7f <= ord(c) <= 0x9f or c in "\u202e\u0430"]
        want = ["\\u{001B}[2Jcleared", "\\u{001B}]52;c;QUJD\\u{0007}osc", "\\u{202E}evil",
                "\\u{0070}\\u{0430}\\u{0079}\\u{0070}\\u{0061}\\u{006C}"]
        return (not raw and all(w in text for w in want) and "see " in text and " now" in text), text
    check("T13", "ESC (CSI and OSC 52), BEL, U+202E and a mixed-script word are shown as code points; no raw control", page_escapes)

    def page_3000():
        ta = T / "ap6"
        ta.mkdir()
        base = fixture_base(ta)
        data = b"".join(b"x %d\n" % i for i in range(3000))
        root = project(ta, rid, data)
        with Trusted():
            res, out = run_approve(root, rid, base, answer=b"no")
        return ("(3000 lines, sha256 " in out and out.rfind("x 2999") < out.find("type «yes ")), out[-300:]
    check("T13", "a 3000-line record: the prompt says «3000 lines», after line 3000", page_3000)

    def page_cli():
        ta = T / "pg"
        ta.mkdir()
        base = fixture_base(ta)
        root = project(ta, rid, rec1)
        before = snap(ta)
        import io
        old = sys.stdout
        buf = io.BytesIO()
        sys.stdout = io.TextIOWrapper(buf, encoding="utf-8")
        try:
            with Trusted():
                rc = O.show_page(root, rid, base)
            sys.stdout.flush()
            val = buf.getvalue().decode()
        finally:
            sys.stdout.detach()
            sys.stdout = old
        return rc == 0 and hashlib.sha256(rec1).hexdigest() in val and snap(ta) == before, rc
    check("O-5", "`owner page` shows the page and writes nothing", page_cli)

    # ---- O-2: the import ------------------------------------------------------------------------------------------------
    def repo_pair(tw: Path, allow: str, changes):
        own = tw / "proj"
        own.mkdir(parents=True)
        gitc(tw, own, "init", "-q", "-b", "main")
        (own / "src").mkdir()
        (own / "src" / "a.py").write_text("a = 1\n")
        gitc(tw, own, "add", "-A")
        gitc(tw, own, "commit", "-q", "-m", "base")
        (own / ".swarmer").mkdir()
        (own / ".swarmer" / "owner_allow.txt").write_text(allow)
        ag = tw / "agent"
        gitc(tw, tw, "clone", "-q", str(own), str(ag))
        for msg, fn in changes:
            fn(ag)
            gitc(tw, ag, "add", "-A")
            gitc(tw, ag, "commit", "-q", "-m", msg)
        (tw / "outbox").mkdir()
        gitc(tw, ag, "bundle", "create", "-q", str(tw / "outbox" / "out.bundle"), "main")
        return own, ag

    def w(path, text):
        def f(ag):
            (ag / path).parent.mkdir(parents=True, exist_ok=True)
            (ag / path).write_text(text)
        return f

    def rm(path):
        return lambda ag: (ag / path).unlink()

    def imp_one():
        tw = T / "imp1"
        tw.mkdir()
        own, ag = repo_pair(tw, "src/*\n", [("c1", w("src/b.py", "b = 2\n")), ("c2", w("src/gone.txt", "DELETED-BLOB\n")),
                                            ("c3", rm("src/gone.txt"))])
        blob = gitc(tw, ag, "rev-parse", "HEAD~1:src/gone.txt")
        head0 = gitc(tw, own, "rev-parse", "HEAD")
        base = fixture_base(tw)
        with Trusted():
            rc = O.do_import(own, base, agent_uid=UID, stdin_fd=os.open(os.devnull, os.O_RDONLY))
        head1 = gitc(tw, own, "rev-parse", "HEAD")
        parents = gitc(tw, own, "rev-list", "--parents", "-n", "1", "HEAD").split()[1:]
        count = gitc(tw, own, "rev-list", "--count", f"{head0}..HEAD")
        same = gitc(tw, own, "rev-parse", "HEAD^{tree}") == gitc(tw, ag, "rev-parse", "HEAD^{tree}")
        gone = subprocess.run(["git", "cat-file", "-e", blob], cwd=str(own), env=env(tw), capture_output=True).returncode
        return (rc == 0 and parents == [head0] and count == "1" and same and gone != 0
                and (own / "src" / "b.py").read_text() == "b = 2\n"), f"rc {rc} parents {parents} count {count} same {same} gone-rc {gone}"
    check("O-2", "3 agent commits import as ONE owner commit (parent: your HEAD), tree equal, the deleted blob absent", imp_one)

    def imp_wait():
        tw = T / "imp2"
        tw.mkdir()
        own, ag = repo_pair(tw, "src/*\n", [("c1", w("docs/x.md", "x\n"))])
        head0 = gitc(tw, own, "rev-parse", "HEAD")
        base = fixture_base(tw)
        try:
            with Trusted():
                O.do_import(own, base, agent_uid=UID, stdin_fd=os.open(os.devnull, os.O_RDONLY))
            return False, "imported"
        except O.Refused as e:
            return ("wait" in str(e) and gitc(tw, own, "rev-parse", "HEAD") == head0
                    and not (own / "docs").exists()), str(e)
    check("O-2", "a path off the owner's allowlist waits: refused without a terminal, HEAD and tree unchanged", imp_wait)

    def imp_control():
        tw = T / "imp3"
        tw.mkdir()
        own, ag = repo_pair(tw, "*\n", [("c1", w(".envrc", "evil\n")), ("c2", w(".swarmer/crossroads/records/U-aaaaaaaaaaaa.md", "KIND user\n"))])
        head0 = gitc(tw, own, "rev-parse", "HEAD")
        base = fixture_base(tw)
        import io
        old, buf = sys.stdout, io.StringIO()
        sys.stdout = buf
        try:
            with Trusted():
                O.do_import(own, base, agent_uid=UID, stdin_fd=os.open(os.devnull, os.O_RDONLY))
            r = "imported"
        except O.Refused as e:
            r = str(e)
        finally:
            sys.stdout = old
        out = buf.getvalue()
        return ("wait" in r and "FLAG .envrc" in out and "FLAG .swarmer/crossroads/records/U-aaaaaaaaaaaa.md" in out
                and gitc(tw, own, "rev-parse", "HEAD") == head0), out + r
    check("O-2", "T19: control paths (.envrc, a U record under .swarmer/) are FLAGged even with allowlist «*»", imp_control)

    def imp_old_git():
        sd = T / "git237"
        sd.mkdir()
        (sd / "git").write_text("#!/bin/sh\necho 'git version 2.37.0'\n")
        os.chmod(sd / "git", 0o755)
        tw = T / "imp4"
        tw.mkdir()
        base = fixture_base(tw)
        old = O.GIT_PATH
        O.GIT_PATH = str(sd)
        try:
            with Trusted():
                O.do_import(tw, base, agent_uid=UID)
            return False, "accepted"
        except O.Refused as e:
            return "2.37.0" in str(e) and "2.38" in str(e), str(e)
        finally:
            O.GIT_PATH = old
    check("O-2", "git 2.37 (a PATH stub) is refused before anything is read", imp_old_git)

    def imp_link():
        tw = T / "imp5"
        tw.mkdir()
        own, ag = repo_pair(tw, "src/*\n", [("c1", w("src/c.py", "c\n"))])
        real = tw / "outbox" / "out.bundle"
        lk = tw / "outbox" / "link.bundle"
        os.symlink(real, lk)
        base = fixture_base(tw)
        out = []
        with Trusted():
            for e, u in ((str(lk), UID), (str(real), UID + 1)):
                try:
                    O.do_import(own, base, outbox=e, agent_uid=u)
                    out.append("imported")
                except O.Refused as x:
                    out.append(str(x)[:60])
        return all("outbox" in x for x in out), out
    check("O-2", "the outbox: a link is not followed, a bundle of another uid is refused", imp_link)

    # ---- O-6, O-9, O-7 ------------------------------------------------------------------------------------------------
    def docs_k013():
        en = (SOURCE / "docs" / "en" / "OWNER.md").read_text(encoding="utf-8")
        it = (SOURCE / "docs" / "it" / "OWNER.md").read_text(encoding="utf-8")
        return ("write-integrity of the owner store" in en and all(f"({x})" in en for x in "abcd")
                and "integrità in scrittura dello store del proprietario" in it and all(f"({x})" in it for x in "abcd")
                and "no secret" in en and "nessun segreto" in it), "K-013 sentence"
    check("O-6", "K-013: the trust root restated in docs/en and docs/it OWNER.md", docs_k013)

    def docs_k115():
        en = (SOURCE / "docs" / "en" / "OWNER.md").read_text(encoding="utf-8")
        it = (SOURCE / "docs" / "it" / "OWNER.md").read_text(encoding="utf-8")
        return all("K-115" in x and "--unshare-net" in x and "AppArmor" in x for x in (en, it)), ""
    check("O-9", "O9-3: K-115 and the per-lane bwrap --unshare-net named in both OWNER.md, with the AppArmor limit", docs_k115)

    def pathguard():
        out = []
        for f in ("engine/ecc_core/assemble.py", "engine/ecc_core/checks.py"):
            L = (SOURCE / f).read_bytes().split(b"\n")
            a = [i for i, x in enumerate(L) if x.startswith(b"# >>> pathguard 1")][0]
            b = [i for i, x in enumerate(L) if x.startswith(b"# <<< pathguard 1")][0]
            out.append(hashlib.sha256(b"\n".join(L[a:b + 1])).hexdigest())
        return out == [PATHGUARD, PATHGUARD], out
    check("O-9", "O9-2b: the pathguard blocks are byte-equal to 5.5.0 (the self-protection is not retired, in 5.6 or in 6.0)", pathguard)

    def engine_lines():
        fx = T / "swarm"
        (fx / "engine").mkdir(parents=True)
        (fx / "engine" / "ok.py").write_text("x\n")
        os.chmod(fx / "engine" / "ok.py", 0o644)
        os.chmod(fx / "engine", 0o755)
        l1, b1 = O.engine_check(fx, UID)
        (fx / "engine" / "w.py").write_text("x\n")
        os.chmod(fx / "engine" / "w.py", 0o646)
        l2, b2 = O.engine_check(fx, UID)
        os.chmod(fx / "engine" / "w.py", 0o644)
        return (not b1 and l1[0].endswith(": ok") and len(b2) == 1 and "w.py" in b2[0]), (l1, l2)
    check("O-9", "O9-2 (a): the plan's engine line: ok on an owner-only engine, a world-writable file named", engine_lines)

    def cache_lines():
        saved = os.environ.pop("XDG_CACHE_HOME", None)   # `tests` sets it (C-7); the plan reads it (owner.py:634)
        try:
            lines, _, _, _ = O.plan(SOURCE, ME, UID, T / "h4", base=OB)   # S6.4 (K-007): never the host's base
        finally:
            if saved is not None:
                os.environ["XDG_CACHE_HOME"] = saved
        t = "\n".join(lines)
        return ("your cache (O9-4): " + str(T / "h4" / ".cache" / "swarmer") in t
                and "the agent's cache (O9-4): %s" % os.path.join("/home", O.AGENT, ".cache") in t), t[:400]
    check("O-9", "O9-4 (b): the plan names your cache (yours, 0700) and the agent's (under its own HOME)", cache_lines)

    def not_distributed():
        src = T / "src"
        for rel in ("engine/x.py", "tests/test_x.py", "tests/real_uid/swarmer-real-uid.sh", "tests/fixtures/f.txt"):
            (src / rel).parent.mkdir(parents=True, exist_ok=True)
            (src / rel).write_text("x\n")
        code = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import swarmer; "
                "print(swarmer.NOT_DISTRIBUTED); print('\\n'.join(swarmer.factory_files(Path(sys.argv[2]))))")
        p = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(SOURCE / "engine"), str(src)], capture_output=True,
                           text=True, env=env(T, T), stdin=subprocess.DEVNULL, timeout=120)
        files = p.stdout.splitlines()[1:]
        return (p.returncode == 0 and "tests/real_uid/" in p.stdout.splitlines()[0] and "tests/test_x.py" in files
                and not any(x.startswith("tests/real_uid/") for x in files)), p.stdout + p.stderr[-300:]
    check("O-7", "tests/real_uid/ is never distributed (NOT_DISTRIBUTED; factory_files of a source that has it)", not_distributed)

    def real_uid_present():
        d = SOURCE / "tests" / "real_uid"
        if not d.is_dir():
            raise Skip("tests/real_uid/ is not in this tree (an installation: NOT_DISTRIBUTED)")
        s = (d / "swarmer-real-uid.sh").read_text()
        return ('--home "$d" --project "$d/p"' in s and "exchange/proj.bundle" in s and "find \"$RP/store\" -mindepth 1 -delete" in s), ""
    check("O-7", "tests/real_uid/: R1 passes --home/--project, R12/R13 clone the exchange bundle, H-004 resets its store per pass", real_uid_present)

    # ---- S6.2 merge (swarmer-56-merge): the two owner modules in one process, and owner approve -> the readers ------
    def f1_coexist():
        """tester-F1: after the extension loader has put crossroads' folder on sys.path, swarmer.py's owner command
        still gets engine/owner.py (by path, its own module name), and crossroads' reader is the other file."""
        code = ("import sys\nsys.dont_write_bytecode = True\n"
                "src = sys.argv[1]\nsys.path.insert(0, src + '/engine')\n"
                "import compat as C\nC.engine_path(__import__('pathlib').Path(src) / 'engine')\n"
                "import extensions as E\nX = E.entry(__import__('pathlib').Path(src), 'crossroads', 'crossroads')\n"
                "import importlib.util as u\n"
                "s = u.spec_from_file_location('swarmer_f1', src + '/engine/swarmer.py')\n"
                "W = u.module_from_spec(s)\ns.loader.exec_module(W)\n"
                "eo, xo = W.engine_owner(), X.owner_module()\n"
                "import owner as plain\n"
                "print('engine', eo.__file__.endswith('/engine/owner.py'), hasattr(eo, 'approve'), "
                "eo.main.__code__.co_argcount, eo.__name__)\n"
                "print('crossroads', xo.__file__.endswith('/crossroads/engine/owner.py'), hasattr(xo, 'verified_bytes'), "
                "hasattr(xo, 'approve'), xo is not eo)\n"
                "print('plain', plain.__file__.endswith('/crossroads/engine/owner.py'))\n")
        p = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(SOURCE)], capture_output=True, text=True,
                           env=env(T), stdin=subprocess.DEVNULL, timeout=120)
        want = ["engine True True 4 swarmer_engine_owner", "crossroads True True False True"]
        got = p.stdout.splitlines()
        # «plain» is informational: `import owner` there resolves to crossroads' reader (the F1 mechanism)
        return p.returncode == 0 and got[:2] == want, f"rc {p.returncode} {got} {p.stderr[-300:]}"
    check("S6.2", "F1: engine/owner.py and crossroads' owner.py coexist in one process after the extension loader ran", f1_coexist)

    def load_checks():
        """checks.py in this process (its floor is 3.10: below it, None and the reason, counted as the suite says)."""
        src = SOURCE / "engine" / "ecc_core" / "checks.py"
        m = type(sys)("checks")
        m.__file__ = str(src)
        sys.modules["checks"] = m
        try:
            exec(compile(src.read_bytes(), str(src), "exec", dont_inherit=True), m.__dict__)
        except Exception as e:  # noqa: BLE001
            del sys.modules["checks"]
            return None, f"{type(e).__name__}: {e}"
        return m, ""

    def crossroads_mod():
        import extensions as E
        return E.entry(SOURCE, "crossroads", "crossroads")

    def cx(X, root, *argv):
        import contextlib
        import io
        import extensions as E
        ctx = {"swarm": SOURCE, "root": Path(root), "lang": "en", "state": None,
               "i18n": E.i18n(SOURCE, "crossroads", "en")}
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = X.main([str(a) for a in argv], ctx)
            except SystemExit as e:
                rc = e.code if isinstance(e.code, int) else 1
        return rc, out.getvalue().strip(), err.getvalue()

    def decide(X, root, q, *extra):
        return cx(X, root, "decide", "--question", q, "--options", "(a) x | (b) y", "--chose", "a", "--rationale", "r",
                  "--time", "2026-12-19T21:00:00+01:00", *extra)

    def e2e():
        """owner approve (L4a) -> L4b's reader approves the same bytes -> crossroads ranks it owner, an unapproved
        user/owner claim does not supersede it -> checks.owner_bytes returns its bytes; a copy changed after approval
        is refused by both readers."""
        X = crossroads_mod()
        xo = X.owner_module()
        te = T / "e2e"
        te.mkdir()
        base = fixture_base(te)
        sd = Path(base) / ME / "owner"
        old = (xo.OWNER_BASE, xo.OWNER_DIR)
        # the reader's hooks on the fixture: OWNER_DIR = <base>/<user>/owner (§6 layout); OWNER_BASE for decide's agent
        # check (owner_dir()'s default base is bound at definition, so OWNER_BASE alone does not move the reader)
        xo.OWNER_BASE, xo.OWNER_DIR = base, str(sd)
        try:
            root = te / "proj"
            (root / ".swarmer").mkdir(parents=True)
            rc1, u1, e1 = decide(X, root, "owner decision", "--authority", "owner")
            recs = root / ".swarmer" / "crossroads" / "records"
            b1 = (recs / f"{u1}.md").read_bytes()
            with Trusted():
                res, _ = run_approve(root, u1, base)
            stored = (sd / "records" / f"{u1}.md").read_bytes()
            v, rb = xo.verified_bytes("ignored", u1)
            rc2, u2, _ = decide(X, root, "agent says user", "--authority", "user", "--supersedes", u1)
            rc3, u3, _ = decide(X, root, "agent says owner", "--authority", "owner", "--supersedes", u1)
            cx(X, root, "derive", "--git", "no")
            view = {}
            for ln in (root / ".swarmer/crossroads/view/graph.jsonl").read_text(encoding="utf-8").splitlines():
                if ln.strip():
                    o = json.loads(ln)
                    view[o["id"]] = o
            vs = {r for r in (u1, u2, u3) if X.vouched(type("St", (), {"base": root / ".swarmer"})(), r,
                                                         (recs / f"{r}.md").read_bytes())}
            ranks = [X.rank({"id": r, "authority": a}, vs) for r, a in ((u1, "owner"), (u2, "user"), (u3, "owner"))]
            m, why = load_checks()
            if m is None:   # below 3.10: checks.py refuses to load (its floor), counted as a pass of the floor
                cb, cb_ok = why, sys.version_info < (3, 10) and ("3.10" in why or "SyntaxError" in why
                                                                   or "TypeError" in why)
                cbad_ok = cb_ok
            else:
                m.U2_OWNER_DIR = str(sd)   # INTERFACES §6's hook; owner.py's OWNER_DIR follows it (S6.2, F2)
                cb = m.owner_bytes(str(root / ".swarmer"), u1)
                cb_ok = cb == b1 and m.U2_LOAD_ERROR is None
            with open(sd / "records" / f"{u1}.md", "ab") as fh:   # changed after approval
                fh.write(b"RATIONALE changed after approval\n")
            v2, rb2 = xo.verified_bytes("ignored", u1)
            if m is not None:
                cbad_ok = m.owner_bytes(str(root / ".swarmer"), u1) is None
                del sys.modules["checks"]
            ok = (rc1 == rc2 == rc3 == 0 and res.get("rc") == 0 and stored == b1 and v.get("ok") is True and rb == b1
                  and view.get(u1, {}).get("lifecycle") == "decided" and ranks == [3, 2.5, 2.5] and cb_ok
                  and v2.get("ok") is False and rb2 is None and cbad_ok)
            return ok, (f"decide {rc1} {rc2} {rc3} {e1[:80]}; approve {res}; stored==record {stored == b1}; reader {v}; "
                        f"lifecycle {view.get(u1, {}).get('lifecycle')}; ranks {ranks}; checks {cb_ok} "
                        f"{'' if m is None else m.U2_LOAD_ERROR}; changed: reader {v2}, checks refused {cbad_ok}")
        finally:
            xo.OWNER_BASE, xo.OWNER_DIR = old
    check("S6.2", "end to end: owner approve -> the store reader -> crossroads ranks it owner, unapproved claims do not "
          "supersede -> checks.owner_bytes; changed after approval: refused", e2e)

    def hook_both():
        """tester-F2: one hook name per side, both tested: checks.U2_OWNER_DIR (INTERFACES §6) alone makes checks.py's
        owner module read the fixture store; crossroads' owner module reads it through its OWNER_DIR."""
        X = crossroads_mod()
        xo = X.owner_module()
        th = T / "hook"
        th.mkdir()
        base = fixture_base(th)
        sd = Path(base) / ME / "owner"
        b = b"KIND user\nTIME 2026-12-19T21:00:00+01:00\nBY user\nAUTHORITY owner\nQUESTION hook\nCHOSE (a)\n"
        rid = "U-" + hashlib.sha256(b).hexdigest()[:12]
        (sd / "records" / f"{rid}.md").write_bytes(b)
        os.chmod(sd / "records" / f"{rid}.md", 0o600)
        (sd / "approved.jsonl").write_text(json.dumps({"id": rid, "sha256": hashlib.sha256(b).hexdigest(),
                                                       "time": "2026-12-19T21:00:00+01:00"}) + "\n")
        os.chmod(sd / "approved.jsonl", 0o600)
        root = th / "proj"
        (root / ".swarmer" / "crossroads" / "records").mkdir(parents=True)
        old = xo.OWNER_DIR
        xo.OWNER_DIR = str(sd)
        try:
            xv, xb = xo.verified_bytes("x", rid)
        finally:
            xo.OWNER_DIR = old
        m, why = load_checks()
        if m is None:
            ck = sys.version_info < (3, 10) and ("3.10" in why or "SyntaxError" in why or "TypeError" in why)
            return xv.get("ok") is True and xb == b and ck, f"crossroads {xv}; checks floor {why}"
        try:
            m.U2_OWNER_DIR = str(th / "absent" / ME / "owner")   # S6.3 H-011: an absent fixture store, never the real one
            before = m.owner_bytes(str(root / ".swarmer"), rid)
            m.U2_OWNER_DIR = str(sd)
            got = m.owner_bytes(str(root / ".swarmer"), rid)
            u = m._u2()
            follows = getattr(u, "OWNER_DIR", None) == str(sd)
        finally:
            del sys.modules["checks"]
        return (xv.get("ok") is True and xb == b and before is None and got == b and follows,
                f"crossroads {xv}; checks unhooked {before is None}, hooked {got == b}, owner.OWNER_DIR follows {follows}")
    check("S6.2", "F2: checks.U2_OWNER_DIR alone reaches checks.py's owner module; crossroads' OWNER_DIR reads the same store", hook_both)

    def lifecycle_records():
        """L4 K5: checks.lifecycle reads the approved copies where owner approve writes them (owner/records/): a record
        superseded only by an approved copy in the store is «superseded»; a superseding copy at the store's top level
        (outside §6's layout) is not read."""
        m, why = load_checks()
        if m is None:
            ok = sys.version_info < (3, 10) and ("3.10" in why or "SyntaxError" in why or "TypeError" in why)
            return ok, f"checks floor {why}"
        try:
            tl = T / "life"
            tl.mkdir()
            base = fixture_base(tl)
            sd = Path(base) / ME / "owner"
            root = tl / "proj"
            recs = root / ".swarmer" / "crossroads" / "records"
            recs.mkdir(parents=True)
            b1 = b"KIND user\nTIME 2026-12-19T21:00:00+01:00\nBY user\nAUTHORITY owner\nQUESTION life\nCHOSE (a)\n"
            u1 = "U-" + hashlib.sha256(b1).hexdigest()[:12]
            (recs / f"{u1}.md").write_bytes(b1)
            frm = f"{u1}@{hashlib.sha256(b1).hexdigest()}"
            m.U2_OWNER_DIR = str(sd)
            live = m.lifecycle(frm, str(root))
            sup = b1 + b"SUPERSEDES " + u1.encode() + b"\n"
            us = "U-" + hashlib.sha256(sup).hexdigest()[:12]
            (sd / f"{us}.md").write_bytes(sup)               # the 5.5 place: the store's top level
            top = m.lifecycle(frm, str(root))
            os.replace(sd / f"{us}.md", sd / "records" / f"{us}.md")   # where owner approve writes it
            os.chmod(sd / "records" / f"{us}.md", 0o600)
            unap = m.lifecycle(frm, str(root))                  # S6.3 K-001: not approved yet: demotes nothing
            (sd / "approved.jsonl").write_text(json.dumps({"id": us, "sha256": hashlib.sha256(sup).hexdigest(),
                                                           "time": "2026-12-20T03:00:00+01:00"}) + "\n")
            os.chmod(sd / "approved.jsonl", 0o600)
            rec = m.lifecycle(frm, str(root))
            (sd / "records" / f"{us}.md").write_bytes(sup + b"x\n")   # changed after approval: refused, demotes nothing
            chg = m.lifecycle(frm, str(root))
        finally:
            sys.modules.pop("checks", None)
        lifecycle_records.k001 = (unap, chg)
        return live == "live" and top == "live" and rec == "superseded", f"none {live}; top level {top}; records/ approved {rec}"
    check("S6.2", "L4 K5: checks.lifecycle reads owner/records/ (where owner approve writes), not the store's top level", lifecycle_records)

    def k001():
        got = getattr(lifecycle_records, "k001", None)
        if got is None:
            m, why = load_checks()
            if m is None:
                return sys.version_info < (3, 10), f"checks floor {why}"
            sys.modules.pop("checks", None)
            return False, "the L4 K5 limb did not run"
        return got == ("live", "live"), f"unapproved in records/ {got[0]}; changed after approval {got[1]}"
    check("K-001", "S6.3 (U-dca9c57ef775): checks.lifecycle counts only what the store reader approves: an unapproved or "
          "changed copy in owner/records/ demotes nothing", k001)

    def j3_pin():
        """S6.3 (U-12d2080abeaf, H-001): J3's exemption is keyed on path + sha256 of the 9 pinned helpers."""
        if not (SOURCE / "tests" / "real_uid").is_dir():
            raise Skip(NOT_SHIPPED)
        code = ("import sys, importlib.util; from pathlib import Path; s = importlib.util.spec_from_file_location('sw', sys.argv[1]); "
                "m = importlib.util.module_from_spec(s); s.loader.exec_module(m); src, fx = Path(sys.argv[2]), Path(sys.argv[3]); "
                "pins = sorted(m.REAL_UID_PINS); r = [all(m.real_uid_pinned(src, x) for x in pins), len(pins)]; "
                "h = 'tests/real_uid/importgate.py'; (fx / h).parent.mkdir(parents=True); "
                "(fx / h).write_bytes((src / h).read_bytes() + b'#'); (fx / 'tests/real_uid/new.py').write_text('x'); "
                "(fx / 'tests/real_uid/s0.py').symlink_to(src / 'tests/real_uid/s0.py'); "
                "r += [m.real_uid_pinned(fx, h), m.real_uid_pinned(fx, 'tests/real_uid/new.py'), m.real_uid_pinned(fx, 'tests/real_uid/s0.py'), "
                "m.real_uid_pinned(src, 'tests/real_uid/../real_uid/s0.py')]; print(r)")
        fx = T / "j3"
        fx.mkdir()
        p = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(SOURCE / "engine" / "swarmer.py"), str(SOURCE), str(fx)],
                           capture_output=True, text=True, env=env(T, T), stdin=subprocess.DEVNULL, timeout=120)
        return p.stdout.strip() == "[True, 9, False, False, False, False]", f"{p.stdout.strip()} {p.stderr[-300:]}"
    check("J3", "S6.3 (U-12d2080abeaf): the real-uid exemption holds for the 9 pinned helpers only: a changed, new, linked or "
          "`..`-named file keeps the full check", j3_pin)

    # ---- S6.4 (swarmer-56-fix): the must-fix rows of S6.3 round 1 (CLOSURE b7cf2577a7df) ---------------------------
    def q4d():
        """Q4(d) (BUILD k2x): owner/ at a foreign uid, a file at owner/, a file at owner/records: refused by name."""
        out = []
        for name, shape, at in (
                ("ownagent", ("dir", "0:700", ("owner", f"{AGENT}:700"), ("owner/records", f"{AGENT}:700")), "owner"),
                ("ownfile", ("dir", "0:700", ("owner", "file")), "owner"),
                ("recfile", ("dir", "0:700", ("owner", f"{UID}:700"), ("owner/records", "file")), "owner/records")):
            S, P = k2_fixture(name, shape)
            p, lines, priv = k2_run(S)
            out.append((name, p.returncode == 1 and f"{P}/{at} is not a folder of uid {UID}" in p.stderr and not priv
                        and not (P / "setup.json").exists(), p.returncode, priv[:2], p.stderr.strip()[-120:]))
        (T / "stat.map").unlink()
        bad = [x for x in out if not x[1]]
        return not bad, f"{len(out) - len(bad)}/{len(out)} refused by name, 0 privileged calls; bad {bad}"
    check("Q4(d)", "S6.4: setup refuses owner/ of a foreign uid, a file at owner/, a file at owner/records, by name, 0 privileged calls", q4d)

    def owner_nl():
        """CC A3 (S6.3 nit): a lone entry named «owner\\n» is not owner/: `ls -A1b` shows it escaped, setup stops on it."""
        S, P = k2_fixture("ownernl", ("dir", "0:700", ("owner\n", f"{UID}:700")))
        p, lines, priv = k2_run(S)
        (T / "stat.map").unlink()
        return (p.returncode == 1 and f"{P} exists and holds more than owner/" in p.stderr and not priv
                and not (P / "setup.json").exists()), f"rc {p.returncode} priv {priv[:2]} {p.stderr.strip()[-160:]}"
    check("CC-A3", "S6.4: an entry «owner\\n» is not owner/: setup stops on it by name (holds more than owner/), 0 privileged calls", owner_nl)

    def undo_joined():
        """K-004's class (VERDICT must-fix 7): each root command of the undo step is checked; the first failure stops it,
        named, rc 1, before setup.json goes and before the hand-back (so the step can run again)."""
        out = []
        for name, cmd, body, why in (("userdel", "userdel", "exit 1\n", "userdel -r swarmer-agent"),
                                     ("pgrep", "pgrep", "exit 0\n", "processes of swarmer-agent still run"),
                                     ("sed", "sed", "exit 1\n", "remove swarmer-agent from")):
            st2 = T / f"stub-undo-{name}"
            shutil.copytree(stub, st2, symlinks=True)
            (st2 / cmd).write_text("#!/bin/bash\n" + body)
            S = sysroot / "k2" / f"undo-{name}"
            P = S / "var/lib/swarmer" / ME
            (P / "owner" / "records").mkdir(parents=True)
            (P / "setup.json").write_text("{}\n")
            (S / "etc").mkdir()   # fix5 (U-585442f5c6df): sed runs only on the files that exist, so the sed limb needs them
            for f in ("subuid", "subgid"):
                (S / "etc" / f).write_text("swarmer-agent:100000:65536\n")
            log.write_text("")
            with account():
                p = subprocess.run(["/bin/bash", "-c", O.undo_block(ME, sysroot=str(S), path=str(st2))], capture_output=True,
                                   text=True, timeout=60, env={"PATH": str(st2), "LC_ALL": "C"}, stdin=subprocess.DEVNULL)
            lines = log.read_text().splitlines()
            out.append((name, p.returncode == 1 and why in p.stderr and "stopped" in p.stderr and (P / "setup.json").is_file()
                        and f"chown [root:root] [{P}]" not in lines and "done" not in p.stdout, p.returncode, p.stderr.strip()[-120:]))
        bad = [x for x in out if not x[1]]
        return not bad, f"{len(out) - len(bad)}/{len(out)} stopped by name; bad {bad}"
    check("K-004", "S6.4: the undo step stops at a failing userdel, a surviving agent process or a failing sed: rc 1, named, setup.json kept", undo_joined)

    def undo_with(name, bodies, present=True, runs=1):
        """The undo step on its own sysroot with some stubs replaced (S6.4, I2): [(rc, stdout, stderr, log lines)], P."""
        st2 = T / f"stub-i2-{name}"
        shutil.copytree(stub, st2, symlinks=True)
        for cmd, b in bodies.items():
            (st2 / cmd).unlink()
            (st2 / cmd).write_text("#!/bin/bash\n" + b)
            os.chmod(st2 / cmd, 0o755)
        S = sysroot / "k2" / f"i2-{name}"
        P = S / "var/lib/swarmer" / ME
        (P / "owner" / "records").mkdir(parents=True)
        (P / "setup.json").write_text("{}\n")
        res = []
        for _ in range(runs):
            log.write_text("")
            with (account() if present else contextlib.ExitStack()):
                p = subprocess.run(["/bin/bash", "-c", O.undo_block(ME, sysroot=str(S), path=str(st2))], capture_output=True,
                                   text=True, timeout=60, env={"PATH": str(st2), "LC_ALL": "C"}, stdin=subprocess.DEVNULL)
            res.append((p.returncode, p.stdout, p.stderr, log.read_text().splitlines()))
        return res, P

    def i2_stop(name, bodies, why, before):
        """A stop of the undo step: rc 1, named, «stopped», setup.json kept, no hand-back, no step after it, no «done»."""
        (rc, out, err, lines), P = (lambda r: (r[0][0], r[1]))(undo_with(name, bodies))
        later = [x for x in lines if x.split(" ", 1)[0] in before or x in before or x == f"chown [root:root] [{P}]"]
        ok = (rc == 1 and why in err and "stopped" in err and (P / "setup.json").is_file() and not later
              and "done" not in out)
        return ok, f"rc {rc} later steps {later[:3]} setup.json kept {(P / 'setup.json').is_file()} err {err.strip()[-160:]!r}"

    ID_FAILS = 'case "$*" in "-u") echo 0;; *) exit 1;; esac\n'   # root's own id -u works; id -u swarmer-agent fails
    check("I2", "S6.4 (U-a1434c64d929): the account exists (getent) and `id -u swarmer-agent` fails: rc 1 stopped, setup.json "
          "kept, no hand-back, no later step", lambda: i2_stop("id", {"id": ID_FAILS}, "id -u swarmer-agent",
                                                               ("pkill", "pgrep", "crontab", "userdel", "sed", "find")))
    check("I2", "S6.4 (U-a1434c64d929): pgrep exits 2 (an error, not «no process»): rc 1 stopped, setup.json kept, no hand-back",
          lambda: i2_stop("pgrep", {"pgrep": "exit 2\n"}, "pgrep -u swarmer-agent (rc 2)", ("crontab", "userdel", "sed", "find")))
    check("I2", "S6.4 (U-a1434c64d929): getent passwd exits 3 (neither found nor absent): rc 1 stopped, setup.json kept",
          lambda: i2_stop("getent", {"getent": "exit 3\n"}, "getent passwd swarmer-agent (rc 3)",
                          ("id [-u] [swarmer-agent]", "pkill", "pgrep", "crontab", "userdel", "sed", "find")))

    def i2_absent():
        """The account is absent (getent rc 2): the user steps are skipped, rc 0, handed back; a rerun is rc 0 too.
        K2 (U-9b9b8a6e58af): the steps keyed on the name (crontab, mail spool, subuid/subgid) run; those keyed on the
        account (id -u, pkill, pgrep, userdel, the uid's find) do not."""
        res, P = undo_with("absent", {}, present=False, runs=2)
        user = [x for r in res for x in r[3] if x.split(" ", 1)[0] in ("pkill", "pgrep", "userdel", "find")
                or x == "id [-u] [swarmer-agent]"]
        ok = (all(r[0] == 0 and "done" in r[1] for r in res) and not user and not (P / "setup.json").exists()
              and f"chown [root:root] [{P}]" in res[0][3] and (P / "owner" / "records").is_dir())
        return ok, f"rc {[r[0] for r in res]} user steps {user[:3]} err {[r[2].strip()[-80:] for r in res]}"
    check("I2", "S6.4 (U-a1434c64d929): the agent account is absent: the user steps are skipped, rc 0, and a rerun is rc 0 (idempotent)", i2_absent)

    def i3_text():
        """I3 (U-32ba28335eb4, declared limit): setup.json goes before the hand-back; when chown fails the step stops rc 1 and
        its «NOT handed back» message names the folder and the two manual commands (chown root:root, chmod 00700)."""
        (rc, out, err, lines), P = (lambda r: (r[0][0], r[1]))(undo_with("i3", {"chown": "exit 1\n"}))
        ok = (rc == 1 and "NOT handed back" in err and str(P) in err and "chown root:root" in err and "chmod 00700" in err
              and not (P / "setup.json").exists() and "done" not in out)
        return ok, f"rc {rc} setup.json gone {not (P / 'setup.json').exists()} err {err.strip()[-200:]!r}"
    check("I3", "S6.4 (U-32ba28335eb4): a failed hand-back stops rc 1; the «NOT handed back» message names the folder, chown root:root and chmod 00700", i3_text)

    def pins_s60u():
        """REAL_UID_PINS against the S6.0u pins (baseline real_uid_2 = the bytes the user's RESULTS_2026-12-19 ran, script
        dbe93a1a8428): 7 helpers equal; swarmer-real-uid.sh is S6.1's F19-F21 rework (db84afd998c6, not S6.0u's bytes)
        and owner-s64u.sh is new for S6.4u (no S6.0u pin): both named here, an open item of FIXES.md, not hidden."""
        if not (SOURCE / "tests" / "real_uid").is_dir():
            raise Skip(NOT_SHIPPED)
        import ast
        s60u = {"agent-launch-test.py": "344ff13243792890e1c04f9be7bc47f36da30f292ddbdd5377ba3f9ebc0e235b",
                "ancestors.py": "0ad842db570282a3eb36e03c8e0250f935ae8741e80939a24c8de8310bc0398c",
                "h004.py": "13879d085adb91c29afd00e80398bb3b4acd59d2f83a680ce3deae18cc3dd642",
                "importgate.py": "d87a209b108075bfe57f8f0ebaf918c946100ca17a0edc07421feabbe7d81a4f",
                "s0.py": "31d706aa6a6be26c0feb9e3354d3a8c528ba9fa5f277cf266fb510c00ec40d0b",
                "setup2.py": "88443240e308bb39e58cda0afd5316e6e8e3d005705583dba48a466df2d48471",
                "swarmer-real-uid.sh": "dbe93a1a84285309697b35020651d7b51be34d1427b6eace80a8d3ff631c3e80",
                "teller_v4.py": "6127a47eb7d73598e10f1481ecacb50f4eab85e94db2d208b9d9bb1afd397a1f"}
        named = {"swarmer-real-uid.sh": "db84afd998c602c3fea7bf6701fc0c231e44659558210542199f68893e278212",
                 "owner-s64u.sh": "de83e2ffee324f3aa40002f3284ee0f88a4d096a9c21478387347a04bc76354c"}
        tree = ast.parse((SOURCE / "engine" / "swarmer.py").read_text(encoding="utf-8"))
        pins = next((ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                     and any(getattr(t, "id", "") == "REAL_UID_PINS" for t in n.targets)), None)
        if not isinstance(pins, dict):
            return False, "swarmer.py has no REAL_UID_PINS"
        rel = {k[len("tests/real_uid/"):]: v for k, v in pins.items()}
        same = sorted(k for k in rel if s60u.get(k) == rel[k])
        other = {k: rel[k] for k in rel if k not in same}
        files = all(hashlib.sha256((SOURCE / "tests" / "real_uid" / k).read_bytes()).hexdigest() == v for k, v in rel.items())
        return (len(same) == 7 and other == named and files and len(rel) == 9,
                f"equal to S6.0u {len(same)}: {same}; not S6.0u bytes {sorted(other)}; pins = files {files}")
    check("J3", "S6.4: REAL_UID_PINS = the S6.0u pins for 7 helpers; swarmer-real-uid.sh (S6.1 rework) and owner-s64u.sh (new) named", pins_s60u)

    def assemble_module(tag):
        """engine/ecc_core/assemble.py of this source, loaded as the LOCK rows load it."""
        import importlib.util
        spec = importlib.util.spec_from_file_location(tag, str(SOURCE / "engine" / "ecc_core" / "assemble.py"))
        A = importlib.util.module_from_spec(spec)
        sys.modules[tag] = A
        try:
            spec.loader.exec_module(A)
        finally:
            del sys.modules[tag]
        return A

    def lock_module(tag, store):
        """assemble.py of this source with the harness hook of checks.py on `store`, never the host's store; None where
        checks.py does not load (Python below 3.10): the lock then has no channel and opens no store."""
        A = assemble_module(tag)
        try:
            A._checks().U2_OWNER_DIR = str(store)
        except A.Refused:
            if sys.version_info >= (3, 10):
                raise
            return A, False
        return A, True

    def lock_case(tag, approve, change=None):
        """`assemble.py lock` through main() on a project whose records folder holds one AUTHORITY owner record that cites a
        valid certificate, beside an owner store of the fixture: (rc, sources admitted, the state of the owner line)."""
        root, store = T / tag / "p", T / tag / "owner"
        conv, rd = root / ".swarmer" / "c1", root / ".swarmer" / "crossroads" / "records"
        for x in (conv, rd, root / ".swarmer" / "ecc" / "packs", store / "records"):
            x.mkdir(parents=True)
        for x in (T / tag, store, store / "records"):
            x.chmod(0o700)
        when, row = "2026-12-20T09:00:00+01:00", b"an admitted row\n"
        (conv / "MANIFEST.json").write_text(json.dumps({"name": "c1", "created": when}))
        (conv / "CONTRACT.md").write_text("# Contract\n\n## Question\n\nq\n")
        (root / ".swarmer" / "ecc" / "packs" / "p.md").write_bytes(row)
        cert = json.dumps({"verdict": "admit", "admits": [hashlib.sha256(row).hexdigest()], "section": "data", "rests_on": []}).encode()
        (conv / "CERT.json").write_bytes(cert)

        def record(extra):
            body = (f"KIND user\nTIME {when}\nBY user\nAUTHORITY owner\nQUESTION admit\nOPTIONS (a) x | (b) y\nCHOSE (a)\n{extra}\n").encode()
            i = "U-" + hashlib.sha256(body).hexdigest()[:12]
            (rd / f"{i}.md").write_bytes(body)
            return i, body
        rid, body = record(f"EVIDENCE c1@{when}/CERT.json@{hashlib.sha256(cert).hexdigest()[:12]}")
        if approve:
            for p, b in ((store / "records" / f"{rid}.md", body), (store / "approved.jsonl", (json.dumps(
                    {"id": rid, "sha256": hashlib.sha256(body).hexdigest(), "time": when}) + "\n").encode())):
                p.write_bytes(b)
                p.chmod(0o600)
        if change == "byte":
            (rd / f"{rid}.md").write_bytes(body.replace(b"QUESTION admit", b"QUESTION admiT"))
        elif change == "superseded":
            record(f"SUPERSEDES {rid}")
        policy = {"default": {"cap": 2048, "class": "U", "kind": "other", "render": "verbatim", "tier": "T3"},
                  "format": "swarmer-assembly-policy/2",
                  "rules": [{"cap": 65536, "class": "L", "kind": "owner_record", "re": r"\.swarmer/crossroads/records/U-[0-9a-f]{12}\.md",
                             "render": "pointer", "tier": "T0"}]}
        (root / ".swarmer" / "policy.json").write_text(json.dumps(policy))
        (T / tag / "cands").write_text(".swarmer/ecc/packs/p.md\tall\tall\n")
        (T / tag / "findings").write_text("")
        A, loads = lock_module("assemble_" + re.sub("[^a-z0-9]", "_", tag), store)
        o = io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(o):
            try:
                rc = A.main(["lock", str(root), ".swarmer/c1", ".swarmer/policy.json", str(T / tag / "cands"), "--findings",
                             str(T / tag / "findings"), "--findings-rc", "0", "--records-digest", A.records_digest(str(root), A.NAMES)])
            except SystemExit as x:
                rc = x.code
        lines = [ln.split("\t") for ln in o.getvalue().splitlines()]
        own = [ln[4] for ln in lines if ln[0] == "owner" and ln[1] == rid]
        return (rc, sum(ln[0] == "admit" for ln in lines), own[0] if len(own) == 1 else repr(own)), loads

    def lock_control():
        """6.0 (LOCK, U-a3d412cadc9e; ITEM_SPECS §2). Until 5.6 this row asserted that no call passes a channel to the lock and
        that nothing is admitted: 6.0 passes one, so the row asserts the new behaviour, and asks more. Admitted: the approved record.
        Withheld: the same not approved, with one byte of the project's file changed, superseded. Below Python 3.10 checks.py
        does not load, and the approved one is withheld too (fail closed)."""
        got = {n: lock_case("lock-" + n, ap, ch) for n, ap, ch in (("approved", True, None), ("unapproved", False, None),
                                                                      ("byte", True, "byte"), ("superseded", True, "superseded"))}
        loads = got["approved"][1]
        res = {k: v[0] for k, v in got.items()}
        ok = (res["approved"] == (0, 1, "live") if loads else res["approved"][:2] == (0, 0)
              and res["approved"][2].startswith("withheld: owner records fail closed"))
        ok = ok and all(res[k][:2] == (0, 0) and res[k][2] not in ("", "live") for k in ("unapproved", "byte", "superseded"))
        return ok and res["superseded"][2] == "superseded", f"checks.py loads {loads}: {res}"
    check("LOCK", "6.0 (U-a3d412cadc9e): the lock admits the record the owner store vouches for, and withholds it unapproved, "
          "changed by one byte, superseded", lock_control)

    def lock_cli():
        """I1 (S6.3 round 2): the lock through its CLI on a project whose records folder holds an agent-written U-*.md with
        AUTHORITY owner. 6.0: with an owner store that vouches for nothing it is withheld for want of an attestation; with
        no store at all, as at the agent's uid, «withheld: owner records fail closed». Never «live»."""
        got, loads = lock_case("lockcli", False)
        A, _ = lock_module("assemble_lockcli2", T / "lockcli" / "no-store")
        ch = A.owner_channel(str(T / "lockcli" / "p"))
        want = "withheld: no user-channel attestation" if loads else "withheld: owner records fail closed"
        ok = got[:2] == (0, 0) and got[2].startswith(want) and ch[0] is None and bool(ch[1])
        return ok, f"with an empty store {got}; without one {ch}"
    check("LOCK-CLI", "6.0 (I1): `assemble.py lock` through main() on an agent-written AUTHORITY owner record that no owner store "
          "vouches for: withheld; no store gives no channel", lock_cli)

    def lock_options():
        """K1 (recheck2 avversario-1, mutant ML4): the options of `assemble.py lock`, read from its real parser, are exactly
        --findings, --findings-rc, --records-digest, --lang, --names and --engine: no channel or other input reaches the
        lock from its command line (U-a3d412cadc9e)."""
        import argparse
        ap = assemble_module("assemble_k1")._parser()
        sub = [a for a in ap._actions if isinstance(a, argparse._SubParsersAction)]
        lk = sub[0].choices.get("lock") if len(sub) == 1 else None
        if lk is None:
            return False, f"{len(sub)} subparser groups, no lock"
        opts = sorted(x for a in lk._actions for x in a.option_strings if x not in ("-h", "--help"))
        pos = [a.dest for a in lk._actions if not a.option_strings]
        want = sorted(["--findings", "--findings-rc", "--records-digest", "--lang", "--names", "--engine"])
        return opts == want, f"options {opts}; positionals {pos}"
    check("K1", "S6.4 finish: `assemble.py lock` has exactly the options --findings, --findings-rc, --records-digest, "
          "--lang, --names, --engine (its real parser)", lock_options)

    def lock_text():
        """S6.4 finish (doc items): the lock's withheld reason is true (6.0): owner records fail closed when the lock
        has no attestation from the owner store (U-a3d412cadc9e), which exists since crossroads 1.2; never «does not exist yet»,
        nor 5.6's «reads no owner channel»."""
        t = assemble_module("assemble_text").NO_CHANNEL
        ok = (t.startswith("owner records fail closed: ") and "does not exist" not in t and "reads no owner channel" not in t and "U-a3d412cadc9e" in t
              and "crossroads 1.2" in t and "owner store" in t)
        return ok, repr(t)
    check("LOCK-TEXT", "S6.4 finish: the lock says owner records fail closed for want of an attestation "
          "(U-a3d412cadc9e), the owner store of crossroads 1.2 existing", lock_text)

    def k2_by_name():
        """K2 (U-9b9b8a6e58af): with the agent account absent (getent 2), the undo step still removes what is keyed on the
        name: the mail spool in /var/mail and /var/spool/mail and the swarmer-agent lines of /etc/subuid and /etc/subgid
        (other lines kept); no step keyed on the account runs (id -u, pkill, pgrep, userdel, the uid's find); rc 0
        «done» twice (idempotent)."""
        S0 = sysroot / "k2" / "i2-byname"
        for d in ("etc", "var/mail", "var/spool/mail"):
            (S0 / d).mkdir(parents=True)
        for d in ("var/mail", "var/spool/mail"):
            (S0 / d / "swarmer-agent").write_text("mail\n")
        other = "someone:200000:65536\n"
        for f in ("subuid", "subgid"):
            (S0 / "etc" / f).write_text(other + "swarmer-agent:100000:65536\n")
        sed = next(x for x in ("/usr/bin/sed", "/bin/sed") if os.path.exists(x))
        res, P = undo_with("byname", {"sed": f'exec {sed} "$@"\n'}, present=False, runs=2)
        acct_steps = [x for r in res for x in r[3] if x.split(" ", 1)[0] in ("pkill", "pgrep", "userdel", "find")
                      or x == "id [-u] [swarmer-agent]"]
        cron = [sum(x.startswith("crontab [-r] [-u] [swarmer-agent]") for x in r[3]) for r in res]
        mail = [str(S0 / d / "swarmer-agent") for d in ("var/mail", "var/spool/mail") if os.path.lexists(S0 / d / "swarmer-agent")]
        sub = {f: (S0 / "etc" / f).read_text() for f in ("subuid", "subgid")}
        ok = (all(r[0] == 0 and "done" in r[1] for r in res) and not mail and all(v == other for v in sub.values())
              and not acct_steps and cron == [1, 1] and not (P / "setup.json").exists())
        return ok, (f"rc {[r[0] for r in res]} mail left {mail} subuid/subgid {sub} account steps {acct_steps[:3]} "
                    f"crontab {cron} err {[r[2].strip()[-80:] for r in res]}")
    check("K2", "S6.4 finish (U-9b9b8a6e58af): the account absent, the undo step removes the mail spool and the subuid/subgid "
          "lines by name, runs no account step, rc 0 twice", k2_by_name)

    def k2_files(name, files, sed_body=None):
        """fix5 (U-585442f5c6df): the account absent; etc/subuid and etc/subgid are each edited only if it exists. With
        the real sed: a missing file is skipped (not created), the other loses only its swarmer-agent line, rc 0 «done»
        twice. With a failing sed and both files: stop rc 1 named on the first file, setup.json kept, no hand-back."""
        S0 = sysroot / "k2" / f"i2-{name}"
        for d in ("etc", "var/mail", "var/spool/mail"):
            (S0 / d).mkdir(parents=True)
        other = "someone:200000:65536\n"
        for f in files:
            (S0 / "etc" / f).write_text(other + "swarmer-agent:100000:65536\n")
        sed = next(x for x in ("/usr/bin/sed", "/bin/sed") if os.path.exists(x))
        res, P = undo_with(name, {"sed": sed_body or f'exec {sed} "$@"\n'}, present=False, runs=1 if sed_body else 2)
        sub = {f: ((S0 / "etc" / f).read_text() if os.path.lexists(S0 / "etc" / f) else None) for f in ("subuid", "subgid")}
        detail = f"rc {[r[0] for r in res]} subuid/subgid {sub} err {[r[2].strip()[-120:] for r in res]}"
        if sed_body:
            rc, out, err, lines = res[0]
            why = f"swarmer uninstall: remove swarmer-agent from {S0}/etc/subuid: stopped"
            ok = (rc == 1 and why in err and (P / "setup.json").is_file() and "done" not in out
                  and f"chown [root:root] [{P}]" not in lines and all(v == other + "swarmer-agent:100000:65536\n" for v in sub.values()))
            return ok, detail
        ok = (all(r[0] == 0 and "done" in r[1] for r in res) and not (P / "setup.json").exists()
              and all(sub[f] == other for f in files) and all(sub[f] is None for f in ("subuid", "subgid") if f not in files))
        return ok, detail
    check("K2-a", "fix5 (U-585442f5c6df): the account absent and etc/subuid missing: subgid edited, subuid not created, rc 0 twice",
          lambda: k2_files("nosubuid", ("subgid",)))
    check("K2-b", "fix5 (U-585442f5c6df): the account absent and etc/subgid missing: subuid edited, subgid not created, rc 0 twice",
          lambda: k2_files("nosubgid", ("subuid",)))
    check("K2-c", "fix5 (U-585442f5c6df): both files present and sed fails: rc 1, stopped, named on etc/subuid, setup.json kept",
          lambda: k2_files("sedfail", ("subuid", "subgid"), sed_body="exit 1\n"))

    def j5_mutant():
        """J5 (S6.2): checks.U2_OWNER_DIR alone moves the store checks.py's owner module reads. With J5's two lines
        removed (a mutant compiled in-process) the same hook reads nothing: the row bites on the join itself."""
        th = T / "j5"
        th.mkdir()
        base = fixture_base(th)
        sd = Path(base) / ME / "owner"
        b = b"KIND user\nTIME 2026-12-20T09:00:00+01:00\nBY user\nAUTHORITY owner\nQUESTION j5\nCHOSE (a)\n"
        rid = "U-" + hashlib.sha256(b).hexdigest()[:12]
        (sd / "records" / f"{rid}.md").write_bytes(b)
        os.chmod(sd / "records" / f"{rid}.md", 0o600)
        (sd / "approved.jsonl").write_text(json.dumps({"id": rid, "sha256": hashlib.sha256(b).hexdigest(),
                                                       "time": "2026-12-20T09:00:00+01:00"}) + "\n")
        os.chmod(sd / "approved.jsonl", 0o600)
        (th / "proj" / ".swarmer" / "crossroads" / "records").mkdir(parents=True)
        src = SOURCE / "engine" / "ecc_core" / "checks.py"
        text = src.read_text(encoding="utf-8")
        j5 = "mod.OWNER_DIR = U2_OWNER_DIR   # 5.6 (S6.2, tester-F2)"
        res = {}
        for name, code in (("checks", text), ("mutant", text.replace(j5, "pass   # J5 removed (mutant)"))):
            m = type(sys)("checks")
            m.__file__ = str(src)
            sys.modules["checks"] = m
            try:
                exec(compile(code, str(src), "exec", dont_inherit=True), m.__dict__)
            except Exception as e:  # noqa: BLE001
                del sys.modules["checks"]
                ck = sys.version_info < (3, 10) and ("3.10" in str(e) or isinstance(e, (SyntaxError, TypeError)))
                return ck, f"checks floor {type(e).__name__}: {e}"
            try:
                u = m._u2()
                if u is not None:
                    u.OWNER_DIR = str(th / "absent" / ME / "owner")   # never the host: the module's own default is a fixture
                m.U2_OWNER_DIR = str(sd)
                res[name] = m.owner_bytes(str(th / "proj" / ".swarmer"), rid) == b
            finally:
                del sys.modules["checks"]
        return res == {"checks": True, "mutant": False} and j5 in text, f"{res}"
    check("J5", "S6.4: checks.U2_OWNER_DIR alone reaches the owner module checks.py loads; without J5 the same hook reads nothing", j5_mutant)

    def f1_entries():
        """F1 by entry path (VERDICT must-fix 8): the owner command reached through the extension loader's entry (what
        swarmer.sh runs for every non-bash command), and swarmer.py with convene's checks loader and crossroads loaded in
        the same process, still gets engine/owner.py; crossroads' reader stays the other file. Children through the boot."""
        out = []
        p = subprocess.run([*PY.boot(OB), str(SOURCE / "engine" / "extensions.py"), "--swarm", str(SOURCE), "owner", "page", "--help"],
                           capture_output=True, text=True, env=env(T, T), stdin=subprocess.DEVNULL, timeout=120)
        out.append(("extensions.py", p.returncode == 0 and "page" in p.stdout and "approve" not in p.stderr, p.returncode, p.stderr[-160:]))
        inst = T / "f1inst"
        inst.mkdir()
        p = subprocess.run([*PY.boot(OB), str(SOURCE / "engine" / "swarmer.py"), "install", "--from", str(SOURCE), "--root",
                            str(inst), "--language", "en", "--targets", "claude"], capture_output=True, text=True,
                           env=env(T, T), stdin=subprocess.DEVNULL, timeout=240)
        if p.returncode != 0:
            return False, f"install rc {p.returncode} {(p.stdout + p.stderr)[-200:]}"
        p = subprocess.run(["bash", str(inst / "swarmer" / "swarmer.sh"), "owner", "page", "--help"], capture_output=True, text=True,
                           env=env(T, T), cwd=str(inst), stdin=subprocess.DEVNULL, timeout=120)
        out.append(("swarmer.sh", p.returncode == 0 and "page" in p.stdout, p.returncode, (p.stdout + p.stderr)[-160:]))
        code = ("import sys, pathlib\nsys.dont_write_bytecode = True\nsrc = pathlib.Path(sys.argv[1])\n"
                "sys.path.insert(0, str(src / 'engine'))\nimport compat as C\nC.engine_path(src / 'engine')\n"
                "import extensions as E\nX = E.entry(src, 'crossroads', 'crossroads')\nimport convene as V\n"
                "try:\n    ck = V._checks_module(); u = ck._u2(); cf = u.__file__ if u is not None else None\n"
                "except Exception as e:\n    cf = 'floor' if sys.version_info < (3, 10) else repr(e)\n"
                "import importlib.util as iu\ns = iu.spec_from_file_location('swarmer_f1e', str(src / 'engine' / 'swarmer.py'))\n"
                "W = iu.module_from_spec(s)\ns.loader.exec_module(W)\neo, xo = W.engine_owner(), X.owner_module()\n"
                "print(eo.__file__.endswith('/engine/owner.py'), eo.__name__, xo.__file__.endswith('/crossroads/engine/owner.py'),"
                " xo is not eo, cf == 'floor' or str(cf).endswith('/crossroads/engine/owner.py'))\n")
        p = subprocess.run([*PY.boot(OB), "-c", code, str(SOURCE)], capture_output=True, text=True, env=env(T, T),
                           stdin=subprocess.DEVNULL, timeout=120)
        out.append(("convene+loader", p.stdout.strip() == "True swarmer_engine_owner True True True", p.stdout.strip(), p.stderr[-200:]))
        bad = [x for x in out if not x[1]]
        return not bad, f"{len(out) - len(bad)}/{len(out)}; bad {bad}"
    check("F1", "S6.4: the owner command through extensions.py and swarmer.sh, and with convene's checks loader and crossroads loaded, gets engine/owner.py", f1_entries)

    def k007_converse():
        """K-007's converse (HIDDEN_ASSUMPTIONS 4): a child reads the owner store wherever its base points. The boot's base
        stands in for the default place: a folder of this uid there (the host after S6.4u: owner/ at the user's uid) is
        read and named by the child; the same child on an absent base names nothing of it. Without the boot the base is
        owner.OWNER_BASE, the host's /var/lib/swarmer: that is why every child of the suites gets a fixture base."""
        out = []
        for name, mk in (("present", True), ("absent", False)):
            fb = T / f"conv-{name}" / "base"
            if mk:
                (fb / ME / "owner" / "records").mkdir(parents=True)
                for d in (fb / ME, fb / ME / "owner", fb / ME / "owner" / "records"):
                    os.chmod(d, 0o700)
            h = T / f"conv-{name}" / "h"
            h.mkdir(parents=True)
            p = subprocess.run([*PY.boot(fb), str(SOURCE / "engine" / "swarmer.py"), "--swarm", str(SOURCE), "owner", "setup",
                                "--dry-run"], capture_output=True, text=True, env=env(T, h), stdin=subprocess.DEVNULL, timeout=240)
            names_fb = [x for x in p.stdout.splitlines() if f"{fb}/{ME}" in x and ("exists:" in x or "absent:" in x)]
            host = [x for x in p.stdout.splitlines() if ("exists:" in x or "absent:" in x) and f"{O.OWNER_BASE}/{ME}" in x]
            want = "records may be forged" if mk else "absent:"
            out.append((name, p.returncode == 0 and len(names_fb) == 1 and want in names_fb[0] and not host, names_fb[:1], p.stderr[-160:]))
        ok = all(x[1] for x in out) and O.OWNER_BASE == "/var/lib/swarmer"
        return ok, f"{out}; default base {O.OWNER_BASE}"
    check("K-007", "S6.4: converse: a child reads the store at the base it is given (a store of this uid is named, an absent one not)", k007_converse)

    # ---- the limbs that need two real uids (O-8: SKIP, never a pass) --------------------------------------------------
    for row, name in (("T4", "as swarmer-agent: ls and stat of the owner's home give EACCES"),
                      ("T8", "as swarmer-agent: write, rename, unlink in the owner store give EACCES"),
                      ("T12", "as swarmer-agent: `owner approve` refused at the real agent uid, the store unchanged"),
                      ("O-9", "O9-2 (b): as swarmer-agent: append to engine/convene.py, create in engine/ecc_core/: EACCES"),
                      ("O-9", "O9-4 (c): as swarmer-agent: create a file in the owner's cache: EACCES"),
                      ("O-9", "O9-7: planted K-111/K-112/K-114 code under the launch: EACCES on the owner's files, no network")):
        def two(): raise Skip(TWO_UID)
        check(row, name, two)

    shutil.rmtree(tmp_all, ignore_errors=True)
    failed = [r for r in results if not r[2]]
    counted = len(results) + len(skipped)
    if counted != DECLARED:
        print(f"\nM.declared FAIL declared {DECLARED}, counted {counted}")
        failed.append(("M", "declared", False))
    print(f"\n{len(results) - len([r for r in results if not r[2]])}/{DECLARED} checks passed; FAIL {len(failed)}, "
          f"ERROR 0, SKIP {len(skipped)}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
