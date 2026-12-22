"""H-004 teller, sicurezza f4_2 BUILD. Base: f4 run/teller_rev.py (dd9a302f42bc). Changes tagged [Bn] (BUILD.md).
Model only: single uid, no network. Frozen MAC message unchanged. ntfy is a bell only (U-4fda78d11d4e)."""
import os, stat, hmac, hashlib, secrets, json, time, unicodedata, subprocess, base64
import fcntl, threading, tempfile, html, re, socket, struct, urllib.parse

CAP = 65536; MAXPEND = 8; TTL = 600
RPID = "swarmer-owner.example.ts.net"; ORIGIN = "https://" + RPID
CHANNELS = ("passkey", "ntfy")            # [B6] "ntfy" = the passkey page plus a bell; approval is always the passkey
BUDGET = 8; OWNER_SLOTS = 1
OPENSSL = "/usr/bin/openssl"              # [B7] absolute; its path chain is checked at start
TRUSTED_ROOT = {0}                        # uids that may own an ancestor besides the owner (model: the overflow uid)
MAX_WS_RUN = 8                            # [B5] longest run of U+0020 / TAB
BELL_TEXT = "swarmer: a record waits on your approval page"   # [B6] constant: no code, no record, no nonce
READ_DEADLINE = 1.0; AGENT_CONN_CAP = 4   # [B2]
STYLE = "pre{white-space:pre-wrap;overflow-wrap:anywhere}"     # [B5]
DI = [(0x00AD,0x00AD),(0x034F,0x034F),(0x061C,0x061C),(0x115F,0x1160),(0x17B4,0x17B5),(0x180B,0x180F),
      (0x200B,0x200F),(0x202A,0x202E),(0x2060,0x206F),(0x3164,0x3164),(0xFE00,0xFE0F),(0xFEFF,0xFEFF),
      (0xFFA0,0xFFA0),(0xFFF0,0xFFF8),(0x1BCA0,0x1BCA3),(0x1D173,0x1D17A),(0xE0000,0xE0FFF)]
BLANK = {0x2800}
# [R1][R2] visibility allowlist: only these code points are shown raw; every other one is shown as ⟦U+XXXX⟧.
INK_RANGES = [(0x0021,0x007E),(0x00A1,0x00AC),(0x00AE,0x024F),(0x0370,0x03FF),(0x0400,0x04FF),
              (0x2010,0x2027),(0x2030,0x205E),(0x20A0,0x20C0),(0x2190,0x21FF)]
INK_CATS = {"Lu","Ll","Lt","Lm","Lo","Nd","Nl","No","Pc","Pd","Ps","Pe","Pi","Pf","Po","Sm","Sc","Sk","So"}
INK_BIDI_OK = {"L","EN","ES","ET","CS","ON"}
def ink(ch):
    o = ord(ch)
    return (any(a <= o <= z for a, z in INK_RANGES) and unicodedata.category(ch) in INK_CATS
            and unicodedata.bidirectional(ch) in INK_BIDI_OK)
def shown(s, ablate=()):
    """What the page displays: newline, tab, space and ink raw; anything else escaped, so nothing is blank and nothing reorders."""
    if "escape" in ablate: return s, 0
    out = []; k = 0
    for ch in s:
        if ch in "\n\t " or ink(ch): out.append(ch)
        else: out.append("\u27e6U+%04X\u27e7" % ord(ch)); k += 1
    return "".join(out), k

