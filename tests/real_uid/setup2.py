"""swarmer agent-uid setup prototype, f4 revision (stdlib). Modes: --dry-run | --apply-user-steps | --uninstall-user-steps | --plan-uninstall.
Changes from f3 (setup_fix.py of the debugger, step table kept):
 - V1a (K1) the enable of the broker is a step of the setup (real: systemctl --user enable --now; model: the symlink it writes);
   the uninstall owns the wants link even when the user ran enable by hand, and disables before removing the unit.
 - V1b (K1) two-phase uninstall: phase 1 plans and checks that every dir to remove holds nothing else; on any foreign entry it
   refuses before acting, manifest intact. The manifest is removed last, after every other undo succeeded.
 - V1c (K2) intent before action: the manifest records the pending step before acting; a rerun reconciles a pending step:
   an existing key that is a regular file, ours, 0600, 32 bytes is adopted; an existing file with the expected bytes is adopted.
 - V1d (K2) records are recognised by place (store/records/), not by «anything else»; the manifest's own .tmp is ours.
The single SUDO block is printed for the user to run (never run here)."""
import argparse, errno, json, os, stat, subprocess, sys
SUDO_STEPS = [  # one table: the root script and the dry run are both generated from it (debugger D5)
  ('S0', 'read-only migration audit before the password: rc files, autostart, systemd --user, environment.d, repo hooks/config, a sudo shell function, git safe.directory entries (K4), Defaults !use_pty, legacy_tiocsti'),
  ('S1', 'useradd -m -U -s /bin/bash swarmer-agent (no supplementary groups)'),
  ('S2', 'install -o root -g root -m 0755 agent-launch /usr/local/libexec/swarmer/agent-launch (pty relay, PR_SET_DUMPABLE 0)'),
  ('S3', 'check /etc/sudoers has @includedir /etc/sudoers.d (abort if not); canonical audit; visudo -c -f; install -m 0440 /etc/sudoers.d/swarmer-agent'),
  ('S4', 'install -d -o swarmer-agent -m 0750 /home/swarmer-agent/work; setfacl -m u:HUMAN:rX (agent tree only)'),
  ('S5', 'install -d -o root -m 0755 /var/lib/swarmer-agent; install -d -o HUMAN -m 0755 /var/lib/swarmer-agent/{exchange,teller}; ancestor walk check'),
  ('S6', 'as swarmer-agent: run each coding agent vendor installer; copy only user-written config (no binaries, no credentials)'),
  ('S7', 'write /var/lib/swarmer-agent/prior-state.json'),
]
SUDO_BLOCK = 'SUDO (one step, run by the user: sudo bash swarmer-agent-root.sh) does exactly:\n' + '\n'.join('  %s %s' % s for s in SUDO_STEPS)
UNIT = ('[Unit]\nDescription=swarmer owner broker\n[Service]\nExecStart=/usr/bin/python3 -I -B %h/.local/lib/swarmer/broker.py\n'
        'NoNewPrivileges=yes\n[Install]\nWantedBy=default.target\n')
def steps(home, project):
    st = os.path.join(home, '.local/state/swarmer-owner'); sd = os.path.join(home, '.config/systemd/user')
    return [
        ('U1', 'dir', st, 0o700, None),
        ('U1r', 'dir', os.path.join(st, 'records'), 0o700, None),
        ('U1k', 'key', os.path.join(st, 'key'), 0o600, None),
        ('U2', 'file', os.path.join(home, '.config/swarmer/owner.json'), 0o600,
         json.dumps({'channel': 'passkey', 'fallback': 'ntfy', 'agent_user': 'swarmer-agent'}, sort_keys=True) + '\n'),
        ('U3', 'file', os.path.join(sd, 'swarmer-broker.service'), 0o644, UNIT),
        ('U3e', 'enable', os.path.join(sd, 'default.target.wants/swarmer-broker.service'), None, '../swarmer-broker.service'),
        ('U4', 'file', os.path.join(home, '.local/bin/swarmer-agent'), 0o755,
         '#!/bin/sh\n# the only daily launch: no password, no argument passed through\n'
         'exec sudo -n -u swarmer-agent /usr/local/libexec/swarmer/agent-launch\n'),
        ('U5', 'git-remote', project, None, '/home/swarmer-agent/work/' + os.path.basename(project)),
    ]
