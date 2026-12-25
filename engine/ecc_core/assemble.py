#!/usr/bin/env python3
"""swarmer 5.5 (X-1..X-4, lane L3a): H-042 ported into the core as engine/ecc_core/assemble.py from the
prototype E/coordinator/H-042-r11-text/proto_r2 (pin 3391b875ee96), by reading. Changes from the pin: the allow-list
is engine/ecc_core/MANIFEST.tsv (K-081: own folder, __pycache__ row), the lock compares the mirror with the compat of
the engine folder that holds ecc_core/ when no --engine or SWARMER_ENGINE is given, and convene.py brief() calls
build/emit (INPUTS.md beside TASK.md, the launch line in it). Runs on Python 3.8+ (tested 3.8, 3.10, 3.14).

H-042 prototype, f4 round 2 (merged candidate): the sealed tiered input (swarmer-assembly/1, lock /2, FORMATS_2).
Standard library only; Python 3.9+ run, 3.8 by a static check (K-002; the suite's TGT case needs tomllib, 3.11+, and
reports «not verified» below it).

No clock, no randomness and no model enter any decision or any byte written; every file is regenerable byte for byte.
Steps: `digest` (before crossroads check) prints the records digest; `lock` (before G0) reads every candidate source
once through `safe_read`, computes its tier and kind from the path by the policy's fixed rule (default T3), decides
admission from the owner's crossroads U records, and copies the servable bytes (pointed records included) to
f0/blobs/<sha256>; `emit` (after G0, which must bind the lock) writes one INPUTS.md + ASSEMBLY.json beside a brief from
the lock and the blobs alone; `verify` (A06) rebuilds every emitted pair byte for byte. Every read and every write goes
through one chain of directory fds with O_NOFOLLOW. f4 changes are marked with the countercheck or defect they answer;
round-2 changes with the must-fix (MF1-MF7, VERDICT §5) or acceptance test (AT-042-n, JT-n, FMT-n) they answer.
Round 2: the escape table is frozen (Unicode 13.0.0, ESC_RANGES; MF1), an unknown crossroads code is HARD (MF2), owner
records admit only with a user-only channel attestation (U-b96c56db6828; AT-042-3; 6.0: crossroads' owner store), every
state and store name comes from `names` (AT-042-9), `verify_brief` + `check_launch` (MF5), withdrawals after the lock
remove only (MF5), JSON is written with allow_nan=False and a named field (FMT-2).
f4_5 (round 9 of f4, AMENDMENT_10): K-058, every engine gate name is read (`-` allowed, re.ASCII) up to GATE_CAP, and an
unread gate is a named reason, never a silent pass; K-052's residual, the twin's digit test is a frozen Nd table (UCD
16.0.0) joined with the running digit class, and the lock compares the mirror with the installed compat (static, never
imported) and refuses on a difference or without an engine (ENGINE-TABLE); K-005 (c), the bound is the measured ≈ 1.3 %
at k = 21, CITE_CAP is a flag at that k, never a cap.
f4_6 (round 10 of f4, AMENDMENT_11): K-064, `_shallow` counts every `lambda` of an element (a `:`, `=` or `,` never
resets it) and ast.parse runs in a thread with a fixed ENGINE_STACK; K-065, the gates are read in the order of their
own `time` field, the (phase, ordinal, suffix) order breaking ties; K-005 (a), the flag CITE_CAP is renamed K005_K and
the bound is stated per k (K005_PP pp per cited record served, from the k = 21 measurement).
f4_7 (round 11 of f4, AMENDMENT_15): K-073, `_shallow` counts the `elif` of each indentation level (an elif chain is one
If nested in the last one's orelse) and refuses past ELIF_MAX; K-074, `_in_thread` refuses (ENGINE-TABLE, «the parse
thread cannot start») instead of parsing on the main thread; K-071/K-075/K-076, H-035's run-time allow-list ported:
ENGINE_MANIFEST.tsv lists every file of this folder, `main` refuses rc 2 `engine-unpinned` on any other entry, and the
folder is off sys.path while the standard library is imported and after the check.
"""
# f4_7 (AMENDMENT_15; H-035 coordinator/H-035-r13-fix proto_r3 ported): no `from __future__` import (it imports the
# module __future__ at run time, before any check; the annotations it served are strings now). Every
# standard-library module assemble uses is imported below with the folder of this file off sys.path, so a sibling with
# a stdlib name, or with a name the running stdlib lacks (tomllib on 3.8-3.10, msvcrt, nt, _winapi), is never imported
# in its place, whatever order a host or loader gave sys.path; the host's sys.path is then given back as it was.
# f4_8 K-080 (HA40): only sys is imported first. `os` is preloaded by site, so under -S (no site), on 3.8-3.10 and on
# 3.11+ with -X frozen_modules=off, `import os` searches sys.path, where the script folder comes first; so, when os is
# not loaded yet, it is imported with every entry that names the folder of this file (by st_dev/st_ino through the
# builtin posix module, which is never a file, or by the folder a finder cached for the entry) off sys.path.
# f4_9 (AMENDMENT_17): that _pre_off is replaced by pathguard 1's form: os is imported with sys.path holding only the
# stdlib folder the interpreter names, so neither __file__'s text nor a launcher link decides it (K-084). K-085 (an
# alias of this folder made by the host, such as a bind mount) is host-made: K71-SELF (3).
# f4_10 (round 10 of H-042, AMENDMENT_18, K-090/K-086): the block is H-035's revised pathguard 1 (f4_15 proto_r2,
# sha256 8d8e3c86...): only the stdlib FileFinder is trusted by its .path (debugger15-1) and a finder cached under a
# non-text key is judged (debugger15-2). The domain of use and the stated host limits: README.md, K71-SELF (3).
# >>> pathguard 1 (AMENDMENT_17, K-086): one text, byte-equal in H-035, H-049 and H-042; the sha256 of the lines from
# this one to the closing marker line, both included, is checked by each branch's test. Only sys is used until os is
# imported. Base: H-035's round-14 helper (f4_14 d4d0018f), plus vm-14-1 and K-087 (legacy finders), K-084 (the real
# file of a launcher link) and vm-14-3 (Windows separators); round 15 R15: debugger15-1 (only the stdlib FileFinder is
# trusted by its .path) and debugger15-2 (a finder cached under a non-text key is judged).
import sys
if "os" not in sys.modules:
    # K-080: under -S (with or without -I) the interpreter has not loaded os, so `import os` would search sys.path,
    # whose first entry may be the engine folder (the script folder, or one a loader inserted): os is imported with
    # sys.path holding only the stdlib folder the interpreter itself names (sys._stdlib_dir, 3.11+) or the folder it
    # loaded its codec package `encodings` from at start-up, before any script ran; with neither, sys.path is empty for
    # that import (fail closed: an ImportError, never a sibling os.py); sys.path is then restored. vm-14-3: on Windows
    # that file name is split on both separators (not verified on a Windows host).
    _p = list(sys.path)
    _e = getattr(sys.modules.get("encodings"), "__file__", None)
    if isinstance(_e, str) and sys.platform == "win32":
        _e = _e.replace("\\", "/")
    _s = getattr(sys, "_stdlib_dir", None) or (_e.rsplit("/", 2)[0] if isinstance(_e, str) and _e.count("/") >= 2 else None)
    sys.path[:] = [_s] if _s else []
    try:
        import os
    finally:
        sys.path[:] = _p
        del _p, _e, _s
import os

# K-084: the engine folder and the name the folder always holds come from the real file, a launcher link resolved (the
# interpreter puts the link target's folder at sys.path[0]), never from the text of __file__.
_ENG = os.path.dirname(os.path.realpath(__file__))
_PROBE = os.path.splitext(os.path.basename(os.path.realpath(__file__)))[0]
_NO = object()      # nothing cached for an entry
_BAD = object()     # K-087: a finder that cannot be judged; never trusted, so its entry is dropped
_FF = getattr(sys.modules.get("_frozen_importlib_external"), "FileFinder", None)   # the stdlib class


def _rp(p):
    """The real path of a sys.path entry, or None. A relative entry or '' resolves against the cwd; when the cwd has been
    removed, os.path.realpath raises FileNotFoundError and the entry resolves nowhere by its name, so the name cannot be
    the engine folder: None (K-077). A non-text entry, or one with a NUL, is None as well. Never an exception. A relative
    entry whose finder CPython cached earlier is judged by that finder's folder (_cached)."""
    if not isinstance(p, (str, bytes)):
        return None
    try:
        return os.path.realpath(os.fsdecode(p) or os.curdir)
    except (OSError, ValueError):
        return None


def _cached(p):
    """The real path of the folder that the finder for the sys.path entry p serves; None when it serves none that can be
    named (no finder, or nothing for _PROBE); _BAD when it cannot be judged. The finder is the one CPython cached for p
    in sys.path_importer_cache or, with nothing cached yet, the one sys.path_hooks gives now, as PathFinder would (not
    stored: the host's first import through p caches its own). A finder with a text .path serves that folder (a '.'
    cached while the cwd was the engine folder still serves it after a chdir); only the stdlib FileFinder class itself
    is trusted by its .path. Any other finder (DB14-1, a host hook) is judged by result, by the folder of the absolute
    file it serves for _PROBE, a name the engine folder always holds: through find_spec or, for a legacy finder
    (vm-14-1, K-087: CPython 3.8-3.11 still serve one), through find_loader or find_module and the loader's
    get_filename; a text .path it reports must name that folder, else _BAD (debugger15-1: a .path that misreports its
    folder), and with nothing served for _PROBE its .path is taken. A non-text entry is None (PathFinder skips it),
    unless a finder is cached under it, which is judged the same way (debugger15-2: _uncache pops it). A hook or finder
    that raises, an answer for _PROBE without an absolute file, and a finder with none of these methods are _BAD (K-087:
    never trusted). A host finder that answers per name is host code (K-078, K71-SELF (3))."""
    if not isinstance(p, (str, bytes)):     # PathFinder skips it; a finder cached under it is still judged (_uncache)
        try:
            if p not in sys.path_importer_cache:
                return None
        except Exception:                   # unhashable, or a host __hash__/__eq__ that raises: nothing can be cached
            return None
    try:
        f = sys.path_importer_cache.get(p, _NO)
        if f is _NO and isinstance(p, str) and p:
            for h in sys.path_hooks:
                try:
                    f = h(p)
                    break
                except ImportError:
                    continue
            else:
                f = None
        q = getattr(f, "path", None)
        if f is None or f is _NO or (isinstance(q, (str, bytes)) and type(f) is _FF):
            return _rp(q)
        q = _rp(q) if isinstance(q, (str, bytes)) else _NO     # another finder's .path is checked against its result
        fs = getattr(f, "find_spec", None)
        if fs is not None:
            s = fs(_PROBE)
            if s is None:
                return None if q is _NO else q
            o = s.origin
        else:
            fl = getattr(f, "find_loader", None)
            ld = fl(_PROBE)[0] if fl is not None else f.find_module(_PROBE)
            if ld is None:
                return None if q is _NO else q
            o = ld.get_filename(_PROBE)
        o = _rp(o) if isinstance(o, str) and os.path.isabs(o) else None
        o = os.path.dirname(o) if o else _BAD
        return o if q is _NO or o == q else _BAD
    except Exception:
        return _BAD


def _off(path, here):
    """sys.path without any entry that resolves to the folder here, by its name now (_rp, K-076) or by the folder its
    finder serves (_cached, AMENDMENT_16), and without any entry whose finder cannot be judged (_BAD, K-087)."""
    return [p for p in path if _rp(p) != here and _cached(p) not in (here, _BAD)]


def _uncache(here):
    """After the check: every sys.path_importer_cache key whose name or whose finder's folder resolves to the folder
    here, or whose finder cannot be judged (K-087), is popped, so no such finder stays cached for a later entry."""
    for k in list(sys.path_importer_cache):
        if _rp(k) == here or _cached(k) in (here, _BAD):
            sys.path_importer_cache.pop(k, None)
# <<< pathguard 1
sys.dont_write_bytecode = True     # H-035 (debugger f4_11 D3): no sibling pyc is written by a launch without -B
# f4_9 (round 9 of H-042, AMENDMENT_17, K-086/K-084/K-087): the block above is H-035's pathguard 1, copied byte for
# byte (sha256 checked by test_assemble.py HELPER); it replaces this file's _pre_off, _cached_at, _off and
# _drop_cached. _ENG is set inside it from the real file (K-084), and _PROBE is «assemble».
# f4_11 (HA53 nit, AMENDMENT_19): the block's K-084 comment «the interpreter puts the link target's folder at
# sys.path[0]» describes a launch without -I; under python3 -I neither '' nor the script folder is on sys.path. The
# comment stays in the block, whose bytes are shared (8d8e3c86), and is qualified here.
_HOST_PATH = list(sys.path)
sys.path[:] = _off(sys.path, _ENG)
try:
    import argparse, ast, calendar, errno, hashlib, io, json, re, stat, threading, tokenize   # noqa: E401
    from bisect import bisect_right
finally:
    sys.path[:] = _HOST_PATH
del _HOST_PATH

FORMAT, LOCK_FORMAT, POLICY_FORMAT = "swarmer-assembly/1", "swarmer-assembly-lock/2", "swarmer-assembly-policy/2"
TIERS = ("T0", "T1", "T2", "T3")
CLASSES = ("L", "U", "E", "X?")
# crossroads 1.0 (crossroads.py:1182-1184), copied with a drift test (regress.py D-HARD), never edited here
HARD = {"CYCLE", "UNMAPPED-STATUS", "INTEGRITY", "DUPLICATE-ANCHOR", "RECORD-CHANGED", "SOURCE-ERROR", "ENGINE-TABLE"}
INFO_OK = {"NOT-RECORDED", "UNSUPPORTED", "NEAR-MISS", "MISSING-DEPENDS", "UNKNOWN-CONCERN", "REALIZATION-PATH-GONE",
           "R-UNMATCHED", "LIVE-DISAGREES"}                 # crossroads' INFO minus EVIDENCE-CHANGED: the allow-list
# MF2/AT-042-2: every other code crossroads 1.0 emits (crossroads.py `F.append`, read by grep); a code outside
# HARD ∪ INFO ∪ PER_RECORD is crossroads drift and is HARD for the consumer, whatever id it names
PER_RECORD = {"EVIDENCE-CHANGED", "CONFLICTING-DECISION", "DANGLING", "INVALIDATED-PREMISE", "ORPHAN", "RECONSIDER",
              "RECORD-VANISHED", "SUPERSEDED-STILL-REALIZED", "TIME-INVERSION"}
KNOWN = HARD | INFO_OK | PER_RECORD
# 5.5 (S5.4, I.5): the four header lines of INPUTS.md are the i18n key «assembly_header» of the swarm
# (<swarm>/i18n/<lang>.json, beside this engine), read once per language under META_CAP and the JSON guard; the bytes
# of each header are those 5.5 wrote in this file, and no Italian prose is left in the English code.
_HEADERS: dict = {}


def header(lang: str) -> "list[str]":
    """The header lines of `lang` (four strings with {role} and {phase}); Refused when the language has none."""
    if lang not in _HEADERS:
        if not isinstance(lang, str) or not re.fullmatch(r"[a-z]{2,3}", lang, re.ASCII):
            raise Refused(f"language {lang!r} has no header")
        up = os.path.dirname(_ENG)
        base = up if os.path.isdir(os.path.join(up, "i18n")) else os.path.dirname(up)
        try:
            with open(os.path.join(base, "i18n", lang + ".json"), "rb") as fh:
                b = fh.read(META_CAP + 1)
            if len(b) > META_CAP:
                raise ValueError("too long")
            h = jload(b).get("assembly_header")
        except (OSError, ValueError, AttributeError):
            h = None
        if not (isinstance(h, list) and len(h) == 4 and all(isinstance(x, str) for x in h)):
            raise Refused(f"language {lang!r} has no header")
        _HEADERS[lang] = list(h)
    return list(_HEADERS[lang])


