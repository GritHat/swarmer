"""propolis codec: optimized-at-source records (G-6, gap-5 §2/§6/§7, the requirements §2.3), revised in f4.

A codec is admitted only (a) for a record type whose decision is FEASIBLE (script-read, no model reader, no writer-side
O certificate needed), (b) registered in registry/codecs.tsv (`tag ⇥ version ⇥ decoder_sha256 ⇥ record_type`,
SHARED_FORMATS §10) with the sha256 of its decoder (content-addressed; decoders are never edited, a higher version for
the same record type supersedes and only the newest encodes), (c) passing the admission lint, (d) canonical:
dec(enc(x)) == x byte for byte AND enc(dec(c)) == c, at encode AND at every expand (f3 D4), (e) convenient:
len(enc) < len(raw) (f3 A12), never on an empty or a sealed file, (f) the tag and decoder sha12 are in line 1.
Trust boundary (f3 D5/A11): the admission lint is a denylist, NOT a sandbox. R1 (the decoder sha256 against the
registry) guards against accidental edits only; whoever can write `extensions/propolis/` can run code anyway.
Every codec failure at expand is exit 4 INTEGRITY, never a traceback.
f4 round 2: a codec with `digest_of` (us3 on) carries the sha256 of the original, computed here and compared at every
expand (D-11: integrity, not only canonicality); the CLI requires TYPE, checks it against the file name, and takes the
sealed set from every SEALS.jsonl under the state folder (D-12, R3 and R5 enforced from the CLI).
P1.2 round 2 (N10, K-001): the admission lint is an allow-list on top of the denylist (imports: `import json` only, no
alias, no `from`; `json` only as `json.loads`/`json.dumps`; attributes only from SAFE_ATTRS; a name read is bound in the
decoder or is in SAFE_BUILTINS), so `json.codecs.sys.modules[...]` and frame attributes are refused; a registry tag must
match TAG_RX and stay a file name, so a row cannot load a decoder outside codecs/. Still not a sandbox (see above).
P1.2 round 2 revision (counterchecks A1-A5): every AST node type is in SAFE_NODES (no `match`, class, lambda, global or
nonlocal: A1's class-pattern route to __globals__); the module body is only a docstring, `import json`, plain name
assignments and defs, so every module binding runs before decode; a free name is resolved by scope with symtable, not
by «bound somewhere» (A2); `type` only as `type(x) is/is not T`; load runs exactly the bytes it checked, read once with
no symlink followed and no bytecode cache read or written (A3, A4); a duplicate registry tag is refused (A5); expand turns
any codec failure, SystemExit included, into Integrity (A2).
P1.3 (K-007, V2-c): (1) a decoder never binds a builtin name (BUILTIN_NAMES, the union over Python 3.10-3.14, checked on
the AST, so the verdict does not depend on the interpreter's symtable): `print = print`, a comprehension, loop, parameter
or def named after a builtin, and import-as are refused; global, nonlocal, walrus, del and augmented assignment are not in
SAFE_NODES. (2) The codec module runs with `__builtins__` = SAFE_BUILTINS plus an `__import__` that gives json only, so a
name outside SAFE_BUILTINS is a NameError even if the lint missed a route; a load failure is R6 (rc 1), never a traceback.
(3) expand is bounded: the decoder runs in a child interpreter (`-I -B`) with a CPU and an address-space limit, a wall-time
limit and an output cap; past any bound expand raises Integrity (exit 4): refuse beats serve. encode turns any codec
failure into ValueError (rc 1). The codecs/ folder itself may not be a symlink. Still not a sandbox."""
import ast, hashlib, importlib.machinery, importlib.util, json, os, re, stat, subprocess, symtable, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODECS = HERE / "codecs"
REGISTRY = HERE / "registry" / "codecs.tsv"
DECISIONS = {
    "usage.jsonl": ("feasible", "script-read only; storage only, 0 tokens read: shipped off by default (P3 principle)"),
    "engine-json": ("feasible", "GATE/SNAPSHOT/MANIFEST/OUTCOME: engine-read only; minify L; storage only"),
    "SEALS.jsonl": ("measure", "read by convene/jury/crossroads: needs a format version and a measurement"),
    "crossroads-record": ("measure", "xr1 L -5.2 % cl100k, 0 output tokens saved; needs a crossroads format version + reader O"),
    "jury-vote": ("measure", "vt1 L -0.16 % cl100k; needs a jury format version decided by jury (R4)"),
    "predictions": ("never", "agent-written prose: terse rewriting is U"),
    "deliverable": ("never", "agent-read prose; at source only with a writer-side O certificate (the requirements §2.3)"),
    "sealed": ("never", "R5: a sealed file is never re-encoded"),
}
ALLOWED_IMPORTS = {"json"}
JSON_ATTRS = frozenset(("loads", "dumps"))
# N10 (P1.2 round 2): what a decoder may reach. Attributes: str/bytes/list/dict methods the codecs use, plus json's two
# functions; names read: the decoder's own bindings plus these builtins. Widen only by a reviewed edit of these lines.
SAFE_ATTRS = frozenset("append count decode encode endswith extend get index items join keys loads dumps lstrip pop "
                       "replace rstrip split splitlines startswith strip values".split())
