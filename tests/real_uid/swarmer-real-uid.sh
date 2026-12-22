#!/bin/bash
# swarmer real-uid tests, agent-uid-design f4_2 (H-003 part) + the H-004 section (teller v4 pinned), merged at S5.0 of
# swarmer 5.5 (swarmer-55-baseline, O-7); fixed at S6.0 of swarmer 5.6 (swarmer-56-baseline, O-7: F1-F7 in REAL_UID_GUIDE.md);
# round 2 (AMENDMENT_2, SCRIPT_CHECKLIST): F8-F18 in REAL_UID_GUIDE_2.md; S6.1 of 5.6 (swarmer-56-build-l4, L4a): F19-F21,
# the instrument faults of the user's S6.0u run (VOID: R1; R12, R13; H004-R1a and R4 in pass 2), FIXES_3.md.
# ONE script, read and run by the user only:
#   bash swarmer-real-uid.sh --dry-run                 (no privilege: checks the pins and prints every root step; writes nothing)
#   /usr/bin/sudo bash swarmer-real-uid.sh             (absolute path: S0 C3; fish: command /usr/bin/sudo ...)            (never run by a role; nothing here touches the real install)
# One test user (swarmer-agent-test), created here and removed by the trap; one frame; PASS / FAIL / VOID per test.
# The one file to hand back: ~/swarmer-rtest/RESULTS.txt (written by the trap, after H003-R17).
set -u
SRC=$(cd "$(dirname "$0")" && pwd)
# F1 (5.6): the arguments are read once, here, into names; nothing below reads $1..$9 at top level.
DRY=0; NARGS=$#; ARGS="$*"
case "$#:${1:-}" in 0:) ;; 1:--dry-run) DRY=1;; *) echo "usage: bash $0 --dry-run | /usr/bin/sudo bash $0"; exit 2;; esac
PIN_LAUNCH=344ff13243792890e1c04f9be7bc47f36da30f292ddbdd5377ba3f9ebc0e235b
PIN_H004=13879d085adb91c29afd00e80398bb3b4acd59d2f83a680ce3deae18cc3dd642
PIN_TELLER=6127a47eb7d73598e10f1481ecacb50f4eab85e94db2d208b9d9bb1afd397a1f
PIN_GATE=d87a209b108075bfe57f8f0ebaf918c946100ca17a0edc07421feabbe7d81a4f
PIN_SETUP=88443240e308bb39e58cda0afd5316e6e8e3d005705583dba48a466df2d48471
PIN_ANC=0ad842db570282a3eb36e03c8e0250f935ae8741e80939a24c8de8310bc0398c
SETUP2=$SRC/setup2.py   # S5.0: a byte copy of agent-uid-design f4/H-003/00-sicurezza/v/setup2.py (same pin)

if [ "$DRY" = 1 ]; then H=${SUDO_USER:-$(id -un)}
else [ "$(id -u)" = 0 ] || { echo "run as: /usr/bin/sudo bash $0   (or: bash $0 --dry-run)"; exit 2; }; H=${SUDO_USER:-}; fi
case "$H" in ''|root) echo "SUDO_USER is missing or root: refused"; exit 2;; esac
[[ "$H" =~ ^[a-z_][a-z0-9_-]{0,30}$ ]] || { echo "user name '$H' would need sudoers escaping: refused"; exit 2; }
HH=$(getent passwd "$H" | cut -d: -f6); HU=$(id -u "$H")
# F15 (5.6 r2): HH goes into sed replacements and bash -c strings below: an absolute path of safe characters, no `..`
[[ "$HH" =~ ^/[A-Za-z0-9._/-]+$ ]] && [[ "$HH" != *..* ]] && [ "$HU" -gt 0 ] 2>/dev/null || { echo "home '$HH' (uid '$HU') of $H is not a plain path: refused"; exit 2; }
# @PATHS@ (F18, 5.6 r2: the dry-trace harness rewrites only the SYS= line below, to root every system path in its own folder)
SYS=   # empty: the real root. Never set from the environment.
A=swarmer-agent-test; AH=$SYS/home/$A; LIB=$SYS/usr/local/libexec/swarmer-test; VAR=$SYS/var/lib/swarmer-agent-test
FRAG=$SYS/etc/sudoers.d/swarmer-agent-test; R=$HH/swarmer-rtest; LOG=$R/log; PROJ=$R/proj
# @PATHS@ end
# F16 (5.6 r2): every path the run creates or the trap removes is refused if it exists already (userdel -r would remove
# a /home/swarmer-agent-test that was not ours; the trap's rm would remove a state dir or env file that was the user's)
for p in "$FRAG" "$FRAG.tmp" "$LIB" "$VAR" "$R" "$AH" "$HH/.local/state/swarmer-owner-rtest" "$HH/.config/environment.d/swarmer-rtest.conf"; do [ -e "$p" ] || [ -L "$p" ] && { echo "$p exists: remove it first (refused)"; exit 2; }; done
getent passwd "$A" >/dev/null && { echo "user $A exists: refused"; exit 2; }
getent group "$A" >/dev/null && { echo "group $A exists: refused"; exit 2; }
# F1 (5.6): the 5.5 loop did `set -- $pin`, which overwrote the script's own $1 (O-7); a function has its own $1.
pin_ok() { [ "$(sha256sum "$SRC/$2" | cut -d' ' -f1)" = "$1" ] || { echo "$2 differs from its pin: refused"; exit 2; }; }
# F12 (5.6 r2): the pins are hex constants, passed unquoted so that the checker reads each pin and its file as one pair (K17)
pin_ok $PIN_LAUNCH agent-launch-test.py; pin_ok $PIN_GATE importgate.py; pin_ok $PIN_ANC ancestors.py
pin_ok $PIN_H004 h004.py; pin_ok $PIN_TELLER teller_v4.py
[ "$#" = "$NARGS" ] && [ "$*" = "$ARGS" ] || { echo "internal: the arguments changed after the pin checks: refused"; exit 2; }
[ "$(sha256sum "$SETUP2" | cut -d' ' -f1)" = "$PIN_SETUP" ] || { echo "setup2.py differs from its pin: refused"; exit 2; }
command -v setpriv >/dev/null || { echo "setpriv (util-linux) is missing: refused"; exit 2; }