def store(home): return os.path.join(home, '.local/state/swarmer-owner')
# V1e (post-V1c): the journal lives at HOME's top, which exists before any step, so it is written before the first mkdir
def manifest_path(home): return os.path.join(home, '.swarmer-setup.json')
def save(man, home):
    p = manifest_path(home); tmp = p + '.tmp'
    with open(tmp, 'w') as f: f.write(json.dumps(man, sort_keys=True))
    os.replace(tmp, p)
def mkparents(path, man, home):
    parts, p = [], os.path.dirname(path)
    while not os.path.isdir(p): parts.append(p); p = os.path.dirname(p)
    for q in reversed(parts):
        if q not in man['dirs']: man['dirs'].append(q); save(man, home)   # V1e: record (intent) before mkdir
        os.mkdir(q, 0o755)
def key_ok(path):
    st = os.lstat(path)
    return stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o600 and st.st_size == 32
def file_ok(path, data, mode):
    st = os.lstat(path)
    return stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == mode and open(path, 'rb').read() == data.encode()
def remote_url(project):
    r = subprocess.run(['git', '-C', project, 'config', '--get', 'remote.swarmer-agent.url'], stdout=subprocess.PIPE)
    return r.stdout.decode().strip() if r.returncode == 0 else None
def apply(home, project, leak=False):
    man_p = manifest_path(home)
    man = json.load(open(man_p)) if os.path.exists(man_p) else {'dirs': [], 'done': [], 'pending': None, 'prior_absent': []}
    for sid, kind, path, mode, data in steps(home, project):
        if sid in man['done']: continue
        man['pending'] = sid; save(man, home)      # V1c intent before action
        if kind == 'dir':
            mkparents(path + '/x', man, home)
            if not os.path.isdir(path):
                if path not in man['dirs']: man['dirs'].append(path); save(man, home)   # V1e
                os.mkdir(path, mode)
            os.chmod(path, mode)
        elif kind == 'key':
            if os.path.lexists(path):
                if man['pending'] == sid and key_ok(path): pass                     # adopt our own half-finished key
                else: sys.exit('refuse: %s exists and is not a key this setup wrote' % path)
            else:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
                os.write(fd, os.urandom(32)); os.fsync(fd); os.close(fd)
        elif kind == 'file':
            if os.path.lexists(path):
                if not (man['pending'] == sid and file_ok(path, data, mode)): sys.exit('refuse: %s exists and is not ours' % path)
            else:
                mkparents(path, man, home)
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode); os.write(fd, data.encode()); os.close(fd)
                os.chmod(path, mode)
        elif kind == 'enable':   # model of: systemctl --user enable --now swarmer-broker
            d = os.path.dirname(path)
            if not os.path.isdir(d):
                if d not in man['prior_absent']: man['prior_absent'].append(d); save(man, home)
                os.mkdir(d, 0o755)
            if os.path.islink(path) and os.readlink(path) == data: pass
            elif os.path.lexists(path): sys.exit('refuse: %s exists and is not our enable link' % path)
            else: os.symlink(data, path)
        elif kind == 'git-remote':
            u = remote_url(path)
            if u is None: subprocess.run(['git', '-C', path, 'remote', 'add', 'swarmer-agent', data], check=True)
            elif u != data: sys.exit('refuse: remote swarmer-agent exists with another url')
        man['done'].append(sid); man['pending'] = None; save(man, home)
    if leak:
        p = os.path.join(home, '.cache/swarmer-leak'); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w').write('x')