SAFE_BUILTINS = frozenset("abs all any bool bytes chr dict enumerate float frozenset int isinstance len list map max min "
                          "ord range reversed set sorted str sum tuple type zip Exception IndexError KeyError TypeError "
                          "ValueError".split())
TAG_RX = re.compile(r"[a-z0-9]+")
# A1 (revision): the node types a decoder may use, the union of what us1-us3 use. Widen only by a reviewed edit.
SAFE_NODES = frozenset("Add And Assign Attribute BinOp BoolOp Call Compare Constant DictComp Eq Expr For FormattedValue "
                       "FunctionDef GeneratorExp GtE If IfExp Import Is IsNot JoinedStr List ListComp Load Lt Module Name "
                       "Not NotEq NotIn Or Raise Return SetComp Slice Store Subscript Tuple USub UnaryOp alias arg arguments "
                       "comprehension keyword".split())
FORBIDDEN_NAMES = {"open", "exec", "eval", "__import__", "compile", "input", "getattr", "setattr", "delattr", "globals",
                   "vars", "locals", "breakpoint", "memoryview", "type.__subclasses__"}
# K-007 (P1.3): every builtin name of Python 3.10-3.14 (the union, dunders aside: those are refused anyway). A decoder may
# not bind any of them, so a name a decoder reads is either its own or a real builtin, and SAFE_BUILTINS decides which.
BUILTIN_NAMES = frozenset("""
ArithmeticError AssertionError AttributeError BaseException BaseExceptionGroup BlockingIOError BrokenPipeError
BufferError BytesWarning ChildProcessError ConnectionAbortedError ConnectionError ConnectionRefusedError
ConnectionResetError DeprecationWarning EOFError Ellipsis EncodingWarning EnvironmentError Exception
ExceptionGroup False FileExistsError FileNotFoundError FloatingPointError FutureWarning GeneratorExit IOError
ImportError ImportWarning IndentationError IndexError InterruptedError IsADirectoryError KeyError
KeyboardInterrupt LookupError MemoryError ModuleNotFoundError NameError None NotADirectoryError NotImplemented
NotImplementedError OSError OverflowError PendingDeprecationWarning PermissionError ProcessLookupError
PythonFinalizationError RecursionError ReferenceError ResourceWarning RuntimeError RuntimeWarning
StopAsyncIteration StopIteration SyntaxError SyntaxWarning SystemError SystemExit TabError TimeoutError True
TypeError UnboundLocalError UnicodeDecodeError UnicodeEncodeError UnicodeError UnicodeTranslateError
UnicodeWarning UserWarning ValueError Warning ZeroDivisionError _IncompleteInputError abs aiter all anext any
ascii bin bool breakpoint bytearray bytes callable chr classmethod compile complex copyright credits delattr
dict dir divmod enumerate eval exec exit filter float format frozenset getattr globals hasattr hash help hex
id input int isinstance issubclass iter len license list locals map max memoryview min next object oct open
ord pow print property quit range repr reversed round set setattr slice sorted staticmethod str sum super
tuple type vars zip""".split()) | SAFE_BUILTINS
# K-007 (P1.3): the codec module's own builtins: SAFE_BUILTINS and nothing else (plus a json-only __import__, below)
_SAFE_OBJS = (abs, all, any, bool, bytes, chr, dict, enumerate, float, frozenset, int, isinstance, len, list, map, max, min,
              ord, range, reversed, set, sorted, str, sum, tuple, type, zip, Exception, IndexError, KeyError, TypeError,
              ValueError)
