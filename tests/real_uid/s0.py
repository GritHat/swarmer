"""S0 migration audit (F4), read-only, run before the sudo step: lists what a same-uid process may already have planted.
It is advice for the user, not a boundary (same uid). Usage: s0.py HOME -> FLAG lines, rc 1 if any.
REVISION (f4_2 round 2, C3): privileged-command shadows (sudo/su/pkexec/doas) as files in HOME PATH dirs and fish
functions, wrappers in every shell start file the stock Ubuntu/fish setup reads (incl. .bash_aliases, fish conf.d), and
hostile env there. The setup step is always typed as `/usr/bin/sudo` (fish: `command /usr/bin/sudo`)."""
import glob, os, re, subprocess, sys
H = sys.argv[1]; flags = []
PRIV = r'(sudo|su|pkexec|doas)'
WRAP = re.compile(r'(^|\n)\s*(function\s+%s\b|%s\s*\(\s*\)|alias\s+(-\S+\s+)*%s[=\s]|abbr\s+(-\S+\s+)*%s\b)' % ((PRIV,) * 4))
ENV = re.compile(r'\b(LD_PRELOAD|LD_LIBRARY_PATH|LD_AUDIT|GSETTINGS_BACKEND|GIO_MODULE_DIR|GTK_MODULES|PROMPT_COMMAND|'
                 r'SUDO_ASKPASS|BASH_ENV|PYTHONSTARTUP|PYTHONPATH|NODE_OPTIONS)\b')
def rd(p):
    try: return open(p, errors='replace').read()
    except OSError: return ''
start = ['.bashrc', '.bash_profile', '.bash_login', '.bash_aliases', '.bash_logout', '.profile', '.zshrc', '.zshenv',
         '.zprofile', '.zlogin', '.pam_environment', '.xprofile', '.xsessionrc', '.xinitrc', '.config/fish/config.fish']
start += sorted(os.path.relpath(p, H) for p in glob.glob(os.path.join(H, '.config/fish/conf.d/*.fish')))
start += sorted(os.path.relpath(p, H) for p in glob.glob(os.path.join(H, '.config/fish/functions/*.fish')))
pathdirs = {'.local/bin', 'bin', '.bin', '.cargo/bin', 'go/bin', '.npm-global/bin', '.config/fish/functions'}
for rc in start:
    t = rd(os.path.join(H, rc))
    if WRAP.search(t): flags.append('privileged-command wrapper in ' + rc)
    if ENV.search(t): flags.append('hostile env in ' + rc)
    for m in re.finditer(r'(?:\$HOME|~|\$\{HOME\})/([^\s:"\'$]+)', t):  # dirs the start files put on PATH
        if 'PATH' in t[max(0, m.start() - 200):m.start()]: pathdirs.add(m.group(1).rstrip('/'))
for d in sorted(pathdirs):
    for n in ('sudo', 'su', 'pkexec', 'doas', 'sudo.fish', 'su.fish', 'pkexec.fish', 'doas.fish'):
        p = os.path.join(H, d, n)
        if os.path.lexists(p): flags.append('privileged-command shadow %s' % os.path.join(d, n))
for d, what in (('.config/autostart', 'autostart entry'), ('.config/systemd/user', 'systemd --user unit'),
                ('.local/share/dbus-1/services', 'D-Bus session service')):
    p = os.path.join(H, d)
    if os.path.isdir(p):
        for n in sorted(os.listdir(p)): flags.append('%s %s' % (what, os.path.join(d, n)))
p = os.path.join(H, '.config/environment.d')
if os.path.isdir(p):
    for n in sorted(os.listdir(p)):
        if re.search(r'(GSETTINGS_BACKEND|LD_PRELOAD|GIO_MODULE_DIR|PATH=)', rd(os.path.join(p, n))): flags.append('environment.d ' + n)
gc = os.path.join(H, '.gitconfig')
if os.path.exists(gc):
    r = subprocess.run(['git', 'config', '--file', gc, '--get-regexp', r'^(core\.(fsmonitor|hookspath|pager|sshcommand)|safe\.directory|diff\..*\.(textconv|command)|filter\..*)$'],
                       stdout=subprocess.PIPE, env={'PATH': '/usr/bin:/bin'})
    for l in r.stdout.decode().splitlines(): flags.append('gitconfig ' + l)
for f in flags: print('FLAG', f)
print('flags', len(flags)); sys.exit(1 if flags else 0)