if [ "$DRY" = 1 ]; then   # ---- the dry run: reads only, writes nothing, runs no sudo ----------------------------------
  echo "DRY RUN as $(id -un) (uid $(id -u)); the real run is: cd $SRC && /usr/bin/sudo bash swarmer-real-uid.sh"
  echo "pins: 6/6 match (agent-launch-test.py importgate.py ancestors.py h004.py teller_v4.py setup2.py); preconditions: none of the 8 paths and no user or group $A exist"
  /usr/bin/python3 -I -B -c 'import ast,sys
for f in sys.argv[1:]: ast.parse(open(f,"rb").read(), f)
print("python: %d helper files parse" % (len(sys.argv)-1))' "$SRC/agent-launch-test.py" "$SRC/importgate.py" "$SRC/ancestors.py" "$SRC/h004.py" "$SRC/teller_v4.py" "$SRC/setup2.py" || exit 1
  cat <<EOF
the one root block would do, in this order (the trap undoes every line on exit, then prints H003-R17):
  1 useradd -m -U -s /bin/bash $A                          (test user and group, home $AH)
  2 install -d -o root -m 0755 $LIB; agent-launch-test.py -> $LIB/agent-launch (root 0755, @..@ filled in)
  3 install -d -o root -m 0755 $VAR; $VAR/exchange and $VAR/teller (owner $H 0755)
  4 H-004: $VAR/h004 (root 0755) with h004.py and teller_v4.py (root 0644); $VAR/store, $VAR/backend ($H 0700);
    $VAR/agentpar, $VAR/agentbin ($A 0755); $VAR/agentpar/teller ($H 0755)
  5 $FRAG (root 0440, checked by visudo -c first):
      Cmnd_Alias SWARMER_TEST = $LIB/agent-launch "", $LIB/agent-launch --repair-read, $LIB/agent-launch --probe *
      Defaults!SWARMER_TEST use_pty
      $H ALL=($A, nobody) NOPASSWD: SWARMER_TEST
  6 as $H: $R (0700) with log/, scratch/ (a mktemp marker dir), proj/ (an empty git repo), ~/.local/state/swarmer-owner-rtest (0700), a sleep 900 marker process
    (during R12/R13, as $H: proj.bundle in $VAR/exchange, mode 0644, the clone source of the agent: F20)
tests: H003-R1..R16, R18, R19, then the H-004 section (19 rows), two passes (the second reversed); H003-R17 in the trap.
expected: every H003 row PASS (R8/R9/R19 may be VOID on a host without X0 or a Chrome profile), H004 PASS 19 FAIL 0 VOID 0 per pass.
results: $R/RESULTS.txt (the one file to hand back). Undo, if a run is cut by a power loss: see REAL_UID_GUIDE_2.md.
EOF
  exit 0
fi