INSTR_CAP = 2048                                           # bytes of admitted instruction blocks per brief (H-037)
META_CAP = 16 << 20                                        # D7/T19: every metadata read is bounded before it is read
CERT_DEPTH = 8                                             # T20: rests_on is transitive, with a depth cap
NAMES = {"state": [".swarmer", ".sciame"], "crossroads": ["crossroads", "incroci"], "propolis": ["propolis"],
         "portfolio": ["portfolio"], "ecc": ["ecc"], "assemble": ["assemble"],
         "MANIFEST.json": ["MANIFEST.json", "MANIFESTO.json"], "SEALS.jsonl": ["SEALS.jsonl", "SIGILLI.jsonl"],
         "contract": ["CONTRACT.md", "CONTRATTO.md"]}
# X8 + AT-042-9: the caller passes paths.all_names (compat CONVENE_FILES, crossroads i18n `files`); these defaults are
# swarmer 5.2's en and it names. AMENDMENT_n / EMENDAMENTO_n follow compat CONVENE_PATTERNS.
AMEND_RE = r"(?:AMENDMENT|EMENDAMENTO)_A?[0-9]+\.md"
# K-005 (c) (AMENDMENT_10, f4_5): the bound is the measured overhead, about 1.3 % at k = 21 cited records (CI 1.21-1.39 %),
# with every cited record in the brief; R4-a and a hard CITE_CAP are not built. CITE_CAP stays a flag only (MF3, A12;
# r4: served, not cited; A8): above k = 21 the bound is not measured, so the lock says so.
# f4_6 K-005 (a) (U decision of 2026-11-22, AMENDMENT_11): the flag is K005_K (was CITE_CAP), and the bound is stated per
# k from the byte law that holds on 229/229 briefs: 1.2965 % at k = 21 (CI 1.21-1.39 %), 0.0575 pp per record served.
K005_K = 21
K005_REF = 1.2965
K005_PP = 0.0575


def k005_bound(k: int) -> str:
    b = K005_REF + K005_PP * (k - K005_K)
    r = 1.0 if "ci_k21" in globals().get("MUT", ()) else b / K005_REF   # f4_6 revision (economista 1): CI scaled to k
    return (f"about {b:.2f} % at k = {k} ({K005_REF} % measured at k = {K005_K}, "
            f"CI {1.21 * r:.2f}-{1.39 * r:.2f} %, plus {K005_PP} pp per cited record served)")


K005_BOUND = k005_bound(K005_K)
# K-058 (HA21, HA22): the engine names every gate GATE_<phase>[_<n>][_<H#>].json (convene.py:1069, :1111), so `-` is
# allowed; a gate is read up to GATE_CAP (the lab's largest is 30.9 MB), and one that cannot be read is named
GATE_RE = re.compile(r"GATE_[A-Za-z0-9_-]+\.json", re.ASCII)
GATE_CAP = 64 << 20
ROLE_RE, PHASE_RE = r"[a-z][a-z0-9-]{0,63}", r"f[0-6]"   # T13/S6
EVID_RE = r"([^/@\s]+@[^/\s]+)/((?:[A-Za-z0-9_.-]+/)*CERT\.json)@([0-9a-f]{12})"  # T26(c): root allowed
DICP = ((0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x115F, 0x1160), (0x17B4, 0x17B5), (0x180B, 0x180F),
        (0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x206F), (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF),
        (0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8), (0x1BCA0, 0x1BCA3), (0x1D173, 0x1D17A), (0xE0000, 0xE0FFF))
# MF1/AT-042-1: the frozen escape table, generated once by work/mktable.py under python3.10 (UCD 13.0.0): every code
# point of category C* except TAB, and Zl, Zp, merged with DICP. The escape no longer reads `unicodedata`, so it is the
# same on every interpreter; a character assigned after 13.0.0 stays escaped (fail safe). 684 ranges, sha256 of the
# literal e231279a7963e499d7b97a8ada1f77468ea56de0e14b4a56c99cbed984e060a3.
ESC_UCD = "13.0.0"
ESC_RANGES = json.loads('[[0,8],[10,31],[127,159],[173,173],[847,847],[888,889],[896,899],[907,907],[909,909],[930,930],[1328,1328],[1367,1368],[1419,1420],[1424,1424],[1480,1487],[1515,1518],[1525,1541],[1564,1565],[1757,1757],[1806,1807],[1867,1868],[1970,1983],[2043,2044],[2094,2095],[2111,2111],[2140,2141],[2143,2143],[2155,2207],[2229,2229],[2248,2258],[2274,2274],[2436,2436],[2445,2446],[2449,2450],[2473,2473],[2481,2481],[2483,2485],[2490,2491],[2501,2502],[2505,2506],[2511,2518],[2520,2523],[2526,2526],[2532,2533],[2559,2560],[2564,2564],[2571,2574],[2577,2578],[2601,2601],[2609,2609],[2612,2612],[2615,2615],[2618,2619],[2621,2621],[2627,2630],[2633,2634],[2638,2640],[2642,2648],[2653,2653],[2655,2661],[2679,2688],[2692,2692],[2702,2702],[2706,2706],[2729,2729],[2737,2737],[2740,2740],[2746,2747],[2758,2758],[2762,2762],[2766,2767],[2769,2783],[2788,2789],[2802,2808],[2816,2816],[2820,2820],[2829,2830],[2833,2834],[2857,2857],[2865,2865],[2868,2868],[2874,2875],[2885,2886],[2889,2890],[2894,2900],[2904,2907],[2910,2910],[2916,2917],[2936,2945],[2948,2948],[2955,2957],[2961,2961],[2966,2968],[2971,2971],[2973,2973],[2976,2978],[2981,2983],[2987,2989],[3002,3005],[3011,3013],[3017,3017],[3022,3023],[3025,3030],[3032,3045],[3067,3071],[3085,3085],[3089,3089],[3113,3113],[3130,3132],[3141,3141],[3145,3145],[3150,3156],[3159,3159],[3163,3167],[3172,3173],[3184,3190],[3213,3213],[3217,3217],[3241,3241],[3252,3252],[3258,3259],[3269,3269],[3273,3273],[3278,3284],[3287,3293],[3295,3295],[3300,3301],[3312,3312],[3315,3327],[3341,3341],[3345,3345],[3397,3397],[3401,3401],[3408,3411],[3428,3429],[3456,3456],[3460,3460],[3479,3481],[3506,3506],[3516,3516],[3518,3519],[3527,3529],[3531,3534],[3541,3541],[3543,3543],[3552,3557],[3568,3569],[3573,3584],[3643,3646],[3676,3712],[3715,3715],[3717,3717],[3723,3723],[3748,3748],[3750,3750],[3774,3775],[3781,3781],[3783,3783],[3790,3791],[3802,3803],[3808,3839],[3912,3912],[3949,3952],[3992,3992],[4029,4029],[4045,4045],[4059,4095],[4294,4294],[4296,4300],[4302,4303],[4447,4448],[4681,4681],[4686,4687],[4695,4695],[4697,4697],[4702,4703],[4745,4745],[4750,4751],[4785,4785],[4790,4791],[4799,4799],[4801,4801],[4806,4807],[4823,4823],[4881,4881],[4886,4887],[4955,4956],[4989,4991],[5018,5023],[5110,5111],[5118,5119],[5789,5791],[5881,5887],[5901,5901],[5909,5919],[5943,5951],[5972,5983],[5997,5997],[6001,6001],[6004,6015],[6068,6069],[6110,6111],[6122,6127],[6138,6143],[6155,6159],[6170,6175],[6265,6271],[6315,6319],[6390,6399],[6431,6431],[6444,6447],[6460,6463],[6465,6467],[6510,6511],[6517,6527],[6572,6575],[6602,6607],[6619,6621],[6684,6685],[6751,6751],[6781,6782],[6794,6799],[6810,6815],[6830,6831],[6849,6911],[6988,6991],[7037,7039],[7156,7163],[7224,7226],[7242,7244],[7305,7311],[7355,7356],[7368,7375],[7419,7423],[7674,7674],[7958,7959],[7966,7967],[8006,8007],[8014,8015],[8024,8024],[8026,8026],[8028,8028],[8030,8030],[8062,8063],[8117,8117],[8133,8133],[8148,8149],[8156,8156],[8176,8177],[8181,8181],[8191,8191],[8203,8207],[8232,8238],[8288,8303],[8306,8307],[8335,8335],[8349,8351],[8384,8399],[8433,8447],[8588,8591],[9255,9279],[9291,9311],[11124,11125],[11158,11158],[11311,11311],[11359,11359],[11508,11512],[11558,11558],[11560,11564],[11566,11567],[11624,11630],[11633,11646],[11671,11679],[11687,11687],[11695,11695],[11703,11703],[11711,11711],[11719,11719],[11727,11727],[11735,11735],[11743,11743],[11859,11903],[11930,11930],[12020,12031],[12246,12271],[12284,12287],[12352,12352],[12439,12440],[12544,12548],[12592,12592],[12644,12644],[12687,12687],[12772,12783],[12831,12831],[40957,40959],[42125,42127],[42183,42191],[42540,42559],[42744,42751],[42944,42945],[42955,42996],[43053,43055],[43066,43071],[43128,43135],[43206,43213],[43226,43231],[43348,43358],[43389,43391],[43470,43470],[43482,43485],[43519,43519],[43575,43583],[43598,43599],[43610,43611],[43715,43738],[43767,43776],[43783,43784],[43791,43792],[43799,43807],[43815,43815],[43823,43823],[43884,43887],[44014,44015],[44026,44031],[55204,55215],[55239,55242],[55292,63743],[64110,64111],[64218,64255],[64263,64274],[64280,64284],[64311,64311],[64317,64317],[64319,64319],[64322,64322],[64325,64325],[64450,64466],[64832,64847],[64912,64913],[64968,65007],[65022,65039],[65050,65055],[65107,65107],[65127,65127],[65132,65135],[65141,65141],[65277,65280],[65440,65440],[65471,65473],[65480,65481],[65488,65489],[65496,65497],[65501,65503],[65511,65511],[65519,65531],[65534,65535],[65548,65548],[65575,65575],[65595,65595],[65598,65598],[65614,65615],[65630,65663],[65787,65791],[65795,65798],[65844,65846],[65935,65935],[65949,65951],[65953,65999],[66046,66175],[66205,66207],[66257,66271],[66300,66303],[66340,66348],[66379,66383],[66427,66431],[66462,66462],[66500,66503],[66518,66559],[66718,66719],[66730,66735],[66772,66775],[66812,66815],[66856,66863],[66916,66926],[66928,67071],[67383,67391],[67414,67423],[67432,67583],[67590,67591],[67593,67593],[67638,67638],[67641,67643],[67645,67646],[67670,67670],[67743,67750],[67760,67807],[67827,67827],[67830,67834],[67868,67870],[67898,67902],[67904,67967],[68024,68027],[68048,68049],[68100,68100],[68103,68107],[68116,68116],[68120,68120],[68150,68151],[68155,68158],[68169,68175],[68185,68191],[68256,68287],[68327,68330],[68343,68351],[68406,68408],[68438,68439],[68467,68471],[68498,68504],[68509,68520],[68528,68607],[68681,68735],[68787,68799],[68851,68857],[68904,68911],[68922,69215],[69247,69247],[69290,69290],[69294,69295],[69298,69375],[69416,69423],[69466,69551],[69580,69599],[69623,69631],[69710,69713],[69744,69758],[69821,69821],[69826,69839],[69865,69871],[69882,69887],[69941,69941],[69960,69967],[70007,70015],[70112,70112],[70133,70143],[70162,70162],[70207,70271],[70279,70279],[70281,70281],[70286,70286],[70302,70302],[70314,70319],[70379,70383],[70394,70399],[70404,70404],[70413,70414],[70417,70418],[70441,70441],[70449,70449],[70452,70452],[70458,70458],[70469,70470],[70473,70474],[70478,70479],[70481,70486],[70488,70492],[70500,70501],[70509,70511],[70517,70655],[70748,70748],[70754,70783],[70856,70863],[70874,71039],[71094,71095],[71134,71167],[71237,71247],[71258,71263],[71277,71295],[71353,71359],[71370,71423],[71451,71452],[71468,71471],[71488,71679],[71740,71839],[71923,71934],[71943,71944],[71946,71947],[71956,71956],[71959,71959],[71990,71990],[71993,71994],[72007,72015],[72026,72095],[72104,72105],[72152,72153],[72165,72191],[72264,72271],[72355,72383],[72441,72703],[72713,72713],[72759,72759],[72774,72783],[72813,72815],[72848,72849],[72872,72872],[72887,72959],[72967,72967],[72970,72970],[73015,73017],[73019,73019],[73022,73022],[73032,73039],[73050,73055],[73062,73062],[73065,73065],[73103,73103],[73106,73106],[73113,73119],[73130,73439],[73465,73647],[73649,73663],[73714,73726],[74650,74751],[74863,74863],[74869,74879],[75076,77823],[78895,82943],[83527,92159],[92729,92735],[92767,92767],[92778,92781],[92784,92879],[92910,92911],[92918,92927],[92998,93007],[93018,93018],[93026,93026],[93048,93052],[93072,93759],[93851,93951],[94027,94030],[94088,94094],[94112,94175],[94181,94191],[94194,94207],[100344,100351],[101590,101631],[101641,110591],[110879,110927],[110931,110947],[110952,110959],[111356,113663],[113771,113775],[113789,113791],[113801,113807],[113818,113819],[113824,118783],[119030,119039],[119079,119080],[119155,119162],[119273,119295],[119366,119519],[119540,119551],[119639,119647],[119673,119807],[119893,119893],[119965,119965],[119968,119969],[119971,119972],[119975,119976],[119981,119981],[119994,119994],[119996,119996],[120004,120004],[120070,120070],[120075,120076],[120085,120085],[120093,120093],[120122,120122],[120127,120127],[120133,120133],[120135,120137],[120145,120145],[120486,120487],[120780,120781],[121484,121498],[121504,121504],[121520,122879],[122887,122887],[122905,122906],[122914,122914],[122917,122917],[122923,123135],[123181,123183],[123198,123199],[123210,123213],[123216,123583],[123642,123646],[123648,124927],[125125,125126],[125143,125183],[125260,125263],[125274,125277],[125280,126064],[126133,126208],[126270,126463],[126468,126468],[126496,126496],[126499,126499],[126501,126502],[126504,126504],[126515,126515],[126520,126520],[126522,126522],[126524,126529],[126531,126534],[126536,126536],[126538,126538],[126540,126540],[126544,126544],[126547,126547],[126549,126550],[126552,126552],[126554,126554],[126556,126556],[126558,126558],[126560,126560],[126563,126563],[126565,126566],[126571,126571],[126579,126579],[126584,126584],[126589,126589],[126591,126591],[126602,126602],[126620,126624],[126628,126628],[126634,126634],[126652,126703],[126706,126975],[127020,127023],[127124,127135],[127151,127152],[127168,127168],[127184,127184],[127222,127231],[127406,127461],[127491,127503],[127548,127551],[127561,127567],[127570,127583],[127590,127743],[128728,128735],[128749,128751],[128765,128767],[128884,128895],[128985,128991],[129004,129023],[129036,129039],[129096,129103],[129114,129119],[129160,129167],[129198,129199],[129202,129279],[129401,129401],[129484,129484],[129620,129631],[129646,129647],[129653,129655],[129659,129663],[129671,129679],[129705,129711],[129719,129727],[129731,129743],[129751,129791],[129939,129939],[129995,130031],[130042,131071],[173790,173823],[177973,177983],[178206,178207],[183970,183983],[191457,194559],[195102,196607],[201547,1114111]]')
_ESC_LO = [a for a, _ in ESC_RANGES]
MUT: set = set()                                           # mutation-test switches (mutants.py); empty in use


class Refused(Exception):
    pass


