"""codec us1 (version 1, frozen: never edited, only superseded by a new tag): calibration usage.jsonl, one JSON object
per line as json.dumps writes it with its default separators. Encoded form: line 1 `#us1 <sha12 of this file>`,
line 2 the columns [[name, kind]] (kind d = a string column coded by dictionary index, r = raw JSON value), line 3
the dictionary, then one compact JSON array per row. Pure stdlib (json only)."""
import json

TAG = "us1"


def encode(raw: bytes, self_sha12: str) -> bytes:
    lines = raw.split(b"\n")
    if lines[-1] != b"":
        raise ValueError("us1: a final newline is needed")
    objs = [json.loads(l) for l in lines[:-1]]
    cols = list(objs[0])
    if any(list(o) != cols for o in objs):
        raise ValueError("us1: rows with other keys or another key order")
    kinds = ["d" if all(isinstance(o[k], str) for o in objs) and len({o[k] for o in objs}) < len(objs) else "r" for k in cols]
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
    if lines[-1] != "":
        raise ValueError("us1: truncated")
    cols = json.loads(lines[1]); dic = json.loads(lines[2])
    out = []
    for l in lines[3:-1]:
        vals = json.loads(l)
        if len(vals) != len(cols):
            raise ValueError("us1: a row of another width")
        out.append(json.dumps({k: (dic[v] if t == "d" else v) for (k, t), v in zip(cols, vals)}))
    return ("\n".join(out) + "\n").encode("utf-8") if out else b""