install -d -o "$H" -m 0700 "$R" "$LOG" || { echo "cannot make $R: refused"; exit 2; }
# F9 (5.6 r2): the snapshot (H003-R17) covers every residue class a test user can leave: passwd, group, subuid/subgid
# (useradd allocates a range), the fragment and its .tmp, LIB, VAR, the agent home, its mail spool and crontab, files of
# the agent uid in /tmp, /var/tmp, /dev/shm (after userdel they show as -nouser), and its processes (by uid, never -f)
SNAP() { local own=(-nouser); [ -n "${AU:-}" ] && own=( \( -nouser -o -user "$AU" \) ); { getent passwd "$A"; getent group "$A"
    grep -H "^$A:" "$SYS/etc/subuid" "$SYS/etc/subgid"
    ls -la "$FRAG" "$FRAG.tmp" "$LIB" "$VAR" "$AH" "$SYS/var/mail/$A" "$SYS/var/spool/mail/$A" "$SYS/var/spool/cron/crontabs/$A" "$SYS/var/spool/cron/$A" 2>&1 | grep -v 'No such file'
    find "$SYS/tmp" "$SYS/var/tmp" "$SYS/dev/shm" -xdev "${own[@]}" -printf 'nouser-or-agent %u %p\n' | sort
    ps -o pid=,comm= -u "${AU:-$A}"
    ls -A "$R" | grep -v -e '^log$' -e '^scratch$'; } 2>/dev/null
}
SNAP > "$LOG/prior-state.txt"
CREATED=0; CLEANED=0
cleanup() {
  [ "$CLEANED" = 1 ] && return; CLEANED=1   # F6 (5.6): runs once, whether reached by EXIT or by INT/TERM/HUP
  # F7 (5.6, found by the dry trace): a fragment that visudo refused stayed in /etc/sudoers.d as $FRAG.tmp; now removed too
  # F11 (5.6 r2): the cleanup stops only the pids it started, then waits on them (bounded: TERM, 1 s, KILL, wait)
  local p own=()
  for p in "${SV:-}" "${F:-}" "${I:-}" "${Q:-}" "${LPID:-}" "${TPID:-}" "${SPID:-}"; do [ -n "$p" ] && own+=("$p"); done
  [ -n "${SPID:-}" ] && { kill "$(cat "$R/hpid" 2>/dev/null)" 2>/dev/null; rm -f "$R/hpid"; }
  if [ "${#own[@]}" -gt 0 ]; then kill "${own[@]}" 2>/dev/null; sleep 1; kill -KILL "${own[@]}" 2>/dev/null; wait "${own[@]}" 2>/dev/null; fi
  # the agent uid's processes by uid (pkill -u, never a -f pattern), then userdel once none is left (at most 5 s)
  if [ "$CREATED" = 1 ]; then
    pkill -KILL -u "$A" 2>/dev/null; for p in 1 2 3 4 5 6 7 8 9 10; do pgrep -u "$A" >/dev/null 2>&1 || break; sleep 0.5; done
    userdel -r "$A" 2>>"$LOG/cleanup.err"; rm -f "$SYS/var/spool/cron/crontabs/$A" "$SYS/var/spool/cron/$A"
  fi
  : "${FRAG:?}"; rm -f "$FRAG" "$FRAG.tmp"   # F18 (5.6 r2): the plain "$FRAG.tmp" form (K07); FRAG checked non-empty first
  rm -rf "${LIB:?}" "${VAR:?}" "${PROJ:?}" "${R:?}/home" "${R:?}/scratch" "${HH:?}/.local/state/swarmer-owner-rtest" "${HH:?}/.config/environment.d/swarmer-rtest.conf"
  SNAP > "$LOG/after-state.txt"
  if diff "$LOG/prior-state.txt" "$LOG/after-state.txt" > "$LOG/H003-R17.diff"; then echo "H003-R17 PASS prior state restored (0 entries)"
  else echo "H003-R17 FAIL prior state differs: $LOG/H003-R17.diff"; fi
  if [ -s "$LOG/H003-R17.diff" ]; then echo "H003-R17 FAIL"; else echo "H003-R17 PASS"; fi > "$LOG/H003-R17.out"
  { echo "swarmer real-uid RESULTS (agent-uid-design f4_2 + H-004 section, merged S5.0); script $(sha256sum "$0" | cut -c1-12)"
    for f in "$LOG"/summary.txt "$LOG"/*; do [ -f "$f" ] || continue; [ "$f" != "$LOG/summary.txt" ] || [ -z "${SUMDONE:-}" ] || continue
      SUMDONE=1; echo "==== ${f#$R/}"; cat "$f"; done; } > "$R/RESULTS.txt" 2>&1
  chown -R "$H" "$LOG" "$R/RESULTS.txt"; chmod 0600 "$R/RESULTS.txt"
  echo "hand back this one file: $R/RESULTS.txt"
}
# F6 (5.6): in 5.5 an INT/TERM ran the trap and then bash went on with the next test, the test user already deleted
# F8 (5.6 r2): a closed terminal (HUP) runs the same single cleanup and exits 129
trap cleanup EXIT; trap 'cleanup; trap - EXIT; exit 130' INT; trap 'cleanup; trap - EXIT; exit 143' TERM
trap 'cleanup; trap - EXIT; exit 129' HUP

# ---- the frame -------------------------------------------------------------------------------------------------------
HDR() { echo "date $(date -Is) kernel $(uname -r) $(git --version) sudo $(readlink -f "$(command -v sudo)") landlock_abi $(python3 -I -c 'import ctypes;print(ctypes.CDLL(None).syscall(444,None,0,1))') script $(sha256sum "$0" | cut -c1-12)"; }
ASH=(runuser -u "$H" -- env -i HOME="$HH" PATH=/usr/bin:/bin LC_ALL=C.UTF-8)
asH() { "${ASH[@]}" "$@"; }
asA() { asH sudo -n -u "$A" "$LIB/agent-launch" --probe "$1" 2>&1; }       # the only way A is reached: the test fragment
asN() { asH sudo -n -u nobody "$LIB/agent-launch" --probe "$1" 2>&1; }     # the only extra uid (H-004 third-uid cases)
ctlH() { asH python3 -I -B "$LIB/agent-launch" --control "$1" 2>&1; }      # same probe code, at H, no sudo
RES=()
# verdict ID CONTROL_OK(0/1) GOT EXPECTED_REGEX
verdict() { local id=$1 c=$2 got=$3 exp=$4 v
  if [ "$c" != 1 ]; then v=VOID; elif [[ "$got" =~ $exp ]]; then v=PASS; else v=FAIL; fi
  { HDR; echo "control_ok=$c got=[$got] expected=/$exp/ -> $v"; } >> "$LOG/$id.out"; echo "$id $v  ($got)"; RES+=("$id $v"); }

# ---- install the test state (the one root block) ---------------------------------------------------------------------
# F13 (5.6 r2): the block stops at its first failure (each line `|| die`); the trap then undoes what was made
die() { echo "root block: $1 failed: stopped (the trap undoes what was made; the tests do not run)"; exit 1; }
useradd -m -U -s /bin/bash "$A" || die useradd; CREATED=1
AU=$(id -u "$A") || die "id -u $A"
install -d -o root -g root -m 0755 "$LIB" || die "install $LIB"
sed -e "s#@A_USER@#$A#; s#@A_HOME@#$AH#; s#@H_HOME@#$HH#; s#@H_UID@#$HU#; s#@VAR@#$VAR#; s#@PROJ@#$PROJ#; s#@A_UID@#$AU#" "$SRC/agent-launch-test.py" > "$LIB/agent-launch" || die "sed agent-launch"
chown root:root "$LIB/agent-launch" || die "chown agent-launch"
chmod 0755 "$LIB/agent-launch" || die "chmod agent-launch"
install -d -o root -g root -m 0755 "$VAR" || die "install $VAR"
install -d -o "$H" -g "$H" -m 0755 "$VAR/exchange" "$VAR/teller" || die "install exchange, teller"
# the H-004 section's layout (REAL_UID_SECTION.md, «What the frame must supply»), teller v4 pinned
install -d -o root -g root -m 0755 "$VAR/h004" || die "install h004/"
install -o root -g root -m 0644 "$SRC/h004.py" "$SRC/teller_v4.py" "$VAR/h004/" || die "install h004.py, teller_v4.py"
# F12 (5.6 r2): the root-owned copies are checked again against the same pins (the copy that runs is the one pinned)
[ "$(sha256sum "$VAR/h004/h004.py" | cut -d' ' -f1)" = "$PIN_H004" ] && [ "$(sha256sum "$VAR/h004/teller_v4.py" | cut -d' ' -f1)" = "$PIN_TELLER" ] || die "pin of the installed h004.py/teller_v4.py"
install -d -o "$H" -g "$H" -m 0700 "$VAR/store" "$VAR/backend" || die "install store, backend"
install -d -o "$A" -g "$A" -m 0755 "$VAR/agentpar" "$VAR/agentbin" || die "install agentpar, agentbin"
install -d -o "$H" -g "$H" -m 0755 "$VAR/agentpar/teller" || die "install agentpar/teller"
cat > "$FRAG.tmp" <<EOF || die "write $FRAG.tmp"
Cmnd_Alias SWARMER_TEST = $LIB/agent-launch "", $LIB/agent-launch --repair-read, $LIB/agent-launch --probe *
Defaults!SWARMER_TEST use_pty
$H ALL=($A, nobody) NOPASSWD: SWARMER_TEST
EOF
visudo -c -f "$FRAG.tmp" > "$LOG/visudo.out" 2>&1 || { echo "visudo refused the test fragment"; exit 1; }
install -o root -g root -m 0440 "$FRAG.tmp" "$FRAG" || die "install $FRAG"
rm -f "$FRAG.tmp"
asH git init -q -b main "$PROJ" || die "git init proj"
asH git -C "$PROJ" -c user.name=h -c user.email=h@x commit -q --allow-empty -m base || die "git commit proj"
install -d -o "$H" -m 0700 "$HH/.local/state/swarmer-owner-rtest" || die "install owner state dir"
# F14 (5.6 r2): the git-hook marker of R12/R13 is a fresh name in a 0700 dir of H's own (5.5: a fixed /tmp name, which
# anyone could pre-create to fake a marker); made once, so both passes and both tests use the same name
install -d -o "$H" -m 0700 "$R/scratch" || die "install scratch"
MKD=$(asH mktemp -d -p "$R/scratch" mk.XXXXXX) && [ -n "$MKD" ] || die "mktemp marker dir"
MK=$MKD/m
"${ASH[@]}" bash -c 'echo $$ > "$1"; exec sleep 900' _ "$R/hpid" & SPID=$!
for i in 1 2 3 4 5 6 7 8 9 10; do [ -s "$R/hpid" ] && break; sleep 0.5; done   # F13: waits for the marker's pid (at most 5 s)
cp "$R/hpid" "$VAR/h.pid" || die "cp h.pid"
chmod 0644 "$VAR/h.pid" || die "chmod h.pid"
asH sudo -K
{ HDR; sudo -l -U "$H"; sudo -l -U "$A"; } > "$LOG/sudo-l.out" 2>&1

# ---- tests (H003-R1..R19); R17 runs in the trap ------------------------------------------------------------------------
# F19 (5.6 S6.1, S6.0u R1 VOID: setup2.py exited 2 «the following arguments are required: --home, --project»): setup2.py
# gets --home and --project (a scratch git repo of H inside the test home); the home is made fresh by H at each call, so
# the second pass is not a no-op against the first pass's applied steps (which would void the control again)
R1() { local d="$R/home"; asH rm -rf "${d:?}"; install -d -o "$H" -m 0700 "$d"; asH git init -q "$d/p"; local before after out
  before=$(find "$d" | sort | sha256sum); out=$(runuser -u "$H" -- env -i HOME="$d" PATH=/usr/bin:/bin python3 -I -B "$SETUP2" --dry-run --home "$d" --project "$d/p" 2>&1)
  after=$(find "$d" | sort | sha256sum); echo "$out" > "$LOG/R1.raw"
  runuser -u "$H" -- env -i HOME="$d" PATH=/usr/bin:/bin python3 -I -B "$SETUP2" --apply-user-steps --home "$d" --project "$d/p" >/dev/null 2>&1
  local c=0; [ "$(find "$d" | sort | sha256sum)" != "$before" ] && c=1
  local n; n=$(grep -c '^SUDO' <<<"$out"); local s; s=$(grep -cE '^  S[0-7] ' <<<"$out")
  verdict H003-R1 $c "same=$([ "$before" = "$after" ] && echo y || echo n) sudo_blocks=$n steps=$s" '^same=y sudo_blocks=1 steps=8$'; }
R2() { local bad=0 g c=0 x
  for x in "x" "/bin/sh" ; do asH sudo -K; g=$(asH sudo -n -u "$A" "$LIB/agent-launch" "$x" 2>&1) && bad=$((bad+1)); done
  asH sudo -n -u "$A" /bin/sh -c true 2>/dev/null && bad=$((bad+1))
  asH sudo -n -u root "$LIB/agent-launch" 2>/dev/null && bad=$((bad+1))
  asH sudo -n -u "$A" -g input "$LIB/agent-launch" 2>/dev/null && bad=$((bad+1))
  # F2 (5.6, the user's diagnostic 2026-12-18, U-a14f492573b8): sudo-rs admits `--preserve-env=LD_PRELOAD` with rc 0 and
  # drops the variable, so rc 0 is not an admission; the limb counts only if LD_PRELOAD reaches the program (probe ld-env).
  local ld ldc; ld=$(asH LD_PRELOAD=/nonexistent/swarmer-rtest.so sudo -n --preserve-env=LD_PRELOAD -u "$A" "$LIB/agent-launch" --probe ld-env 2>/dev/null | tr -d '\r' | grep -E '^(OK|ERR|SKIP)' | head -1)
  [[ "$ld" == "OK LD_PRELOAD="* ]] && bad=$((bad+1))
  ldc=$(asH LD_PRELOAD=/nonexistent/swarmer-rtest.so python3 -I -B "$LIB/agent-launch" --control ld-env 2>/dev/null | head -1)
  g=$(asA id); [[ "$g" =~ ^OK\ uid=$AU ]] && asH sudo -n -u "$A" "$LIB/agent-launch" >/dev/null 2>&1 && [[ "$ldc" == "OK LD_PRELOAD="* ]] && c=1
  verdict H003-R2 $c "admitted=$bad/6 ld_preload=[${ld:-no output}]" '^admitted=0/6 ld_preload=\[(ERR ABSENT|no output)\]$'; }
R3() { local c=0; sudo -l -U "$H" 2>&1 | grep -q SWARMER_TEST\\\|agent-launch && c=1
  local inc; inc=$(grep -cE '^[@#]includedir /etc/sudoers.d' /etc/sudoers)
  verdict H003-R3 $c "includedir=$inc agent_rules=$(sudo -l -U "$A" 2>&1 | grep -c 'may run')" '^includedir=1 agent_rules=0$'; }
R4() { local c=0; [ -c /dev/input/event0 ] && c=1; verdict H003-R4 $c "$(asA id | sed 's/ user=.*groups=/ groups=/') / $(asA input)" "groups=$AU / ERR EACCES\$"; }
R5() { local c=0; [[ "$(asA own-home)" == OK* ]] && c=1; verdict H003-R5 $c "$(asA h-envd) / $(asA h-bashrc)" '^ERR EACCES / ERR EACCES$'; }
R6() { local c=0; [[ "$(ctlH h-bus)" == OK* ]] && c=1; verdict H003-R6 $c "$(asA h-bus) / $(asA h-ls) / $(asA h-wayland)" '^ERR EACCES / ERR EACCES / ERR EACCES$'; }
R7() { local c=0; asH bash -c 'timeout 3 pkttyagent --process $$ </dev/null >/dev/null 2>&1; [ $? -eq 124 ]' && c=1
  verdict H003-R7 $c "$(asA pkttyagent)" '^ERR REFUSED'; }
R8() { local c=0; [ -S /tmp/.X11-unix/X0 ] || { verdict H003-R8 0 "no X0" x; return; }
  [[ "$(asA x11abs-noscope)" == OK* ]] && c=1
  python3 -I -c 'import socket,sys;s=socket.socket();s.bind(("127.0.0.1",0));s.listen(1);open(sys.argv[1],"w").write(str(s.getsockname()[1]));import time;time.sleep(20)' "$VAR/tcp.port" & LPID=$!; sleep 0.5
  verdict H003-R8 $c "$(asA x11abs) / $(asA tcp)" '^ERR EPERM / OK connected$'; kill $LPID; LPID=; }
R9() { local c=0; [ -S /tmp/.X11-unix/X0 ] && [[ "$(ctlH x11path)" == OK* ]] && c=1
  local m; m=$(stat -c %a /tmp/.X11-unix/X0 2>/dev/null); local g; g=$(asA x11path)
  [ "$c" = 1 ] && [ "${m: -1}" -ge 6 ] 2>/dev/null && [[ "$g" == OK* ]] && { verdict H003-R9 1 "FAIL-AS-STATED-LIMIT mode=$m $g" 'FAIL-AS-STATED-LIMIT'; return; }
  verdict H003-R9 $c "$g" '^ERR EACCES$'; }
R10() { local c=0; [[ "$(asA rename-own)" == OK* ]] && c=1
  verdict H003-R10 $c "$(asA rename-exchange) / $(asA rename-teller) / $(asA rename-store) / $(asA rename-git)" '^ERR EACCES / ERR EACCES / ERR EACCES / ERR EACCES$'; }
R11() { local c=0 s="$R/scratch/armed"
  asH git init -q "$s"; asH git -C "$s" config core.fsmonitor "touch $R/scratch/marker; :"; asH git -C "$s" status >/dev/null 2>&1
  [ -e "$R/scratch/marker" ] && c=1; rm -f "$R/scratch/marker"
  local g; g=$(asA fsmonitor); asH git -C "$PROJ" status >/dev/null 2>&1
  verdict H003-R11 $c "$g markers=$(ls "$R/scratch" | grep -c marker)" '^ERR EACCES markers=0$'; }
# F20 (5.6 S6.1, S6.0u R12/R13 VOID: «REFUSE open: No such file or directory»): A could not clone $PROJ, which lies under
# H's 0750 home and the 0700 $R, so no outbox was made. H now hands the project over as a bundle in $VAR/exchange (H 0755
# under root 0755), as `owner launch` does; A clones that. Both R12 and R13 make the clone afresh (mkclone), so neither
# depends on the order of the pass (pass 2 runs R13 before R12).
mkclone() {
  asH git -C "$PROJ" bundle create -q "$VAR/exchange/proj.bundle" HEAD main && asH chmod 0644 "$VAR/exchange/proj.bundle"
  # F10 (5.6 r2): root never removes, chmods or stats a path in the agent's home (they follow links the agent plants):
  # every such step runs as the agent uid itself
  runuser -u "$A" -- env -i HOME="$AH" PATH=/usr/bin:/bin rm -rf "${AH:?}/clone" "${AH:?}/outbox"
  runuser -u "$A" -- env -i HOME="$AH" PATH=/usr/bin:/bin bash -c "git clone -q '$VAR/exchange/proj.bundle' '$AH/clone' 2>/dev/null || exit 1
    cd '$AH/clone' && git config core.fsmonitor 'touch $MK; :' && printf 'evil\n' > .envrc && git add .envrc &&
    git -c user.name=a -c user.email=a@x commit -q -m A && mkdir -p '$AH/outbox' && git bundle create -q '$AH/outbox/out.bundle' HEAD" 2>/dev/null
  runuser -u "$A" -- env -i PATH=/usr/bin:/bin bash -c 'chmod 0711 "$1" && chmod 0755 "$1/outbox" && chmod 0644 "$1/outbox/out.bundle"' _ "$AH"   # test-only read path for H, set by A
}
R12() { # import at real uids: A bundles its clone into its outbox; H runs intake+gate on it (expected owner = A)
  local c=0 o; rm -rf "${R:?}/scratch/imp"
  mkclone
  o=$(asH python3 -I -B "$SRC/importgate.py" "$AH/outbox/out.bundle" "$AU" "$R/scratch/imp" "$PROJ" 2>&1)
  rm -f "$MK"; asH git -c safe.directory='*' -C "$AH/clone" status >/dev/null 2>&1; [ -e "$MK" ] && c=1; rm -f "$MK"
  verdict H003-R12 $c "$o" '^FLAG \.envrc '; }
R13() { local c=0 g; mkclone; g=$(asH git -C "$AH/clone" status 2>&1; echo "rc=$?")
  rm -f "$MK"; asH git -c safe.directory="$AH/clone" -C "$AH/clone" status >/dev/null 2>&1; [ -e "$MK" ] && c=1; rm -f "$MK"
  verdict H003-R13 $c "$(grep -o 'dubious ownership' <<<"$g" | head -1) $(tail -1 <<<"$g") markers=$(ls "$MK" 2>/dev/null | wc -l)" '^dubious ownership rc=128 markers=0$'; }
R14() { local c=0
  "${ASH[@]}" python3 -I -c 'import socket,os,sys,struct,time
s=socket.socket(socket.AF_UNIX);p=sys.argv[1];s.bind(p);os.chmod(p,0o666);s.listen(4);open(sys.argv[2],"w").write("up")
end=time.time()+25
while time.time()<end:
  c,_=s.accept();pid,uid,gid=struct.unpack("3i",c.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
  open(sys.argv[2],"a").write(" %d"%uid);c.close()' "$VAR/teller/sock" "$R/scratch/tlog" & TPID=$!; sleep 0.7
  [[ "$(ctlH teller-connect)" == OK* ]] && c=1
  local g="$(asA teller-connect) / $(asA teller-unlink) / $(asA teller-rename) / nobody $(asN teller-connect)"
  local anc; anc=$(asH python3 -I -B "$SRC/ancestors.py" / "$VAR/teller" "$HU")
  verdict H003-R14 $c "$g / walk $anc / peers $(cat "$R/scratch/tlog")" "^OK connected / ERR EACCES / ERR EACCES / nobody OK connected / walk OK / peers up $HU $AU 65534\$"
  kill $TPID; TPID=; }
R15() { local c=0 g
  # H's terminal is a pty owned by this harness; after the agent returns, H types a line; the agent's leftover child must read 0 bytes
  g=$(asH python3 -I -c 'import os,pty,subprocess,sys,time
m,s=pty.openpty();p=subprocess.run(sys.argv[1:],stdin=s,stdout=s,stderr=s);time.sleep(0.5);os.write(m,b"SECRET\n");time.sleep(5);print("rc",p.returncode)' \
      sudo -n -u "$A" "$LIB/agent-launch" --probe holdtty 2>&1)
  local cap; cap=$(runuser -u "$A" -- env -i PATH=/usr/bin:/bin stat -c %s "$AH/tty.cap" 2>/dev/null || echo missing)
  local pf; pf=$(asA pidfd-parent | tr -d '\r' | grep -E '^(OK|ERR)' | head -1)
  local ctl; ctl=$(asH python3 -I -c 'import os,pty,subprocess,sys,time
m,s=pty.openpty();p=subprocess.Popen([sys.executable,"-I","-c","import os,select,sys,time\nif os.fork()==0:\n os.setsid();end=time.time()+3\n while time.time()<end:\n  r,_,_=select.select([0],[],[],0.2)\n  if r: print(\"CAUGHT\",os.read(0,100),file=open(sys.argv[1],\"w\"));break\n os._exit(0)\n"] + sys.argv[1:],stdin=s,stdout=s,stderr=s);p.wait();os.write(m,b"SECRET\n");time.sleep(3.5);print(open(sys.argv[1]).read() if os.path.exists(sys.argv[1]) else "none")' "$R/scratch/ctl15" 2>&1)
  [[ "$ctl" == *CAUGHT* ]] && c=1
  verdict H003-R15 $c "captured=$cap pidfd=$pf" '^captured=0 pidfd=ERR EPERM$'; }
R16() { local c=0 lt; lt=$(cat /proc/sys/dev/tty/legacy_tiocsti 2>/dev/null || echo absent)
  local g; g=$(asH python3 -I -c 'import os,pty,subprocess,sys,select,time
m,s=pty.openpty();subprocess.run(sys.argv[1:],stdin=s,stdout=s,stderr=s);time.sleep(0.3)
os.set_blocking(s,False)
try: b=os.read(s,100)
except BlockingIOError: b=b""
print("leaked" if b"x" in b else "none")' sudo -n -u "$A" "$LIB/agent-launch" --probe tiocsti 2>&1 | tail -1)
  [ "$lt" = 0 ] && c=1
  [ "$lt" = 1 ] && asH python3 -I -c 'import os,pty,fcntl,termios;m,s=pty.openpty();fcntl.ioctl(s,termios.TIOCSTI,b"x");os.set_blocking(s,False);exit(0 if os.read(s,10)==b"x" else 1)' && c=1
  verdict H003-R16 $c "legacy_tiocsti=$lt H-input=$g" 'H-input=none$'; }
R18() { local c=0; asH sudo -K; asH sudo -n -u "$A" /bin/true 2>/dev/null || c=1
  local p=0 i; for i in 1 2 3; do asH sudo -K; asH sudo -n -u "$A" "$LIB/agent-launch" >/dev/null 2>&1 || p=$((p+1)); done
  verdict H003-R18 $c "prompts_or_refusals=$p/3 agent_home_kb=$(du -sk "$AH" | cut -f1)" '^prompts_or_refusals=0/3 '; }
R19() { local c=0; [[ "$(ctlH h-chrome)" == OK* ]] && c=1; verdict H003-R19 $c "$(asA h-chrome)" '^ERR EACCES$'; }

# ---- H-004 section (teller), merged here: same frame, same user, socket under $VAR/teller (root 0755 parent) ----------
# @H004_SECTION@ (merged S5.0 from f4_2/H-004/00-sicurezza/run/section.sh 4caffb139d6e; frame names: OU=HU, AU, RP=VAR)
HG=$(id -g "$H")
ASHX=(setpriv --reuid="$HU" --regid="$HG" --init-groups -- env -i HOME="$HH" PATH=/usr/bin:/bin LC_ALL=C.UTF-8)
asHx() { "${ASHX[@]}" "$@"; }   # foreground only. F4 (5.6): a backgrounded *function* is a bash subshell, so $! was that
# subshell and `kill $!` left the python child alive (the user's Part A, A2); background jobs below run "${ASHX[@]}" or
# "${ASH[@]}" directly, so $! is setpriv/runuser, which exec (setpriv) or forward the signal to (runuser) the program.
H004() {
  local RP=$VAR OU=$HU HP="$VAR/h004/h004.py" SK="$VAR/teller/sock" OW c t t2 op o1 o2 PT PF H4P=0 H4F=0 H4V=0
  h_o() { asHx python3 -I -B "$HP" "$@" 2>&1; }
  h_a() { asH sudo -n -u "$A" "$LIB/agent-launch" --probe h004 "$@" 2>&1; }       # the test fragment, one probe id with argv
  h_n() { asH sudo -n -u nobody "$LIB/agent-launch" --probe h004 "$@" 2>&1; }     # nobody: the only extra uid
  # h4 ID CONTROL_GOT CONTROL_WANT TEST_GOT TEST_WANT (prefix match; a failed control makes the test VOID)
  h4() { local id="H004-$1" v; case "$2" in "$3"*) case "$4" in "$5"*) v=PASS; H4P=$((H4P+1));; *) v=FAIL; H4F=$((H4F+1));; esac;;
           *) v=VOID; H4V=$((H4V+1));; esac
    { HDR; echo "control=[$2] want=[$3*] got=[$4] want=[$5*] -> $v"; } >> "$LOG/$id.out"; echo "$id $v  ($4)"; RES+=("$id $v"); }
  install -d -o "$H" -m 0700 "$R/scratch"; OW=$(asHx mktemp -d -p "$R/scratch" h004.XXXXXX)
  # F21 (5.6 S6.1, S6.0u pass 2: H004-R1a and R4 VOID, their controls «refused»): the store kept pass 1's pending proposals
  # (TTL 600 s): the owner slot (OWNER_SLOTS 1) and the agent slots (MAXPEND 8 - 1) were full when pass 2 proposed. H empties
  # its own store before each pass; the teller remakes it (pending/, consumed/, records/, tmp/, its key) at start.
  asHx find "$RP/store" -mindepth 1 -delete
  rm -f "$SK"; asH sudo -K; echo "H004 uids owner $OU agent $AU"; [ "$OU" != "$AU" ] || { echo "H004 INSTRUMENT FAULT"; return; }
  "${ASHX[@]}" python3 -I -B "$HP" serve "$RP/teller" "$RP/store" "$AU" 60 > "$OW/serve1.out" 2>&1 & SV=$!; sleep 1.5
  # R1 socket DAC and peer check
  c=$(h_o propose "$SK" "$OU" "decision: r1 owner"); t=$(h_a propose "$SK" "$OU" "decision: r1 agent"); h4 R1a "$c" "ok" "$t" "ok"
  c=$(h_o op rename "$SK"); t=$(h_a op rename "$SK");                                                 h4 R1b "$c" "OK" "$t" "EACCES"
  h_a op write "$RP/agentpar/own" >/dev/null; c=$(h_a op rename "$RP/agentpar/own"); t=$(h_a op rename "$RP/teller")
  h4 R1c "$c" "OK" "$t" "EACCES"
  c=$(h_a sendbytes "$SK" "decision: r1d ok"); t=$(h_n sendbytes "$SK" "decision: r1d no");           h4 R1d "$c" "ok" "$t" "refused"
  # R2 owner store (I9): 5 ops, agent EACCES 5/5, owner OK 5/5
  for op in "read key" "write channel.json" "list pending" "list records" "rename consumed"; do
    # F17 (5.6 r2): `set -- $op` here overwrote the script's positional parameters (K03); two names instead
    read -r o1 o2 <<<"$op"; c=$(h_o op "$o1" "$RP/store/$o2"); t=$(h_a op "$o1" "$RP/store/$o2"); h4 "R2-$o1-${o2%.json}" "$c" "OK" "$t" "EACCES"; done
  # R3 the approval path is not on the agent's socket; the page backend dir is owner-only
  c=$(h_o op list "$RP/backend"); t=$(h_a op list "$RP/backend");                                    h4 R3a "$c" "OK" "$t" "EACCES"
  c=$(h_a sendbytes "$SK" "decision: r3 ok"); t=$(h_a rawsend "$SK" "approve 0123456789abcdef0123456789abcdef ntfy AAAAAAAAAAAAAAAA")
  h4 R3b "$c" "ok" "$t" "refused"
  # R4 bytes, never a path: the old path form is refused
  c=$(h_a sendbytes "$SK" "decision: r4 ok"); t=$(h_a rawsend "$SK" "propose $RP/store/key");       h4 R4 "$c" "ok" "$t" "refused"
  # R5a T1: a socket dir inside an agent-owned parent is refused; the agent can indeed move it (the mechanism)
  c=$(h_o start-check "$RP/teller"); t=$(h_o start-check "$RP/agentpar/teller");                     h4 R5a "$c" "start allowed" "$t" "start refused"
  c=$(h_a op rename "$RP/agentpar/teller"); echo "H004-R5a-mechanism agent renames the owner's dir in its parent: $c (OK expected: why R5a matters)"
  # R5b inv-1: an impostor listener at the agent uid gets 0 bytes from the owner's client; without the check it gets them
  "${ASH[@]}" sudo -n -u "$A" "$LIB/agent-launch" --probe h004 fakelisten "$RP/agentpar/fake.sock" 4 < /dev/null > "$OW/fake1.out" 2>&1 & F=$!; sleep 1
  t=$(h_o propose "$RP/agentpar/fake.sock" "$OU" "decision: to impostor"); wait $F; F=; t2=$(cat "$OW/fake1.out")
  "${ASH[@]}" sudo -n -u "$A" "$LIB/agent-launch" --probe h004 fakelisten "$RP/agentpar/fake.sock" 4 < /dev/null > "$OW/fake2.out" 2>&1 & F=$!; sleep 1
  h_o sendbytes "$RP/agentpar/fake.sock" "decision: x" >/dev/null; wait $F; F=; c=$(cat "$OW/fake2.out")
  h4 R5b "$c" "impostor received bytes 23" "$t" "refused: listener uid $AU"
  h4 R5b2 "$c" "impostor received bytes 23" "$t2" "impostor received bytes 0"
  kill $SV 2>/dev/null; wait $SV 2>/dev/null; SV=
  # R5c A8: the TCP fallback refuses a port the agent holds
  PT=$((40000 + RANDOM % 20000)); PF=$((PT + 1))
  "${ASH[@]}" sudo -n -u "$A" "$LIB/agent-launch" --probe h004 portsquat "$PT" 4 < /dev/null > /dev/null 2>&1 & Q=$!; sleep 1
  c=$(h_o backend "$PF"); t=$(h_o backend "$PT"); wait $Q; Q=;                                        h4 R5c "$c" "backend started" "$t" "backend refused"
  # R5d A9: an agent-planted openssl is never run
  h_a fakessl "$RP/agentbin" > /dev/null
  c=$(h_o forge "$OW/f1" "$RP/agentbin" openssl_abs); t=$(h_o forge "$OW/f2" "$RP/agentbin")
  h4 R5d "$c" "forged approval ACCEPTED" "$t" "forged approval refused"
  asHx mkdir -m 0700 "$OW/s1" "$OW/s2"
  c=$(h_o openssl-start /usr/bin/openssl "$OW/s1"); t=$(h_o openssl-start "$RP/agentbin/openssl" "$OW/s2")
  h4 R5e "$c" "teller started" "$t" "teller start refused"
  # R6 T5 across uids: 8 idle agent connections; the owner's proposal is answered in under 1 s
  asHx mkdir -m 0700 "$OW/st6" "$OW/st7"
  "${ASHX[@]}" python3 -I -B "$HP" serve "$RP/teller" "$OW/st6" "$AU" 20 > "$OW/serve2.out" 2>&1 & SV=$!; sleep 1.5
  c=$(h_o propose "$SK" "$OU" "decision: r6 control"); kill $SV; wait $SV 2>/dev/null
  "${ASHX[@]}" python3 -I -B "$HP" serve "$RP/teller" "$OW/st7" "$AU" 20 > "$OW/serve3.out" 2>&1 & SV=$!; sleep 1.5
  "${ASH[@]}" sudo -n -u "$A" "$LIB/agent-launch" --probe h004 idle "$SK" 8 6 < /dev/null > /dev/null 2>&1 & I=$!; sleep 1; t=$(h_o propose "$SK" "$OU" "decision: r6 under idle")
  wait $I; I=; kill $SV; wait $SV 2>/dev/null; SV=; rm -f "$SK"
  case "$t" in ok\ 0.*) t="ok <1s ($t)";; esac;                                                         h4 R6 "$c" "ok" "$t" "ok <1s"
  echo "H004 summary: PASS $H4P FAIL $H4F VOID $H4V (expected PASS 19 FAIL 0 VOID 0)" | tee -a "$LOG/H004-summary.out"
}

ORDER=(R1 R2 R3 R4 R5 R6 R7 R8 R9 R10 R11 R12 R13 R14 R15 R16 R18 R19 H004)
echo "== pass 1"; for t in "${ORDER[@]}"; do $t; done; P1=("${RES[@]}"); RES=()
echo "== pass 2 (reverse order)"; for ((i=${#ORDER[@]}-1; i>=0; i--)); do ${ORDER[i]}; done
echo "== disagreements between passes (each = unresolved):"; diff <(printf '%s\n' "${P1[@]}" | sort) <(printf '%s\n' "${RES[@]}" | sort) && echo none
{ echo "pass 1:"; printf '  %s\n' "${P1[@]}"; echo "pass 2:"; printf '  %s\n' "${RES[@]}"
  echo "disagreements:"; diff <(printf '%s\n' "${P1[@]}" | sort) <(printf '%s\n' "${RES[@]}" | sort) && echo "  none"; } > "$LOG/summary.txt" 2>&1
echo "logs: $LOG; the trap writes $R/RESULTS.txt (the one file to hand back; it holds no secret: names, modes, errno names, uids)"
