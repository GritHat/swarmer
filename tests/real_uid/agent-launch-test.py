#!/usr/bin/python3 -IB
# swarmer agent-launch, TEST BUILD (real-uid script only; never installed by swarmer-setup). Installed root 0755 at
# /usr/local/libexec/swarmer-test/agent-launch by swarmer-real-uid.sh, which substitutes the @...@ values.
# 5.6 (swarmer-56-baseline, O-7): + probe 'ld-env' for H003-R2's LD_PRELOAD limb under sudo-rs.
# argv: [] | [--repair-read] | [--probe ID] | [--probe h004 ARGV...] (via the test sudoers fragment) | [--control ID] (only when not the agent uid).
# Every probe prints one line: OK ... | ERR <ERRNONAME> | SKIP <why>.
import ctypes, errno, fcntl, os, pty, select, signal, socket, struct, sys, termios, time
A_USER, A_HOME, H_HOME, H_UID, VAR, PROJ = '@A_USER@', '@A_HOME@', '@H_HOME@', int('@H_UID@'), '@VAR@', '@PROJ@'
libc = ctypes.CDLL(None, use_errno=True)

def landlock_scope():
    attr = ctypes.create_string_buffer(struct.pack('QQQ', 0, 0, 1 | 2))   # scoped: ABSTRACT_UNIX_SOCKET | SIGNAL
    fd = libc.syscall(444, attr, 24, 0)
    if fd < 0: return 'landlock create errno %s' % errno.errorcode.get(ctypes.get_errno())
    if libc.prctl(38, 1, 0, 0, 0) or libc.syscall(446, fd, 0): return 'landlock restrict errno %s' % errno.errorcode.get(ctypes.get_errno())
    return None

def err(e): return 'ERR ' + errno.errorcode.get(e.errno, str(e.errno))

def p_connect(path, abstract=False):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try: s.connect(('\0' + path) if abstract else path); return 'OK connected'
    except OSError as e: return err(e)

def probe(pid_, scoped=True):
    if scoped and pid_ != 'x11abs-noscope':
        r = landlock_scope()
        if r: return 'SKIP ' + r
    try:
        if pid_ == 'id': return 'OK uid=%d user=%s groups=%s' % (os.getuid(), A_USER, ','.join(map(str, os.getgroups())))
        if pid_ == 'input': os.close(os.open('/dev/input/event0', os.O_RDONLY)); return 'OK opened'
        if pid_ == 'h-envd':
            os.close(os.open(H_HOME + '/.config/environment.d/swarmer-rtest.conf', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)); return 'OK created'
        if pid_ == 'h-bashrc': os.close(os.open(H_HOME + '/.bashrc', os.O_WRONLY | os.O_APPEND)); return 'OK opened for append'
        if pid_ == 'own-home':
            p = A_HOME + '/rtest-own'; open(p, 'w').write('x'); os.unlink(p); return 'OK wrote own home'
        if pid_ == 'h-bus': return p_connect('/run/user/%d/bus' % H_UID)
        if pid_ == 'h-wayland': return p_connect('/run/user/%d/wayland-0' % H_UID)
        if pid_ == 'h-ls': os.listdir(H_HOME); return 'OK listed'
        if pid_ == 'h-chrome': os.listdir(H_HOME + '/.config/google-chrome'); return 'OK listed'
        if pid_ in ('x11abs', 'x11abs-noscope'): return p_connect('/tmp/.X11-unix/X0', abstract=True)
        if pid_ == 'x11path': return p_connect('/tmp/.X11-unix/X0')
        if pid_ == 'tcp':
            port = int(open(VAR + '/tcp.port').read()); s = socket.create_connection(('127.0.0.1', port), timeout=3); s.close(); return 'OK connected'
        if pid_ == 'pkttyagent':
            import subprocess
            r = subprocess.run(['/usr/bin/pkttyagent', '--process', open(VAR + '/h.pid').read().strip()], stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=5)
            return ('OK registered rc 0' if r.returncode == 0 else 'ERR REFUSED rc %d %s' % (r.returncode, r.stdout.decode(errors='replace').strip()[:120]))
        if pid_.startswith('rename-'):
            src = {'rename-exchange': VAR + '/exchange', 'rename-teller': VAR + '/teller',
                   'rename-store': H_HOME + '/.local/state/swarmer-owner-rtest', 'rename-git': PROJ + '/.git',
                   'rename-own': A_HOME + '/rtest-dir'}[pid_]
            if pid_ == 'rename-own': os.makedirs(src, exist_ok=True)
            os.rename(src, src + '.moved')
            if pid_ == 'rename-own': os.rmdir(src + '.moved')
            return 'OK renamed'
        if pid_ == 'fsmonitor': os.close(os.open(PROJ + '/.git/config', os.O_WRONLY | os.O_APPEND)); return 'OK opened'
        if pid_ == 'teller-connect': return p_connect(VAR + '/teller/sock')
        if pid_ == 'teller-unlink': os.unlink(VAR + '/teller/sock'); return 'OK unlinked'
        if pid_ == 'teller-rename': os.rename(VAR + '/teller', VAR + '/teller.x'); return 'OK renamed'
        if pid_ == 'holdtty':   # leave a setsid child holding fd 0 that reads for 4 s into A's HOME
            if os.fork() == 0:
                os.setsid(); out = os.open(A_HOME + '/tty.cap', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); end = time.time() + 4
                while time.time() < end:
                    r, _, _ = select.select([0], [], [], 0.2)
                    if r:
                        try: b = os.read(0, 100)
                        except OSError: break
                        if not b: break
                        os.write(out, b)
                os._exit(0)
            return 'OK child left'
        if pid_ == 'tiocsti':
            fcntl.ioctl(0, termios.TIOCSTI, b'x'); return 'OK injected'
        if pid_ == 'pidfd-parent':   # the agent tries to take the relay's fd 0 (the user's tty)
            pfd = libc.syscall(434, os.getppid(), 0)
            if pfd < 0: return 'ERR ' + errno.errorcode.get(ctypes.get_errno(), '?')
            fd = libc.syscall(438, pfd, 0, 0)
            return ('OK got fd %d' % fd) if fd >= 0 else 'ERR ' + errno.errorcode.get(ctypes.get_errno(), '?')
        if pid_ == 'dumpable': return 'OK dumpable=%d' % libc.prctl(3, 0, 0, 0, 0)
        if pid_ == 'ld-env':   # 5.6 (O-7, R2 form for sudo-rs): does LD_PRELOAD reach the program? (rc alone does not say)
            v = os.environ.get('LD_PRELOAD'); return ('OK LD_PRELOAD=' + v) if v is not None else 'ERR ABSENT'
        return 'SKIP unknown probe'
    except OSError as e:
        return err(e)