assert {o.__name__ for o in _SAFE_OBJS} == SAFE_BUILTINS
# V2-c (P1.3): the bounds of one expand. Past any of them expand refuses (Integrity, exit 4)
EXPAND_SECONDS = 5                 # CPU seconds of the child, and (plus 5 s of start-up) its wall time
EXPAND_MAX_OUT = 64 << 20          # bytes of expanded output
EXPAND_MEMORY = 1 << 30            # the child's address space
EXPAND_ERR_CAP = 4096              # bytes of the child's stderr the parent keeps (f4_3 countercheck A3)


class Integrity(Exception):
    pass


def sha(b): return hashlib.sha256(b).hexdigest()


def registry(path=REGISTRY):
    out = {}
    for l in Path(path).read_text(encoding="utf-8").split("\n"):
        if l and not l.startswith("#"):
            tag, ver, dsha, rtype = l.split("\t")
            if not TAG_RX.fullmatch(tag):
                raise ValueError(f"R4: registry tag {tag[:40]!r} is not [a-z0-9]+ (K-001)")
            if tag in out:
                raise ValueError(f"R4: registry tag {tag!r} appears twice (A5: a row cannot relabel a codec)")
            out[tag] = {"version": int(ver), "sha256": dsha, "type": rtype}
    return out


def newest(rtype, reg):
    c = [(v["version"], t) for t, v in reg.items() if v["type"] == rtype]
    return max(c)[1] if c else None


def _free_names(src: bytes):
    """A2 (revision): the names a decoder reads that no scope of it binds, resolved as Python resolves them (symtable):
    a name bound in another function does not count. The module body holds only unconditional bindings (see
    _module_body), so a module-level binding has always run when decode runs"""
    top = symtable.symtable(importlib.util.decode_source(src), "<codec>", "exec")
    mod = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}
    out = set()

    def walk(t):
        for s in t.get_symbols():
            n = s.get_name()
            if s.is_referenced() and n not in mod and (s.is_global() if t is not top else
                                                       not (s.is_assigned() or s.is_imported() or s.is_namespace())):
                out.add(n)
        for ch in t.get_children():
            walk(ch)
    walk(top)
    return out


def _module_body(tree):
    """the module body: a docstring, `import json`, assignments to plain names, defs; nothing conditional"""
    bad = []
    for i, s in enumerate(tree.body):
        ok = (isinstance(s, (ast.Import, ast.FunctionDef))
              or isinstance(s, ast.Assign) and all(isinstance(t, ast.Name) for t in s.targets)
              or i == 0 and isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str))
        if not ok:
            bad.append(f"module statement {type(s).__name__} at line {s.lineno} (only docstring, import, name = …, def)")
    return bad


def _bound_names(tree):
    """K-007 (P1.3): every name the source binds, read on the AST (the same on every interpreter): assignment, loop and
    comprehension targets, del, walrus, parameters, def/class names, import names and aliases, global/nonlocal names,
    except-as and match captures"""
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
            out.add(n.id)
        elif isinstance(n, ast.arg):
            out.add(n.arg)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
        elif isinstance(n, ast.alias):
            out.add((n.asname or n.name).split(".")[0])
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            out.update(n.names)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            out.add(n.name)
        elif type(n).__name__ in ("MatchAs", "MatchStar") and getattr(n, "name", None):
            out.add(n.name)
        elif type(n).__name__ == "MatchMapping" and getattr(n, "rest", None):
            out.add(n.rest)
    return out


