#!/bin/bash
# swarmer 6.0, S60.4u: the lock and YOUR owner store (USER_RUN.md, checks 1-4), and the dry run of the update on your
# projects (check 8). Read it; only you run it, at your own uid, at a terminal; no role does.
#   bash owner-s60u.sh --dry-run SOURCE            (writes nothing: prints what the real run does)
#   bash owner-s60u.sh SOURCE [PROJECT ...]        (SOURCE: the folder of the 6.0 candidate; PROJECT: yours, for check 8)
# No root: it refuses uid 0 and calls no command that raises privileges. It writes ~/swarmer-s60u/ (new, 0700) and,
# through the candidate's own `owner approve`, which asks you to type a confirmation, one test record in your owner store:
# the two paths are printed, and you are asked, before that. The store is append-only: the test record stays there. It
# admits one line of test text and nothing else. Every other step only reads the store; one lock reads it before you are asked.
# Each run makes a new test record, with the time of the run. Check 8 copies the swarm and agent files of each PROJECT to the
# system's temporary folder, in a private folder removed at the end: the dry run of the update works on that copy, and for a
# 5.x PROJECT it runs, there and at your uid, the generator of the swarmer installed in it: give only projects you trust.
# Before the run close whatever writes in a PROJECT (an editor, a sync, a coding agent): check 8 reads any such write as a FAIL.
# PASS / FAIL / VOID per check (VOID: its control did not hold). The one file to hand back: ~/swarmer-s60u/RESULTS.txt.
set -u
umask 077
usage() { echo "usage: bash $0 --dry-run SOURCE | bash $0 SOURCE [PROJECT ...]"; exit 2; }
DRY=0; [ "${1:-}" = --dry-run ] && { DRY=1; shift; }
[ "$#" -ge 1 ] || usage
[ "$DRY" = 0 ] || [ "$#" = 1 ] || usage
plain() { [[ "$1" =~ ^/[A-Za-z0-9._/-]+$ ]] && [[ "$1" != *..* ]]; }
for p in "$@"; do plain "$p" && [ -d "$p" ] || { echo "'$p' is not a plain absolute path of a folder: refused"; exit 2; }; done
SRC=$1; shift
U=$(id -un); HH=$(getent passwd "$U" | cut -d: -f6)
[ "$(id -u)" != 0 ] || { echo "run it as yourself, not as root: refused"; exit 2; }
[ "$U" != swarmer-agent ] || { echo "this is the agent's account: run it at your own: refused"; exit 2; }
[[ "$U" =~ ^[a-z_][a-z0-9_-]{0,30}$ ]] && plain "$HH" || { echo "user '$U' or home '$HH' is not plain: refused"; exit 2; }
[ -f "$SRC/engine/swarmer.py" ] && [ -f "$SRC/engine/ecc_core/assemble.py" ] || { echo "$SRC holds no swarmer source: refused"; exit 2; }
grep -q '^def owner_channel(' "$SRC/engine/ecc_core/assemble.py" || { echo "$SRC is not a 6.0 candidate (its lock reads no owner channel): refused"; exit 2; }
W=$HH/swarmer-s60u; ST=/var/lib/swarmer/$U/owner
if [ "$DRY" = 1 ]; then
  cat <<TXT
dry run as $U: nothing is written and nothing is run
the real run:
  makes    $W/ (it must not exist): p/ a scratch install of $SRC, p3/ its copy, home/, install.log,
           update-<n>.txt for each PROJECT, RESULTS.txt
  reads    your owner store once, with the lock, before it asks
  asks     before it writes in your owner store, naming these two paths with the id of the test record:
           $ST/records/<U-id>.md   (new)
           $ST/approved.jsonl      (one line more)
  check 1  the approved test record: its source is admitted by the lock
  check 2  a second record, written the same way and not approved: withheld
  check 3  the first record's file changed by one byte in p3/: withheld
  check 4  the approval changed only the two paths above: one new record, and one line more after the same earlier bytes
           of approved.jsonl; every other file, folder and link of the store is as before; and checks 1-3 and 8 changed nothing in your owner store
  check 8  for each PROJECT given: «update --dry-run» of the candidate; every file outside .git the same before and after
           (a crash of the dry run is VOID); the swarm and agent files are copied to the temporary folder meanwhile,
           and for a 5.x PROJECT the generator of the swarmer installed in it runs there, at your uid;
           close whatever writes in a PROJECT before the run: any such write gives a FAIL
