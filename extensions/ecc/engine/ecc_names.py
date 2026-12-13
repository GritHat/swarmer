"""swarmer-ecc: ECC names against swarmer's register (H-044 «two command ids», H-046 with a stated cognate rule).

The register is read from data (db/professionals.json ids and their en/it names; the command tables of i18n/*.json
of the core and of every extension), never hard-coded, so the english-ids convening renames by data.
Rule, in order: exact (normalized ids equal) → translation (ECC name equals a role's localized name, normalized) →
cognate (common prefix ≥ 6 letters and ≥ 0.75 of the shorter, after folding a final vowel) → near (optimal-string-
alignment distance ≤ 2, both names ≥ 5 letters). An exact one is served only as `ecc:<name>`; the rest are listed.
"""
from __future__ import annotations
import json, re
from pathlib import Path


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def fold(s: str) -> str:
    return re.sub(r"[aeiou]+$", "", norm(s))


def osa(a: str, b: str, cap: int = 3) -> int:
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            c = a[i - 1] != b[j - 1]
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + c)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def register(swarm: Path) -> list[dict]:
    """(id, kind, owner, strings) of every swarmer role and command, from data."""
    out = []
    db = json.loads((swarm / "db" / "professionals.json").read_text(encoding="utf-8"))
    for e in db["entries"]:
        texts = e.get("texts") or {}
        names = [t.get("name", "") for t in texts.values() if isinstance(t, dict)]
        out.append({"id": e["id"], "kind": "role", "owner": "swarmer", "names": [n for n in names if n]})
    for i18n in sorted(swarm.glob("i18n/*.json")) + sorted(swarm.glob("extensions/*/i18n/*.json")):
        owner = "swarmer" if i18n.parent.parent == swarm else i18n.parent.parent.name
        cmds = json.loads(i18n.read_text(encoding="utf-8")).get("commands", {})
        for c, al in cmds.items():
            out.append({"id": c, "kind": "command", "owner": owner, "names": [a for a in al if not a.startswith("-")]})
    seen, uniq = set(), []
    for r in out:
        k = (r["id"], r["kind"], r["owner"])
        if k in seen:
            next(u for u in uniq if (u["id"], u["kind"], u["owner"]) == k)["names"] += r["names"]
        else:
            seen.add(k); uniq.append(r)
    return uniq


def ecc_names(manifest_paths) -> list[dict]:
    out = {}
    for p in manifest_paths:
        parts = p.split("/")
        if parts[0] == "agents" and len(parts) == 2 and p.endswith(".md"):
            out[("agent", parts[1][:-3])] = p
        elif parts[0] == "commands" and len(parts) == 2 and p.endswith(".md"):
            out[("command", parts[1][:-3])] = p
        elif parts[0] == "skills" and len(parts) == 3 and parts[2] == "SKILL.md":
            out[("skill", parts[1])] = p
    return [{"kind": k, "name": n, "path": p} for (k, n), p in sorted(out.items())]


def collisions(ecc: list[dict], reg: list[dict]) -> list[dict]:
    found = []
    for e in ecc:
        en = norm(e["name"]); ef = fold(e["name"])
        for r in reg:
            cands = [("id", r["id"])] + [("name", n) for n in r["names"]]
            best = None
            for how, s in cands:
                sn, sf = norm(s), fold(s)
                if not sn:
                    continue
                if en == sn:
                    best = ("exact" if how == "id" else "translation"); break
                pre = len(__import__("os").path.commonprefix([ef, sf]))
                if pre >= 6 and pre >= 0.75 * min(len(ef), len(sf)):
                    best = best or "cognate"
                elif len(en) >= 5 and len(sn) >= 5 and osa(en, sn) <= 2:
                    best = best or "near"
            if best:
                found.append({"ecc_kind": e["kind"], "ecc": e["name"], "swarmer": r["id"], "swarmer_kind": r["kind"],
                              "owner": r["owner"], "how": best,
                              "served_as": f"ecc:{e['name']}" if best in ("exact", "translation") else e["name"]})
    return found