def admission_lint(src: bytes):
    """R6: imports only from ALLOWED_IMPORTS; no forbidden name; no dunder name or attribute (f3 A11). P1.2 round 2 (N10):
    `import json` only (no alias, no `from`); `json` read only as json.loads/json.dumps; every attribute in SAFE_ATTRS;
    every name read bound by the decoder or in SAFE_BUILTINS. Revision (A1, A2): every node type in SAFE_NODES; the module
    body unconditional; free names by scope; `type` only as `type(x) is/is not T`"""
    bad = []
    tree = ast.parse(src)
    bad += sorted({f"node {type(n).__name__} (not in SAFE_NODES)" for n in ast.walk(tree) if type(n).__name__ not in SAFE_NODES})
    bad += sorted(f"binds builtin name {x} (K-007)" for x in _bound_names(tree) & BUILTIN_NAMES)
    if bad:
        return bad
    bad += _module_body(tree)
    try:
        bad += [f"name {x} (free: not bound in its scope, not in SAFE_BUILTINS)"
                for x in sorted(_free_names(src) - SAFE_BUILTINS - {"json"})]
    except (SyntaxError, ValueError, UnicodeDecodeError) as e:
        bad.append(f"symtable: {type(e).__name__}")
    parent = {id(ch): n for n in ast.walk(tree) for ch in ast.iter_child_nodes(n)}
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and n.id == "type":
            call, cmp_ = parent.get(id(n)), None
            if isinstance(call, ast.Call) and call.func is n:
                cmp_ = parent.get(id(call))
            if not (isinstance(call, ast.Call) and call.func is n and len(call.args) == 1 and not call.keywords
                    and isinstance(cmp_, ast.Compare) and all(isinstance(o, (ast.Is, ast.IsNot)) for o in cmp_.ops)):
                bad.append(f"type used other than as type(x) is/is not T (line {n.lineno})")
    json_ok = {id(n.value) for n in ast.walk(tree)
               if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "json" and n.attr in JSON_ATTRS}
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]
            bad += [f"import {m}" for m in mods if m.split(".")[0] not in ALLOWED_IMPORTS]
            if isinstance(n, ast.ImportFrom):
                bad.append(f"from {n.module or '.'} import (only `import json`)")
            else:
                bad += [f"import {a.name} (only `import json`)" for a in n.names if a.name != "json" or a.asname]
        if isinstance(n, ast.Name) and (n.id in FORBIDDEN_NAMES or n.id.startswith("__")):
            bad.append(f"name {n.id}")
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            if n.id == "json" and id(n) not in json_ok:
                bad.append("json used other than as json.loads/json.dumps")
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id == "json":
            bad.append("json rebound")
        if isinstance(n, ast.Attribute) and (n.attr in FORBIDDEN_NAMES or n.attr.startswith("__")):
            bad.append(f"attribute {n.attr}")
        if isinstance(n, ast.Attribute) and n.attr not in SAFE_ATTRS:
            bad.append(f"attribute {n.attr} (not in SAFE_ATTRS)")
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.startswith("__") and n.value != "__main__":
            bad.append(f"dunder string {n.value}")
    return bad


class _Checked(importlib.machinery.SourceFileLoader):
    """A3 (revision): the loader runs exactly the bytes load checked (sha256 and lint). No bytecode cache is read or
    written: path_stats fails, so SourceLoader.get_code neither reads codecs/__pycache__ nor caches; get_data serves the
    checked bytes and nothing else, so the file is not read a second time"""
    def __init__(self, name, path, src):
        super().__init__(name, path)
        self._src = src

    def path_stats(self, path):
        raise OSError("propolis codecs: no bytecode cache")

    def get_data(self, path):
        if path == self.path:
            return self._src
        raise OSError("propolis codecs: only the checked source is read")

    def set_data(self, *a, **k):
        pass