# --- round 4 (K-050, K-052a): every metadata JSON passes one linear pre-parse guard before json.loads ---
JSON_DEPTH, JSON_DIGITS = 64, 4300                         # VERDICT f4_3 §5.1: depth <= 64, a digit run <= 4 300
_JSTR = re.compile(rb'"[^"\\]*(?:\\[\s\S][^"\\]*)*(?:"|\\?\Z)')   # a string, or an unterminated tail: linear
_JDIG = re.compile(rb"(?<![0-9])[0-9]{%d}" % (JSON_DIGITS + 1))
_JMAP, _JDEL = bytes.maketrans(b"{}", b"[]"), bytes(sorted(set(range(256)) - set(b"[]{}")))


class JSONGuard(ValueError):
    """A ValueError, so every reader that refuses malformed JSON refuses these bytes the same way (fail closed)."""


def jload(b):
    """K-052a: decode first (UTF-8 only, no BOM), as crossroads' read_json does, so UTF-16/32 bytes are refused.
    K-050: before json.loads, outside strings, refuse a digit run over JSON_DIGITS (HA16, 3.8/3.9 before the int
    digit limit) and a bracket nesting over JSON_DEPTH (HA15: no C recursion is ever reached, so no SIGSEGV on a small
    stack). Regexes and bytes.replace only: linear in the bytes, no recursion."""
    if isinstance(b, str):
        b = b.encode("utf-8")
    if "no_json_guard" in MUT:
        return json.loads(b)
    if b.startswith(b"\xef\xbb\xbf"):
        raise JSONGuard("a UTF-8 BOM")
    t = b.decode("utf-8")                                  # UnicodeDecodeError is a ValueError
    bare = _JSTR.sub(b'""', b)
    if (re.search(rb"[0-9]{%d}" % (JSON_DIGITS + 1), bare) if "no_lookbehind" in MUT else _JDIG.search(bare)):
        raise JSONGuard(f"a digit run over {JSON_DIGITS}")
    br = bare.translate(_JMAP, _JDEL)
    for _ in range(JSON_DEPTH):
        nb = br.replace(b"[]", b"")
        if nb == br:
            break
        br = nb
    if br:
        raise JSONGuard(f"a nesting over {JSON_DEPTH} or unbalanced brackets")
    return json.loads(t)


def H(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _nonfinite(o, path="$"):
    if isinstance(o, float) and (o != o or o in (float("inf"), float("-inf"))):
        return path
    if isinstance(o, dict):
        for k, v in o.items():
            if isinstance(k, float):
                hit = _nonfinite(k, f"{path}.<key>")
                if hit:
                    return hit
            hit = _nonfinite(v, f"{path}.{k}")
            if hit:
                return hit
    if isinstance(o, (list, tuple)):
        for i, v in enumerate(o):
            hit = _nonfinite(v, f"{path}[{i}]")
            if hit:
                return hit
    return None


def dump(o) -> str:
    """FORMATS_2 A.1 (FMT-2): allow_nan=False; a refusal at write names the field (xcheck correction 3)."""
    try:
        return json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"
    except ValueError as e:
        raise Refused(f"non-finite number at {_nonfinite(o) or '?'}: not written ({e})")


def _platform():                                           # T29: refuse to run, never a traceback
    try:
        ok = all(hasattr(os, n) for n in ("O_NOFOLLOW", "O_DIRECTORY", "O_CLOEXEC")) and \
             all(f in os.supports_dir_fd for f in (os.open, os.rename, os.mkdir, os.unlink, os.stat))
    except AttributeError:
        ok = False
    if not ok:
        raise Refused("this platform lacks openat with O_NOFOLLOW: assemble refuses to run (fail closed)")


def _comps(rel: str) -> "list[str]":
    if not isinstance(rel, str) or not rel or "\x00" in rel or rel.startswith("/"):
        raise Refused("absolute, empty or NUL path")
    comps = rel.split("/")
    for c in comps:
        try:
            c.encode("utf-8")
        except UnicodeEncodeError:
            raise Refused("non-UTF-8 file name")
    return comps


def _open(name: str, flags: int, dir_fd: int, mode: int = 0o644) -> int:
    try:
        return os.open(name, flags, mode, dir_fd=dir_fd)
    except NotImplementedError:
        raise Refused("this platform lacks openat: assemble refuses to run (fail closed)")


def _walk_dirs(root: str, comps: "list[str]", create: bool = False) -> "tuple[list[int], list[str]]":
    """Open every directory component from the root with O_NOFOLLOW; `..` pops a held fd and never resolves."""
    _platform()
    fds = [os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)]
    names: "list[str]" = []
    try:
        for c in comps:
            if c in ("", "."):
                continue
            if c == "..":
                if not names:
                    raise Refused("outside the root")
                os.close(fds.pop()); names.pop()
                continue
            flags = os.O_RDONLY | (0 if "follow" in MUT else os.O_NOFOLLOW) | os.O_CLOEXEC | os.O_DIRECTORY
            try:
                nfd = _open(c, flags, fds[-1])
            except FileNotFoundError:
                if not create:
                    raise Refused("missing")
                os.mkdir(c, 0o755, dir_fd=fds[-1])
                nfd = _open(c, flags, fds[-1])
            except OSError as e:
                raise Refused({errno.ELOOP: "symlink", errno.ENOTDIR: "symlink or not a folder"}.get(
                    e.errno, f"unreadable ({errno.errorcode.get(e.errno)})"))
            fds.append(nfd); names.append(c)
        return fds, names
    except BaseException:
        for fd in fds:
            os.close(fd)
        raise


# --- the path clause: no symlink in any component, st_nlink == 1, regular, bounded, UTF-8 ---
def safe_read(root: str, rel: str, _after_open=None, max_bytes: "int | None" = META_CAP,
              utf8: bool = True) -> "tuple[str, bytes]":
    """Read `rel` under `root` through one chain of directory fds (openat + O_NOFOLLOW), so the bytes hashed are the
    bytes served (TOCTOU). The size is checked against `max_bytes` before any byte is read (D7). Returns (canonical
    path, bytes); raises Refused with the reason."""
    comps = _comps(rel)
    if comps[-1] in ("", ".", ".."):
        raise Refused("not a file" if comps[-1] != ".." else "outside the root")
    fds, names = _walk_dirs(root, comps[:-1])
    ffd = None
    try:
        flags = os.O_RDONLY | (0 if "follow" in MUT else os.O_NOFOLLOW) | os.O_CLOEXEC | os.O_NONBLOCK
        try:
            ffd = _open(comps[-1], flags, fds[-1])
        except OSError as e:
            raise Refused({errno.ELOOP: "symlink", errno.ENOTDIR: "symlink or not a folder",
                           errno.ENOENT: "missing"}.get(e.errno, f"unreadable ({errno.errorcode.get(e.errno)})"))
        st = os.fstat(ffd)
        if not stat.S_ISREG(st.st_mode):
            raise Refused("not a regular file")
        if st.st_nlink != 1 and "nlink" not in MUT:
            raise Refused("hard link (st_nlink != 1)")
        if max_bytes is not None and st.st_size > max_bytes:
            raise Refused(f"over the cap of {max_bytes} B")
        if _after_open:
            _after_open()
        buf = bytearray()
        limit = (max_bytes + 1) if max_bytes is not None else None
        while True:
            b = os.read(ffd, 1 << 16)
            if not b:
                break
            buf += b
            if limit is not None and len(buf) >= limit:
                raise Refused(f"over the cap of {max_bytes} B")
        data = bytes(buf)
        del buf
    finally:
        for fd in fds + ([ffd] if ffd is not None else []):
            os.close(fd)
    try:
        if utf8:                                           # round 3 (HA4): SEALS.jsonl is decoded per line instead
            data.decode("utf-8")
    except UnicodeDecodeError:
        raise Refused("non-UTF-8 content")
    return "/".join(names + [comps[-1]]), data


def safe_write(root: str, rel: str, data: bytes) -> str:
    """T09/T15 (F5/C3): write through the same fd chain: O_CREAT|O_EXCL|O_NOFOLLOW on a temporary name, then renameat,
    which replaces a planted link and never follows it. Missing folders are made with mkdirat."""
    comps = _comps(rel)
    if comps[-1] in ("", ".", "..") or ".." in comps:
        raise Refused("not a writable file name")
    fds, names = _walk_dirs(root, comps[:-1], create=True)
    d = fds[-1]
    tmp = f".{comps[-1]}.assemble-tmp"
    try:
        try:
            os.unlink(tmp, dir_fd=d)                       # a stale temporary or a planted link: unlink never follows
        except FileNotFoundError:
            pass
        fd = _open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, d)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
        except BaseException:
            os.unlink(tmp, dir_fd=d)
            raise
        try:
            os.rename(tmp, comps[-1], src_dir_fd=d, dst_dir_fd=d)
        except OSError as e:
            os.unlink(tmp, dir_fd=d)
            raise Refused(f"cannot replace {rel} ({errno.errorcode.get(e.errno)})")
    finally:
        for fd in fds:
            os.close(fd)
    return "/".join(names + [comps[-1]])


def safe_unlink(root: str, rel: str) -> None:
    """Remove a derived file through the fd chain; unlinkat never follows a link; a missing file is not an error."""
    comps = _comps(rel)
    try:
        fds, _ = _walk_dirs(root, comps[:-1])
    except Refused:
        return
    try:
        os.unlink(comps[-1], dir_fd=fds[-1])
    except FileNotFoundError:
        pass
    finally:
        for fd in fds:
            os.close(fd)


def _listdir(root: str, rel: str) -> "list[str]":
    """The names in a folder reached without following any link; [] when it is missing or refused."""
    try:
        fds, _ = _walk_dirs(root, _comps(rel))
    except Refused:
        return []
    try:
        return sorted(os.listdir(fds[-1]))
    finally:
        for fd in fds:
            os.close(fd)


# --- the policy: a fixed rule from the canonical path to (kind, tier, class, render, cap); default T3 ---
def load_policy(root: str, rel: str, names: dict) -> "tuple[dict, str]":
    _, b = safe_read(root, rel)
    try:
        p = jload(b)
    except (ValueError, RecursionError):
        p = None
    if not isinstance(p, dict) or p.get("format") != POLICY_FORMAT:
        raise Refused("policy format")
    keys = ("kind", "tier", "class", "render", "cap")
    ok = lambda r, need: (isinstance(r, dict) and all(k in r for k in need) and type(r["cap"]) is int and   # A3
                          all(isinstance(r[k], str) for k in need if k != "cap"))
    if "policy_unchecked" not in MUT and (not isinstance(p.get("rules"), list) or not all(ok(r, keys + ("re",)) and isinstance(r["re"], str)
                                                     for r in p["rules"]) or not ok(p.get("default"), keys)):
        raise Refused("policy format")
    for r in p["rules"]:                                    # X8: store names from paths.all_names, never literals
        r["re"] = re.sub(r"\{([a-z]+)\}", lambda m: "(?:" + "|".join(map(re.escape, _names(names, m.group(1)))) + ")", r["re"])
        r["re"] = r["re"].replace("<AMEND>", AMEND_RE)       # AT-042-9: the amendment names of every language
        try:
            if "policy_unchecked" not in MUT:
                re.fullmatch(r["re"], "")                  # the first compile, here and not in classify (A3)
        except (re.error, RecursionError, OverflowError):
            raise Refused("policy format")
    return p, H(b)


def _names(names: dict, k: str) -> "list[str]":
    if not names.get(k):
        raise Refused(f"policy names an unknown store {k!r}")
    return names[k]


def classify(policy: dict, path: str) -> dict:
    for r in policy["rules"]:
        if "trust_kind" in MUT or re.fullmatch(r["re"], path):
            return {k: r[k] for k in ("kind", "tier", "class", "render", "cap")}
    return dict(policy["default"])


def max_cap(policy: dict) -> int:
    return max([r["cap"] for r in policy["rules"]] + [policy["default"]["cap"]])


# --- the owner's records (crossroads 1.0 format, read as text) and the certificate ---
def parse_record(text: str) -> dict:
    f: dict = {}
    for line in text.split("\n"):
        k, _, v = line.partition(" ")
        if re.fullmatch(r"[A-Z][A-Z-]*", k):
            f.setdefault(k, []).append(v.strip())
    return f


def is_owner(f: dict) -> bool:
    """T24/T25: crossroads' own rank (crossroads.py:882): AUTHORITY owner or user ranks 3; BY as `decide` writes it."""
    return f.get("KIND") == ["user"] and len(f.get("AUTHORITY", [])) == 1 and f["AUTHORITY"][0] in ("owner", "user") \
        and f.get("BY") in (["user"], ["who:user"])


def parse_findings(text: "str | None", rc: "int | None") -> "tuple[dict | None, str]":
    """crossroads `check -v` lines «KIND<TAB>id<TAB>detail» → id → set of kinds, or (None, why) when the findings
    cannot vouch for the store (T03, T16, D2: the exit status gives completeness, the codes are still parsed; T04:
    any store-level HARD code withholds everything)."""
    if text is None:
        return None, "crossroads findings not read"
    if "exit_code_only" in MUT:
        return {}, "ok"
    if rc != 0:
        return None, f"crossroads check did not complete cleanly (exit status {rc})"
    out: "dict[str, set]" = {}
    for line in text.split("\n"):
        if not line:
            continue
        parts = line.split("\t", 2)
        if len(parts) != 3 or not re.fullmatch(r"[A-Z][A-Z0-9-]+", parts[0]):
            return None, "findings: a line that is not «KIND<TAB>id<TAB>detail»"
        out.setdefault(parts[1], set()).add(parts[0])
    hard = sorted({k for ks in out.values() for k in ks if k in HARD})
    if hard:
        return None, f"store-level HARD finding {hard[0]}"
    unknown = sorted({k for ks in out.values() for k in ks if k not in KNOWN})
    if unknown and "unknown_ok" not in MUT:               # MF2/AT-042-2: crossroads drift is HARD, any id
        return None, f"HARD: unknown crossroads code {unknown[0]} (not in crossroads 1.0's sets)"
    return out, "ok"


def state_dir(root: str, names: dict = NAMES) -> str:
    """AT-042-9: the state folder as paths.state_dir finds it: the one name of `names["state"]` that exists (both →
    refused, as paths.find_project_file), else the canonical one."""
    found = [n for n in names["state"] if os.path.lexists(os.path.join(root, n))]
    if len(found) > 1:
        raise Refused(f"both {found[0]} and {found[1]} exist")
    return found[0] if found else names["state"][0]


def store_dirs(root: str, names: dict = NAMES) -> "tuple[list[str], str | None]":
    """The crossroads records folders, one per store name in `names` order (FORMATS_2 1b), and the reason every
    admission is withheld when the store is ambiguous (two names present, as crossroads' find_project_file refuses)."""
    try:
        st = state_dir(root, names)
    except Refused as e:
        return [], str(e)
    dirs = [f"{st}/{n}/records" for n in names["crossroads"]]
    found = [n for n in names["crossroads"] if os.path.lexists(os.path.join(root, st, n))]
    return dirs, (f"both {st}/{found[0]} and {st}/{found[1]} exist" if len(found) > 1 else None)


def contract_name(root: str, conv: str, names: dict = NAMES) -> str:
    found = [n for n in names["contract"] if os.path.lexists(os.path.join(root, conv, n))]
    if len(found) > 1:
        raise Refused(f"both {found[0]} and {found[1]} exist in {conv}")
    return found[0] if found else names["contract"][0]


