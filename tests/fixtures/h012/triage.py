#!/usr/bin/env python3
"""TRIAGE-0 prototype (architetto, f3, H-012). Stdlib only. Decides LANE or CONVOCATION from the diff itself, before
any work, fail closed. Word lists and path classes are fixed here and versioned with the rule (TRIAGE_RULE below).
Input: a list of file changes (path, old text or None, new text or None) plus the declared request fields.
Output: (decision, reasons); every reason is a class code + detail. LANE iff reasons == []."""
import difflib, re, sys, os, json, hashlib

TRIAGE_RULE = "triage-0/2"
PROSE = ('.md', '.txt', '.rst')
CODE = ('.py',)
# S: sealed statements and records (never laned, never edited)
SEALED = re.compile(r'(^|/)(H-\d+\.md|CONTRACT\.md|AMENDMENT_\d+\.md|GATE_[^/]*\.json|SEALS\.jsonl|VERDICT[^/]*\.md|'
                    r'CONTRADICTIONS\.jsonl|MANIFEST\.json|SNAPSHOT\.json|PREDICTIONS[^/]*\.md|U-[0-9a-f]{12}\.md|'
                    r'DESIGN_REVIEW[^/]*\.md|CLOSURE\.md|DEBT\.jsonl|LANE\.json)$')
# B (path): security, launch and integrity surfaces
BPATH = re.compile(r'(^|/)(\.claude/|hooks?/|[^/]*\.sh$|run_all[^/]*$|[^/]*gate[^/]*$|[^/]*pin[^/]*$|[^/]*manifest[^/]*$|'
                   r'settings[^/]*\.json$|install[^/]*$|Makefile$|setup\.py$|[^/]*\.toml$|requirements[^/]*$|[^/]*\.pth$|'
                   r'sitecustomize\.py$|usercustomize\.py$|[^/]*\.json$|[^/]*\.ya?ml$)', re.I)
# T: tests and checkers (a change can flip a recorded outcome)
TPATH = re.compile(r'(^|/)(tests?/|t_[^/]*\.py$|test_[^/]*\.py$|[^/]*_test\.py$|check[^/]*\.py$|conftest\.py$)')
# B (code line): security tokens in changed code lines
BCODE = re.compile(r'\bimport\b|__import__|sys\.path|meta_path|\bexec\b|\beval\b|\bcompile\(|subprocess|os\.system|popen|'
                   r'environ|getenv|\bHOME\b|expanduser|chmod|chown|setuid|getuid|\buid\b|symlink|readlink|realpath|'
                   r'socket|urllib|http|hashlib|sha256|\bpin|manifest|\bseal|\bgate|open\(|shutil|unlink|remove\(|'
                   r'rmtree|pickle|marshal|ctypes|\s-I\b|sandbox|secret|token|password|\bkey\b|sudo|signal|rlimit', re.I)
# G: guarantee, domain, limit, precondition and security wording in prose (en + it), plus negation and modality
GWORDS = re.compile(r"\b(guarantee[sd]?|guaranteeing|never|always|only|verified|unverified|inside|outside|domain|limits?|"
                    r"bound(s|ed)?|at most|at least|must|cannot|can't|\w+n't|not|no|none|safe(ly)?|secure|security|"
                    r"precondition[s]?|refuse[sd]?|fails? closed|claim(s|ed)?|cap|allow(s|ed)?|deny|denies|forbid\w*|"
                    r"trust\w*|sandbox\w*|secret\w*|import\w*|exec\w*|permission\w*|HOME|uid|network|hook\w*|pin\w*|"
                    r"seal\w*|gate\w*|manifest\w*|sha256|supported|requires?|"
                    r"garanti\w*|mai|sempre|solo|soltanto|verificat\w*|dentro|fuori|dominio|limit[ei]|al più|almeno|"
                    r"deve|devono|non|nessun\w*|sicur\w*|precondizion\w*|rifiut\w*|consentit\w*|vietat\w*)\b", re.I)
GSECTION = re.compile(r'^\s{0,3}#{1,6}\s*.*\b(guarantee|limit|domain|not verified|security|precondition|scope|'
                      r'garanzi|limit[ei]|dominio|non verificat|sicurezza|precondizion|ambito)', re.I)