def load(tag, reg=None, folder=CODECS):
    reg = reg if reg is not None else registry()
    if not isinstance(tag, str) or not TAG_RX.fullmatch(tag):
        raise PermissionError(f"R4: codec tag {str(tag)[:40]!r} is not [a-z0-9]+ (K-001: a tag is a file name in codecs/)")
    if tag not in reg:
        raise PermissionError(f"R4: codec «{tag}» is not in the registry (no per-agent dialects)")
    if os.path.islink(folder):                                     # V2 r3 (P1.3): a symlinked codecs/ is refused
        raise PermissionError("R4: the codecs folder is a symlink (V2 r3)")
    p = Path(folder) / f"{tag}.py"
    if os.path.islink(p):                                         # A4: a symlinked codec is refused, not followed
        raise PermissionError(f"R4: codecs/{tag}.py is a symlink (A4)")
    fd = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise PermissionError(f"R4: codecs/{tag}.py is not a regular file (A4)")
        with os.fdopen(os.dup(fd), "rb") as f:
            src = f.read()
    finally:
        os.close(fd)
    if sha(src) != reg[tag]["sha256"]:
        raise PermissionError(f"R1: decoder {tag} sha256 {sha(src)[:12]} != registry {reg[tag]['sha256'][:12]}")
    bad = admission_lint(src)
    if bad:
        raise PermissionError(f"R6: decoder {tag} fails the admission lint: {', '.join(bad)}")
    spec = importlib.util.spec_from_file_location(f"propolis_codec_{tag}", p, loader=_Checked(f"propolis_codec_{tag}", str(p), src))
    m = importlib.util.module_from_spec(spec)
    m.__dict__["__builtins__"] = _codec_builtins()                 # K-007: only SAFE_BUILTINS reachable by name
    try:
        spec.loader.exec_module(m)
    except KeyboardInterrupt:
        raise
    except BaseException as e:                                     # f4_2 nit: a load failure is R6 (rc 1), not INTERNAL
        raise PermissionError(f"R6: decoder {tag} failed to load: {type(e).__name__}: {str(e)[:80]}") from None
    return m, sha(src)[:12]


def _json_only_import(name, g=None, l=None, fromlist=(), level=0):
    if name != "json" or level or fromlist:
        raise ImportError(f"propolis codecs: only `import json` ({name!r} refused)")
    return json


def _codec_builtins():
    """K-007 (P1.3): the builtins a codec module sees: SAFE_BUILTINS and an __import__ that gives json only"""
    d = {o.__name__: o for o in _SAFE_OBJS}
    d["__import__"] = _json_only_import
    return d


def encode(rtype, raw: bytes, sealed=frozenset(), path="", reg=None, folder=CODECS):
    if path and path in sealed:
        raise PermissionError(f"R5: {path} is sealed: never re-encoded")
    dec = DECISIONS.get(rtype, ("never", "unknown type"))
    if dec[0] != "feasible":
        raise PermissionError(f"R3: record type {rtype} is «{dec[0]}»: {dec[1]}")
    if not raw:
        raise ValueError("R2: an empty input is not encoded")
    reg = reg if reg is not None else registry()
    tag = newest(rtype, reg)
    if tag is None:
        raise PermissionError(f"R4: no codec registered for {rtype}")
    m, s12 = load(tag, reg, folder)
    try:
        enc = m.encode(raw, s12, sha(raw)) if hasattr(m, "digest_of") else m.encode(raw, s12)
        back = m.decode(enc)
        again = m.encode(back, s12, sha(raw)) if hasattr(m, "digest_of") else m.encode(back, s12)
    except KeyboardInterrupt:
        raise
    except BaseException as e:                     # f4_2 nit: a codec failure at encode is R2 (rc 1), not a traceback
        raise ValueError(f"R2: codec {tag} failed at encode: {type(e).__name__}: {str(e)[:80]}") from None
    if back != raw:
        raise ValueError(f"R2: dec(enc(x)) != x for {path or rtype}: kept verbatim")
    if again != enc:
        raise ValueError("R2: enc(dec(c)) != c: a second form")
    if len(enc) >= len(raw):
        raise ValueError(f"R8: not convenient ({len(enc)} B >= {len(raw)} B): kept verbatim")
    return enc


