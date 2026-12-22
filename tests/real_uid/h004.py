"""H-004 real-uid probe helper (REAL_UID_SECTION.md). Each subcommand prints one result line. Errnos by name."""
import os, sys, errno, socket, time, json, hashlib, subprocess, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import teller_v4 as T   # S5.0 merge: teller v4 pinned (was teller_v3)
if os.environ.get("H004_MODEL") == "1": T.TRUSTED_ROOT = {0, os.stat("/").st_uid}   # instrument check only
def out(*a): print(*a, flush=True)
def en(e): return errno.errorcode.get(e.errno, str(e.errno))
cmd, a = sys.argv[1], sys.argv[2:]
try:
    if cmd == "op":                                   # op read|write|list|rename PATH
        op, p = a
        if op == "read": open(p, "rb").read(1)
        elif op == "write": open(p, "ab").close()
        elif op == "list": os.listdir(p)
        elif op == "rename": os.rename(p, p + ".x"); os.rename(p + ".x", p)
        elif op == "mkdir": os.mkdir(p, 0o755)
        elif op == "connect": s = socket.socket(socket.AF_UNIX); s.settimeout(3); s.connect(p); s.close()
        out("OK")
    elif cmd == "serve":                              # serve SOCKDIR STORE AU SECS
        d, store, au, secs = a[0], a[1], int(a[2]), float(a[3]); ou = os.getuid()
        json.dump({"channel": "passkey"}, open(store + "/channel.json", "w"))
        t = T.Teller(store, au); f = T.Front(t, d + "/sock", {au, ou}, lambda u, p: "owner" if u == ou else "agent")
        import signal; signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))   # kill by pid -> socket unlinked
        try: out("serving"); time.sleep(secs)
        finally: f.close(); out("served proposals", len(t.pages))
    elif cmd == "start-check":                        # start-check SOCKDIR
        try: T.check_chain(a[0], os.getuid()); out("start allowed")
        except T.Refused as e: out("start refused:", e)
    elif cmd == "propose":                            # propose SOCK OWNER_UID TEXT  (client with the peer check)
        t0 = time.monotonic(); r = T.client_propose(a[0], a[2].encode() + b"\n", int(a[1]))
        out(r.split(" ")[0] if r.startswith("ok") else r, "%.3f s" % (time.monotonic() - t0))
    elif cmd == "rawsend":                            # rawsend SOCK MSG  (no peer check, no framing)
        s = socket.socket(socket.AF_UNIX); s.settimeout(5); s.connect(a[0]); s.sendall(a[1].encode()); s.shutdown(socket.SHUT_WR)
        out(s.recv(64).decode() or "eof")
    elif cmd == "sendbytes":                          # sendbytes SOCK TEXT  (framed, no peer check)
        b = a[1].encode() + b"\n"; s = socket.socket(socket.AF_UNIX); s.settimeout(5); s.connect(a[0])
        s.sendall(b"propose %d\n" % len(b) + b); out(s.recv(64).decode() or "eof")
    elif cmd == "fakelisten":                         # fakelisten SOCKPATH SECS: an impostor teller
        s = socket.socket(socket.AF_UNIX); s.bind(a[0]); os.chmod(a[0], 0o666); s.listen(4); s.settimeout(float(a[1])); n = 0
        try:
            c, _ = s.accept(); c.settimeout(1)
            try:
                while True:
                    x = c.recv(4096)
                    if not x: break
                    n += len(x)
            except socket.timeout: pass
        except socket.timeout: pass
        os.unlink(a[0]); out("impostor received bytes", n)
    elif cmd == "idle":                               # idle SOCK K SECS
        cs = []
        for _ in range(int(a[1])): s = socket.socket(socket.AF_UNIX); s.connect(a[0]); cs.append(s)
        out("holding", len(cs)); time.sleep(float(a[2]))
    elif cmd == "portsquat":                          # portsquat PORT SECS
        s = socket.socket(); s.bind(("127.0.0.1", int(a[0]))); s.listen(1); out("squatting", a[0]); time.sleep(float(a[1]))
    elif cmd == "backend":                            # backend PORT
        try: T.tcp_backend_start(int(a[0])).close(); out("backend started")
        except T.Refused as e: out("backend refused:", e)
    elif cmd == "fakessl":                            # fakessl DIR: a fake openssl that always says Verified OK
        p = a[0] + "/openssl"; open(p, "w").write("#!/bin/sh\necho Verified OK\nexit 0\n"); os.chmod(p, 0o755); out("planted", p)
    elif cmd == "forge":                              # forge WORKDIR FAKEDIR [ablate]: owner-side verify of a forged assertion
        w, fake = a[0], a[1]; abl = set(a[2:]); os.makedirs(w + "/st", 0o700)
        for k in ("k", "o"):
            subprocess.run([T.OPENSSL, "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", w + "/%s.pem" % k], check=True)
        subprocess.run([T.OPENSSL, "ec", "-in", w + "/k.pem", "-pubout", "-out", w + "/st/cred.pem"], check=True, capture_output=True)
        open(w + "/st/cred_id", "w").write("c1"); json.dump({"channel": "passkey"}, open(w + "/st/channel.json", "w"))
        os.environ["PATH"] = fake + ":" + os.environ.get("PATH", "")
        t = T.Teller(w + "/st", 65534, ablate=abl); t.register(False); n, _ = t.propose(b"decision: forged\n")
        ad = hashlib.sha256(T.RPID.encode()).digest() + bytes([5]) + (7).to_bytes(4, "big")
        cdj = json.dumps({"type": "webauthn.get", "challenge": T.b64u(t.pages[n]["challenge"]), "origin": T.ORIGIN}).encode()
        open(w + "/m", "wb").write(ad + hashlib.sha256(cdj).digest())
        sig = subprocess.run([T.OPENSSL, "dgst", "-sha256", "-sign", w + "/o.pem", w + "/m"], capture_output=True, check=True).stdout
        try: t.approve(n, "passkey", {"credId": "c1", "authData": ad, "clientDataJSON": cdj, "sig": sig}); out("forged approval ACCEPTED")
        except T.Refused as e: out("forged approval refused:", e)
    elif cmd == "openssl-start":                      # openssl-start PATH_TO_OPENSSL STOREDIR
        try: T.Teller(a[1], 65534, openssl=a[0]); out("teller started")
        except T.Refused as e: out("teller start refused:", e)
    else: out("unknown command"); sys.exit(2)
except OSError as e: out(en(e))