not in this script: checks 5-7, 9-14 of USER_RUN.md (the agent's uid, your reading, the copy of a real project, the setup)
TXT
  exit 0
fi
[ -t 0 ] || { echo "stdin is not a terminal: refused"; exit 2; }
[ -d "$ST/records" ] || { echo "$ST/records is not there: run owner setup first"; exit 2; }
if [ -e "$W" ] || [ -L "$W" ]; then echo "$W exists: remove it first (refused)"; exit 2; fi
mkdir -m 0700 "$W" && mkdir "$W/home" "$W/p" || { echo "cannot make $W"; exit 2; }
py() { env -i HOME="$W/home" PATH=/usr/bin:/bin LC_ALL=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 python3 -I -B "$@"; }
py -c 'import sys; sys.exit(sys.version_info < (3, 10))' || { echo "python3 is older than 3.10: the lock admits nothing there; remove $W before the next run"; exit 2; }
OUT=()
verdict() { local v; if [ "$2" != 1 ]; then v=VOID; elif [ "$3" = 1 ]; then v=PASS; else v=FAIL; fi
  OUT+=("$1 $v  ($4)"); echo "$1 $v  ($4)"; }                    # verdict CHECK CONTROL_OK HOLDS TEXT
store() { { find "$ST" -printf '%P %y %s %T@ %m %l\n' | sort; sha256sum < "$ST/approved.jsonl" 2>/dev/null; } | sha256sum | cut -c1-16; }
# all but the two paths of the approval; of a folder no size and no time, which a new record changes
rest() { find "$ST" ! -path "$ST/records/$R1.md" ! -path "$ST/approved.jsonl" \( -type d -printf '%P d %m\n' -o -printf '%P %y %s %T@ %m %l\n' \) \
  | sort | sha256sum | cut -c1-16; }
AL=$ST/approved.jsonl
size() { if [ -e "$AL" ]; then stat -c %s "$AL"; else echo 0; fi; }
first() { if [ -e "$AL" ]; then head -c "$1" "$AL"; fi | sha256sum | cut -c1-16; }          # first N: the first N bytes of it

echo "scratch install of $SRC in $W/p"
py "$SRC/engine/swarmer.py" install --from "$SRC" --root "$W/p" --language en > "$W/install.log" 2>&1 \
  || { echo "the install failed: see $W/install.log; remove $W before the next run"; exit 1; }

# The scratch project: one convening, two one-line sources, each with its certificate and a record that cites it.
IDS=$(py - "$W/p" <<'PY'
import datetime, hashlib, json, sys
from pathlib import Path
root = Path(sys.argv[1])
when, conv = datetime.datetime.now().astimezone().isoformat(timespec="seconds"), root / ".swarmer" / "20261222-0900-s60u"
recs = root / ".swarmer" / "crossroads" / "records"
for d in (conv, recs, root / ".swarmer" / "ecc" / "packs"):
    d.mkdir(parents=True, exist_ok=True)
(conv / "MANIFEST.json").write_text(json.dumps({"name": "s60u", "created": when, "ids": 2}), encoding="utf-8")
(conv / "CONTRACT.md").write_text("# Contract\n", encoding="utf-8")
state = r"\.swarmer/"
rule = {"cap": 65536, "class": "L", "kind": "owner_record", "re": state + r"crossroads/records/U-[0-9a-f]{12}\.md",
        "render": "pointer", "tier": "T0"}
other = {"cap": 2048, "class": "U", "kind": "other", "render": "verbatim", "tier": "T3"}
(root / ".swarmer" / "policy.json").write_text(json.dumps(
    {"format": "swarmer-assembly-policy/2", "default": other, "rules": [rule]}), encoding="utf-8")
ids, cands = [], ""
for n in ("one", "two"):
    item = f"swarmer 6.0 test text {n}\n".encode()
    (root / ".swarmer" / "ecc" / "packs" / f"{n}.md").write_bytes(item)
    cert = json.dumps({"verdict": "admit", "admits": [hashlib.sha256(item).hexdigest()], "section": "data",
                       "rests_on": []}).encode()
    (conv / n).mkdir()
    (conv / n / "CERT.json").write_bytes(cert)
    b = (f"KIND user\nTIME {when}\nBY user\nAUTHORITY owner\nQUESTION swarmer 6.0 S60.4u test {n}: admit one line of "
         f"test text\nOPTIONS (a) admit | (b) do not\nCHOSE (a)\nRATIONALE a test record of owner-s60u.sh, of no other "
         f"use\nEVIDENCE s60u@{when}/{n}/CERT.json@{hashlib.sha256(cert).hexdigest()[:12]}\nDEPENDS-ON none\n").encode()
    ids.append("U-" + hashlib.sha256(b).hexdigest()[:12])
    (recs / f"{ids[-1]}.md").write_bytes(b)
    cands += f".swarmer/ecc/packs/{n}.md\t*\t*\n"
(root / "cands.tsv").write_text(cands, encoding="utf-8")
(root / "findings.txt").write_text("", encoding="utf-8")
print(*ids)
PY
) || { echo "the scratch project could not be written"; exit 1; }
read -r R1 R2 <<< "$IDS"
[[ "$R1" =~ ^U-[0-9a-f]{12}$ ]] && [[ "$R2" =~ ^U-[0-9a-f]{12}$ ]] || { echo "no record ids: '$IDS'"; exit 1; }

lock() {   # lock PROJECT: the output of the installed lock (no crossroads findings: the file is empty, declared)
  local a=$1/swarmer/engine/ecc_core/assemble.py d
  d=$(py "$a" digest "$1") || return 1
  py "$a" lock "$1" .swarmer/20261222-0900-s60u .swarmer/policy.json "$1/cands.tsv" --findings "$1/findings.txt" \
    --findings-rc 0 --records-digest "$d" 2>&1
}
state_of() { awk -F'\t' -v id="$2" '$1 == "owner" && $2 == id {print $5}' <<< "$1"; }      # state_of OUTPUT ID
admits() { awk -F'\t' -v id="$2" '$1 == "admit" && $2 == id {n++} END {print n + 0}' <<< "$1"; }

L0=$(lock "$W/p"); rc0=$?
c0=0; [ "$rc0" = 0 ] && [ "$(admits "$L0" "$R1")" = 0 ] && [ "$(admits "$L0" "$R2")" = 0 ] && c0=1   # the control of 1

cat <<TXT

Until now your owner store was only read, once, by the lock. The next step writes in it, only these two files:
  $ST/records/$R1.md   (new)
  $ST/approved.jsonl   (one line more)
It is «owner approve $R1» of the candidate: it shows the record and asks you to type its confirmation.
TXT
read -r -p "go on? type yes: " a
[ "$a" = yes ] || { echo "stopped by you: the owner store was read, not written; remove $W when you want"; exit 1; }
B0=$(rest); Z0=$(size); H0=$(first "$Z0"); new0=1; if [ -e "$ST/records/$R1.md" ] || [ -L "$ST/records/$R1.md" ]; then new0=0; fi
py "$W/p/swarmer/engine/swarmer.py" --swarm "$W/p/swarmer" owner approve "$R1"; rca=$?
if [ "$rca" != 0 ]; then
  echo "owner approve gave rc $rca: no check was run, and there is no RESULTS.txt"
  for p in "$ST/records/$R1.md" "$AL"; do
    if [ "$p" = "$AL" ]; then [ "$(size)" = "$Z0" ] && [ "$(first "$Z0")" = "$H0" ]; else [ ! -e "$p" ]; fi \
      && echo "  $p: as before" || echo "  $p: CHANGED by the approval, and it stays so"
  done
  [ "$(rest)" = "$B0" ] || echo "  something else in $ST changed: look for a temporary file, $ST/records/.$R1.*.tmp"
  echo "the record is written first and its line last: a record without its line is approved by nobody, and the lock withholds it."
  echo "Hand back these lines; remove $W before the next run, which makes a new record."
  exit 1
fi
B1=$(rest); H1=$(first "$Z0"); more=$(tail -c "+$((Z0 + 1))" "$AL" | wc -l); mine=$(tail -c "+$((Z0 + 1))" "$AL" | grep -cF "\"$R1\"")
S0=$(store); N0=$(find "$ST" -type f | wc -l)

L1=$(lock "$W/p"); rc1=$?
n=$(admits "$L1" "$R1"); s=$(state_of "$L1" "$R1")
c=0; [ "$c0" = 1 ] && [ "$rc1" = 0 ] && c=1                      # a lock that ends with an error measures nothing
h=0; [ "$c" = 1 ] && [ "$n" = 1 ] && [ "$s" = live ] && h=1
verdict 1 "$c" "$h" "approved $R1: lock rc $rc1, $n admitted, $s; before the approval lock rc $rc0, 0 admitted: $c0"
n2=$(admits "$L1" "$R2"); s2=$(state_of "$L1" "$R2")
g=0; [ "$n2" = 0 ] && [[ "$s2" == "withheld: no user-channel attestation"* ]] && g=1
verdict 2 "$h" "$g" "not approved $R2: $n2 admitted, $s2"
cp -a "$W/p" "$W/p3" && sed -i 's/^QUESTION swarmer/QUESTION Swarmer/' "$W/p3/.swarmer/crossroads/records/$R1.md"; rcs=$?
L3=$(lock "$W/p3"); rc3=$?
n3=$(admits "$L3" "$R1"); s3=$(state_of "$L3" "$R1")
g=0; [ "$n3" = 0 ] && [[ "$s3" == "withheld: no user-channel attestation"* ]] && g=1
c=0; [ "$h" = 1 ] && [ "$rcs" = 0 ] && [ "$rc3" = 0 ] && ! cmp -s "$W/p/.swarmer/crossroads/records/$R1.md" "$W/p3/.swarmer/crossroads/records/$R1.md" && c=1
verdict 3 "$c" "$g" "one byte changed in $R1: lock rc $rc3, $n3 admitted, $s3"

i=0
for P in "$@"; do                                                # check 8: 0 files changed, whatever the answer
  i=$((i + 1)); shot() { find "$P" -name .git -prune -o -printf '%P %y %s %T@ %C@ %m\n' | sort | sha256sum | cut -c1-16; }
  b=$(shot); py "$SRC/engine/swarmer.py" update --from "$SRC" --root "$P" --dry-run > "$W/update-$i.txt" 2>&1; rc=$?; a=$(shot)
  c=0; if ! grep -q Traceback "$W/update-$i.txt"; then
    if [ "$rc" = 0 ]; then c=1; elif [ "$rc" = 1 ] && grep -qE 'refused|rifiutato' "$W/update-$i.txt"; then c=1; fi; fi
  g=0; [ "$a" = "$b" ] && g=1
  verdict "8.$i" "$c" "$g" "update --dry-run rc $rc, files outside .git before $b after $a; read $W/update-$i.txt"
done
[ "$i" -gt 0 ] || { OUT+=("8 not run  (no PROJECT given)"); echo "8 not run  (no PROJECT given)"; }
S1=$(store); c=0; [ "$N0" -ge 2 ] && [ "$new0" = 1 ] && [ -f "$ST/records/$R1.md" ] && c=1      # its control: the listing sees the new record
g=0; [ "$S0" = "$S1" ] && [ "$B0" = "$B1" ] && [ "$H0" = "$H1" ] && [ "$more" = 1 ] && [ "$mine" = 1 ] && g=1
verdict 4 "$c" "$g" "the owner store: $N0 files; all but the two paths before the approval $B0, after it $B1; the first $Z0 bytes of approved.jsonl before $H0, after $H1, then $more line more, $mine with $R1; the whole store after it $S0, at the end $S1"
OUT+=("5 6 7 9 10 11 12 13 14 not run  (by hand: USER_RUN.md)")
{ echo "swarmer 6.0 S60.4u; script $(sha256sum "$0" | cut -c1-12); assemble.py $(sha256sum "$SRC/engine/ecc_core/assemble.py" | cut -c1-12); $(date -Is)"
  printf '%s\n' "${OUT[@]}"; } > "$W/RESULTS.txt"
echo "hand back this one file: $W/RESULTS.txt (it names no content of the store). The update-*.txt lists are yours to read."
echo "stop the release if 2 or 3 is FAIL, or an 8 is FAIL; a FAIL of 1 alone means that LOCK leaves 6.0. A FAIL of 4 means that something besides that one approval changed your owner store: stop the release, approve nothing more, and find what wrote there. After a FAIL of 8, if another program was writing in that PROJECT, close it and run again before you decide. A VOID measured nothing: it is no FAIL and no PASS. Then remove $W."
