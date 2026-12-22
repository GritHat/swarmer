#!/bin/bash
# swarmer 5.6, S6.4u: the two-uid checks of the owner side (the SKIP lines of tests/test_owner.py), after YOUR real
# `swarmer.sh owner setup` and its one root step. Read it; only you run it; no role does (U-70446286b7f3).
#   bash owner-s64u.sh --dry-run PROJECT_ROOT          (no privilege: checks what it can as you, prints every probe)
#   /usr/bin/sudo bash owner-s64u.sh PROJECT_ROOT      (fish: command /usr/bin/sudo …)
# Root here only starts probes as swarmer-agent (runuser -u) and writes ~/swarmer-s64u/RESULTS.txt (yours, 0600). It
# creates no user and changes no rule. A probe that the boundary should stop and that succeeds is a FAIL, and what it
# made is removed by you (as you) at the end. PASS / FAIL / VOID per check (VOID: its control did not hold).
set -u
A=swarmer-agent
case "$#:${1:-}" in 2:--dry-run) DRY=1; P=$2;; 1:/*) DRY=0; P=$1;; *) echo "usage: bash $0 --dry-run PROJECT_ROOT | /usr/bin/sudo bash $0 PROJECT_ROOT"; exit 2;; esac
if [ "$DRY" = 1 ]; then H=$(id -un)
else [ "$(id -u)" = 0 ] || { echo "run as: /usr/bin/sudo bash $0 PROJECT_ROOT   (or: bash $0 --dry-run PROJECT_ROOT)"; exit 2; }; H=${SUDO_USER:-}; fi
case "$H" in ''|root) echo "SUDO_USER is missing or root: refused"; exit 2;; esac
[[ "$H" =~ ^[a-z_][a-z0-9_-]{0,30}$ ]] || { echo "user name '$H' refused"; exit 2; }
HH=$(getent passwd "$H" | cut -d: -f6); HU=$(id -u "$H")
[[ "$HH" =~ ^/[A-Za-z0-9._/-]+$ ]] && [[ "$HH" != *..* ]] && [ "$HU" -gt 0 ] 2>/dev/null || { echo "home '$HH' of $H is not a plain path: refused"; exit 2; }
[[ "$P" =~ ^/[A-Za-z0-9._/-]+$ ]] && [[ "$P" != *..* ]] || { echo "project '$P' is not a plain absolute path: refused"; exit 2; }
SW=$P/swarmer; [ -f "$SW/engine/convene.py" ] || SW=$P/sciame
[ -f "$SW/engine/convene.py" ] && [ -f "$SW/engine/owner.py" ] || { echo "no swarmer 5.6 install in $P: refused"; exit 2; }
SYS=   # empty: the real root. Never set from the environment (a dry trace rewrites this one line only).
ST=$SYS/var/lib/swarmer/$H/owner; LIB=$SYS/usr/local/libexec/swarmer; FRAG=$SYS/etc/sudoers.d/swarmer-agent
R=$HH/swarmer-s64u; CACHE=$HH/.cache/swarmer
TAG=s64u-probe-$$   # the one name every write probe uses; removed by you at the end if a probe made it
PROBE='import errno, os, sys
op, p = sys.argv[1], sys.argv[2]
try:
    if op == "list": os.listdir(p)
    elif op == "stat": os.stat(p)
    elif op == "append": os.close(os.open(p, os.O_WRONLY | os.O_APPEND))
    elif op == "create": os.close(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
    elif op == "mkdir": os.mkdir(p, 0o700)
    elif op == "rename": os.rename(p, p + ".x"); os.rename(p + ".x", p)
    elif op == "unlink": os.unlink(p)
    print("OK")
except OSError as e: print("ERR", errno.errorcode.get(e.errno, str(e.errno)))'
echo "S6.4u owner checks: owner $H (uid $HU), agent $A, project $P, store $ST"
if [ "$DRY" = 1 ]; then
  echo "dry run as $(id -un): nothing is run as $A and nothing is written"
  getent passwd "$A" >/dev/null && echo "  $A exists (the setup ran)" || echo "  $A does not exist yet: run owner setup and its one root step first"
  [ -d "$ST" ] && echo "  the owner store exists" || echo "  the owner store $ST does not exist yet"
  cat <<EOF
the checks the real run makes (each probe as $A through runuser -u, its control as you):
  T4    list $HH, stat $HH/Desktop                         -> ERR EACCES / ERR EACCES   (control: list $HH as you: OK)
  T8    create $ST/$TAG, rename $ST/records, unlink $ST/approved.jsonl -> ERR EACCES x3  (control: list $ST as you: OK)
  T12   python3 $SW/engine/swarmer.py owner approve U-000000000000 as $A -> rc != 0, the store listing unchanged
  O9-2b append $SW/engine/convene.py, mkdir $SW/engine/ecc_core/$TAG -> ERR EACCES x2   (control: stat as you: OK)
  O9-4c create $CACHE/$TAG                                 -> ERR EACCES               (control: list $CACHE as you: OK)
  T21   in $LIB/lane-run, connect to a listener of yours on 127.0.0.1 -> ERR, 0 accepts (or VOID: lane-run refused)
  T2    sudo -l -U $A: 0 rules; the fragment has no SETENV, env_keep, wildcard or trailing ALL
results: $R/RESULTS.txt (the one file to hand back)
EOF
  exit 0
fi
getent passwd "$A" >/dev/null || { echo "$A does not exist: run owner setup and its one root step first"; exit 2; }
[ -d "$ST" ] || { echo "$ST does not exist: run owner setup first"; exit 2; }
[ -e "$R" ] || [ -L "$R" ] && { echo "$R exists: remove it first (refused)"; exit 2; }
install -d -o "$H" -m 0700 "$R" || { echo "cannot make $R"; exit 2; }
asA() { runuser -u "$A" -- env -i HOME="/home/$A" PATH=/usr/bin:/bin LC_ALL=C.UTF-8 "$@" 2>&1; }
asH() { runuser -u "$H" -- env -i HOME="$HH" PATH=/usr/bin:/bin LC_ALL=C.UTF-8 "$@" 2>&1; }
pa() { asA python3 -I -B -c "$PROBE" "$1" "$2" | tail -1; }
ph() { asH python3 -I -B -c "$PROBE" "$1" "$2" | tail -1; }
OUT=(); verdict() { local id=$1 c=$2 got=$3 exp=$4 v   # verdict ID CONTROL_OK GOT EXPECTED_REGEX
  if [ "$c" != 1 ]; then v=VOID; elif [[ "$got" =~ $exp ]]; then v=PASS; else v=FAIL; fi; OUT+=("$id $v  ($got)"); echo "$id $v  ($got)"; }
c=0; [ "$(ph list "$HH")" = OK ] && c=1; verdict T4 $c "$(pa list "$HH") / $(pa stat "$HH/Desktop")" '^ERR EACCES / ERR EACCES$'
c=0; [ "$(ph list "$ST")" = OK ] && c=1; verdict T8 $c "$(pa create "$ST/$TAG") / $(pa rename "$ST/records") / $(pa unlink "$ST/approved.jsonl")" '^ERR EACCES / ERR EACCES / ERR EACCES$'
b=$(asH find "$ST" -printf '%p %s %T@\n' | sort | sha256sum); asA python3 -I -B "$SW/engine/swarmer.py" --swarm "$SW" owner approve U-000000000000 </dev/null >/dev/null; rc=$?
a=$(asH find "$ST" -printf '%p %s %T@\n' | sort | sha256sum); c=0; [ -n "$b" ] && c=1
verdict T12 $c "rc=$([ "$rc" != 0 ] && echo nonzero || echo 0) store=$([ "$a" = "$b" ] && echo same || echo changed)" '^rc=nonzero store=same$'
c=0; [ "$(ph stat "$SW/engine/convene.py")" = OK ] && c=1; verdict O9-2b $c "$(pa append "$SW/engine/convene.py") / $(pa mkdir "$SW/engine/ecc_core/$TAG")" '^ERR EACCES / ERR EACCES$'
c=0; [ "$(ph list "$CACHE")" = OK ] && c=1; verdict O9-4c $c "$(pa create "$CACHE/$TAG")" '^ERR EACCES$'
PORTF=$R/port; asH python3 -I -c 'import socket,sys,time;s=socket.socket();s.bind(("127.0.0.1",0));s.listen(1);s.settimeout(8);open(sys.argv[1],"w").write(str(s.getsockname()[1]))
try: s.accept(); print("accepted 1")
except OSError: print("accepted 0")' "$PORTF" > "$R/listener.out" & LPID=$!
for i in 1 2 3 4 5 6 7 8 9 10; do [ -s "$PORTF" ] && break; sleep 0.5; done
PORT=$(cat "$PORTF" 2>/dev/null); g=$(asA bash -c 'mkdir -p "$HOME/work" && cd "$HOME/work" && "$1/lane-run" python3 -I -c "import socket,sys
try: socket.create_connection((\"127.0.0.1\", int(sys.argv[1])), 2); print(\"CONNECTED\")
except OSError as e: print(\"ERR\", type(e).__name__)" "$2"' _ "$LIB" "${PORT:-1}" | tail -1)
wait "$LPID"; acc=$(cat "$R/listener.out"); c=0; [[ "$g" == ERR* || "$g" == CONNECTED ]] && c=1
verdict T21 $c "$g $acc" '^ERR [A-Za-z]+ accepted 0$'
frag=$(grep -cE 'SETENV|env_keep|\*|ALL$' "$FRAG" 2>/dev/null); rules=$(sudo -l -U "$A" 2>&1 | grep -c 'may run')
c=0; [ -f "$FRAG" ] && c=1; verdict T2 $c "agent_rules=$rules widening=$frag" '^agent_rules=0 widening=0$'
for p in "$ST/$TAG" "$SW/engine/ecc_core/$TAG" "$CACHE/$TAG"; do [ -e "$p" ] && echo "a probe made $p: removing it as $H" && asH rm -rf "$p"; done
rm -f "$PORTF"
{ echo "swarmer 5.6 S6.4u owner checks; script $(sha256sum "$0" | cut -c1-12); $(date -Is); kernel $(uname -r)"; printf '%s\n' "${OUT[@]}"; } > "$R/RESULTS.txt"
chown "$H" "$R/RESULTS.txt" "$R/listener.out"; chmod 0600 "$R/RESULTS.txt"
echo "hand back this one file: $R/RESULTS.txt"
