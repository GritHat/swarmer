"""swarmer import, f4_2 model (DESIGN_REVIEW §2; K-001, K-002, must-fix 4). Owner side, stdlib, argv arrays only.

intake: the agent hands over a `git bundle` file in its outbox. The owner opens it with O_NOFOLLOW|O_NONBLOCK, checks the
  open fd (regular file, expected owner uid, one link, size cap), copies the bytes from that fd into an owner scratch dir,
  and only then lets git see the copy: `git bundle verify` + fetch into a fresh owner bare repo whose alternates point at
  the human repo's objects. git never runs inside an agent path; no gitfile, symlink or alternates of the agent is followed.
gate: merge bases must be exactly 1; `git merge-tree --write-tree HEAD tip` (conflict -> refuse); the diff HEAD -> result
  tree is the change the merge brings in; any control path or mode 120000/160000 -> FLAG (needs an owner record through
  H-004, bound to sha256 of the full binary diff); else ADMIT.
apply: commit-tree of exactly the gated tree (parents HEAD, tip) **in the owner scratch repo**, where merge-tree wrote it;
  the human repo then fetches that one commit (so the tree objects travel; REVISION C1), checks commit^{tree} == the gated
  tree, read-tree -m -u, update-ref HEAD new old (CAS).
REVISION (f4_2 round 2): C1 apply on diverged history; C2 control list extended + owner extension; C4 cap on the inflated
  size of the new blobs, checked before the full diff is computed.
"""
import fnmatch
import hashlib, os, stat, subprocess, sys

CAP = 64 * 1024 * 1024
CONTROL_TOP = ('swarmer',)
INFLATE_CAP = 64 * 1024 * 1024  # sum of the sizes of the blobs the merge brings in (C4)
# The control list is an allowlist of KNOWN exec/instruction surfaces (C2), not a closed set: the owner extends it with
# fnmatch patterns (owner config, `extra=`); everything else the agent writes is code the human chooses to run.
CONTROL_ANY_DIR = ('.claude', '.github', '.husky', '.vscode', '.idea', '.devcontainer', '.gitlab', '.circleci')
CONTROL_NAMES = ('.envrc', '.lfsconfig', 'claude.md', 'claude.local.md', 'agents.md', 'preamble.md', '.mcp.json',
                 '.pre-commit-config.yaml', '.pre-commit-hooks.yaml', 'lefthook.yml', 'lefthook.yaml', '.lefthook.yml',
                 '.lefthook.yaml', 'lefthook-local.yml', 'lefthook-local.yaml', '.lefthookrc', '.gitlab-ci.yml',
                 '.tool-versions', '.mise.toml', 'mise.toml', '.direnvrc')


class Refused(Exception):
    pass


def genv(home):
    return {'PATH': '/usr/bin:/bin', 'HOME': home, 'LC_ALL': 'C', 'GIT_CONFIG_GLOBAL': '/dev/null',
            'GIT_CONFIG_NOSYSTEM': '1', 'GIT_ATTR_NOSYSTEM': '1', 'GIT_TERMINAL_PROMPT': '0',
            'GIT_LFS_SKIP_SMUDGE': '1', 'GIT_PAGER': 'cat', 'PAGER': 'cat', 'GIT_NO_REPLACE_OBJECTS': '1',
            'GIT_OPTIONAL_LOCKS': '0'}


HARD = ['-c', 'core.hooksPath=/dev/null', '-c', 'core.fsmonitor=false', '-c', 'transfer.fsckObjects=true',
        '-c', 'fetch.fsckObjects=true', '-c', 'core.pager=cat', '-c', 'diff.external=', '-c', 'core.sshCommand=false']