def _expand_here(enc: bytes, reg=None, folder=CODECS, max_out=EXPAND_MAX_OUT) -> bytes:
    """R7 in this process (the child's half of expand): the expansion, re-checked canonical (enc(dec(c)) == c) and at most
    max_out bytes, else Integrity"""
    try:
        head = enc.split(b"\n", 1)[0].decode("utf-8")
        if not head.startswith("#") or len(head.split()) != 2:
            raise Integrity("R1: no codec tag in the first line")
        tag, s12 = head[1:].split()
        m, have = load(tag, reg, folder)
        if have != s12:
            raise Integrity(f"R1: file names decoder {s12}, registry has {have}")
        raw = m.decode(enc)
        if not isinstance(raw, bytes) or len(raw) > max_out:
            raise Integrity(f"R9: the expansion is not bytes or exceeds {max_out} B: refused (V2-c)")
        if hasattr(m, "digest_of"):
            if sha(raw) != m.digest_of(enc):
                raise Integrity("R2: the decoded bytes do not have the recorded sha256: refused")
            if m.encode(raw, s12, sha(raw)) != enc:
                raise Integrity("R2: the encoded file is not canonical (enc(dec(c)) != c): refused")
        elif m.encode(raw, s12) != enc:
            raise Integrity("R2: the encoded file is not canonical (enc(dec(c)) != c): refused")
        return raw
    except (Integrity, KeyboardInterrupt):
        raise
    except BaseException as e:                     # A2: SystemExit/GeneratorExit from a codec is a failure, never rc 0
        try:                                       # A3 (f4_3): a codec's message is cut, its size is never the reader's
            msg = str(e)[:200]
        except BaseException:
            msg = "?"
        raise Integrity(f"{type(e).__name__}: {msg}") from None


def _feed(f, data):
    """write data to the child's stdin and close it (a thread of expand); a child that exits early is not an error here"""
    try:
        f.write(data)
    except (OSError, ValueError):
        pass
    finally:
        try:
            f.close()
        except (OSError, ValueError):
            pass


def _drain(f, cap, box):
    """read f to its end (a thread of expand), keep at most cap bytes and count all of them: box = [kept, count]. The
    parent's memory for a child's stream is at most cap, whatever the child writes (f4_3 countercheck A3)"""
    kept, n = [], 0
    try:
        while True:
            b = f.read1(65536)
            if not b:
                break
            if n < cap:
                kept.append(b[:cap - n])
            n += len(b)
    except (OSError, ValueError):
        pass
    finally:
        box[:] = [b"".join(kept), n]