class Refused(Exception): pass
def b64u(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

def grammar(b, ablate=()):
    try: s = b.decode("utf-8", "strict")
    except UnicodeDecodeError: raise Refused("utf8")
    if not s and "nonempty" not in ablate: raise Refused("empty")                     # [R4]
    if s.startswith("-"): raise Refused("lead-dash")
    if re.search(r"\n[ \t]*\n[ \t]*\n[ \t]*\n", s): raise Refused("blank run")
    if "ws_run" not in ablate and re.search(r"[ \t]{%d}" % (MAX_WS_RUN + 1), s): raise Refused("whitespace run")   # [B5]
    run = 0
    for ch in s:
        cat = unicodedata.category(ch); o = ord(ch)
        if ch in "\n\t": run = 0; continue
        if cat[0] == "C" or cat in ("Zl", "Zp"): raise Refused("cat " + cat)
        if any(a <= o <= z for a, z in DI): raise Refused("DI")
        if (cat == "Zs" and ch != " ") or o in BLANK: raise Refused("blank")
        run = run + 1 if cat[0] == "M" else 0
        if run > 2: raise Refused("M run")
    return s

def check_chain(p, owner_uid, trusted=None, want_dir=True):          # [B1] one rule with H-003's ancestor walk
    """Every component from / to p: no symlink, owner root or the owner, no group/other write (sticky not excused)."""
    trusted = (TRUSTED_ROOT if trusted is None else trusted) | {owner_uid}
    p = os.path.abspath(p); parts = [q for q in p.split("/") if q]; cur = "/"
    for i in range(len(parts) + 1):
        if i: cur = os.path.join(cur, parts[i - 1])
        st = os.lstat(cur)
        if stat.S_ISLNK(st.st_mode): raise Refused("chain symlink " + cur)
        last = i == len(parts)
        if not last or want_dir:
            if not stat.S_ISDIR(st.st_mode): raise Refused("chain not dir " + cur)
        elif not stat.S_ISREG(st.st_mode): raise Refused("chain not regular " + cur)
        if st.st_uid not in trusted: raise Refused("chain owner " + cur)
        if st.st_mode & 0o022: raise Refused("chain writable " + cur)
    return True

LDH = re.compile(r"^(?=.{1,253}$)([A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$")
def ntfy_server_ok(srv, third_party_ok, ablate=()):                   # [B4] parse, don't suffix
    if "url_parse" in ablate: return srv.endswith(".ts.net") or third_party_ok is True
    try: u = urllib.parse.urlsplit(srv)
    except ValueError: return False
    if u.scheme != "https" or u.username or u.password or u.query or u.fragment or u.path not in ("", "/"): return False
    try: u.port
    except ValueError: return False
    host = (u.hostname or "")
    if "ldh" not in ablate and not LDH.match(host): return False                       # [R4]
    host = host.rstrip(".")
    return bool(host) and (host.endswith(".ts.net") or third_party_ok is True)

def es256_verify(pem, msg, der_sig, openssl=None):                   # [B7][B8] factored for spec vectors
    d = tempfile.mkdtemp(); m, s = d + "/m", d + "/s"
    try:
        open(m, "wb").write(msg); open(s, "wb").write(der_sig)
        out = subprocess.run([openssl or OPENSSL, "dgst", "-sha256", "-verify", pem, "-signature", s, m],
                             capture_output=True, timeout=5, env={"PATH": "/nonexistent", "LC_ALL": "C"})
        return out.returncode == 0 and b"Verified OK" in out.stdout
    finally:
        for f in (m, s):
            try: os.unlink(f)
            except FileNotFoundError: pass
        os.rmdir(d)

def cose_p256_to_pem(x, y):                                           # [R8] COSE EC2 (x, y) -> SPKI PEM
    spki = bytes.fromhex("3059301306072a8648ce3d020106082a8648ce3d030107034200") + b"\x04" + x + y
    return "-----BEGIN PUBLIC KEY-----\n" + base64.encodebytes(spki).decode().replace("\n", "") + "\n-----END PUBLIC KEY-----\n"

def der_sig(r, s):
    def i(v):
        b = v.lstrip(b"\x00") or b"\x00"
        if b[0] & 0x80: b = b"\x00" + b
        return b"\x02" + bytes([len(b)]) + b
    body = i(r) + i(s); return b"\x30" + bytes([len(body)]) + body

class Teller:
    def __init__(self, store, agent_uid, clock=time.time, ablate=(), trusted=None, openssl=None):
        self.store, self.agent_uid, self.clock = store, agent_uid, clock
        self.owner_uid = os.getuid(); self.ablate = set(ablate); self.trusted = trusted
        self.openssl = openssl or OPENSSL
        if self.on("openssl_chain"): check_chain(self.openssl, self.owner_uid, trusted, want_dir=False)   # [B7]
        for d in ("pending", "consumed", "records", "tmp"): os.makedirs(os.path.join(store, d), 0o700, exist_ok=True)
        kp = os.path.join(store, "key")
        if not os.path.exists(kp):
            fd = os.open(kp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600); os.write(fd, secrets.token_bytes(32)); os.fsync(fd); os.close(fd)
        self.K = open(kp, "rb").read()
        self.outbox, self.pages, self.commits = [], {}, []
        self._tlock = threading.Lock()
        self._lfd = os.open(os.path.join(store, "lock"), os.O_RDWR | os.O_CREAT, 0o600)

    def on(self, name): return name not in self.ablate
    def _locked(self, f, *a):
        with self._tlock:
            fcntl.flock(self._lfd, fcntl.LOCK_EX)
            try: return f(*a)
            finally: fcntl.flock(self._lfd, fcntl.LOCK_UN)
    def _get(self, name, default):
        p = os.path.join(self.store, name)
        return json.load(open(p)) if os.path.exists(p) else default
    def _put(self, name, obj):
        fd, t = tempfile.mkstemp(dir=os.path.join(self.store, "tmp")); os.write(fd, json.dumps(obj).encode()); os.fsync(fd); os.close(fd)
        os.replace(t, os.path.join(self.store, name))
    def config(self): return self._get("channel.json", {})
    def channel(self):
        ch = self.config().get("channel", "passkey")
        if ch not in CHANNELS: raise Refused("unknown channel")
        return ch

    def code(self, h, nonce, exp):                                     # frozen MAC message (SELECTION §2)
        return hmac.new(self.K, b"swarmer-approve-v1|%s|%s|%d" % (h.encode(), nonce.encode(), exp), hashlib.sha256).digest()

    def sweep(self):
        now = self.clock()
        for sub in ("pending", "consumed"):
            pd = os.path.join(self.store, sub)
            for n in os.listdir(pd):
                p = os.path.join(pd, n)
                try:
                    if json.load(open(p))["exp"] <= now: os.unlink(p)
                except FileNotFoundError: pass
                except Exception:
                    try: os.unlink(p)
                    except FileNotFoundError: pass

    def render_page(self, nonce):                                      # [B5] wrapped, hashed style, nothing off-screen
        b = self.pages[nonce]["render"]; s, k = shown(b.decode(), self.ablate)           # [R1][R2]
        head = "%d lines, %d bytes, sha256 %s, %d characters shown as \u27e6U+XXXX\u27e7" % (s.count("\n") + 1, len(b), hashlib.sha256(b).hexdigest()[:12], k)
        sh = base64.b64encode(hashlib.sha256(STYLE.encode()).digest()).decode()
        hdr = {"Content-Type": "text/html; charset=utf-8",
               "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'sha256-%s'; frame-ancestors 'none'" % sh}
        return hdr, "<style>%s</style><p>%s</p><pre dir=ltr>%s</pre>" % (STYLE, html.escape(head), html.escape(s))

    def _pending_by(self, role):
        n = 0
        for f in os.listdir(os.path.join(self.store, "pending")):
            try: n += json.load(open(os.path.join(self.store, "pending", f))).get("role", "agent") == role
            except Exception: pass
        return n

    def propose(self, data, role="agent"):                             # [B3] bytes, never a path
        if not isinstance(data, (bytes, bytearray)): raise Refused("bytes only")
        return self._locked(self._propose, bytes(data), role)

    def _propose(self, b, role):
        if role not in ("agent", "owner"): raise Refused("role")
        cfg = self.config(); ch = self.channel()
        reserve = role == "owner" and self.on("owner_slot")
        self.sweep()
        if reserve:
            if self._pending_by("owner") >= OWNER_SLOTS: raise Refused("slots full")
        elif self._pending_by("agent") >= MAXPEND - (OWNER_SLOTS if self.on("owner_slot") else 0): raise Refused("slots full")
        now = self.clock(); bname = "deliveries_owner.json" if reserve else "deliveries.json"
        log = [x for x in self._get(bname, []) if x > now - TTL]
        if len(log) >= BUDGET: raise Refused("delivery budget")
        if len(b) > CAP: raise Refused("size")
        grammar(b, self.ablate)
        if ch == "ntfy":
            if not ntfy_server_ok(cfg.get("ntfy_server", ""), cfg.get("ntfy_third_party_ok"), self.ablate): raise Refused("ntfy server")
            if not cfg.get("ntfy_topic_in_store") is True: raise Refused("ntfy topic")
        h = hashlib.sha256(b).hexdigest(); nonce = secrets.token_hex(16); exp = int(self.clock()) + TTL
        c = self.code(h, nonce, exp)
        pp = os.path.join(self.store, "pending", nonce + ".json")
        fd, t = tempfile.mkstemp(dir=os.path.join(self.store, "tmp"))
        os.write(fd, json.dumps({"h": h, "exp": exp, "ch": "passkey", "b": b.hex(), "role": role}).encode()); os.close(fd)
        os.link(t, pp); os.unlink(t)
        self._put(bname, log + [now])
        self.pages[nonce] = {"render": b, "challenge": c, "rpId": RPID}
        if ch == "ntfy":                                               # [B6] the bell: constant text only
            if self.on("bell_only"): self.outbox.append({"text": BELL_TEXT})
            else: self.outbox.append({"text": BELL_TEXT, "nonce": nonce, "code": b64u(c)[:16]})
        return nonce, h

    def approve(self, nonce, channel, resp):
        try: return self._locked(self._approve, nonce, channel, resp)
        except Refused: raise
        except Exception as e: raise Refused("fail closed: " + e.__class__.__name__)

    def _approve(self, nonce, channel, resp):
        pd = os.path.join(self.store, "pending")
        if not (isinstance(nonce, str) and len(nonce) == 32 and all(x in "0123456789abcdef" for x in nonce)): raise Refused("nonce form")
        if self.on("passkey_only") and channel != "passkey": raise Refused("approval is passkey only")   # [B6]
        src = os.path.join(pd, nonce + ".json"); dst = os.path.join(self.store, "consumed", nonce + ".json")
        if self.on("consume"):
            try: os.rename(src, dst)
            except FileNotFoundError: raise Refused("not pending")
            p = json.load(open(dst)); self._put(os.path.join("consumed", nonce + ".json"), {"h": p["h"], "exp": p["exp"]})
        else:
            if not os.path.exists(src): raise Refused("not pending")
            p = json.load(open(src))
        if self.on("exp") and not self.clock() < p["exp"]: raise Refused("expired")
        if self.on("channel"): self.channel()
        b = bytes.fromhex(p["b"])
        if self.on("hash") and hashlib.sha256(b).hexdigest() != p["h"]: raise Refused("hash")
        c = self.code(p["h"], nonce, p["exp"])
        if channel == "passkey": self.verify_assertion(resp, c)
        elif not (isinstance(resp, str) and hmac.compare_digest(resp, b64u(c)[:16])): raise Refused("code")   # ablated path only
        if not self.on("consume"): os.rename(src, dst)
        try:
            fd = os.open(os.path.join(self.store, "records", p["h"] + ".rec"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.write(fd, b); os.fsync(fd); os.close(fd)
        except FileExistsError:
            if open(os.path.join(self.store, "records", p["h"] + ".rec"), "rb").read() != b: raise
        self.commits.append(b); return p["h"]

    def register(self, be): self._put("cred_flags.json", {"be": bool(be)})

    def verify_assertion(self, r, c):
        if not isinstance(r, dict): raise Refused("form")
        if self.on("credid") and r.get("credId") != open(os.path.join(self.store, "cred_id")).read(): raise Refused("cred")
        cdj = r["clientDataJSON"]; cd = json.loads(cdj)
        if self.on("type") and cd.get("type") != "webauthn.get": raise Refused("type")
        if self.on("challenge") and cd.get("challenge") != b64u(c): raise Refused("challenge")
        if self.on("origin") and cd.get("origin") != ORIGIN: raise Refused("origin")
        if self.on("crossorigin") and (cd.get("crossOrigin", False) is not False or "topOrigin" in cd): raise Refused("crossOrigin")
        ad = r["authData"]
        if len(ad) < 37: raise Refused("authData")
        if self.on("rpid") and ad[:32] != hashlib.sha256(RPID.encode()).digest(): raise Refused("rpId")
        if self.on("UP") and not ad[32] & 0x01: raise Refused("UP")
        if self.on("UV") and not ad[32] & 0x04: raise Refused("UV")
        be, bs = bool(ad[32] & 0x08), bool(ad[32] & 0x10)
        if self.on("synced"):
            if bs and not be: raise Refused("BS without BE")
            if (be or bs) and self.config().get("passkey_allow_synced") is not True: raise Refused("synced passkey")
        reg = self._get("cred_flags.json", None)
        if self.on("be_pin"):                                          # [B7] a missing cred_flags.json is refused
            if reg is None: raise Refused("no cred_flags")
            if be != reg["be"]: raise Refused("BE changed")
        cnt = int.from_bytes(ad[33:37], "big"); last = self._get("sign_count.json", 0)
        if self.on("signcount") and (cnt or last) and cnt <= last: raise Refused("signCount")
        if self.on("sig"):
            if self.on("openssl_abs"): ok = es256_verify(os.path.join(self.store, "cred.pem"), ad + hashlib.sha256(cdj).digest(), r["sig"], self.openssl)
            else:                                                       # round-1 behaviour: PATH lookup, inherited env
                d = tempfile.mkdtemp(); m = d + "/m"; s = d + "/s"
                open(m, "wb").write(ad + hashlib.sha256(cdj).digest()); open(s, "wb").write(r["sig"])
                out = subprocess.run(["openssl", "dgst", "-sha256", "-verify", os.path.join(self.store, "cred.pem"), "-signature", s, m], capture_output=True, timeout=5)
                ok = out.returncode == 0 and b"Verified OK" in out.stdout
            if not ok: raise Refused("sig")
        if cnt > last: self._put("sign_count.json", cnt)

# [B1][B2] socket front: persistent, one thread per connection, read deadline, agent connection cap, owner exempt.
class Front:
    def __init__(self, teller, sock_path, allowed, classify, trusted=None, ablate=()):
        self.t, self.path, self.allowed, self.classify, self.ablate = teller, sock_path, allowed, classify, set(ablate)
        if "chain" not in self.ablate: check_chain(os.path.dirname(sock_path), teller.owner_uid, trusted)
        self.srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.srv.bind(sock_path); os.chmod(sock_path, 0o666); self.srv.listen(64)
        self.lock = threading.Lock(); self.agent_conns = 0; self.stop = False
        self.th = threading.Thread(target=self._loop, daemon=True); self.th.start()

    def _loop(self):
        while not self.stop:
            try: con, _ = self.srv.accept()
            except OSError: return
            threading.Thread(target=self._one, args=(con,), daemon=True).start()

    def _one(self, con):
        counted = False
        with con:
            try:
                pid, uid, gid = struct.unpack("3i", con.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
                if uid not in self.allowed: raise Refused("peer")
                role = self.classify(uid, pid)
                if role == "agent" and "conn_cap" not in self.ablate:
                    with self.lock:
                        if self.agent_conns >= AGENT_CONN_CAP: raise Refused("cap")
                        self.agent_conns += 1; counted = True
                deadline = time.monotonic() + (READ_DEADLINE if "deadline" not in self.ablate else 3600)
                buf = b""
                while b"\n" not in buf:
                    left = deadline - time.monotonic()
                    if left <= 0: raise Refused("deadline")
                    con.settimeout(left); x = con.recv(64)
                    if not x: raise Refused("eof")
                    buf += x
                    if "hdr_fix" in self.ablate:
                        if len(buf) > 64: raise Refused("header")
                    elif b"\n" not in buf[:65] and len(buf) > 64: raise Refused("header")   # [R3] bound the header, not the body
                head, buf = buf.split(b"\n", 1)
                if len(head) > 64: raise Refused("header")
                f = head.decode("ascii", "strict").split(" ")
                if len(f) != 2 or f[0] != "propose" or not f[1].isdigit() or int(f[1]) > CAP: raise Refused("form")
                n = int(f[1])
                while len(buf) < n:
                    left = deadline - time.monotonic()
                    if left <= 0: raise Refused("deadline")
                    con.settimeout(left); x = con.recv(65536)
                    if not x: raise Refused("eof")
                    buf += x
                if len(buf) != n: raise Refused("length")
                nonce, h = self.t.propose(buf, role); out = "ok %s %s" % (nonce, h)
            except Exception: out = "refused"
            finally:
                if counted:
                    with self.lock: self.agent_conns -= 1
            try: con.settimeout(1); con.sendall(out.encode())
            except OSError: pass

    def close(self):
        self.stop = True; self.srv.close()
        try: os.unlink(self.path)
        except FileNotFoundError: pass

def client_propose(sock_path, data, owner_uid, timeout=5, check_peer=True):   # [B1] inv-1: the client checks the server
    c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); c.settimeout(timeout)
    try:
        c.connect(sock_path)
        pid, uid, gid = struct.unpack("3i", c.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        if check_peer and uid != owner_uid: return "refused: listener uid %d" % uid
        c.sendall(b"propose %d\n" % len(data) + data); return c.recv(4096).decode()
    finally: c.close()

def backend_check(dir_path, owner_uid, trusted=None):                 # [B7] A8: the page backend is a unix socket
    check_chain(os.path.dirname(dir_path), owner_uid, trusted)
    st = os.lstat(dir_path)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != owner_uid or st.st_mode & 0o077: raise Refused("backend dir")
    return True

def tcp_backend_start(port):                                          # [B7] fallback: refuse to start on a bound port
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try: s.bind(("127.0.0.1", port))
    except OSError: s.close(); raise Refused("backend port bound")
    s.listen(1); return s