# D5 (f4_4 revision): crossroads canonicalises a MANIFEST with compat.to_canonical(…, MANIFEST_SCHEMA, …, []) and
# refuses the whole file on «the same key in two languages» at any schema path (through lists too), on two f1 keys that
# map to one (agent-N, agente-N) and on agente-<non-ASCII digits>. _MFIELDS/_MKEYMAPS copy MANIFEST_SCHEMA.fields
# (path -> (en, it)) and its keymaps; the suite (R6) compares them with compat's, so a schema change fails a test.
_MFIELDS = {("version",): ("version", "versione"), ("name",): ("name", "nome"),
            ("strategy",): ("strategy", "strategia"), ("profile",): ("profile", "profilo"),
            ("question",): ("question", "domanda"), ("seed",): ("seed", "seme"), ("created",): ("created", "creato"),
            ("f1",): ("f1", "f1"), ("f1", "*"): ("*", "*"), ("f1", "*", "folder"): ("folder", "cartella"),
            ("f1", "*", "lane"): ("lane", "corsia"), ("f1", "*", "role"): ("role", "ruolo"),
            ("selected",): ("selected", "selezionate"), ("radical",): ("radical", "radicale"),
            ("map",): ("map", "mappa"), ("gate_rules",): ("gate_rules", "regole_cancelli"), ("ids",): ("ids", "sigle"),
            ("radical_funded",): ("radical_funded", "radicale_finanziato"), ("fan_out",): ("fan_out", "ventaglio"),
            ("fan_out", "n"): ("n", "n"), ("fan_out", "form"): ("form", "forma"), ("fan_out", "rule"): ("rule", "regola")}
_MKEYMAPS = {("f1", "*"): [("agent-", "agente-")]}
# K-052 residual (HA26): compat.wide(NUMBER) is `\d+` on crossroads' interpreter, whose UCD may be newer than ours. The
# test is the frozen Nd table (generated once by work/mknd.py under python3.14, UCD 16.0.0; Nd is a stable category)
# joined with the running `\d`, so the mirror refuses wherever any interpreter up to UCD 16.0.0 or this one refuses
# (fail closed). 71 ranges, 760 code points, sha256 of the literal 813b0301dd8366f257ac91252999b0ed2d9034d032176113fcacadc3c2b7f87c.
ND_UCD = "16.0.0"
ND_RANGES = json.loads('[[48,57],[1632,1641],[1776,1785],[1984,1993],[2406,2415],[2534,2543],[2662,2671],[2790,2799],[2918,2927],[3046,3055],[3174,3183],[3302,3311],[3430,3439],[3558,3567],[3664,3673],[3792,3801],[3872,3881],[4160,4169],[4240,4249],[6112,6121],[6160,6169],[6470,6479],[6608,6617],[6784,6793],[6800,6809],[6992,7001],[7088,7097],[7232,7241],[7248,7257],[42528,42537],[43216,43225],[43264,43273],[43472,43481],[43504,43513],[43600,43609],[44016,44025],[65296,65305],[66720,66729],[68912,68921],[68928,68937],[69734,69743],[69872,69881],[69942,69951],[70096,70105],[70384,70393],[70736,70745],[70864,70873],[71248,71257],[71360,71369],[71376,71395],[71472,71481],[71904,71913],[72016,72025],[72688,72697],[72784,72793],[73040,73049],[73120,73129],[73552,73561],[90416,90425],[92768,92777],[92864,92873],[93008,93017],[93552,93561],[118000,118009],[120782,120831],[123200,123209],[123632,123641],[124144,124153],[124401,124410],[125264,125273],[130032,130041]]')
_ND_LO = [a for a, _ in ND_RANGES]
_LIVE_NUM = re.compile(r"\d")                              # the running interpreter's digit; the suite swaps it


def _nd(ch: str) -> bool:
    o = ord(ch)
    k = bisect_right(_ND_LO, o) - 1
    return (k >= 0 and ND_RANGES[k][0] <= o <= ND_RANGES[k][1] and "wide_live" not in MUT) or \
        bool(_LIVE_NUM.fullmatch(ch))


def _wide_num(rest: str) -> bool:
    """compat.wide(NUMBER).fullmatch(rest) on any interpreter up to UCD 16.0.0 or the running one."""
    return bool(rest) and all(_nd(c) for c in rest)


def _mkey(path: tuple, key: str):
    """compat._key_map toward en; None where compat raises (agente- + a number with a non-ASCII digit)."""
    for en, it in _MKEYMAPS.get(path, ()):
        if key.startswith(it):
            rest = key[len(it):]
            if _wide_num(rest) and not rest.isascii():
                return None
            if re.fullmatch(r"[0-9]+", rest):
                return en + rest
    return key


def _xr_refuses(obj, path: tuple = ()) -> bool:
    """True when compat._walk(obj, MANIFEST_SCHEMA, path, "en", …, unknown=[]) raises: crossroads refuses the file."""
    if "no_twin" in MUT:
        return False
    if isinstance(obj, list):
        return any(_xr_refuses(x, path) for x in obj)
    if not isinstance(obj, dict) or (path != () and path not in _MFIELDS):
        return False
    if path + ("*",) in _MFIELDS:
        seen = set()
        for k, v in obj.items():
            ck = _mkey(path + ("*",), k)
            if ck is None or ck in seen:
                return True
            seen.add(ck)
            if _xr_refuses(v, path + ("*",)):
                return True
        return False
    by_name = {}
    for p, (en, it) in _MFIELDS.items():
        if len(p) == len(path) + 1 and p[:-1] == path and p[-1] != "*":
            by_name.setdefault(en, p[-1])
            by_name.setdefault(it, p[-1])
    seen = set()
    for k, v in obj.items():
        c = by_name.get(k)
        if c is None:
            continue                                       # unknown keys are kept, never walked (unknown=[])
        if c in seen:
            return True
        seen.add(c)
        if _xr_refuses(v, path + (c,)):
            return True
    return False


_ENGINE_SEEN: dict = {}


def engine_schema(engine: str) -> "tuple[dict, dict]":
    """K-052 residual (HA27): MANIFEST_SCHEMA's fields (path -> (en, it)) and keymaps, read from the installed
    <engine>/compat.py by its syntax tree (it is never imported or run), as compat.Schema._build makes them."""
    text = _argtext(os.path.join(engine, "compat.py"), "ENGINE-TABLE: compat.py")
    key = H(text.encode("utf-8"))
    if key in _ENGINE_SEEN:                                # the bytes are read every lock; a parse per content
        return _ENGINE_SEEN[key]
    if "cr_kept" not in MUT:                               # f4_8 K-079 (HA39): the parser reads a str with \r\n and a lone
        text = text.replace("\r\n", "\n").replace("\r", "\n")   # \r as line ends, tokenize's readline splits on \n only
    if "no_shallow" not in MUT and not _shallow(text):     # dbg5 D1: before ast.parse, which recurses in C
        raise Refused(f"ENGINE-TABLE: compat.py nests deeper than {ENGINE_DEPTH} (or chains more than {ELIF_MAX} "
                      f"elif), refused before it is parsed")
    fields, km = _in_thread(_schema_of, text)
    _ENGINE_SEEN[key] = (fields, km)
    return fields, km


def _schema_of(text: str) -> "tuple[dict, dict]":
    """The body of engine_schema, run by _in_thread: the syntax tree is built, read and freed on the parse thread."""
    import ast
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as e:
        raise Refused(f"ENGINE-TABLE: compat.py does not parse ({type(e).__name__})")
    call = None
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "MANIFEST_SCHEMA" for t in n.targets):
            call = n.value
    if not (isinstance(call, ast.Call) and len(call.args) >= 2 and isinstance(call.args[1], ast.Dict)):
        raise Refused("ENGINE-TABLE: compat.py has no MANIFEST_SCHEMA = Schema(name, {...})")
    fields: dict = {}

    def build(d, path):
        for k, v in zip(d.keys, d.values):
            if not (isinstance(k, ast.Constant) and isinstance(k.value, str) and isinstance(v, ast.Tuple) and v.elts
                    and isinstance(v.elts[0], ast.Constant) and (v.elts[0].value is None or
                                                                 isinstance(v.elts[0].value, str))):
                raise Refused("ENGINE-TABLE: a MANIFEST_SCHEMA field is not (it key, ...)")
            it = v.elts[0].value
            fields[path + (k.value,)] = (k.value, it if it is not None else k.value)
            ch = v.elts[2] if len(v.elts) > 2 else None
            if isinstance(ch, ast.Dict):
                build(ch, path + (k.value,))
            elif not (ch is None or isinstance(ch, ast.Constant) and ch.value is None):
                raise Refused("ENGINE-TABLE: MANIFEST_SCHEMA children are not a dict")

    build(call.args[1], ())
    km: dict = {}
    for kw in call.keywords:
        if kw.arg == "keymaps":
            try:
                lit = ast.literal_eval(kw.value)
                if not isinstance(lit, dict) and "km_any" not in MUT:   # dbg5 D2: `.items()` of a list/None/str/set
                    raise TypeError
                km = {tuple(p): [tuple(x) for x in v] for p, v in lit.items()}
            except (ValueError, TypeError, SyntaxError, RecursionError, MemoryError):
                raise Refused("ENGINE-TABLE: MANIFEST_SCHEMA keymaps are not a literal")
    return fields, km


ENGINE_DEPTH = 64       # dbg5 D1 (= JSON_DEPTH): bracket levels plus operator, attribute and trailer runs in one element
ELIF_MAX = 1000         # f4_7 K-073: elif clauses open on the path to a statement, over all indentation levels
ENGINE_STACK = 64 << 20  # f4_6 K-064: the parse thread's stack, fixed whatever the host's `ulimit -s` or thread default


def _in_thread(fn, text: str):
    """f4_6 K-064 (HA32): ast.parse recurses in C, and so do the AST's free and its walk, so the whole read of the tree
    (_schema_of) runs in a thread whose stack is ENGINE_STACK, and only plain dicts or a Refused without a traceback
    come back; a host with a small main-thread stack (CI, containers, `ulimit -s 128`) then meets the parser's own
    limit (MemoryError, RecursionError, SyntaxError), never a signal.
    f4_7 K-074 (HA36): when the stack size cannot be set or the thread cannot start (no thread support, `ulimit -v`,
    a thread limit), the read is refused with ENGINE-TABLE «the parse thread cannot start», never run on the main
    thread, whose stack the host decides (HA32's class); the host's thread stack size is restored either way."""
    import threading
    if "parse_main" in MUT:
        return fn(text)

    def cannot(e):
        if "thread_fallback" in MUT:                       # f4_7: the round-6 silent fallback, for the mutant
            return fn(text)
        raise Refused(f"ENGINE-TABLE: the parse thread cannot start ({type(e).__name__}; ENGINE_STACK "
                      f"{ENGINE_STACK >> 20} MiB): compat.py is refused, never parsed on the main thread")
    box: dict = {}

    def run():
        try:
            box["out"] = fn(text)
        except BaseException as e:  # noqa: BLE001  carried to the caller without its frames (they hold the tree)
            e.__traceback__ = e.__context__ = e.__cause__ = None
            box["err"] = e
    try:
        old = threading.stack_size(ENGINE_STACK)
    except (ValueError, RuntimeError, MemoryError) as e:
        return cannot(e)
    try:
        t = threading.Thread(target=run, name="assemble-parse", daemon=True)
        t.start()
    except (RuntimeError, MemoryError) as e:
        return cannot(e)
    finally:
        threading.stack_size(old)
    t.join()
    if "err" in box:
        raise box.pop("err")
    return box["out"]


def _fexprs(tok: str) -> list:
    """dbg6 D1 (C35): on 3.8-3.11 an f-string is one STRING token; its replacement fields (the expression of each
    `{...}`, up to a top-level `!` or `:`, and the fields nested in its format spec) are given back in parentheses."""
    q = tok.lstrip("bBrRuUfF")
    k = 3 if q[:3] in ('"""', "'''") else 1
    b, out = q[k:-k], []

    def field(i):                                          # b[i - 1] is the field's `{`; returns the index of its `}`
        j, d, qc = i, 0, None
        while j < len(b):
            c = b[j]
            if qc:
                qc = None if c == qc else qc
            elif c in "'\"":
                qc = c
            elif c in "([{":
                d += 1
            elif c in ")]}" and d:
                d -= 1
            elif c == "}" or d == 0 and (c == ":" or c == "!" and b[j + 1:j + 2] != "="):
                break
            j += 1
        out.append("(" + b[i:j] + ")")
        while j < len(b) and b[j] != "}":                  # the conversion and the spec, with its nested fields
            j = field(j + 1) + 1 if b[j] == "{" else j + 1
        return j
    i = 0
    while i < len(b):
        if b[i:i + 2] in ("{{", "}}"):
            i += 2
            continue
        i = (field(i + 1) if b[i] == "{" else i) + 1
    return out


def _shallow(text: str, base: int = 0) -> bool:
    """dbg5 D1 (the K-050 class in the parser): CPython's parser and AST builder recurse in C on a chain of unary or
    binary operators, attributes or calls, and die on SIGSEGV (3.8, 3.9) or MemoryError; the tokens are read
    iteratively and a statement deeper than ENGINE_DEPTH is refused before ast.parse sees it.
    f4_7 K-073 (HA35): an `elif` is an If nested in the orelse of the one before it, so a chain nests the tree once per
    elif across NEWLINEs (ast2obj_stmt on 3.8 at 10**6). `elif` counts the clauses of the chain open at each indentation
    level (a statement other than elif or else at that level ends it), and their sum over the levels open on the path
    must stay within ELIF_MAX; real code reaches 20 (HIDDEN_ASSUMPTIONS f4_6)."""
    import io
    import tokenize
    kw = {"not", "and", "or", "if", "else", "lambda", "in", "is", "await"}
    ops = {"+", "-", "*", "/", "//", "%", "**", "@", "<<", ">>", "&", "|", "^", "~", "<", ">", "<=", ">=", "==", "!=",
           ".", ":=", "->"}
    stack, lam, prev = [0], [0], None                    # f4_6 K-064: lam, the lambdas of each bracket level
    elif_, first = [0], True                               # f4_7 K-073: the open elif clauses of each indentation level
    try:
        for t in tokenize.generate_tokens(io.StringIO(text).readline):
            ty, s = t.type, t.string
            if ty == tokenize.INDENT:
                elif_.append(0)
            elif ty == tokenize.DEDENT:
                if len(elif_) > 1:
                    elif_.pop()
            elif first and ty not in (tokenize.NL, tokenize.COMMENT, tokenize.NEWLINE, tokenize.ENDMARKER):
                first = False                              # the first token of a statement at this level
                if ty == tokenize.NAME and s == "elif" and "elif_uncounted" not in MUT:
                    elif_[-1] += 1
                    if sum(elif_) > ELIF_MAX:
                        return False
                elif not (ty == tokenize.NAME and s == "else"):
                    elif_[-1] = 0
            if ty == tokenize.OP and s in ("(", "[", "{"):
                if s != "{" and prev is not None and (prev.string in (")", "]", "}") or prev.type in (
                        tokenize.NAME, tokenize.STRING, tokenize.NUMBER) and prev.string not in kw):
                    stack[-1] += 1                         # a trailer: a call or a subscript nests the tree
                stack.append(0)
                lam.append(0)
            elif ty == tokenize.OP and s in (")", "]", "}"):
                if len(stack) > 1:
                    stack.pop()
                    lam.pop()
            elif ty == tokenize.OP and s in (",", ":", ";", "="):
                stack[-1] = 0                              # a lambda's `:` or default `=` does not reset lam (HA32)
                if s == ";":
                    lam[-1] = 0                            # (a `;` starts no statement of this level: K-073 keeps)
            elif ty == tokenize.NEWLINE:
                stack, lam, first = [0], [0], True
            elif ty == tokenize.STRING and "f" in s[:3].lower().split(s[-1])[0] and "fstring_skip" not in MUT:
                at = base + len(stack) + sum(stack) + sum(lam)          # dbg6 D1: f-strings on 3.8-3.11 (C35)
                if not all(_shallow(e, at) for e in _fexprs(s)):
                    return False
            elif (ty == tokenize.OP and s in ops) or (ty == tokenize.NAME and s in kw):
                stack[-1] += 1
                if s == "lambda" and "lambda_reset" not in MUT:
                    lam[-1] += 1
            if base + len(stack) + sum(stack) + sum(lam) > ENGINE_DEPTH:
                return False
            if ty not in (tokenize.NL, tokenize.COMMENT, tokenize.INDENT, tokenize.DEDENT):
                prev = t
    except (SyntaxError, ValueError, tokenize.TokenError) as e:   # dbg7 E09: 3.12+ IndentationError past 100 levels
        if "tok_false" in MUT:                             # f4_7 revision mutant: dbg7 D4 undone
            return False
        raise Refused(f"ENGINE-TABLE: compat.py does not tokenize ({type(e).__name__}), refused before it is parsed")
    except (RecursionError, MemoryError):
        return False
    return True