def git(repo, args, home, check=True, inp=None):
    r = subprocess.run(['git', '-C', repo] + HARD + list(args), env=genv(home), input=inp,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and r.returncode != 0:
        verb = next((x for i, x in enumerate(args) if x != '-c' and (i == 0 or args[i - 1] != '-c')), '?')
        raise Refused('git %s rc %d: %s' % (verb, r.returncode, r.stderr.decode(errors='replace').strip()[:200]))
    return r


def intake(entry, expected_uid, scratch, human_repo, cap=CAP):
    """Returns the tip oid fetched into scratch/repo refs/swarmer-import/tip."""
    try:
        fd = os.open(entry, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError as e:
        raise Refused('open: %s' % os.strerror(e.errno))
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode): raise Refused('not a regular file')
        if st.st_uid != expected_uid: raise Refused('owner uid %d != %d' % (st.st_uid, expected_uid))
        if st.st_nlink != 1: raise Refused('link count %d' % st.st_nlink)
        if st.st_size > cap: raise Refused('size %d over cap' % st.st_size)
        chunks, n = [], 0
        while True:
            b = os.read(fd, 1 << 20)
            if not b: break
            n += len(b)
            if n > cap: raise Refused('grew over cap')
            chunks.append(b)
    finally:
        os.close(fd)
    data = b''.join(chunks)
    if not (data.startswith(b'# v2 git bundle\n') or data.startswith(b'# v3 git bundle\n')):
        raise Refused('not a git bundle')
    os.makedirs(scratch, mode=0o700)
    home = os.path.join(scratch, 'home'); os.mkdir(home, 0o700)
    copy = os.path.join(scratch, 'in.bundle')
    wfd = os.open(copy, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(wfd, 'wb') as f: f.write(data)
    repo = os.path.join(scratch, 'repo')
    r = subprocess.run(['git', 'init', '-q', '--bare', repo], env=genv(home), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode: raise Refused('init failed')
    hobj = git(human_repo, ['rev-parse', '--path-format=absolute', '--git-common-dir'], home).stdout.decode().strip()
    with open(os.path.join(repo, 'objects/info/alternates'), 'w') as f: f.write(os.path.join(hobj, 'objects') + '\n')
    git(repo, ['bundle', 'verify', '-q', copy], home)
    heads = [l.split(b' ', 1) for l in git(repo, ['bundle', 'list-heads', copy], home).stdout.splitlines() if l]
    if len(heads) != 1: raise Refused('bundle must carry exactly one ref, has %d' % len(heads))
    oid = heads[0][0].decode()
    git(repo, ['fetch', '-q', '--no-tags', '--no-recurse-submodules', copy, '+%s:refs/swarmer-import/tip' % heads[0][1].decode()], home)
    if git(repo, ['rev-parse', 'refs/swarmer-import/tip'], home).stdout.decode().strip() != oid:
        raise Refused('tip mismatch')
    return oid


def is_control(path, extra=()):
    parts = path.lower().split('/')
    if parts[0] in CONTROL_TOP: return True
    if any(fnmatch.fnmatchcase(path.lower(), x.lower()) for x in extra): return True
    if any(p in CONTROL_ANY_DIR for p in parts[:-1]): return True
    base = parts[-1]
    return base.startswith('.git') or base in CONTROL_NAMES or '/agents/' in '/' + path.lower() and base.endswith('.md')


def raw_entries(out):
    f = out.split(b'\0'); i = 0; res = []
    while i + 1 < len(f) and f[i]:
        meta = f[i].decode().split(); res.append((meta[0][1:], meta[1], f[i + 1].decode('utf-8', 'surrogateescape'))); i += 2
    return res


def gate(human_repo, scratch, tip, old=False, extra=(), inflate_cap=INFLATE_CAP):
    home = os.path.join(scratch, 'home'); repo = os.path.join(scratch, 'repo')
    head = git(human_repo, ['rev-parse', '--verify', 'HEAD^{commit}'], home).stdout.decode().strip()
    bases = git(repo, ['merge-base', '--all', head, tip], home, check=False).stdout.split()
    if old:  # round-1 C1 gate (same-rule control): diff merge-base..ref
        mb = git(repo, ['merge-base', head, tip], home, check=False).stdout.decode().strip()
        if not mb: raise Refused('no merge base')
        out = git(repo, ['diff', '-z', '--raw', '--no-renames', '--no-ext-diff', '--no-textconv', mb, tip], home).stdout
        ents = raw_entries(out)
        return {'verdict': 'FLAG' if any(is_control(p) for _, _, p in ents) else 'ADMIT', 'flags': [p for _, _, p in ents if is_control(p)]}
    if len(bases) != 1: raise Refused('merge bases %d' % len(bases))
    r = git(repo, ['merge-tree', '--write-tree', '--no-messages', head, tip], home, check=False)
    if r.returncode == 1: raise Refused('conflict')
    if r.returncode != 0: raise Refused('merge-tree rc %d' % r.returncode)
    tree = r.stdout.split()[0].decode()
    out = git(repo, ['diff-tree', '-r', '-z', '--raw', '--no-renames', '--full-index', head, tree], home).stdout
    ents = raw_entries(out)
    new = sorted(set(m.decode().split()[3] for m in out.split(b'\0')[0::2] if m.startswith(b':') and m.decode().split()[1] != '160000'))
    new = [o for o in new if set(o) != {'0'}]
    if new:  # C4: bound what the apply would write, before the full diff is built in memory
        sizes = git(repo, ['cat-file', '--batch-check=%(objectsize)'], home, inp=('\n'.join(new) + '\n').encode()).stdout.split()
        total = sum(int(x) for x in sizes)
        if total > inflate_cap: raise Refused('inflated size %d over cap %d' % (total, inflate_cap))
    flags = sorted(set(p for om, nm, p in ents if is_control(p, extra) or nm in ('120000', '160000') or om in ('120000', '160000')))
    full = git(repo, ['diff-tree', '-r', '-p', '--binary', '--full-index', '--no-renames', '--no-ext-diff', '--no-textconv', head, tree], home).stdout
    return {'verdict': 'FLAG' if flags else 'ADMIT', 'flags': flags, 'head': head, 'tree': tree, 'tip': tip,
            'diff_sha256': hashlib.sha256(full).hexdigest()}


def apply(human_repo, scratch, g, approved_sha256=None):
    if g['verdict'] == 'FLAG' and approved_sha256 != g['diff_sha256']: raise Refused('flagged: owner record needed')
    home = os.path.join(scratch, 'home'); repo = os.path.join(scratch, 'repo')
    if git(human_repo, ['rev-parse', 'HEAD'], home).stdout.decode().strip() != g['head']: raise Refused('HEAD moved since the gate')
    # C1: the merged tree exists only in the scratch repo (merge-tree wrote it there): commit there, then fetch that commit.
    c = git(repo, ['-c', 'user.name=swarmer import', '-c', 'user.email=import@swarmer.invalid', 'commit-tree', g['tree'],
                   '-p', g['head'], '-p', g['tip'], '-m', 'swarmer import ' + g['tip'][:12]], home).stdout.decode().strip()
    git(repo, ['update-ref', 'refs/swarmer-import/merge', c], home)
    git(human_repo, ['fetch', '-q', '--no-tags', '--no-recurse-submodules', repo, '+refs/swarmer-import/merge:refs/swarmer-import/merge'], home)
    if git(human_repo, ['rev-parse', '--verify', c + '^{tree}'], home).stdout.decode().strip() != g['tree']: raise Refused('fetched tree != gated tree')
    git(human_repo, ['read-tree', '-m', '-u', g['head'], c], home)
    git(human_repo, ['update-ref', '-m', 'swarmer import', 'HEAD', c, g['head']], home)
    return c


if __name__ == '__main__':
    a = sys.argv[1:]
    try:
        tip = intake(a[0], int(a[1]), a[2], a[3])
        g = gate(a[3], a[2], tip)
        print(g['verdict'], ' '.join(g['flags']), g['diff_sha256'])
        if g['verdict'] == 'ADMIT' and '--apply' in a: print('applied', apply(a[3], a[2], g))
    except Refused as e:
        print('REFUSE', e); sys.exit(1)