def uninstall(home, project, plan_only=False):
    man_p = manifest_path(home)
    if not os.path.exists(man_p):
        if os.path.isdir(store(home)): sys.exit('refuse: owner store present without a journal: state unknown, nothing changed')
        print('nothing installed'); return
    man = json.load(open(man_p)); st = store(home)
    recs = os.listdir(os.path.join(st, 'records')) if os.path.isdir(os.path.join(st, 'records')) else []
    if recs: sys.exit('refuse: owner store holds %d records: export them first (U0), records are never deleted' % len(recs))
    touched = set(man['done']) | ({man['pending']} if man['pending'] else set())
    out, gone = [], set()
    for sid, kind, path, mode, data in reversed(steps(home, project)):
        if kind == 'enable':   # V1a: owned even when the user enabled by hand
            if os.path.islink(path) and os.readlink(path) == data:
                out.append(('systemctl --user disable --now swarmer-broker  [model: rm %s]' % path, lambda p=path: os.unlink(p))); gone.add(path)
            continue
        if sid not in touched: continue
        if kind == 'git-remote':
            if remote_url(path) is not None:
                out.append(('git -C %s remote remove swarmer-agent' % path, lambda p=path: subprocess.run(['git', '-C', p, 'remote', 'remove', 'swarmer-agent'], check=True)))
        elif kind in ('file', 'key') and os.path.lexists(path): out.append(('rm ' + path, lambda p=path: os.unlink(p))); gone.add(path)
    for tmp in (man_p + '.tmp',):
        if os.path.lexists(tmp): out.append(('rm ' + tmp, lambda p=tmp: os.unlink(p))); gone.add(tmp)
    dirs = sorted(set(man['dirs']) | set(man['prior_absent']), key=len, reverse=True)
    gone |= set(dirs) | {man_p}
    foreign = []                                                       # V1b phase 1: nothing foreign inside what we remove
    for d in dirs:
        if not os.path.isdir(d): continue
        for dp, dn, fn in os.walk(d):
            for n in dn + fn:
                q = os.path.join(dp, n)
                if q not in gone: foreign.append(q)
    if foreign: sys.exit('refuse: not ours, remove or move first (nothing changed, rerun after): %s' % sorted(foreign))
    late = []   # V1e: the journal is outside every dir we remove, so it simply goes last
    for d in dirs:
        if d not in late: out.append(('rmdir ' + d, lambda d=d: os.rmdir(d) if os.path.isdir(d) else None))
    out.append(('rm ' + man_p + '  (last: only after every undo above succeeded)', lambda: os.unlink(man_p)))
    for d in late: out.append(('rmdir ' + d, lambda d=d: os.rmdir(d) if os.path.isdir(d) else None))
    for i, (txt, fn) in enumerate(out):
        print('UNDO%02d %s' % (i + 1, txt))
        if not plan_only: fn()
if __name__ == '__main__':
    a = argparse.ArgumentParser(); g = a.add_mutually_exclusive_group(required=True)
    for m in ('--dry-run', '--apply-user-steps', '--uninstall-user-steps', '--plan-uninstall'): g.add_argument(m, dest='mode', action='store_const', const=m)
    a.add_argument('--home', required=True); a.add_argument('--project', required=True)
    a.add_argument('--control-leak', action='store_true'); o = a.parse_args()
    if o.mode == '--dry-run':
        for sid, kind, path, mode, data in steps(o.home, o.project):
            print('%s %s %s mode=%s' % (sid, kind, path, oct(mode) if mode else '-'))
        print(SUDO_BLOCK)
    elif o.mode == '--apply-user-steps': apply(o.home, o.project, o.control_leak)
    elif o.mode in ('--uninstall-user-steps', '--plan-uninstall'): uninstall(o.home, o.project, o.mode == '--plan-uninstall')