def check_engine(engine: "str | None") -> None:
    """K-052 residual (HA27): the lock refuses unless the installed compat's MANIFEST_SCHEMA equals the mirror."""
    if "no_engine_cmp" in MUT:
        return
    engine = engine or os.environ.get("SWARMER_ENGINE") or os.path.dirname(_ENG)   # 5.5: the core engine folder
    if not engine:
        raise Refused("ENGINE-TABLE: no installed engine to compare the MANIFEST mirror with (--engine or SWARMER_ENGINE)")
    fields, km = engine_schema(engine)
    if fields != _MFIELDS or km != _MKEYMAPS:
        diff = sorted("/".join(p) for p in set(fields) ^ set(_MFIELDS)) + \
            sorted("/".join(p) for p in set(fields) & set(_MFIELDS) if fields[p] != _MFIELDS[p])
        raise Refused(f"ENGINE-TABLE: the installed compat MANIFEST_SCHEMA differs from the mirror "
                      f"({', '.join(diff[:5]) or 'keymaps'}): update assemble before the lock")


def anchors(root: str, names: dict = NAMES) -> "dict[str, str]":
    """crossroads evidence anchors «name@created» → convening folder; the twin of crossroads.load_convening: MANIFEST
    first, then MANIFESTO with the Italian keys (X8); a duplicated anchor resolves nowhere (D3); a bad file is skipped."""
    out: dict = {}
    try:
        st = state_dir(root, names)
    except Refused:
        return {}
    for d in _listdir(root, st):
        for mn in names["MANIFEST.json"]:
            try:
                _, b = safe_read(root, f"{st}/{d}/{mn}")
            except Refused as e:
                if str(e) == "missing" or "fallback_any" in MUT:   # D5/P2: crossroads falls back only when there is no file
                    continue
                break
            try:
                m = jload(b)
                if not isinstance(m, dict) or _xr_refuses(m):
                    break
                a = f"{m.get('name', m.get('nome'))}@{m.get('created', m.get('creato'))}"
                if None in (m.get('name', m.get('nome')), m.get('created', m.get('creato'))):
                    break
            except (ValueError, AttributeError, TypeError, RecursionError):
                break                                      # T19(a): a planted bad MANIFEST skips its folder only
            out[a] = None if a in out else f"{st}/{d}"
            break
    return {a: d for a, d in out.items() if d is not None}


def _rests(root: str, rests, depth: int, seen: set) -> str:
    if not isinstance(rests, list):
        raise ValueError("rests_on is not a list")
    for r in rests:
        if not isinstance(r, dict) or not isinstance(r.get("path"), str) or not isinstance(r.get("sha256"), str):
            raise ValueError("a rests_on entry is not {path, sha256}")
        try:
            _, rb = safe_read(root, r["path"])
        except Refused as e:
            return f"cert rests on a refused file: {e}"
        if H(rb) != r["sha256"]:
            return f"cert rests on a changed file: {r['path']}"
        if os.path.basename(r["path"]) == "CERT.json":    # T20: transitive, with a depth cap and a cycle guard
            if r["path"] in seen or depth >= CERT_DEPTH:
                return "cert chain too deep or cyclic"
            sub = jload(rb)
            if not isinstance(sub, dict):
                raise ValueError("a CERT.json is not an object")
            why = _rests(root, sub.get("rests_on", []), depth + 1, seen | {r["path"]})
            if why != "ok":
                return why
    return "ok"


def check_cert(root: str, ref: str, anc: dict) -> "tuple[dict | None, str | None, str]":
    """EVIDENCE «<anchor>/<path>@<sha12>» naming a CERT.json inside the anchor's folder (T26(d): no `.` or `..`): the
    sha12 matches, verdict admit, typed fields (T11), and every file it rests on verifies, transitively (T20).
    Returns (cert, full sha256, reason); a malformed certificate refuses this certificate only."""
    m = re.fullmatch(EVID_RE, ref)
    if not m or m.group(1) not in anc:
        return None, None, "evidence is not a CERT.json@sha12 under a known anchor"
    if any(c in (".", "..") for c in m.group(2).split("/")):
        return None, None, "evidence leaves its convening folder"
    rel = f"{anc[m.group(1)]}/{m.group(2)}"
    try:
        _, b = safe_read(root, rel)
    except Refused as e:
        return None, None, f"CERT.json refused: {e}"
    if H(b)[:12] != m.group(3):
        return None, None, "CERT.json changed since cited"
    try:
        cert = jload(b)
        if not isinstance(cert, dict):
            raise ValueError("CERT.json is not an object")
        if cert.get("verdict") != "admit":
            return None, None, "certificate does not admit"
        if not isinstance(cert.get("admits"), list) or not all(isinstance(x, str) and re.fullmatch(r"[0-9a-f]{64}", x)
                                                               for x in cert["admits"]):
            raise ValueError("admits is not a list of sha256")
        if cert.get("section", "data") not in ("data", "instructions"):
            raise ValueError("section is not data or instructions")
        why = _rests(root, cert.get("rests_on", []), 0, {rel})
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError) as e:
        return None, None, f"malformed CERT.json: {e}"
    return (cert, H(b), "ok") if why == "ok" else (None, None, why)


def rec_dir(names: dict, root: str = ".") -> "list[str]":
    return store_dirs(root, names)[0]


def records_digest(root: str, names: dict = NAMES) -> str:
    """T22: the digest of the records folder (name, sha256 or refusal), taken by the caller before crossroads check
    and recomputed by the lock: any record added or changed in between withholds every admission."""
    rows = []
    for rd in rec_dir(names, root):
        for fn in _listdir(root, rd):
            try:
                _, b = safe_read(root, f"{rd}/{fn}")
                rows.append(f"{rd}/{fn}\t{H(b)}\n")
            except Refused as e:
                rows.append(f"{rd}/{fn}\trefused: {e}\n")
    return H("".join(rows).encode())


NO_CHANNEL = ("owner records fail closed: the lock has no attestation from the owner store of crossroads 1.2 and later "
              "(U-b96c56db6828, U-a3d412cadc9e)")
CHECKS = "checks.py"
_CHECKS: list = []       # [module]: checks.py is compiled once per process, from the bytes its MANIFEST.tsv row pins


def _checks():
    """6.0 (LOCK): engine/ecc_core/checks.py, the one reader of the owner channel (its owner_bytes loads crossroads'
    owner.py through its own pin). The bytes that run are the bytes hashed against the pinned MANIFEST.tsv; Refused when
    they differ or the module does not load (Python below 3.10). A module of its own: never convene's `checks`."""
    if _CHECKS:
        return _CHECKS[0]
    try:
        with open(os.path.join(_ENG, ENGINE_MANIFEST), "rb") as f:
            mb = f.read()
        with open(os.path.join(_ENG, CHECKS), "rb") as f:
            src = f.read()
    except OSError as e:
        raise Refused(f"{CHECKS}: {e.strerror or e}")
    row = f"{CHECKS}\t{len(src)}\t{H(src)}"
    if H(mb) != ENGINE_MANIFEST_SHA256 or row not in mb.decode("utf-8", "replace").split("\n"):
        raise Refused(f"engine-unpinned: {CHECKS} is not the one the pinned {ENGINE_MANIFEST} lists")
    m = type(sys)("swarmer_ecc_checks")
    m.__file__ = os.path.join(_ENG, CHECKS)
    try:
        exec(compile(src, m.__file__, "exec", dont_inherit=True), m.__dict__)
    except Exception as e:  # noqa: BLE001  its FloorError below 3.10 included: fail closed, and say why
        raise Refused(f"{CHECKS} does not load: {e}")
    _CHECKS.append(m)
    return m


def owner_channel(root: str, names: dict = NAMES, only: "set | None" = None) -> "tuple[dict | None, str]":
    """6.0 (LOCK, U-a3d412cadc9e): record id → sha256 of the bytes the owner store vouches for (checks.owner_bytes), for
    the user records of the project's store (`only`: these ids alone); no bytes, no entry. (None, why) when the store
    as a whole gives nothing: no store this uid can read, an unpinned checks.py or owner.py, Python below 3.10.
    Nothing outside the engine names the store: no option, no environment variable, no file of the project. A record
    that another vouched record supersedes has no entry, also when the project no longer holds the second one.
    An agent's uid has no store, so there every admission is withheld."""
    dirs, ambiguous = store_dirs(root, names)
    ids = sorted({fn[:-3] for rd in dirs for fn in _listdir(root, rd) if re.fullmatch(r"U-[0-9a-f]{12}\.md", fn, re.ASCII)
                  and (only is None or fn[:-3] in only)})
    if not ids:
        return {}, "ok"
    if ambiguous:
        return None, f"crossroads store is ambiguous ({ambiguous})"
    try:
        K = _checks()
        own = K._owner_dir()
        if not own or not os.path.isdir(own):
            return None, "this uid has no owner store"
        mod = K._u2()
        if mod is None or getattr(mod, "REFUSED", None):
            return None, str(K.U2_LOAD_ERROR)
        gone = set()
        for fn in sorted(os.listdir(os.path.join(own, "records"))):
            b = K._approved_copy(fn[:-3]) if fn.endswith(".md") else None
            f = parse_record(b.decode("utf-8", "replace")) if b is not None else {}
            gone |= {x for k in K.SUPERSEDE_KEYS for v in f.get(k, []) for x in v.split()}
        state = os.path.join(root, state_dir(root, names))
        got = {rid: K.owner_bytes(state, rid) for rid in ids if rid not in gone}
    except Refused as e:
        return None, str(e)
    except Exception as e:  # noqa: BLE001  an unreadable store or a changed interface: fail closed, and say why
        return None, f"the owner store cannot be read ({type(e).__name__})"
    return {rid: H(b) for rid, b in got.items() if b is not None}, "ok"


def readmitted(root: str, rows: "list[dict]") -> "list[bool]":
    """6.0 (LOCK): ASSEMBLY_LOCK.json is a plain file, so an admission written in it is a claim. For each row, whether it
    holds now: the owner channel vouches for `admitted_by`, whose project file has those very bytes and cites `cert`,
    and that certificate admits the row's sha256 (as instructions, for a `served` row). Asked at every build."""
    ids = {s["admitted_by"] for s in rows if isinstance(s.get("admitted_by"), str)}
    channel = owner_channel(root, NAMES, ids)[0] if ids else {}
    if not channel:
        return [False] * len(rows)
    recs, anc = {}, anchors(root, NAMES)
    for rd in store_dirs(root, NAMES)[0]:
        for rid, sh in channel.items():
            try:
                _, b = safe_read(root, f"{rd}/{rid}.md")
            except Refused:
                continue
            f = parse_record(b.decode("utf-8"))
            if H(b) == sh and is_owner(f):
                recs[rid] = " ".join(f.get("EVIDENCE", [])).split()
    out = []
    for s in rows:
        rid, ev = s.get("admitted_by"), s.get("cert")
        ok = isinstance(rid, str) and isinstance(ev, str) and ev in recs.get(rid, [])
        cert, csha, _ = check_cert(root, ev, anc) if ok else (None, None, "")
        out.append(bool(cert) and csha == s.get("cert_sha256") and s["sha256"] in cert["admits"] and
                   (s["status"] == "data" or cert.get("section") == "instructions"))
    return out


def owner_admissions(root: str, policy: dict, findings_text: "str | None", findings_rc: "int | None" = None,
                     digest: "str | None" = None, names: dict = NAMES, channel: "dict | None" = None,
                     report: "list | None" = None, why_none: str = "") -> "tuple[dict, list, str]":
    """item sha256 → (record id, cert ref, section, cert sha256) for every live owner record whose EVIDENCE cites a
    valid CERT.json admitting it; the live owner records (id, path, sha256, bytes); and the admission state («ok» or
    the reason every admission is withheld).
    AT-042-3 (K-042-1, U-b96c56db6828): `crossroads decide` defaults to BY user, AUTHORITY owner, so a record written by
    an agent is byte-identical to the user's. A record admits only when `channel` (record id → sha256, attested by the
    user-only channel) names it with its exact sha256. channel None withholds every admission: the caller has none, or
    owner_channel() gave none and `why_none` is its reason. `report` gets one (id, state) per owner record, which the lock
    prints for G0."""
    recs, superseded, unreadable = {}, set(), []
    dirs, ambiguous = store_dirs(root, names)
    for rd in dirs:
        for fn in _listdir(root, rd):
            path = f"{rd}/{fn}"
            try:
                p, b = safe_read(root, path)
            except Refused as e:
                if fn.endswith(".md"):
                    unreadable.append(f"{fn}: {e}")         # T05/F1: a withdrawal never depends on a readable file
                continue
            f = parse_record(b.decode("utf-8"))
            if "superseded_admits" not in MUT:                # T24/F1: every record's SUPERSEDES withdraws, any author
                superseded |= {s for v in f.get("SUPERSEDES", []) for s in v.split() if s != "none"}
            if fn.endswith(".md") and classify(policy, path)["kind"] == "owner_record" and is_owner(f):
                recs[fn[:-3]] = (p, H(b), f, b)
    bad, state = parse_findings(findings_text, findings_rc)
    if state == "ok" and ambiguous:
        bad, state = None, f"crossroads store is ambiguous ({ambiguous})"
    if state == "ok" and channel is None and "no_channel_ok" not in MUT:
        bad, state = None, NO_CHANNEL + (f": {why_none}" if why_none else "")
    if state == "ok" and unreadable:
        bad, state = None, f"records folder holds an unreadable record ({unreadable[0]})"
    if state == "ok" and "exit_code_only" not in MUT and digest != records_digest(root, names):
        bad, state = None, "records changed since crossroads check (digest missing or different)"
    anc = anchors(root, names)
    adm = {}
    for rid, (p, sh, f, _) in sorted(recs.items()):
        why = ("superseded" if rid in superseded else f"withheld: {state}" if bad is None else
               f"withheld: crossroads {sorted(bad.get(rid, set()) - INFO_OK)[0]}" if bad.get(rid, set()) - INFO_OK else
               "withheld: no user-channel attestation of this sha256"
               if channel is not None and channel.get(rid) != sh and "no_channel_ok" not in MUT else "live")
        if report is not None:
            report.append((rid, p, sh, why))
        if why != "live":
            continue                                       # fail closed; T17: an allow-list of per-record codes
        for ev in " ".join(f.get("EVIDENCE", [])).split():
            cert, csha, why = check_cert(root, ev, anc)
            if cert:
                for item in cert["admits"]:
                    adm.setdefault(item, (rid, ev, cert.get("section", "data"), csha))
    live = [(rid, p, sh, b) for rid, (p, sh, f, b) in sorted(recs.items()) if rid not in superseded]
    return adm, live, state


