"""Ancestor walk (f4 revision, D6/I2): every component from ANCHOR down to PATH must be a real directory (no symlink),
owned by root or HUMAN_UID, and not group- or other-writable (sticky does not excuse it). Real setup: ANCHOR='/'.
Usage: ancestors.py ANCHOR PATH HUMAN_UID -> rc 1 and REFUSE line, else OK."""
import os, stat, sys
def check(anchor, path, human):
    rel = os.path.relpath(path, anchor)
    if rel.startswith('..'): return 'path outside anchor'
    p = anchor
    for c in [anchor] + [os.path.join(anchor, *rel.split('/')[:i + 1]) for i in range(len(rel.split('/')))] if rel != '.' else [anchor]:
        st = os.lstat(c)
        if stat.S_ISLNK(st.st_mode): return 'symlink component: ' + c
        if not stat.S_ISDIR(st.st_mode) and c != path: return 'not a directory: ' + c
        if st.st_uid not in (0, human): return 'foreign owner %d: %s' % (st.st_uid, c)
        if st.st_mode & 0o022: return 'group/other writable %o: %s' % (stat.S_IMODE(st.st_mode), c)
    return None
def naive(anchor, path, human):   # same-rule control: checks the leaf only
    st = os.lstat(path)
    return ('group/other writable: ' + path) if st.st_mode & 0o022 else None
if __name__ == '__main__':
    fn = naive if os.environ.get('ANCESTORS_NAIVE') else check
    r = fn(sys.argv[1], sys.argv[2], int(sys.argv[3]))
    print('REFUSE ' + r if r else 'OK'); sys.exit(1 if r else 0)