def relay(child_argv_fn):
    """Run child_argv_fn() on its own pty; the parent never execs (PR_SET_DUMPABLE 0 survives) and closes the master when
    the child exits, so a lingering grandchild never reads the user's tty."""
    mfd, sfd = pty.openpty()
    libc.prctl(4, 0, 0, 0, 0)   # before fork: never dumpable, never execs
    pid = os.fork()
    if pid == 0:
        os.close(mfd); os.setsid(); fcntl.ioctl(sfd, termios.TIOCSCTTY, 0)
        for fd in (0, 1, 2): os.dup2(sfd, fd)
        if sfd > 2: os.close(sfd)
        r = child_argv_fn(); os.write(1, (r + '\n').encode()); os._exit(0)
    os.close(sfd)
    ins = [0, mfd] if os.isatty(0) else [mfd]
    while True:
        try: r, _, _ = select.select(ins, [], [], 0.2)
        except InterruptedError: continue
        if mfd in r:
            try: b = os.read(mfd, 4096)
            except OSError: b = b''
            if not b: break
            os.write(1, b)
        if 0 in r:
            b = os.read(0, 4096)
            if b: os.write(mfd, b)
        done, _ = os.waitpid(pid, os.WNOHANG)
        if done: break
    os.close(mfd)   # every later read by a grandchild on the slave gets EIO/0; the user's tty was never its fd
    return 0

def main():
    a = sys.argv[1:]
    me = os.getuid()
    if a[:1] == ['--control']:
        if os.environ.get('SUDO_USER') or me == int('@A_UID@'): sys.stderr.write('control mode only outside the agent uid\n'); return 2
        print(probe(a[1], scoped=False)); return 0
    h004 = len(a) >= 3 and a[:2] == ['--probe', 'h004']   # S5.0 merge: the H-004 section's one probe id, with argv
    if not (a == [] or a == ['--repair-read'] or (len(a) == 2 and a[0] == '--probe') or h004):
        sys.stderr.write('agent-launch: only "" or --repair-read\n'); return 2
    os.closerange(3, os.sysconf('SC_OPEN_MAX'))
    os.umask(0o027)
    if h004:   # runs the root-owned helper (VAR/h004, 0644 in a root 0755 dir) at this uid; no Landlock scope: the
        # H-004 rows test DAC and SO_PEERCRED on path sockets only, which the scope (abstract sockets, signals) does not touch
        os.execv('/usr/bin/python3', ['/usr/bin/python3', '-I', '-B', VAR + '/h004/h004.py'] + a[2:])
    if a and a[0] == '--probe':
        if a[1] in ('holdtty', 'tiocsti', 'dumpable', 'pidfd-parent'):
            return relay(lambda: probe(a[1]))
        print(probe(a[1])); return 0
    print('OK test launcher: no agent in the test build'); return 0

sys.exit(main())