# --- the seals of the file's own convening (T06, T07 / F7), bounded and per line (T19(b)) ---
def _seals(root: str, conv_dir: str, names: dict) -> "tuple[dict, dict, list]":
    rows: "dict[str, list]" = {}
    for sn in names["SEALS.jsonl"]:
        try:
            _, sb = safe_read(root, f"{conv_dir}/{sn}", utf8=False)
        except Refused:
            continue
        if "seals_file_decode" in MUT:
            sb.decode("utf-8")                              # the round-2 behaviour (mutant): one bad byte drops all
        for raw in sb.split(b"\n"):                      # round 3 (HA4): one bad line drops that line only
            try:
                line = raw.decode("utf-8")
                s = jload(line) if line.strip() else None
                if isinstance(s, dict) and isinstance(s.get("file"), str) and isinstance(s.get("sha256"), str):
                    n = s.get("bytes", s.get("byte"))
                    rows.setdefault(s["file"], []).append((s["sha256"], n if type(n) is int and n >= 0 else None))
            except (ValueError, RecursionError):
                continue
    fps, unread = {}, []
    def _order(fn):                                        # dbg5 D4: sorted names put f4_2 before f4 and f4_10
        m = re.fullmatch(r"GATE_f([0-9]+)(?:_([0-9]+))?(_.*)?\.json", fn, re.ASCII)
        return (1, int(m.group(1)), int(m.group(2) or 1), m.group(3) or "") if m else (0, 0, 0, fn)
    read_ = []
    for fn in (_listdir(root, conv_dir) if "gate_name_order" in MUT else sorted(_listdir(root, conv_dir), key=_order)):
        if re.fullmatch(r"GATE_[A-Za-z0-9_]+\.json", fn) if "gate_no_hyphen" in MUT else GATE_RE.fullmatch(fn):
            try:                                           # K-058: HA21 (the class) and HA22 (the cap, a named reason)
                _, gb = safe_read(root, f"{conv_dir}/{fn}", max_bytes=GATE_CAP)
                g = jload(gb)
                fp = g.get("fingerprints", g.get("impronte", {} if "gate_empty_ok" in MUT else None)) \
                    if isinstance(g, dict) else None                                         # dbg5 D5
                if not isinstance(fp, dict):
                    raise Refused("no fingerprints object")
                read_.append((_gate_time(g), len(read_), {k: v for k, v in fp.items() if isinstance(v, str)}))
            except (Refused, ValueError, RecursionError, MemoryError) as e:   # f4_5 revision: C31's class here too
                unread.append(f"{fn}: {e}"[:200] if not isinstance(e, MemoryError) else f"{fn}: MemoryError")
    # f4_6 K-065 (HA31): the newest gate by its own time field wins a shared key; the round order breaks a tie and
    # orders a gate without a readable time before every timed one (the engine writes `time`/`ora` in every gate)
    for _, _, fp in (read_ if "gate_round_order" in MUT else sorted(read_, key=lambda x: (x[0], x[1]))):
        fps.update(fp)
    return rows, fps, ([] if "gate_silent" in MUT else unread)


_GATE_T = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]{1,6}))?"
                     r"(Z|[+-][0-9]{2}:[0-9]{2})?", re.ASCII)


def _gate_time(g: dict) -> tuple:
    """f4_6 K-065: a gate's `time` (it: `ora`), as convene.py's now() writes it (YYYY-MM-DDTHH:MM:SS[.ffffff], then
    +HH:MM, -HH:MM, Z or nothing, which is UTC), as a sort key in UTC seconds; (0, 0.0) for anything else. dbg6 D2:
    read by one regex and calendar.timegm, so every interpreter gives the same key (C36(c)) and no date module (T36)."""
    import calendar
    t = g.get("time", g.get("ora"))
    m = _GATE_T.fullmatch(t) if isinstance(t, str) else None
    if not m:
        return (0, 0.0)
    y, mo, d, h, mi, s = (int(x) for x in m.group(1, 2, 3, 4, 5, 6))
    z, off = m.group(8), 0
    if z and z != "Z":
        if int(z[1:3]) > 23 or int(z[4:6]) > 59:
            return (0, 0.0)
        off = (-1 if z[0] == "-" else 1) * (int(z[1:3]) * 3600 + int(z[4:6]) * 60)
    if not (y >= 1 and 1 <= mo <= 12 and 1 <= d <= calendar.monthrange(y, mo)[1] and h < 24 and mi < 60 and s < 60):
        return (0, 0.0)
    return (1, calendar.timegm((y, mo, d, h, mi, s, 0, 0, 0)) - off + int((m.group(7) or "0").ljust(6, "0")) / 1e6)


def _by_path(table: dict, rroot: str, rel: str, many: bool = False):
    """Round 3 (HA2): a seal row or a gate fingerprint is keyed by the absolute path the engine resolved at seal or gate
    time. The exact key wins; only when it is absent, the keys that end in /<rel> (the same file, the project moved or
    mounted elsewhere) are used: every row of them (many) or their one common value (else None)."""
    ap = os.path.join(rroot, rel)
    if ap in table:
        return table[ap]
    hits = [v for k, v in table.items() if isinstance(k, str) and k.endswith("/" + rel) and "moved_root_off" not in MUT]
    if many:
        return [x for v in hits for x in v]
    return hits[0] if len({json.dumps(v) for v in hits}) == 1 else None


def _conv_dir(path: str, names: dict = NAMES) -> "str | None":
    st = "|".join(map(re.escape, names["state"]))           # AT-042-9: the state folder of every language
    m = re.match(rf"((?:{st})/[0-9]{{8}}-[^/]+)/", path)
    return m.group(1) if m else None


def cited_records(root: str, conv: str, names: dict = NAMES) -> set:
    """T30/P-prest-1: the owner records the question touches = the U ids cited in the contract and its amendments."""
    ids = set()
    for fn in _listdir(root, conv):
        if fn in names["contract"] or re.fullmatch(AMEND_RE, fn):   # round 3 (HA5, lock side)
            try:
                ids |= set(re.findall(r"U-[0-9a-f]{12}", safe_read(root, f"{conv}/{fn}")[1].decode("utf-8")))
            except Refused:
                pass
    return ids


# --- lock: before G0 ---
def lock(root: str, conv: str, policy_rel: str, candidates: "list[dict]", findings_text: "str | None",
         findings_rc: "int | None" = None, records_digest_: "str | None" = None, lang: str = "en",
         names: "dict | None" = None, channel: "dict | None" = None, engine: "str | None" = None,
         why_none: str = "") -> dict:
    """candidates: [{path, roles: [..] | ["*"], phases: [..] | ["*"]}] (from the extensions' provides lists).
    Writes <conv>/f0/ASSEMBLY_LOCK.json and <conv>/f0/blobs/<sha256>; returns the lock with its admissions."""
    names = dict(NAMES, **(names or {}))
    header(lang)                                           # Refused for a language without a header
    check_engine(engine)                                   # K-052 residual (HA27): before any byte is read or written
    policy, psha = load_policy(root, policy_rel, names)
    _, cb = safe_read(root, f"{conv}/{contract_name(root, conv, names)}")
    try:                                                   # MF5 (C1): the admission delta since the last lock
        _, pb = safe_read(root, f"{conv}/f0/ASSEMBLY_LOCK.json")
        prev = {(s["admitted_by"], s["sha256"], s["status"]) for s in jload(pb).get("sources", [])
                if isinstance(s, dict) and s.get("admitted_by")}
    except (Refused, ValueError, AttributeError, TypeError, KeyError, RecursionError):
        prev = set()
    report: list = []
    adm, live, adm_state = owner_admissions(root, policy, findings_text, findings_rc, records_digest_, names, channel,
                                            report, why_none)
    seal_cache: dict = {}
    rroot = os.path.realpath(root)
    cap_all = max_cap(policy)
    sources, blobs = [], {}
    for c in candidates:
        scope = {"roles": sorted(c.get("roles", ["*"])), "phases": sorted(c.get("phases", ["*"]))}
        try:
            path, data = safe_read(root, c["path"], max_bytes=cap_all)   # D7: refused before it is read
        except Refused as e:
            sources.append({"path": c["path"], "sha256": None, "bytes": 0, "status": "refused", "reason": str(e),
                            "scope": scope, **dict(policy["default"]), "admitted_by": None, "cert": None,
                            "cert_sha256": None, "sealed_prefix_bytes": None})
            continue
        cl = classify(policy, path)
        prefix, gnote = None, ""
        if cl["tier"] in ("T0", "T1"):
            cd = _conv_dir(path, names)
            if cd not in seal_cache:
                seal_cache[cd] = _seals(root, cd, names) if cd else ({}, {}, [])
            rows, fps, gunread = seal_cache[cd]
            mine = _by_path(rows, rroot, path, many=True)
            whole = any(sh == H(data) for sh, _ in mine) or _by_path(fps, rroot, path) == H(data)
            if not whole and "tail_t1" not in MUT:
                pre = [n for sh, n in mine if n is not None and n <= len(data) and H(data[:n]) == sh]
                if pre and cl["tier"] == "T1":
                    prefix = max(pre)                       # F7: any row, the longest sealed prefix
                elif cl["tier"] == "T1" or mine:
                    cl = dict(policy["default"], kind="unsealed" if not mine else "changed_after_seal")  # X1/F3
                    gnote = f"; gate not read: {'; '.join(gunread)}" if gunread else ""   # K-058 (HA22)
        parts = [(data[:prefix], cl), (data[prefix:], dict(policy["default"], kind="tail_after_seal"))] \
            if prefix is not None else [(data, cl)]
        for chunk, k in parts:
            try:
                chunk.decode("utf-8")
            except UnicodeDecodeError:                     # a seal boundary inside a character
                k = dict(k, kind="refused_split")
            sh = H(chunk)
            row = {"path": path, "sha256": sh, "bytes": len(chunk), "scope": scope, **k,
                   "sealed_prefix_bytes": prefix, "admitted_by": None, "cert": None, "cert_sha256": None}
            if k.get("kind") == "refused_split":
                row.update(status="refused", reason="seal boundary splits a character")
            elif len(chunk) > k["cap"] and "truncate" not in MUT:
                row.update(status="refused", reason=f"over the cap of {k['cap']} B")
            elif k["class"] == "L" and k["render"] == "pointer":
                row.update(status="data", reason="L pointer")
                blobs[sh] = chunk
            elif sh in adm and k["class"] in ("U", "E"):
                rid, ev, section, csha = adm[sh]
                ok_instr = section == "instructions" and (k["tier"] in ("T0", "T1") or "instr_any_tier" in MUT)
                if ok_instr and any(re.match(r"--- (data|end) ", ln) for ln in chunk.decode("utf-8").split("\n")):
                    row.update(status="refused", reason="fence-like line in an instruction block",
                               admitted_by=rid, cert=ev, cert_sha256=csha)
                    sources.append(row)
                    continue
                row.update(status="served" if ok_instr else "data", admitted_by=rid, cert=ev, cert_sha256=csha,
                           reason="admitted" + ("" if ok_instr or section != "instructions" else
                                                ", instructions refused below T1: served as data"))
                blobs[sh] = chunk
            else:
                row.update(status="refused", reason="not admitted (U/E/X? without a live owner record and CERT.json)"
                           + ("" if adm_state == "ok" else f"; every admission withheld: {adm_state}"))
            if gnote and k.get("kind") in ("unsealed", "changed_after_seal"):
                row["reason"] += gnote
            sources.append(row)
    used = {s["admitted_by"] for s in sources if s["status"] in ("served", "data") and s["admitted_by"]}
    cited = cited_records(root, conv, names)
    have = {s["path"] for s in sources}                    # P-prest-1: a set, not a scan per record
    for rid, p, sh, b in live:                             # T30: only the records the question touches
        if p not in have and (rid in cited or rid in used):
            k = classify(policy, p)
            sources.append({"path": p, "sha256": sh, "bytes": len(b), "scope": {"roles": ["*"], "phases": ["*"]}, **k,
                            "sealed_prefix_bytes": None, "admitted_by": None, "cert": None, "cert_sha256": None,
                            "status": "data" if k["render"] == "pointer" else "refused", "reason": "L pointer"})
            if k["render"] == "pointer":
                blobs[sh] = b                              # X2/F4: the pointed bytes are locked, sealed by G0
            have.add(p)
    if "unsorted" not in MUT:
        sources.sort(key=lambda s: (s["tier"], s["kind"], s["path"], s["sha256"] or ""))
    for i, s in enumerate(sources):
        s["i"] = i
    for sh in sorted(blobs):
        rel = f"{conv}/f0/blobs/{sh}"
        try:
            _, have_b = safe_read(root, rel, max_bytes=None)
            if H(have_b) == sh:
                continue                                   # an existing blob is re-verified, never trusted
        except Refused:
            pass
        safe_write(root, rel, blobs[sh])
    lk = {"format": LOCK_FORMAT, "convening": conv, "seed": H(cb), "lang": lang,
          "policy": {"path": policy_rel, "sha256": psha},
          "findings_sha256": H(findings_text.encode()) if findings_text is not None else None,
          "findings_rc": findings_rc, "records_digest": records_digest(root, names), "admission": adm_state,
          "sources": sources}
    safe_write(root, f"{conv}/f0/ASSEMBLY_LOCK.json", dump(lk).encode())
    now = {(s["admitted_by"], s["sha256"], s["status"]) for s in sources if s["admitted_by"]}
    # not part of the lock file (its format is FORMATS_2 1b): what the CLI prints for the user's yes at G0
    lk["_report"] = {"owners": report, "added": sorted(now - prev), "removed": sorted(prev - now),
                     "cited": sorted(cited), "cited_served": sorted(r for r, *_ in live if r in cited),
                     "cited_over_k": len({r for r, *_ in live if r in cited}) > K005_K,   # r4: served, not cited
                     "gates_unread": sorted({u for v in seal_cache.values() for u in v[2]})}   # K-058
    return lk


# --- rendering: escaping, nonce, fences ---
def _invisible(o: int) -> bool:
    return any(a <= o <= b for a, b in DICP)


def escaped(o: int) -> bool:
    """MF1: membership in the frozen table (C* but TAB, Zl, Zp under UCD 13.0.0, and DICP), by bisection."""
    if "esc_cc_only" in MUT:                               # T49's m2 (`cat == "Cc"`), as a mutant of the table
        return (o < 32 and o != 9) or 0x7F <= o <= 0x9F or o in (0x2028, 0x2029) or _invisible(o)
    k = bisect_right(_ESC_LO, o) - 1
    return k >= 0 and ESC_RANGES[k][0] <= o <= ESC_RANGES[k][1]


def escape(line: str) -> str:
    """D5: every backslash is doubled, so the escape is injective; X12 and MF1: every code point of the frozen table
    becomes \\u{XXXX}; TAB stays. No `unicodedata`: byte-equal on every interpreter (AT-042-1)."""
    if "no_escape" in MUT:
        return line
    if "esc_no_double" in MUT:                             # round 2 revision: the avversario's M11 (no doubling)
        return "".join(f"\\u{{{ord(ch):04X}}}" if escaped(ord(ch)) else ch for ch in line)
    return "".join(f"\\u{{{ord(ch):04X}}}" if escaped(ord(ch)) else ch for ch in line.replace("\\", "\\\\"))


def nonce(seed: str, brief: str, shas: "list[str]") -> str:
    if "clock" in MUT:
        import time
        seed = seed + repr(time.time())
    return H(("swarmer-fence/1\n" + seed + "\n" + brief + "\n" + "".join(s + "\n" for s in sorted(shas))).encode())[:32]


def _lines(text: str) -> "list[str]":
    ls = text.splitlines() if "no_escape" in MUT else text.split("\n")
    return ls[:-1] if ls and ls[-1] == "" else ls


def withdrawals(root: str, names: dict = NAMES) -> "set | None":
    """MF5 (remove-only mid-convening emit): the record ids that any readable record supersedes now; None (withdraw
    every admission) when the store is ambiguous or a record .md is unreadable. Read at emit and at verify alike, so
    A06 stays byte-equal; it can only remove a source the lock admitted, never add one."""
    dirs, ambiguous = store_dirs(root, names)
    if ambiguous:
        return None
    out = set()
    for rd in dirs:
        for fn in _listdir(root, rd):
            try:
                _, b = safe_read(root, f"{rd}/{fn}")
            except Refused:
                if fn.endswith(".md"):
                    return None
                continue
            out |= {x for v in parse_record(b.decode("utf-8")).get("SUPERSEDES", []) for x in v.split() if x != "none"}
    return out


