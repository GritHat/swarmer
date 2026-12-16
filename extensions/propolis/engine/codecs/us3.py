"""codec us3 (version 3, frozen: never edited, only superseded by a new tag). It supersedes us2 for usage.jsonl and
fixes f4 D-11 (N9): us2 is a bijection on valid inputs, so a tamper that lands on another canonical form passed the
enc(dec(c)) == c re-check. us3 carries the sha256 of the original bytes on line 2; pcodec computes it (decoders import
json only) and compares it at every expand, so any tamper that changes the decoded bytes is exit 4. Layout: line 1
`#us3 <sha12 of this file>`, line 2 `sha256 <64 hex of the original>`, line 3 the columns [[name, kind]], line 4 the
dictionary, then one compact JSON array per row. The dictionary indexes are type-checked as in us2. Pure stdlib (json)."""
import json

TAG = "us3"
DIGEST_LINE = 2


def _index(v, n):
    if type(v) is not int or v < 0 or v >= n:
        raise ValueError("us3: a dictionary index that is not an int in range")
    return v


def _hex64(d):
    if type(d) is not str or len(d) != 64 or any(c not in "0123456789abcdef" for c in d):
        raise ValueError("us3: the digest is not 64 lowercase hex")
    return d


def encode(raw: bytes, self_sha12: str, digest: str) -> bytes:
    if not raw:
        raise ValueError("us3: empty input")
    lines = raw.split(b"\n")
    if lines[-1] != b"":
        raise ValueError("us3: a final newline is needed")
    objs = [json.loads(l) for l in lines[:-1]]
    if not objs or not all(type(o) is dict for o in objs):
        raise ValueError("us3: one JSON object per line")
    cols = list(objs[0])
    if any(list(o) != cols for o in objs):
        raise ValueError("us3: rows with other keys or another key order")
    kinds = ["d" if all(type(o[k]) is str for o in objs) and len({o[k] for o in objs}) < len(objs) else "r" for k in cols]
    dic = sorted({o[k] for o in objs for k, t in zip(cols, kinds) if t == "d"})
    ix = {v: i for i, v in enumerate(dic)}
    out = [f"#{TAG} {self_sha12}", "sha256 " + _hex64(digest),
           json.dumps([[k, t] for k, t in zip(cols, kinds)], separators=(",", ":")),
           json.dumps(dic, separators=(",", ":"), ensure_ascii=False)]
    for o in objs:
        out.append(json.dumps([ix[o[k]] if t == "d" else o[k] for k, t in zip(cols, kinds)], separators=(",", ":"),
                              ensure_ascii=False))
    return ("\n".join(out) + "\n").encode("utf-8")


def digest_of(enc: bytes) -> str:
    lines = enc.decode("utf-8").split("\n")
    if len(lines) < 6 or not lines[1].startswith("sha256 "):
        raise ValueError("us3: no digest line")
    return _hex64(lines[1][7:])


def decode(enc: bytes) -> bytes:
    lines = enc.decode("utf-8").split("\n")
    if len(lines) < 6 or lines[-1] != "":
        raise ValueError("us3: truncated")
    digest_of(enc)
    cols = json.loads(lines[2]); dic = json.loads(lines[3])
    out = []
    for l in lines[4:-1]:
        vals = json.loads(l)
        if type(vals) is not list or len(vals) != len(cols):
            raise ValueError("us3: a row of another width")
        out.append(json.dumps({k: (dic[_index(v, len(dic))] if t == "d" else v) for (k, t), v in zip(cols, vals)}))
    return ("\n".join(out) + "\n").encode("utf-8")