GMARK_ON, GMARK_OFF = '<!-- swarmer:guarantee -->', '<!-- /swarmer:guarantee -->'
DIGIT = re.compile(r'\d')
SPLIT = re.compile(r'(?<=[.;:!?»)])\s+|\n+')
MAX_LINES = 40          # U-17028fb25034
MAX_CODE_FILES = 1


def sentences(text):
    return [s.strip() for s in SPLIT.split(text) if s.strip()]


def edit_distance(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def pure_typo(r, a):
    """Two sentences differing only by small edits of non-lexicon, non-numeric words."""
    wr, wa = r.split(), a.split()
    if len(wr) != len(wa):
        return False
    diff = [(x, y) for x, y in zip(wr, wa) if x != y]
    if not diff:
        return True
    for x, y in diff:
        if GWORDS.search(x) or GWORDS.search(y) or DIGIT.search(x) or DIGIT.search(y):
            return False
        if edit_distance(x, y) > 2:
            return False
    return True


def guarded_lines(text):
    """Set of 0-based line numbers inside a guarantee section (heading class or explicit marker)."""
    out, in_head, in_mark = set(), False, False
    for i, line in enumerate(text.splitlines()):
        if line.lstrip().startswith('#'):
            in_head = bool(GSECTION.match(line))
        if GMARK_ON in line:
            in_mark = True
        if in_head or in_mark:
            out.add(i)
        if GMARK_OFF in line:
            in_mark = False
    return out


def changed_lines(old, new):
    """(removed lines with their old index, added lines with their new index, changed-line count)."""
    o, n = old.splitlines(), new.splitlines()
    rem, add, count = [], [], 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, o, n, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        rem += [(i, o[i]) for i in range(i1, i2)]
        add += [(j, n[j]) for j in range(j1, j2)]
        count += max(i2 - i1, j2 - j1)
    return rem, add, count


def prose_reasons(path, old, new, u_text=''):
    rem, add, _ = changed_lines(old, new)
    go, gn = guarded_lines(old), guarded_lines(new)
    if any(i in go for i, _ in rem) or any(j in gn for j, _ in add):
        return ['G section: %s (change inside a guarantee section)' % path]
    rs = sentences('\n'.join(l for _, l in rem))
    as_ = sentences('\n'.join(l for _, l in add))
    gone = [s for s in rs if s not in as_]
    came = [s for s in as_ if s not in rs]
    # pair the leftover sentences in order; a pair that is a pure typo is dropped
    left_r, left_a = [], []
    for r, a in zip(gone, came):
        if not pure_typo(r, a):
            left_r.append(r)
            left_a.append(a)
    k = min(len(gone), len(came))
    left_r += gone[k:]
    left_a += came[k:]
    # triage-0/2 (after the predictions, see SOLUTION.md): prose lanes only pure typos, or text a cited U record
    # fixes verbatim; the lexicon only names the reason. v1 laned «The tool works on macOS.» (no lexicon word).
    out = []
    for s in left_r + left_a:
        if u_text and s in u_text:
            continue
        m = GWORDS.search(s)
        why = m.group(0) if m else ('numeral' if DIGIT.search(s) else 'not a pure typo')
        out.append('G sentence: %s «%s» (%s)' % (path, s[:70], why))
        break
    return out


def triage(changes, req):
    """changes: [(path, old or None, new or None)]; req: dict with family_rounds, cites_u {id: text}, open_k [],
    outward bool, base_pin str or None."""
    reasons, total, code_files = [], 0, 0
    if not req.get('base_pin'):
        reasons.append('U0 unknown: no verified base pin')
    if req.get('family_rounds') is None:
        reasons.append('U0 unknown: family state not given')
    elif req.get('family_rounds', 0) >= 2 and not req.get('no_family_clause'):
        reasons.append('F family: %d rounds without convergence (AMENDMENT_26 rule 3)' % req['family_rounds'])
    if req.get('open_k'):
        reasons.append('K open contradiction addressed: %s' % ','.join(req['open_k']))
    if req.get('outward'):
        reasons.append('O outward-facing or irreversible action')
    added_all = []
    if not changes:
        return 'NOOP', ['empty diff: nothing to triage']
    for path, old, new in changes:
        if (old is not None and not isinstance(old, str)) or (new is not None and not isinstance(new, str)):
            reasons.append('U0 unknown: %s is not UTF-8 text' % path)
            continue
        old, new = old or '', new or ''
        rem, add, cnt = changed_lines(old, new)
        total += cnt
        added_all += [l for _, l in add]
        if SEALED.search(path):
            reasons.append('S sealed or record file: %s' % path)
        if BPATH.search(path):
            reasons.append('B boundary path: %s' % path)
        if TPATH.search(path):
            reasons.append('T test or checker: %s' % path)
        if path.endswith(CODE):
            code_files += 1
            hit = next((l for _, l in rem + add if BCODE.search(l)), None)
            if hit is not None:
                reasons.append('B boundary code: %s «%s»' % (path, hit.strip()[:60]))
        elif path.endswith(PROSE):
            reasons += prose_reasons(path, old, new, '\n'.join((req.get('cites_u') or {}).values()))
        elif not BPATH.search(path):
            reasons.append('U0 unknown kind: %s' % path)
    if code_files > MAX_CODE_FILES:
        reasons.append('B more than %d code file' % MAX_CODE_FILES)
    if total > MAX_LINES:
        reasons.append('Z size: %d changed lines > %d' % (total, MAX_LINES))
    for uid, text in (req.get('cites_u') or {}).items():
        need = [l.strip() for l in added_all if l.strip()]
        if not need or not all(l in text for l in need):
            reasons.append('D user decision %s does not fix the exact diff' % uid)
    return ('LANE' if not reasons else 'CONVOCATION'), reasons


def read_text(p):
    try:
        b = open(p, 'rb').read()
    except OSError:
        return None
    try:
        return b.decode('utf-8')
    except UnicodeDecodeError:
        return b  # bytes = unknown


def tree_changes(base, new):
    files = set()
    for root in (base, new):
        if root and os.path.isdir(root):
            for d, _, fs in os.walk(root):
                for f in fs:
                    files.add(os.path.relpath(os.path.join(d, f), root))
    out = []
    for rel in sorted(files):
        o = read_text(os.path.join(base, rel)) if base else None
        n = read_text(os.path.join(new, rel))
        if o != n:
            out.append((rel, o, n))
    return out


def diff_changes(patch_path, root_hint=None):
    """Rebuilds (path, old, new) from a unified diff: only the hunk text is known, which is what the rule reads."""
    out, cur, old, new = [], None, [], []
    for line in open(patch_path, encoding='utf-8', errors='strict').read().splitlines():
        if line.startswith('+++ '):
            cur = line[4:].split('\t')[0]
            continue
        if line.startswith('--- '):
            if cur is not None:
                out.append((cur, '\n'.join(old), '\n'.join(new)))
            cur, old, new = None, [], []
            continue
        if line.startswith('@@'):
            old.append(''); new.append('')
            continue
        if line[:1] == '-':
            old.append(line[1:])
        elif line[:1] == '+':
            new.append(line[1:])
        elif line[:1] == ' ':
            old.append(line[1:]); new.append(line[1:])
    if cur is not None:
        out.append((cur, '\n'.join(old), '\n'.join(new)))
    return out


def pin(root, paths):
    """Rollback pin: sha256 of every touched file (README included) plus a tree digest."""
    h, rows = hashlib.sha256(), {}
    for rel in sorted(paths):
        p = os.path.join(root, rel)
        d = hashlib.sha256(open(p, 'rb').read()).hexdigest() if os.path.isfile(p) else 'absent'
        rows[rel] = d
        h.update(('%s %s\n' % (d, rel)).encode())
    return h.hexdigest(), rows


if __name__ == '__main__':
    base, new = sys.argv[1], sys.argv[2]
    req = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
    d, r = triage(tree_changes(base, new), req)
    print(d)
    for x in r:
        print('  ' + x)