def build(root: str, lk: dict, brief: str, role: str, phase: str, lang: "str | None" = None,
          withdrawn: "set | None" = frozenset()) -> "tuple[str | None, str | None]":
    """INPUTS.md and ASSEMBLY.json text for one brief, from the lock and the blobs only (None, None when nothing is
    served: the input is off for that brief and neither file is written). `withdrawn`: record ids withdrawn since the
    lock (None: all), whose admitted sources are dropped (MF5, remove only)."""
    if not isinstance(role, str) or not re.fullmatch(ROLE_RE, role) or not isinstance(phase, str) \
            or not re.fullmatch(PHASE_RE, phase):
        raise Refused("role or phase is not an identifier")   # T13/S6
    lang = lk.get("lang", "en") if lang is None else lang
    if lang != lk.get("lang", "en"):
        raise Refused(f"language {lang} differs from the lock's {lk.get('lang')}")   # T10/X10
    conv = lk["convening"]
    blobs = f"{conv}/f0/blobs"
    rows = []
    # 6.0 (LOCK): only an L pointer is served without an admission; any other text needs one that holds now
    claims = [s for s in lk["sources"] if s["status"] == "served" or s["status"] == "data" and s["render"] != "pointer"]
    unheld = [s for s, ok in zip(claims, readmitted(root, claims)) if not ok and "lock_trusted" not in MUT]
    for s in lk["sources"]:
        r = dict(s)
        inscope = ("*" in s["scope"]["roles"] or role in s["scope"]["roles"]) and \
                  ("*" in s["scope"]["phases"] or phase in s["scope"]["phases"])
        if not inscope:
            continue
        if s["status"] in ("served", "data") and s.get("admitted_by") and "no_withdraw" not in MUT and \
                (withdrawn is None or s["admitted_by"] in withdrawn) or \
                s["status"] == "data" and s["render"] == "pointer" and withdrawn and _record(s) in withdrawn \
                and "no_withdraw" not in MUT:              # a superseded record is no longer pointed to either
            r.update(status="refused", reason="withdrawn after the lock (SUPERSEDES or an unreadable record)")
        elif any(s is x for x in unheld):
            r.update(status="refused", reason="the owner channel does not vouch for this admission now")
        if r["status"] in ("served", "data"):
            if s["render"] == "pointer":
                r["text"] = f"decision {_record(s)} ({blobs}/{s['sha256']})\n"
            else:
                _, b = safe_read(root, s["path"] if "no_lock" in MUT else f"{blobs}/{s['sha256']}", max_bytes=None)
                if "truncate" in MUT:
                    b = b[:s["cap"]]
                if H(b) != s["sha256"] and "no_lock" not in MUT and "truncate" not in MUT:
                    raise Refused(f"blob {s['sha256'][:12]} changed")
                r["text"] = b.decode("utf-8")
        rows.append(r)
    instr_rows = [r for r in rows if r["status"] == "served"]
    used = 0
    for r in instr_rows:                                   # the instruction cap: whole blocks only, never truncated
        if used + len(r["text"].encode()) > INSTR_CAP:
            r.update(status="refused", reason=f"instruction cap {INSTR_CAP} B")
        else:
            used += len(r["text"].encode())
    data_rows = [r for r in rows if r["status"] == "data"]
    while True:                                            # quarantine to a fixpoint: no data source holds the nonce
        n = nonce(lk["seed"], brief, [r["sha256"] for r in data_rows])
        hit = [r for r in data_rows if n in r["text"]]
        if not hit:
            break
        for r in hit:
            r.update(status="quarantined", reason="contains the fence nonce")
        data_rows = [r for r in data_rows if r["status"] == "data"]
    served = [r for r in rows if r["status"] == "served"]
    if not served and not data_rows:
        return None, None
    out, prov = [], []

    def put(text, section, src=None, src_line=None, sha=None):
        out.append(text)
        prov.append({"n": len(out), "section": section, "src": src, "src_line": src_line,
                     "sha256": sha if sha is not None else H(text.encode())})

    for h in header(lang):
        put(h.format(role=role, phase=phase), "instructions")
    for r in served:
        for j, ln in enumerate(_lines(r["text"]), 1):
            put(escape(ln), "instructions", r["i"], j, H(ln.encode()))
    put(f"--- data {n} ---", "data")
    for r in data_rows:
        put(f"| [{r['i']}] {r['tier']} {r['kind']} {escape(r['path'])}@{r['sha256'][:12]}", "data", r["i"], 0)
        for j, ln in enumerate(_lines(r["text"]), 1):     # D6: a generated pointer line is src_line 0
            put(("" if "no_prefix" in MUT else "| ") + escape(ln), "data", r["i"],
                0 if r["render"] == "pointer" else j, H(ln.encode()))
    put(f"--- end {n} ---", "data")
    text = "\n".join(out) + "\n"
    srcs = [dict({k: r.get(k) for k in ("i", "tier", "kind", "path", "sha256", "sealed_prefix_bytes", "admitted_by",
                                        "cert", "status", "reason")}, record=_record(r)) for r in rows]   # K-002

    def tot(sec):
        ls = [o for o, p in zip(out, prov) if p["section"] == sec]
        return {"bytes": sum(len(x.encode()) + 1 for x in ls), "lines": len(ls)}

    asm = {"format": FORMAT, "convening": conv, "brief": brief, "seed": lk["seed"], "nonce": n,
           "policy": lk["policy"], "sources": srcs, "lines": prov,
           "totals": {"instructions": tot("instructions"), "data": tot("data"),
                      "quarantined": sum(r["status"] == "quarantined" for r in rows),
                      "refused": sum(r["status"] == "refused" for r in rows)}}
    return text, dump(asm)


def _record(r: dict) -> str:
    b = os.path.basename(r["path"])
    return b[:-3] if re.fullmatch(r"U-[0-9a-f]{12}\.md", b) else r["path"]


def read_bound_lock(root: str, conv: str) -> "tuple[dict, list[str]]":
    """T14/S1 (C2): the lock is read once and must equal GATE_f0.json's fingerprint (LOCK-UNBOUND when the gate or
    its fingerprint is missing, LOCK-CHANGED when it differs). Returns (lock, findings)."""
    lock_rel = f"{conv}/f0/ASSEMBLY_LOCK.json"
    try:
        _, lb = safe_read(root, lock_rel)
        lk = jload(lb)
        if not isinstance(lk, dict) or lk.get("format") != LOCK_FORMAT:
            raise ValueError("lock format")
    except (Refused, ValueError, RecursionError) as e:
        return {}, [f"LOCK-UNREADABLE\t{lock_rel}\t{e}"]
    try:
        _, gb = safe_read(root, f"{conv}/GATE_f0.json")
        g = jload(gb)
        fps = g.get("fingerprints", g.get("impronte", {})) if isinstance(g, dict) else {}
        fp = _by_path(fps, os.path.realpath(root), lock_rel) if isinstance(fps, dict) else None   # HA2
    except (Refused, ValueError, RecursionError):
        fp = None
    if "unbound_ok" in MUT:
        return lk, []
    if fp is None:
        return lk, [f"LOCK-UNBOUND\t{lock_rel}\tGATE_f0.json does not bind the lock"]
    if fp != H(lb):
        return lk, [f"LOCK-CHANGED\t{lock_rel}\tdiffers from GATE_f0.json"]
    return lk, []


def read_lock(root: str, conv: str) -> dict:
    """The lock as written (no binding check): for `show` and tests; emit and verify use read_bound_lock."""
    _, b = safe_read(root, f"{conv}/f0/ASSEMBLY_LOCK.json")
    try:
        lk = jload(b)
    except ValueError as e:                                # K-052b: a refusal, never a traceback
        raise Refused(f"lock unreadable: {e}")
    if not isinstance(lk, dict) or lk.get("format") != LOCK_FORMAT:
        raise Refused("lock format")
    return lk


def emit(root: str, conv: str, brief: str, role: str, phase: str, lang: "str | None" = None) -> "list[str]":
    lk, bad = read_bound_lock(root, conv)
    if bad:
        raise Refused(bad[0].replace("\t", " "))
    _, pb = safe_read(root, lk["policy"]["path"])
    if H(pb) != lk["policy"]["sha256"]:
        raise Refused("policy changed since the lock")
    text, asm = build(root, lk, brief, role, phase, lang, withdrawals(root, NAMES))
    folder = f"{conv}/{os.path.dirname(brief)}"
    written = []
    for name, body in (("INPUTS.md", text), ("ASSEMBLY.json", asm)):
        if body is not None:
            written.append(os.path.join(root, safe_write(root, f"{folder}/{name}", body.encode())))
        else:
            safe_unlink(root, f"{folder}/{name}")         # T31 (f4 rerun): a brief that now serves nothing keeps no pair
    return written


def verify(root: str, conv: str, briefs: "list[tuple[str, str, str]]", lang: "str | None" = None,
           only_listed: bool = False) -> "list[str]":
    """A06: the lock bound by G0, the seed, the policy and every blob (pointed records included); then every
    (brief, role, phase) rebuilt and compared byte for byte; then any other INPUTS.md or ASSEMBLY.json (T21/C5)."""
    lk, finds = read_bound_lock(root, conv)
    if finds:
        return finds
    try:                                                   # the seed is the sha256 of CONTRACT.md at G0
        cn = contract_name(root, conv, NAMES)              # round 2 (AT-042-9): CONTRATTO.md in an Italian convening
        _, cb = safe_read(root, f"{conv}/{cn}")
        if H(cb) != lk["seed"]:
            finds.append(f"SEED-STALE\t{conv}/{cn}\tthe contract differs from the lock's seed")
    except Refused as e:
        finds.append(f"SEED-STALE\t{conv}/CONTRACT.md\t{e}")
    try:
        _, pb = safe_read(root, lk["policy"]["path"])
        if H(pb) != lk["policy"]["sha256"]:
            finds.append(f"POLICY-CHANGED\t{lk['policy']['path']}\t")
    except Refused as e:
        finds.append(f"POLICY-CHANGED\t{lk['policy']['path']}\t{e}")
    for s in lk["sources"]:
        if s["status"] in ("served", "data"):             # X2: pointer blobs are checked too
            try:
                _, b = safe_read(root, f"{conv}/f0/blobs/{s['sha256']}", max_bytes=None)
                if H(b) != s["sha256"]:
                    finds.append(f"BLOB-CHANGED\t{conv}/f0/blobs/{s['sha256']}\t")
            except Refused as e:
                finds.append(f"BLOB-CHANGED\t{conv}/f0/blobs/{s['sha256']}\t{e}")
    if finds:
        return finds
    expected = set()
    wd = withdrawals(root, NAMES)
    for brief, role, phase in briefs:
        try:
            text, asm = build(root, lk, brief, role, phase, lang, wd)
        except Refused as e:
            finds.append(f"REBUILD-REFUSED\t{conv}/{brief}\t{e}")
            continue
        d = os.path.dirname(brief)
        for name, body in (("INPUTS.md", text), ("ASSEMBLY.json", asm)):
            rel = f"{conv}/{d}/{name}"
            if body is not None:
                expected.add(rel)
            try:
                _, b = safe_read(root, rel, max_bytes=None)
                have = b.decode("utf-8")
            except Refused:
                have = None
            if have != body:
                finds.append(f"{'INPUTS' if name == 'INPUTS.md' else 'ASSEMBLY'}-CHANGED\t{rel}\t")
    if only_listed:
        return sorted(set(finds), key=finds.index)
    for dp, dns, fns in os.walk(os.path.join(root, conv)):  # T21/S9: a planted pair is named
        for fn in sorted(fns + [d for d in dns if os.path.islink(os.path.join(dp, d))]):
            if fn in ("INPUTS.md", "ASSEMBLY.json"):
                rel = os.path.relpath(os.path.join(dp, fn), root).replace(os.sep, "/")
                if rel not in expected:
                    finds.append(f"INPUTS-UNEXPECTED\t{rel}\tnot emitted for any listed brief")
    return sorted(set(finds), key=finds.index)


def launch_line(root: str, conv: str, brief: str) -> str:
    """MF5 (C5, economista-1): the line the computed task carries beside TASK.md: INPUTS.md's path and sha12."""
    rel = f"{conv}/{os.path.dirname(brief)}/INPUTS.md"
    try:
        _, b = safe_read(root, rel, max_bytes=None)
    except Refused:
        return f"Inputs: none for {conv}/{brief}"
    try:                                                   # round 3 (C05(d)): the pair, so check-launch sees both
        _, ab = safe_read(root, rel[:-len("INPUTS.md")] + "ASSEMBLY.json", max_bytes=None)
        asm = H(ab)[:12] if "launch_inputs_only" not in MUT else "-"
    except Refused:
        asm = "-"
    return (f"Inputs: {rel} sha12 {H(b)[:12]} assembly {asm} (read it with TASK.md; if its sha12 differs, stop and "
            f"report BLOCKED)")


def verify_brief(root: str, conv: str, brief: str, role: str, phase: str, lang: "str | None" = None) \
        -> "tuple[list[str], str | None]":
    """MF5/AT-042-5: the pre-launch verify of one brief (lock bound by G0, seed, policy, blobs, the pair rebuilt byte
    for byte); returns (findings, the launch line, or None when a finding stops the launch)."""
    finds = verify(root, conv, [(brief, role, phase)], lang, only_listed=True)
    return finds, (None if finds else launch_line(root, conv, brief))


def check_launch(root: str, conv: str, brief: str, line: str) -> None:
    """MF5/AT-042-5: at launch, INPUTS.md must still have the sha12 the verified launch line names (the window between
    verify and launch); LAUNCH-CHANGED otherwise. The window between launch and the agent's read stays (K-042-6): the
    agent checks the sha12 itself, as the line tells it."""
    if line != launch_line(root, conv, brief):
        raise Refused(f"LAUNCH-CHANGED {conv}/{os.path.dirname(brief)}/INPUTS.md or ASSEMBLY.json differs from the "
                      f"verified launch line")


