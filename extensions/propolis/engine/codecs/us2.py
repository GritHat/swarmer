"""codec us2 (version 2, frozen: never edited, only superseded by a new tag). It supersedes us1 for usage.jsonl and
fixes f3 D4/A12 in the decoder itself: every dictionary index is type-checked (an int, not a bool, 0 <= v < len),
an empty input is refused. Same encoded layout as us1: line 1 `#us2 <sha12 of this file>`, line 2 the columns
[[name, kind]] (d = string column coded by dictionary index, r = raw JSON value), line 3 the dictionary, then one
compact JSON array per row. Pure stdlib (json only)."""
import json

TAG = "us2"


def _index(v, n):
    if type(v) is not int or v < 0 or v >= n:
        raise ValueError("us2: a dictionary index that is not an int in range")
    return v


def encode(raw: bytes, self_sha12: str) -> bytes:
    if not raw:
        raise ValueError("us2: empty input")
    lines = raw.split(b"\n")
    if lines[-1] != b"":
        raise ValueError("us2: a final newline is needed")
    objs = [json.loads(l) for l in lines[:-1]]
    if not objs or not all(type(o) is dict for o in objs):
        raise ValueError("us2: one JSON object per line")
    cols = list(objs[0])
    if any(list(o) != cols for o in objs):
        raise ValueError("us2: rows with other keys or another key order")
    kinds = ["d" if all(type(o[k]) is str for o in objs) and len({o[k] for o in objs}) < len(objs) else "r" for k in cols]
    dic = sorted({o[k] for o in objs for k, t in zip(cols, kinds) if t == "d"})
    ix = {v: i for i, v in enumerate(dic)}
    out = [f"#{TAG} {self_sha12}", json.dumps([[k, t] for k, t in zip(cols, kinds)], separators=(",", ":")),
           json.dumps(dic, separators=(",", ":"), ensure_ascii=False)]
    for o in objs:
        out.append(json.dumps([ix[o[k]] if t == "d" else o[k] for k, t in zip(cols, kinds)], separators=(",", ":"),
                              ensure_ascii=False))
    return ("\n".join(out) + "\n").encode("utf-8")


def decode(enc: bytes) -> bytes:
    lines = enc.decode("utf-8").split("\n")
    if len(lines) < 5 or lines[-1] != "":
        raise ValueError("us2: truncated")
    cols = json.loads(lines[1]); dic = json.loads(lines[2])
    out = []
    for l in lines[3:-1]:
        vals = json.loads(l)
        if type(vals) is not list or len(vals) != len(cols):
            raise ValueError("us2: a row of another width")
        out.append(json.dumps({k: (dic[_index(v, len(dic))] if t == "d" else v) for (k, t), v in zip(cols, vals)}))
    return ("\n".join(out) + "\n").encode("utf-8")