def expand(enc: bytes, reg=None, folder=CODECS, seconds=EXPAND_SECONDS, max_out=EXPAND_MAX_OUT) -> bytes:
    """R7 and V2-c (P1.3): every reader gets the expansion, re-checked canonical, else Integrity (exit 4). The decoder runs
    in a child interpreter (this file, `-I -B`, `--expand-child`) under RLIMIT_CPU = seconds and RLIMIT_AS = EXPAND_MEMORY,
    a wall limit of seconds + 5 and an output cap of max_out bytes; a decoder past any bound, killed or failing is
    Integrity: refuse beats serve. The child gets the registry and the folder from the parent, so it checks what the
    parent would"""
    try:
        reg = reg if reg is not None else registry()
        hdr = json.dumps({"reg": reg, "folder": str(folder), "max_out": int(max_out)}).encode("utf-8")
        if not sys.executable:
            raise Integrity("R9: no interpreter to run the bounded decoder")
        p = subprocess.Popen([sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--expand-child", str(int(seconds)),
                              str(EXPAND_MEMORY)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except Integrity:
        raise
    except Exception as e:
        raise Integrity(f"R9: the bounded decoder could not start: {type(e).__name__}") from None
    boxes = ([], [])
    ts = [threading.Thread(target=_feed, args=(p.stdin, hdr + b"\n" + enc), daemon=True),
          threading.Thread(target=_drain, args=(p.stdout, int(max_out), boxes[0]), daemon=True),
          threading.Thread(target=_drain, args=(p.stderr, EXPAND_ERR_CAP, boxes[1]), daemon=True)]
    end = time.monotonic() + int(seconds) + 5
    late = False
    try:
        for t in ts:
            t.start()
        for t in ts:
            t.join(max(0.0, end - time.monotonic()))
        late = any(t.is_alive() for t in ts)
        if not late:
            try:
                p.wait(max(0.0, end - time.monotonic()))
            except subprocess.TimeoutExpired:
                late = True
    except BaseException:
        p.kill(); p.wait()
        raise
    if late:
        p.kill(); p.wait()
        for t in ts:
            t.join(5)
        raise Integrity(f"R9: the decoder exceeded {int(seconds) + 5} s of wall time: refused (V2-c)")
    (out, nout), (err, _) = boxes
    if p.returncode != 0:
        why = err.decode("utf-8", "replace").strip().split("\n")[-1][:200] if err.strip() else ""
        if p.returncode < 0:
            why = f"stopped by signal {-p.returncode} (CPU {int(seconds)} s or memory bound) {why}".strip()
        raise Integrity(f"R9: {why or f'decoder child rc {p.returncode}'}")
    if nout > max_out:
        raise Integrity(f"R9: the expansion exceeds {max_out} B: refused (V2-c)")
    return out


def _expand_child(argv):
    """the child half of expand: set the bounds on itself, then _expand_here on stdin (a JSON header line, then the file)"""
    try:
        import resource
        cpu, mem = int(argv[0]), int(argv[1])
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
    except (ImportError, IndexError, ValueError, OSError) as e:
        print(f"INTEGRITY R9: the bounds could not be set ({type(e).__name__}): refused", file=sys.stderr)
        return 4
    try:
        data = sys.stdin.buffer.read()
        hdr, enc = data.split(b"\n", 1)
        h = json.loads(hdr)
        out = _expand_here(enc, h["reg"], Path(h["folder"]), int(h["max_out"]))
    except Integrity as e:
        print(f"INTEGRITY {str(e)[:400]}", file=sys.stderr); return 4
    except BaseException as e:
        print(f"INTEGRITY {type(e).__name__}", file=sys.stderr); return 4
    sys.stdout.buffer.write(out)
    return 0


NAME_RULES = {"usage.jsonl": r"usage\.jsonl", "SEALS.jsonl": r"SEALS\.jsonl",
              "engine-json": r"(GATE_.*|SNAPSHOT|MANIFEST|OUTCOME_.*)\.json"}


def sealed_set(state):
    """D-12: every file named in a SEALS.jsonl under the state folder (resolved paths); R5 never re-encodes them"""
    out = set()
    for dp, dn, fn in os.walk(state):
        dn[:] = [d for d in dn if not d.startswith(".")]
        if "SEALS.jsonl" in fn:
            with open(os.path.join(dp, "SEALS.jsonl"), "rb") as f:
                for l in f:
                    try: v = json.loads(l).get("file")
                    except (ValueError, AttributeError): continue
                    if isinstance(v, str):
                        out.add(os.path.realpath(v if os.path.isabs(v) else os.path.join(dp, v)))
            out.add(os.path.realpath(os.path.join(dp, "SEALS.jsonl")))
    return frozenset(out)


def cli(rest, state=None):
    op = rest[0] if rest else "check"
    try:
        if op == "check":                          # in-process, like encode: writer-side, not bounded (f4_3 A6, declared)
            reg = registry()
            for tag in reg:
                load(tag, reg)
            print(f"codecs {len(reg)} admitted; decisions: " + ", ".join(f"{k}={v[0]}" for k, v in DECISIONS.items()))
            return 0
        if op not in ("encode", "expand") or len(rest) < 2:
            print("USAGE codec check | encode FILE TYPE | expand FILE", file=sys.stderr); return 2
        if op == "encode":
            if len(rest) < 3:
                print("USAGE codec encode FILE TYPE: the record type is required (D-12)", file=sys.stderr); return 2
            rtype = rest[2]
            if rtype not in DECISIONS:
                print(f"USAGE unknown record type {rtype}", file=sys.stderr); return 2
            if rtype in NAME_RULES and not re.fullmatch(NAME_RULES[rtype], os.path.basename(rest[1])):
                raise PermissionError(f"R3: {os.path.basename(rest[1])} is not a {rtype} file")
            if not state:
                raise PermissionError("R5: no state folder, so no SEALS.jsonl to check the sealed set against")
            data = Path(rest[1]).read_bytes()
            out = encode(rtype, data, sealed=sealed_set(state), path=os.path.realpath(rest[1]))
        else:
            out = expand(Path(rest[1]).read_bytes())
        sys.stdout.buffer.write(out); return 0
    except Integrity as e:
        print(f"INTEGRITY {e}", file=sys.stderr); return 4
    except (PermissionError, ValueError) as e:
        print(f"REFUSED {e}", file=sys.stderr); return 1


if __name__ == "__main__":
    if sys.argv[1:2] != ["--expand-child"]:
        print("USAGE pcodec.py is a module; `--expand-child CPU_S MEMORY_B` is expand's own child", file=sys.stderr)
        sys.exit(2)
    sys.exit(_expand_child(sys.argv[2:]))