def _argfile(path: str, what: str) -> bytes:
    """K-052b (HA18, T29): an argument file is the caller's own, read with META_CAP and no link followed in its last
    component; a missing, linked, oversized or unreadable file is a refusal (rc 2), never a traceback."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    except OSError as e:
        raise Refused(f"{what}: {e.strerror or e}")
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > META_CAP:
            raise Refused(f"{what}: not a regular file under the cap of {META_CAP} B")
        b = os.read(fd, META_CAP + 1)
        while len(b) <= META_CAP:
            more = os.read(fd, META_CAP + 1 - len(b))
            if not more:
                break
            b += more
        if len(b) > META_CAP:
            raise Refused(f"{what}: over the cap of {META_CAP} B")
        return b
    except OSError as e:
        raise Refused(f"{what}: {e.strerror or e}")
    finally:
        os.close(fd)


def _argtext(path: str, what: str) -> str:
    try:
        return _argfile(path, what).decode("utf-8")
    except UnicodeDecodeError:
        raise Refused(f"{what}: non-UTF-8 content")


def _argnames(path: str) -> dict:
    try:
        nm = jload(_argfile(path, "--names"))
    except ValueError as e:
        raise Refused(f"--names: not JSON ({e})")
    if not isinstance(nm, dict) or not all(isinstance(k, str) and isinstance(v, list) and
                                           all(isinstance(x, str) for x in v) for k, v in nm.items()):
        raise Refused("--names: not an object of name lists")
    for k, v in nm.items() if "names_unchecked" not in MUT else ():
        for x in v:
            try:
                x.encode("utf-8")
            except UnicodeEncodeError:
                raise Refused(f"--names: {k}: a non-UTF-8 name")
        if not v or any(x in ("", ".", "..") or "/" in x or "\x00" in x for x in v):
            raise Refused(f"--names: {k}: an empty list or a name that is not one path component")
    return dict(NAMES, **nm)


# f4_7 (AMENDMENT_15: K-071, K-075, K-076, ported from H-035's coordinator/H-035-r13-fix proto_r3): the run-time
# allow-list. ENGINE_MANIFEST.tsv lists every file of this folder (path, bytes, sha256); assemble.py, the trust root
# (K71-SELF), and README.md, which holds the pin and so cannot be hashed by a file the pin hashes, by name only. Its own
# sha256 is this constant, so the list cannot change without changing assemble.py. gen_manifest.py writes both.
ENGINE_MANIFEST = "MANIFEST.tsv"   # 5.5 (K-081): the core folder engine/ecc_core/
ENGINE_MANIFEST_SHA256 = "729c1737b0eb23c050720483c25fa159af1c9805a5a9b3cad6f936c80d718c65"   # sha256 of MANIFEST.tsv


def _pyc_header_ok(b: bytes, src: bytes) -> bool:
    """f4_8 arbitro-2 (VERDICT f4_7 §4.1): the 16-byte header of a pyc is checked as importlib checks it (the running
    interpreter's magic; flags 0 with the source's mtime and size, or a hash-based pyc whose hash is the source's), so
    marshal.loads, which the marshal docs say is not safe against crafted data, reads only a pyc that importlib itself
    would load for assemble.py, and a header-mismatched crafted file is never unmarshalled."""
    import _imp
    ext = sys.modules.get("_frozen_importlib_external")    # importlib's own module, always loaded at start-up
    if len(b) < 16 or ext is None or b[:4] != ext.MAGIC_NUMBER:
        return False
    flags = int.from_bytes(b[4:8], "little")
    if flags == 0:
        st = os.stat(__file__)
        return (int.from_bytes(b[8:12], "little") == (int(st.st_mtime) & 0xFFFFFFFF) and
                int.from_bytes(b[12:16], "little") == (st.st_size & 0xFFFFFFFF))
    if flags in (1, 3):
        key = getattr(_imp, "pyc_magic_number_token", None)    # 3.14+; up to 3.13 importlib's _RAW_MAGIC_NUMBER
        return b[8:16] == _imp.source_hash(key if key is not None else ext._RAW_MAGIC_NUMBER, src)
    return False


_OWN_OK: set = set()     # f4_8 rev (prestazioni T24b): (sha256 of the pyc, sha256 of assemble.py) pairs already compared equal


def _own_cache() -> set:
    """H-035 (debugger f4_11 D3): the one pyc importlib wrote for this module while a host imported it without -B, and
    its __pycache__ folder when it holds nothing else, are not refused when that pyc holds exactly the code of
    assemble.py as it is now; any other pyc is refused (a forged pyc of assemble.py itself has already run: K71-SELF)."""
    c = globals().get("__cached__")
    if not c or not os.path.isfile(c) or os.path.islink(c):
        return set()
    try:
        import marshal
        with open(c, "rb") as f:
            b = f.read()
        with open(__file__, "rb") as f:
            src = f.read()
        if not _pyc_header_ok(b, src) and "pyc_header_unchecked" not in MUT:
            return set()                                   # f4_8 arbitro-2: marshal never reads a pyc importlib would not
        key = (hashlib.sha256(b).digest(), hashlib.sha256(src).digest())
        if key not in _OWN_OK or "own_memo_off" in MUT:    # f4_8 rev T24b: compile once per process per (pyc, source)
            if marshal.loads(b[16:]) != compile(src, __file__, "exec", dont_inherit=True):
                return set()
            _OWN_OK.add(key)
        d = os.path.dirname(c)
        if "cache_listdir_out" in MUT:                     # f4_7 revision mutant: dbg7 D2 undone
            raise StopIteration
        return {c, d} if os.listdir(d) == [os.path.basename(c)] else {c}
    except StopIteration:
        return {c, d} if os.listdir(d) == [os.path.basename(c)] else {c}
    except Exception:  # noqa: BLE001  an unreadable or foreign pyc, or an unlistable folder, is not exempt
        return set()


def unpinned(root=None) -> "list[str]":
    """Every entry of the folder of assemble.py that the pinned ENGINE_MANIFEST.tsv does not list as it is: an extra
    file (a sibling with a stdlib name such as tokenize.py, fcntl.py or tomllib.py, an extension module, a pyc), any
    folder (a package folder, __pycache__; the folder holds none), any link, a non-regular file, a listed file that is
    missing or whose size or sha256 differs. Links are never followed. A manifest that is missing, linked, too large
    or not the pinned one is itself a hit (fail closed). H-042's engine is one module and imports no sibling, so
    there is no module-resolution step and no pinned finder (H-035 needs both for its 13 engine modules)."""
    root = os.path.realpath(root or _ENG)
    mp = os.path.join(root, ENGINE_MANIFEST)
    if "allow_any" in MUT:
        return []
    try:
        st = os.lstat(mp)
        if not stat.S_ISREG(st.st_mode) or st.st_size > (1 << 20):
            return [mp]
        with open(mp, "rb") as f:
            mb = f.read()
    except OSError:
        return [mp]
    if hashlib.sha256(mb).hexdigest() != ENGINE_MANIFEST_SHA256 and "manifest_any" not in MUT:
        return [mp]
    want = {}
    for ln in mb.decode("utf-8", "replace").split("\n")[1:]:
        c = ln.split("\t")
        if len(c) == 3:
            want[c[0]] = (c[1], c[2])
    own, hits, seen = _own_cache(), [], set()
    if os.path.islink(root) or not os.path.isdir(root):
        return [root]
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return [root]
    for n in names:
        q = os.path.join(root, n)
        if q in own or n == ENGINE_MANIFEST:
            continue
        if "seen_late" not in MUT:
            seen.add(n)                                    # dbg7 A11: a hit is recorded once
        try:
            st = os.lstat(q)
        except OSError:
            hits.append(q)
            continue
        if stat.S_ISDIR(st.st_mode):
            if n == "__pycache__" and want.get(n) == ("pyc", "-"):
                hits += _pyc_hits(q, want)                 # f4_8 K-081: the install layout's one allowed folder
            elif "allow_dirs" not in MUT:
                hits.append(q)                             # any folder: a package, __pycache__, tmp/
            continue
        if stat.S_ISLNK(st.st_mode) and "allow_links" in MUT and os.path.isfile(q):
            st = os.stat(q)
        if "seen_late" in MUT:                             # f4_7 revision mutant: dbg7 D3 undone
            seen.add(n)
        w = want.get(n)
        if w is None or not stat.S_ISREG(st.st_mode) or w == ("pyc", "-"):   # f4_8: a file named __pycache__ is a hit
            hits.append(q)
            continue
        if w[1] == "-":                                    # assemble.py: by name only
            continue
        if str(st.st_size) != w[0]:
            hits.append(q)
            continue
        try:
            with open(q, "rb") as f:
                b = f.read()
        except OSError:                                    # dbg7 A14: unreadable, so not the pinned bytes
            if "unread_raises" in MUT:                     # f4_7 revision mutant: dbg7 D1 undone
                raise
            hits.append(q)
            continue
        if hashlib.sha256(b).hexdigest() != w[1] and "size_only" not in MUT:
            hits.append(q)
    # 5.5 (K-081): a row listed by name only («-») may be absent. 6.0: checks.py has its size and sha256, since the lock
    # takes the owner channel from it, so a changed or missing checks.py is a hit
    hits += [os.path.join(root, q) for q in sorted(set(want) - seen) if want[q] != ("pyc", "-") and want[q][1] != "-"]
    return sorted(hits)


PYC_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\.(?!opt-)[a-z]+-[0-9]+(?:\.opt-[12])?\.pyc", re.ASCII)   # f4_8 rev (dbg F5): no opt-N as the tag


def _pyc_hits(d: str, want: dict) -> "list[str]":
    """f4_8 K-081 (HA41): in the install layout (PLAN Q4 I3, assemble in the swarmer core engine/, whose __pycache__
    builds up from every launch without -B), the manifest row «__pycache__ pyc -» allows that one folder, holding only
    regular files named <stem>.<tag>[.opt-N].pyc whose <stem>.py is a listed regular file. importlib reads such a pyc
    only when it imports that listed source from this folder, and assemble imports no sibling (compat.py is read as
    text, never imported); a stale or forged pyc of a sibling is the concern of the process that imports the sibling
    (K71-SELF (6)). Any other entry (a pyc of an unlisted name such as tokenize, a folder, a link, a FIFO) is a hit,
    and so is a folder that cannot be listed. The pin folder's manifest has no such row, so there every folder stays a
    hit."""
    try:
        names = sorted(os.listdir(d))
    except OSError:
        return [d]
    out = []
    for n in names:
        q = os.path.join(d, n)
        m = PYC_RE.fullmatch(n)
        try:
            st = os.lstat(q)
        except OSError:
            out.append(q)
            continue
        w = want.get(m.group(1) + ".py") if m else None
        if not stat.S_ISREG(st.st_mode) or ((w is None or w == ("pyc", "-")) and "pyc_any_stem" not in MUT):
            out.append(q)
    return out


def _refuse_unpinned(root=None) -> "str | None":
    """rc 2 `engine-unpinned` when the folder of assemble.py is not exactly the pinned list. Whatever the outcome, the
    folder is then off sys.path (H-035 f4_13 K-076): every stdlib module assemble uses was imported with it off, and a
    name imported later by the standard library (tomllib on 3.8-3.10, fcntl, msvcrt, nt, _winapi, any other) can no
    longer fall through to a file written in the folder after the check. Precondition (H-035 K-078): no other code of
    the same process inserts a finder or the folder again, or imports from another thread, after the check (such code
    runs with the engine's rights already: K71-SELF (3))."""
    try:
        hits = unpinned(root)
    finally:
        if "path_kept" not in MUT:
            sys.path[:] = _off(sys.path, _ENG)
            if "finder_ignored" not in MUT:
                _uncache(_ENG)                             # f4_8 arbitro14-1 (AMENDMENT_16); f4_9 pathguard 1
    if not hits:
        return None
    return (f"engine-unpinned: {len(hits)} entr{'y' if len(hits) == 1 else 'ies'} of the folder of assemble.py that its "
            f"pinned MANIFEST.tsv does not list as they are (an extra file, folder or link, a changed or missing "
            f"file): Python could run them in place of the pinned source. First: {hits[0]}. Reinstall assemble from its "
            f"pin, or remove the extra entries (run it as python3 -I -B), then run the command again")


def build_parser(al=None):
    """f4_11 (round 11 of H-042, AMENDMENT_19, K-095): swarmer's extensions.entry interface (its `check` calls
    build_parser(aliases) with no command to run). The folder goes off sys.path here as in main (K-076); main still
    refuses an unpinned folder before any argument is parsed. `al` (swarmer's aliases) is not used."""
    _refuse_unpinned()
    return _parser()


def _parser():
    import argparse
    ap = argparse.ArgumentParser(prog="assemble")
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("lock"); a.add_argument("root"); a.add_argument("conv"); a.add_argument("policy")
    a.add_argument("candidates"); a.add_argument("--findings"); a.add_argument("--findings-rc", type=int)
    a.add_argument("--records-digest"); a.add_argument("--lang", default="en"); a.add_argument("--names")
    a.add_argument("--engine")
    b = sp.add_parser("emit"); b.add_argument("root"); b.add_argument("conv"); b.add_argument("brief")
    b.add_argument("role"); b.add_argument("phase"); b.add_argument("--lang")
    c = sp.add_parser("verify"); c.add_argument("root"); c.add_argument("conv"); c.add_argument("briefs")
    c.add_argument("--lang")
    d = sp.add_parser("digest"); d.add_argument("root"); d.add_argument("--names")
    e = sp.add_parser("verify-brief"); e.add_argument("root"); e.add_argument("conv"); e.add_argument("brief")
    e.add_argument("role"); e.add_argument("phase"); e.add_argument("--lang")
    g = sp.add_parser("check-launch"); g.add_argument("root"); g.add_argument("conv"); g.add_argument("brief")
    g.add_argument("line")
    return ap


def main(argv=None, ctx=None) -> int:
    """`ctx` (f4_11 K-095): the context dict swarmer's run_extension passes (swarm, root, lang, state, i18n); not used,
    every path is an argument, so the script, link, -c and loader forms and extensions.entry behave alike."""
    why = _refuse_unpinned()                               # f4_7: the allow-list, before any argument is parsed
    if why:
        print(f"refused: {why}", file=sys.stderr)
        return 2
    ns = _parser().parse_args(argv)
    try:
        names = _argnames(ns.names) if getattr(ns, "names", None) else NAMES
        if ns.cmd == "digest":
            print(records_digest(ns.root, names))
        elif ns.cmd == "lock":
            cands = []
            raw = _argfile(ns.candidates, "candidates")   # FMT-3: no quoting; LF only; refusals name the line
            if raw.startswith(b"\xef\xbb\xbf") or (raw and not raw.endswith(b"\n")):
                raise Refused("candidates: a BOM or a last line without LF")
            try:
                rtext = raw.decode("utf-8")
            except UnicodeDecodeError:
                raise Refused("candidates: non-UTF-8 content")
            for n, ln in enumerate(rtext.split("\n")[:-1], 1):
                f = ln.split("\t")
                if len(f) != 3 or any(x.startswith('"') or "\r" in x or "\x00" in x or len(x) > 131072 for x in f):
                    raise Refused(f"candidates line {n}: not path<TAB>roles<TAB>phases (FMT-3)")
                cands.append({"path": f[0], "roles": f[1].split(","), "phases": f[2].split(",")})
            ft = _argtext(ns.findings, "--findings") if ns.findings else None
            channel, why = owner_channel(ns.root, names)   # 6.0 (LOCK): never from the command line or the environment
            lk = lock(ns.root, ns.conv, ns.policy, cands, ft, ns.findings_rc, ns.records_digest, ns.lang, names,
                      channel, ns.engine, "" if channel is not None else why)
            rep_ = lk.pop("_report")
            for rid, p, sh, why in rep_["owners"]:         # AT-042-3: every owner record, with its state, for G0
                print(f"owner\t{rid}\t{p}\t{sh[:12]}\t{why}")
            for sign, key in (("+", "added"), ("-", "removed")):   # MF5 (C1): the delta since the last lock
                for rid, sh, st in rep_[key]:
                    print(f"{sign}admit\t{rid}\t{sh[:12]}\t{st}")
            if rep_["cited_over_k"]:                       # MF3 (A12); f4_6 K-005 (a): the bound at the live k
                k_ = len(rep_["cited_served"])
                print(f"flag\tthe contract cites {len(rep_['cited'])} records, {k_} served (> K005_K = {K005_K}): "
                      f"L may pass {k005_bound(K005_K)}; the bound per k is {k005_bound(k_)}, K-005")
            for u in rep_["gates_unread"]:                 # K-058: a gate not read is named, never silent
                print(f"gate\t{u}")
            adm = [s for s in lk["sources"] if s["admitted_by"]]
            for s in adm:                                  # C1 (T18, T23(a)): what the user's yes at G0 covers
                print(f"admit\t{s['admitted_by']}\t{s['path']}\t{s['sha256'][:12]}\t{s['bytes']} B\t{s['status']}\t"
                      f"cert {s['cert_sha256'][:12]}")
            print(f"locked {len(lk['sources'])} sources; {len(adm)} admitted; admission: {lk['admission']}")
        elif ns.cmd == "emit":
            for p in emit(ns.root, ns.conv, ns.brief, ns.role, ns.phase, ns.lang):
                print(p)
        elif ns.cmd == "verify-brief":
            f, line = verify_brief(ns.root, ns.conv, ns.brief, ns.role, ns.phase, ns.lang)
            print("\n".join(f) if f else line)
            return 2 if f else 0
        elif ns.cmd == "check-launch":
            check_launch(ns.root, ns.conv, ns.brief, ns.line)
            print("launch: INPUTS.md as verified")
        else:
            bs = [tuple(ln.split("\t")) for ln in _argtext(ns.briefs, "briefs").split("\n") if ln.strip()]
            if any(len(x) != 3 for x in bs):
                raise Refused("briefs: a line is not brief<TAB>role<TAB>phase")
            f = verify(ns.root, ns.conv, bs, ns.lang)
            print("\n".join(f) if f else "verify: 0 findings")
            return 2 if f else 0
    except Refused as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
