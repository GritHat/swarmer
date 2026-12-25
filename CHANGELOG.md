# Changelog

*[Italiano](CHANGELOG.it.md)*

## 6.0.0

The English ids. 99 roles and 7 cores have an id in English in every language of the installation (`arbitro` → `arbiter`), and `update`
moves a project there with a plan, a list of what stops it and a way back. crossroads goes to 1.3; swarmer-ecc stays 1.0.1
(one message and two sentences of its page change) and swarmer-propolis 1.0 (only its tests change: they read both generations of ids).

### Breaking
- **The agents are renamed**: `swarmer-arbitro` is now `swarmer-arbiter`, and so on. The old ids still work where you type them (`--roles`, `models`,
  `--owner`, `launch`, `translate`), with a note; anything outside swarmer that names an agent file must be changed by you.
- **A convening born on 6.0 cannot be continued on 5.x**: its manifest carries `"ids": 2` (`"sigle": 2` in Italian), which 5.4-5.6 refuse. An
  older convening keeps its folder names, its rules and its gates whatever engine continues it.
- **An older `swarmer.sh` must not be run over a 6.0 project.** Over a finished 6.0 the `update` of 5.4-5.6 refuses and
  writes nothing; over an `update` or a `restore` of 6.0 that did not finish it may go on (see the declared limits). For 5.0-5.3 see the repair below.
- `crossroads decide --by arbitro` writes `BY arbiter`, so the same command gives a different record id than with 1.2. No record
  is rewritten.

### New
- **The migration** (`engine/migrate.py`): `update --dry-run` runs every check and prints the plan; `update` rehearses the whole change in a private copy, saves
  the restore point `<swarm folder>.before-6.0/` and writes a journal; `restore` (`ripristina`) gives the project back byte for byte. It stops, before the first
  write, at a pending brief that names an agent of 5.x, a file or card of yours that a renamed id would capture, a symbolic link on a path swarmer writes, a folder it cannot write,
  the agent's outbox, or an earlier migration that did not finish. Your own links in the agent and skill folders are listed and left alone. If the system stops it
  half of the way (a full disk), it prints the `restore` to run: until the end that command is a second script, `<swarm folder>/MIGRATION_6.0.swarmer.sh`.
  What you wrote meanwhile in a file that `restore` puts back is saved first in `<swarm folder>.saved-6.0/`, and named: do not commit that folder.
- **What `update` prints for a pending brief is quoted for the shell**, also with a space or another sign in a path; the declared limits name the cases
  where it is refused. Where no command could work
  (the manifest of the convening is damaged, or a name in the reference has a space), it says to deliver the brief or close its convening, and names it.
- **A `config.json` that is not JSON** stops `update` with a message that names the file; before, it was a Python traceback.
- **One lock per project**: install, update, restore, regenerate and the other commands that write the agents never run together.
- **Gate rules 4**, for convenings born on 6.0 only: an absolute link into the convening is bound by its path inside it, so a copy verifies after
  a rebase. The rules 3 are contained in them.
- **The agent line**: a gate refuses a brief whose Agent line gives a bare name (`Planner`) instead of the full one (`swarmer-planner`).
- **The assembler's lock reads the owner store**: a source admitted by a record that you approved with `owner approve` is served; every
  other one is withheld, with its reason. `build` asks again, so an admission written by hand in ASSEMBLY_LOCK.json is not served.
- **crossroads 1.3**: reads both generations of ids, one node per role; needs swarmer 6.0.

### Changed, declared
- `crossroads show` of an unknown id writes nothing. The view of the graph is derived again once after the update.
- A check of a convening outside the state folder logs no fire: one line says so (B4c of 5.6's declared limits).
- `update` does not write a file again when its bytes are the same: a second update writes 0 files.
- After an older `swarmer.sh` left a role twice in the database, the 6.0 entry stays; a text of the project in the other is kept in
  `db/dropped_entries.json`, and the update names it.
- The preamble of every agent says `creative-2` where it said `creativo-2`.
- The CI fetches the history and the tags, so the checks on real older versions run there.

### Declared limits
- The gate reads the Agent line of a brief; it cannot see which agent the tool then launches, and a brief without that line passes.
- 5.6 does not refuse an English jury born on 6.0 (`jury.json` with `"ids": 2`): its `jury count` counts it, with the same bytes as 6.0.
  Finish it on 6.0. Over a 6.0 project the `gate` and `jury count` of 5.6 also write their own records on what was born on 5.x, as they do in a
  5.6 project.
- A hard-linked copy of the project (`cp -al`, some snapshots) makes `restore` refuse, 0 files written: remove that copy, then run the same
  command again.
- Only the owner's uid serves admitted sources, with Python 3.10 or later; at the agent's uid they are withheld.
- The commands of convenings, juries and extensions are not stopped while an `update` or a `restore` is unfinished: run the printed command before any
  other. A convening made in that state may have to be made again. A power loss during the writes is not tested.
- A restore point without its journal, made by another project, is accepted and then removed when all it holds is identical in this one; one that
  differs is refused.
- The restore point finds damage, it is not an authentication: who can write both it and the journal can forge them.
- An `update` of 5.4-5.6 over a migration that did not finish may be accepted: the project is then a mix of the two, and the restore point is renamed
  `<swarm folder>.before-6.0.retired-<time>/`, with the journal in it. Run the printed `restore` first. To go back after that, rename the folder
  `<swarm folder>.before-6.0`, move `MIGRATION_6.0.json` from it into the swarm folder, and run `restore` with the 6.0 `swarmer.sh`.
- The engine of 5.4-5.6, run by hand from its own source tree (`engine/swarmer.py --swarm …`), does not refuse everything: its `remove` takes a 6.0
  installation away. Their `swarmer.sh` does not reach it.
- A link of yours whose name begins as those of swarmer's agents do (`swarmer-`, `sciame-`, your prefix) stops the update, also when no role has that name.
- An agent file of yours that has a 5.x id under the other prefix (`sciame-logico.md`) beside the generated agent of that role does not become an override:
  after the printed rename the update asks for another name, such as `logician-local`. Your text is kept.
- Only a clear yes to the question of a pending brief frees it: the option chosen is «yes», «y», «si» or «sì» and no other word. Every other answer
  keeps stopping the update, also a yes with more words («yes, update», «(y) update»): then run the printed command as it is. Such an answer takes
  an earlier yes back only with `--supersedes <id of the yes>`. The rule is in `docs/en/README.md`.
- A label before a yes is one letter from a to z: `(è) sì` waits.
- When the swarm folder's name begins with a dash, the printed commands do not run, the `restore` after a stop included: put `./` before the folder
  (`bash './-my swarm/swarmer.sh' …`). For `update` and `restore`, a name without a space also needs the option:
  `bash swarmer.sh update --folder ./-dash`; to go back, the printed script, with `./` before it, then `restore --folder ./-dash`.
- A printed `close-branch` can be refused, when the convening's manifest has a wrong field, or its gate G3 or G5 is damaged or no longer holds: deliver
  the brief, or record a yes that names it with `crossroads decide`.
- A printed `close-branch` that succeeds can open a new brief, for the arbiter who closes the branch: it stops the next `update` in its turn, which prints
  its `crossroads decide`. To let an old brief go without closing its branch, use `crossroads decide`.
- A printed `crossroads decide` is refused with «AUTHORITY user is refused for this uid» when this computer was set up for the owner channel and you have
  no owner folder now: you ran `owner uninstall`, or another user of the computer did the setup. Nothing is written: run the same command again with
  ` --authority recommendation` at its end, then `update`.
- The printed `crossroads decide` is run in the project folder, also after `update -C <project>` from another one.
- After a finished update, a later `update` with another 6.0, or `targets --add`, `extensions --add`, `language`, `models` or
  `import-cards`, makes `restore` refuse, 0 files written. Keep the `swarmer.sh` of 6.0.0: its `update`, then `restore`, goes back from another 6.0; for the other commands the way is in
  `docs/en/README.md`. In the restore point a name that begins with a dot has `dot` before it (`.swarmer` is `dot.swarmer`), and `SKILL.md`, `CLAUDE.md`,
  `AGENTS.md` and `GEMINI.md` have `.bak` after it: look for those names before you remove a file.
- A convening whose gates follow the rules 1 lets its briefs through when its G5 holds, also when its closure says «not closed».
- What you write in a file in the instant between the last look of `update` or `restore` and its write is not seen.
- A damaged file can end `update` or `restore` with a Python traceback instead of a message, and no file is lost: a `config.json` with a value of the
  wrong type (`"local": 3`, `"models": []`), one that is not UTF-8, or a `config.json` or `MANIFEST.json` nested thousands deep. Repair that file, or
  put it back as it was, then run the command again.
- A printed `close-branch` is also refused for a branch folder made by hand that the convening never selected: use `crossroads decide`.
- No command goes back from 5.6.1 to 5.2: `restore` goes back to the 5.x version that `update` found.
- Verified on Linux only. The way back was tried after a kill at every write made while the journal says `started`, on an English project with the target
  claude and Python 3.14; at the other writes, and in Italian, after a sample of kills. On the other targets it was tried only without a stop, and on
  the other Pythons only by the test suites. The list of agents that a coding tool shows after the update was not
  looked at in a real tool.

### If an older swarmer.sh ran over a 6.0 project
A swarmer.sh of 5.0-5.3 does not know 6.0: its `update` stops halfway and leaves both sets of ids (over a finished 6.0,
5.4-5.6 refuse and write nothing).
Do not use `restore` for this. Put the 6.0 swarmer.sh in the root of the project and run, from there:
```
bash swarmer.sh update
bash swarmer/swarmer.sh check
rm swarmer.sh
```
The project is again as 6.0 had left it; your cards, records and convenings are not touched, and `restore` works as before.

## 5.6.1

Tests and CI only: the engine, the extensions and the installed agents are those of 5.6.0.

- 5.6.0's CI failed on `main` and on the tag. On a host where AppArmor does not restrict user namespaces, `test_owner`
  still gave that restriction as the reason of its two-uid SKIPs, and `test_open56` refuses that. The reason is now read
  from the host.
- `test_open56`'s check of those SKIPs ran `test_owner` on a copy without `swarmer.sh`, where one row always failed, and that
  failure hid behind the expected exit 1. The copy is now whole, and no failure is accepted.
- `test_owner` no longer fails on a host without `bwrap`: that lane check is a SKIP. The lane itself was, and is, refused there.
- `test_owner`'s stand-in uid for `swarmer-agent` is never the uid that runs the suite: it was a fixed 1001, which is the CI
  runner's own, so two rows on a foreign owner tested the owner against itself.
- The CI installs `bubblewrap`, so the network isolation of a lane is really run there; it runs every suite even after a
  failure, and every Python version even if another fails.

## 5.6.0

The release of the owner channel: agents can run under a Unix user of their own (`swarmer-agent`), and the records that
rank as the owner's come only from an owner store that the agent uid cannot write. crossroads goes to 1.2; swarmer-ecc
stays 1.0.1 and swarmer-propolis 1.0. Backward compatible for the files an installation writes, except the declared
change of `crossroads decide` below. Built and verified in the lab convenings swarmer-56-baseline, -build (-l4, -l6),
-merge, -verify (closed), -fix, -fix2, -recheck, -fix3, -recheck2, -finish, -fix4, -recheck3, -fix5, -recheck4 and
-closure (closed); 29 suites under `tests --strict` on Python 3.8, 3.10, 3.11, 3.13 and 3.14 (the last fix's changed
suites rerun on all five); the owner's real-uid run (setup, launch, import, approval, uninstall plan) and the seven two-uid probes passed on the
user's host.

### New
- **The owner channel** (`engine/owner.py`, docs/en/OWNER.md): `swarmer.sh owner setup|uninstall|launch|import|approve|page`.
  `owner setup --dry-run` prints the checks, the root step line by line with its sha256 and the uninstall plan, and
  writes nothing; `owner setup` writes the root step and prints the one sudo line you type (it checks the sha256 again).
  The root step makes the user `swarmer-agent` (no supplementary group), the launcher, `lane-run`, the exchange and
  outbox folders, the owner store `/var/lib/swarmer/<user>` and one NOPASSWD rule for the launcher only, checked by
  visudo. Setup reuses only a root-owned, empty or uninstall-shaped `<base>/<user>` and refuses a set-id, sticky or ACL
  folder by name; `owner uninstall` checks every step, removes the sudoers rule first and the setup record last, keeps
  the owner store and hands its folder back to root 0700.
- **`owner launch`**: a login shell as `swarmer-agent` through the one rule, with its own Chrome profile (never your
  logins); lane code runs through `lane-run`, `bwrap --unshare-net`, and does not start when bwrap cannot make the
  namespace.
- **`owner import`**: the agent's outbox bundle comes in as ONE owner commit, tree only (git ≥ 2.38), on your HEAD;
  paths off `.swarmer/owner_allow.txt` wait for a typed challenge.
- **`owner page` and `owner approve U-…`**: the record shown vertically, every line numbered, with its sha256 (K-012);
  approve asks for a typed challenge at the terminal (a piped answer is refused) and writes the record into the owner
  store. The trust root is the write-integrity of that store plus honest registration (K-013), stated in OWNER.md.
- **crossroads 1.2**: AUTHORITY owner is read only from records the owner store approved; `decide --authority owner`
  is refused for a uid with no owner folder on a host set up for the channel (the agent uid), nothing written. A record
  that supersedes an approved one with an authority the store does not vouch for is not applied, and `crossroads check`
  says so. `decide --admits/--recovery` write the ADMITS and RECOVERY lines (K-057), owner records only; a NUL is refused.
- **The assembler for coordinators**: `assemble.py lock` and ASSEMBLY_LOCK.json are documented in the coordinator
  block, PIPELINE and the help (en and it). test_assemble's R-jury, R-check and R-block now discriminate between ECC
  states, R-ext.validate bites on its own and R-agensi.on is tested directly.
- **Gates and tests**: a closure (G5) checks every earlier gate of its chain, so a new G5 whose G1 no longer holds is
  refused, and `gate f5 --verify` of an existing closure warns with the exit code unchanged (C-1); `tests --strict`
  refuses a suite that declares M = 0 (C-2) and names only the clause that fails (C-4); a seal time without an offset
  fails closed on every timezone (C-3); the total line reads «(n checks, k skipped)» (C-5); test_engine532 has fixed
  interpreter slots, so its M no longer depends on the host (C-6); `tests` writes nothing under `~/.cache/swarmer` (C-7).
- The owner tests that need two real uids print «SKIP AppArmor userns restricted …» and are never counted as passed;
  they run in tests/real_uid/ (not installed), the owner's own script.

### Changed, declared
- `crossroads decide` without `--authority` now writes AUTHORITY user (1.1 wrote owner), so the same command writes
  different bytes and a different record id than in 1.1 (U-7f983ff94a16). Owner and user rank only for records the
  owner store approved (T9).
- The assembler's lock reads no owner channel in 5.6: the owner store exists, but the lock gets no attestation from it,
  so every owner record is withheld («owner records fail closed»), and its message says so. The channel through the lock
  is 6.0 work (U-a3d412cadc9e).

### Fixed (during 5.6's verification)
- `owner uninstall` stops (rc 1, nothing after it ran) when the agent account exists but `id -u` fails, or when getent
  or pgrep report an error; an absent account skips its steps.
- `owner uninstall` removes the agent's mail spool and its /etc/subuid and /etc/subgid lines even when the agent
  account is already gone, and edits each of those files only where it exists: a missing file is skipped; a sed that
  fails on an existing file still stops the step, naming that file.

### Known limits
- B4c, the fire-log chain rewrite outside the state folder, is for 6.0 (U-9d134f3fdbdb).
- At one uid: an owner-uid process can outlive uninstall (A3); the agent can write engine bytes (refused as
  engine-unpinned, fails closed for authority). Both close with two uids.
- No proposal channel from the agent (T16; remote approvals moved after 6.0, D1); the agent's own ~/.bashrc is not
  guarded (T3); no refusal of an engine run from an agent-writable tree (T1); T20's 1 GiB caps are not verified.
- `owner uninstall` removes setup.json before it hands `<base>/<user>` back to root. If that chown or chmod fails it
  stops with rc 1 and says the folder was NOT handed back; fix it by hand with `chown root:root <base>/<user>` and
  `chmod 00700 <base>/<user>`: the uninstall cannot run again, since it finds no setup record (U-32ba28335eb4).
- `owner uninstall` was run for real only with stubs and fixture roots; the owner's real-uid check ran its plan (dry
  run). Its printed plan lists the removal of /var/lib/swarmer-agent before the list of what is left; the root step
  lists first (and only when the account exists).
- `owner setup` refuses set-id, sticky and ACL on `<base>/<user>` only; ACLs on owner/ and owner/records inside a
  reused folder are not checked.
- `owner launch` and `owner import` do not pass GIT_CEILING_DIRECTORIES on; the project is the enclosing git repository
  of the current folder.
- A record that SUPERSEDES an owner-approved one, even an agent's, withdraws the check row it admitted («rows not
  certified»): fails closed and visible.
- `crossroads show <id>` with an unknown id on a store that has no derived view writes the derived view files
  (.swarmer/crossroads/.gitignore, log/, view/) before it refuses; they are regenerable. Same in 1.1; for 6.0.
- ecc.py and a checks.py comment still say owner records fail closed «until» the channel exists; the lock's message is
  current.
- The suites' host-store guard watches a fixed list of literal paths under /var/lib/swarmer; other paths under it are
  covered by code reading only.
- On an Italian install, `tests` fails test_migration K.4d, K.1 and I.5 (the suite creates local/ beside the installed
  locale/, and counts the generated AGENTI.md as English); the same on 5.5.0; a test defect, for 6.0.
- test_engine532 runs its interpreter sets on 3.8, 3.10 and 3.14 only.
- Convenings whose gates bind absolute links are still not relocatable: the relative link waits for 6.0's format change.

## 5.5.0

The release that closes 5.4's known limits and brings two ECC prototypes into the core: the brief assembler and the
learned gate checks. Backward compatible for the files an installation writes: no id written changes. crossroads stays
1.1, swarmer-ecc 1.0.1 and swarmer-propolis 1.0. Built and verified in the lab convenings swarmer-55-baseline, -build,
-merge, -verify (closed), -fix, -merge2, -recheck (closed) and -gates48; 26 suites full on Python 3.8, 3.10, 3.11, 3.13
and 3.14.

### New
- **`gate --checks`** (`engine/ecc_core/checks.py`): the learned gate checks run on certified rows only, with caps. An
  uncertified rows file is not run and prints one line; every warning matches the documented GRAMMAR, and a failed log
  step prints one GRAMMAR line and logs nothing (K-117). The row-fidelity table names the three declared misses of
  c-stdlib and c-no-network: K-111, K-112 and K-114.
- **`gate X --verify` rechecks X itself**: it replays the recorded rules and roles not delivered, refuses when X's files
  differ from its record, and works on earlier rounds of a branch (`f4_1/H-004` while `f4_2` exists). A fingerprint that
  contradicts a seal made after the gate is refused; when the contradicting seal is earlier than the gate it warns and
  the exit code is unchanged. Entries with absolute links are named «not relocatable».
- **`merge-arbiter C H`** replaces the printed shell line for two arbiter folders (P04): it refuses a
  collision naming it, changes 0 files, and needs no shell.
- **`criteria --as-of T`** keeps only the sources first sealed by T; `criteria C --check SNAPSHOT` lists those left
  out.
- **`tests` has a third state, SKIP**: a skipped suite is no longer counted as passed; each suite declares its M and the
  total shows the skips. `tests --strict` exits non-zero on any skip, on a last line that is not the full form
  «N/M checks passed; FAIL f, ERROR e, SKIP k», or when passed and skipped checks do not add up to the declared M.
- The seal, gate and manifest readers cap line length before parsing, so the nesting and digit bombs answer within 1 s
  on Python 3.8 as on 3.14 (K-050).
- Italian aliases `--verifiche`, `--alla-data`, `unisci-arbitro`.

### Fixed
- `Countersigns:` is read as an ASCII-only line (a no-break space before it is refused).
- test_engine531_diff fails a named Unicode key that matches no item (the stale allowance is gone).
- test_engine532 finds a Python 3.8 outside PATH through `SWARMER_TEST_PYTHONS`; every suite that runs `bash swarmer.sh`
  uses the 3.8 shim when run under 3.8.

### Changed, declared
- `gate X --verify` can now give rc 1 on a convening that 5.4 accepted, when X's own files drifted from its record.
- The ECC assembler (`engine/ecc_core/assemble.py`) ships engine-only: no coordinator block, skill or help names it; it
  is meant for the owner channel of 5.6.

### Known limits
- AT-042-6's R-jury, R-check and R-block in tests/test_assemble.py are plain regression checks, not an ECC-state
  comparison; R-ext.validate has no independent bite and R-agensi.on is a proxy. tests/test_checks.py is the suite that
  discriminates X-7 and X-8..X-10.
- Convenings whose gates bind absolute links are not relocatable.
- `tests --strict` passes a suite that prints «0/0 checks passed»; a seal time written without a timezone is read in the
  host's timezone instead of being refused (hand-written seal lines only); the strict failure message has a fixed
  either/or wording. The `(N checks)` total counts only the skipped checks.
- `tests` writes under `~/.cache/swarmer`.
- `gate --verify` passes a closure (G5) whose G1 no longer holds, as in 5.4 (a question for 5.6).
- The owner channel and the agent-uid setup are not in 5.5: they move to 5.6.

## 5.4.0

The reader release of the English identifiers, and crossroads 1.1. It reads both spellings of every role and core
(the Italian 5.x id and its English `former`) and writes exactly what 5.3 writes: no id written by an installation
changes. Built and verified in the lab convenings swarmer-54-baseline, -build, -merge, -verify (closed) and -finish.

### New
- **A resolver** (`engine/resolver.py`): every role and core token is read through one function with a kind guard;
  each db entry carries `former`, the English id that 6.0 will write. Gates, juries, countersigns, sentinels and
  crossroads `who:` compare canonical ids, so a container written with either spelling reads the same.
- **Refusals before any write**: `install`, `update` and `regenerate` refuse a source whose `requires.swarmer` is newer
  than the running engine, an enabled extension whose requirement fails, and a container marked `"ids": 2` (written by
  6.0). A local card named by a `former` id is refused; a same-id override regenerates as in 5.3.
- **The fast lane** (`convene.py lane check|record`) for small fixes, with a pre-filter, a user record naming the exact
  diff, at most 40 lines, a rollback pin and a debt ledger; it never writes a verdict, a gate or a seal.
- **`convene.py criteria`**: one criteria snapshot per branch with `Supersedes:` lines (correctness only).
- **Cost discipline in the gates**: a replay round's PREDICTIONS.md must fix its metric, weights and a same-rule control
  before any run; `seal` refuses a REVISION.md sealed before the round's counterchecks.
- **The `generalist` card**: a plain role with no persona, for quick tasks and the fast lane.
- **crossroads 1.1**: `who:` read through the resolver; marker keys refused instead of collected; `BY user` renders
  once (no more `who:who:user`). Requires swarmer 5.4.
- **Faster dispatch**: `swarmer.sh` adds about 0.05 s before an engine command instead of about 0.2 s.

### Fixed
- Python 3.8: a dict union in `conditions` crashed `gate --verify` on convenings with an amendment (K-007 of 5.3).
- The retire path no longer loses a journal when two retirements share a second (K-006); the db is written with a final
  newline, so a bundle install equals a source install (K-008).

### Changed, declared
- The `generalist` joins the sentinel draws and the f1 team of `full` convenings: with the same seed a convening may draw
  a different sentinel than 5.3 did (19 of the lab's fixtures per language).
- Unicode in the new patterns: the cost lines and the lane digest are stricter; the resolver's word split reads Unicode
  spaces; `Countersigns:` accepts only an ASCII space or tab.

### Known limits
- `propolis find` through `swarmer.sh` after an edit at 20 000 files: p90 0.51-0.55 s (load 1.0-2.8); the rest is
  propolis's own engine, to be cut in propolis 1.1.
- `tests` counts a skipped suite as passed (test_engine531_diff without git history, test_open54 without its fixtures,
  test_engine532's Python 3.8 limb when python3.8 is not on PATH): a third state comes in 5.5.
- `gate --verify` checks only the latest round of a branch; earlier-round gates are not re-verified (5.5).
- The repair command printed for two arbiter folders (P04) is for sh and does nothing if the target exists (5.5).

## 5.3.6

A release that ships swarmer-propolis 1.0. Backward compatible: no gate, manifest or file format change for the core;
the engine's version stays 5.3, crossroads stays 1.0 and swarmer-ecc stays 1.0.1.

- **swarmer-propolis 1.0** (`extensions/propolis`, optional: `bash swarmer/swarmer.sh extensions --add propolis`):
  navigation over unchanged files (`propolis find|show|map|check`) so a coordinator reads the bytes it needs and not
  whole documents, plus the L-id chooser. Requires crossroads 1.0. Denied files (keys, `.env` and the like) are listed
  by name and size only and never read; a hard link of a denied file is denied too. No provider or network call.
  Python 3.10 or later (below that the entry file exits 6 with one line). Adopted at «supported by data» after the
  convenings propolis-p1-merge, -p1-fixes and -p1-verify; its limits are declared in `PROPOLIS.md`.
- The README lists propolis among the extensions.

## 5.3.5

A release that detaches the Agensi edition. Backward compatible: no engine, gate, manifest or file format change; the
engine's version stays 5.3 and swarmer-ecc stays 1.0.1.

- **The Agensi edition leaves the main project.** `agensi/`, `.github/scripts/agensi.py`, `mdhtml.py`, `docs_ui.*.md` and
  the `agensi.yml` workflow are removed from `main`; the edition is frozen as it was in 5.3.4 on the branch `agensi`,
  not kept updated. The catalog and documentation pages already on GitHub Pages stay as published and are no longer
  regenerated. swarmer goes forward on GitHub with its extensions: swarmer-crossroads, swarmer-ecc and swarmer-propolis.
- CI no longer builds the Agensi package; the tests that checked it are removed.

## 5.3.4

A release that ships swarmer-ecc 1.0.1. Backward compatible: no gate, manifest or file format changes, and the engine's
version stays 5.3. The extension's own `extension.json` still says «1.0»: 1.0.1 is named here and by its pin.

### What 1.0.1 is
- The folder `extensions/ecc` (31 files: 1.0's 30 plus `data/INVOKES.tsv`) is byte-equal to the verified pin
  `823d0723bf4135544cc654391a3a76672d0c3a33bd02152897c516ce04304d22` (112 hashed files with its tests; ENGINE_MANIFEST
  a518173a, path helper 8d8e3c86 unchanged). Verified for swarmer 5.3.0 to 5.3.3, with what 1.0 was verified for
  (Linux, CPython 3.8 to 3.14 with `-I -B`, ECC 4adeee67 and its ledger bb9cca7d, minimal manual installs, targets claude
  and claude-project).
- **`affected` reads the clock conservatively.** An interval whose times all parse and are in order is read as recorded.
  A reversed, future or otherwise suspect one is read as open from its earliest time and named in `unreadable` and by
  `status` (`interval_suspect`): it lists more, the safe side. A later `restore --yes` settles it only when it comes at
  or after every other time of that interval and not after now. This fixes 1.0's clock limit.
- `status` now names an open interval whose store was deleted (1.0's ECC.md erratum, fixed in the guide too).
- **A store written before 1.0** (912ba348, for example): the first 1.0.1 step that reads it (`ledger --from DIR`,
  `affected --seed`, `status`, or a step of the store) records the sha256 of its SNAPSHOT.tsv, ROOTS.json and POST.tsv
  and prints them (`store_recorded`). So on such a store the first `status` writes STORE_SHA256.txt and the first
  `affected` writes `.swarmer/ecc/state/.gitignore`: compare the printed sha256 with a value you recorded before.
- No traceback when a state file is replaced by a folder or a FIFO; the guide names ECC's session-start listings.
- `affected --since` over the lab's 92.8 MB of gates now takes about 0.26 s (1.0: 0.51 to 0.55 s).

### Upgrade
- With this swarmer.sh, `install` and `update` bring the new folder. By hand: `rm -rf swarmer/extensions/ecc` first, then
  `cp -R PACKAGE/ecc swarmer/extensions/ecc` (a copy into a folder that exists nests the new one inside it).
- Then `bash swarmer/swarmer.sh regenerate` (ECC.md and the swarmer-ecc skill are generated copies), then `ecc status`.

### Stated limits (in ECC.md, «Three limits of the reading»)
- A `record-install` typed after its store's interval closed opens its suspect interval from its own time: convenings
  between the close and that row are not listed. Use `affected --since T`. 1.0 does not list them either.
- A time that does not parse opens no interval and is named only in `unreadable`; which times parse depends on Python
  (a trailing `Z` and the basic form parse on 3.11 and later, not on 3.8-3.10). Type times as `date -Is` prints them.
- A store copied without its file times reads from the copy time: use `--seed STORE --since T` or `affected --since T
  --until T`.
- Three sentences of ECC.md still say more than the code does, to be fixed in the next version: the clock paragraph
  also names the cases of the first two limits among the safe ones; «it lists more until that time has passed» needs a
  later `restore --yes` at or after that time; «every later step refuses a changed one by name» does not cover `status`,
  which stays silent on a changed POST.tsv.
- A clock set back by more than the whole interval is still not caught: `affected --since T --until T` with the times
  you know is the answer.

## 5.3.3

A release that ships swarmer-ecc 1.0. Backward compatible: no gate, manifest or file format changes, and the engine's
version stays 5.3.

swarmer.sh now ships the extension `ecc` (swarmer-ecc 1.0) beside crossroads. Nothing changes until you enable it:
`bash swarmer/swarmer.sh extensions --add ecc`, then `bash swarmer/swarmer.sh ecc status` prints «absent». The guide
is `ECC.md` in the swarm folder (`sciame/ECC.md` in Italian).

### What 1.0 is
- The folder `extensions/ecc` (30 files) is byte-equal to the verified pin
  `e7c017b6ba5bc0fdb063f1474ba3ae57c15dda176a20dbb0979e803c865638e4` (108 hashed files with its tests; ENGINE_MANIFEST
  005df998, path helper 8d8e3c86). The engine checks its own files at every run (`engine-unpinned`, exit 2).
- Verified for: swarmer 5.3.0 to 5.3.2; Linux, CPython 3.8 to 3.14 with `-I -B`; ECC 2.2.3 at commit 4adeee67 and its
  ledger bb9cca7d (5 156 rows); installs made by hand with ECC's official commands, as `ecc install --plan` prints
  them; profile minimal (targets claude and claude-project), and profile core only with `--no-hooks`. The
  disclosures: minimal 0501bf8bde95 (claude) and a5f96d817a21 (claude-project); core 6425dfc4586b (claude) and
  3cd16c19c9bd (claude-project); full 88710994a51d (claude).
- Not verified: ECC installed through Claude Code's plugin route, `--enable-hooks` (unsupported), macOS, Windows.

### Install and upgrade
- With this swarmer.sh, `install` and `update` bring `extensions/ecc`: step 1 of ECC.md «Install the extension» (copy
  the folder) and its paragraph «Where the package comes from» apply only to a swarm on an older swarmer.sh.
- From an earlier swarmer-ecc (such as 912ba348): `ecc ledger --from DIR` once, then `ecc affected --seed`; `status`
  names each step until it is done.
- After the upgrade, also run `bash swarmer/swarmer.sh regenerate`: ECC.md and the swarmer-ecc skill in the swarm
  folder are generated copies and keep the earlier text until then (ECC.md's upgrade text omits this step; 1.0.1 adds
  it, and `status` will name a stale guide).

### Errata and stated limits
- **ECC.md is wrong in one place** (en lines 26-27, it lines 29-30): it says `status` names the store of a snapshot that
  was later deleted. It does not: when the current plan's store is deleted after a snapshot with nothing installed,
  `status` says nothing and `affected` lists every later convening. `affected --since T --until T` gives the bounded
  answer. Fixed in 1.0.1.
- **Your premises.** The install window (K-120): between `ecc snapshot` and `ecc record-install` nothing but ECC's
  installer changes the roots, since the restore takes every change of the window as ECC's. ECC.md says «no Claude
  Code session in the project»; for target claude the roots are your `~/.claude`, shared by every project, so read it
  as no Claude Code session in *any* project: a user-scope agent made there in the window is removed by `restore
  --yes`, and a settings key added there can be lost with exit 0 and no DRIFTED line. The way back: between `ecc
  uninstall --plan` and `ecc restore`, nothing but ECC's own uninstaller changes the roots.
- **The clock.** A host clock set back between snapshot and restore, or reversed times taken from files by `--seed`,
  can leave an interval that closes before it opens; `affected` then lists nothing for it. In 1.0.1 such an interval
  is read as open and named (it lists more, the safe direction).
- **A store written before 1.0** (by 912ba348, for example): its SNAPSHOT.tsv, ROOTS.json and POST.tsv have no
  recorded sha256, and `restore` checks only U0.tsv. 1.0.1 records the three at the first 1.0 step that reads the
  store.
- **Context cost.** ECC's always-on rules cost 15 176 input tokens at every session start, and about 1 400 more at the
  first read of a `.py` file (Claude Code 2.1.337, claude-opus-5-5, claude-project minimal). These figures do not count
  the listing of ECC's skills, agents and commands at session start (not measured).
- **`affected` cost.** Over the lab's 92.8 MB of gates, `affected --since` takes 0.51 to 0.55 s of CPU (whole process,
  idle host, 7 runs), a little over its 0.5 s design bound; the result is unaffected.
- K-115 (the agents' network) is a host limit.
- The verification tree's README says «109 files» on line 1; the pin hashes 108 (the top README is outside the hash).

## 5.3.2

A patch release: what `python3 -I -B` guarantees when the engine loads its own modules (K-100 and S18 of the ECC act).
Backward compatible: no gate, manifest or file format changes, and the engine's version stays 5.3.

### The engine
- The engine folder no longer goes at the head of `sys.path`, ahead of the standard library: every module of the
  engine puts it right after the standard library (`compat.engine_path`), and `extensions.entry` does the same with
  the named swarm's `<swarm>/engine` and with the extension's folder, as does crossroads run directly. A file named like
  a stdlib module (`difflib.py`, `secrets.py`, …) beside the engine, or in the engine folder of the swarm that
  `--swarm` names, never runs in place of the stdlib one.
- The engine compiles its modules from their source, never from bytecode: `-B` stops Python from writing a `.pyc`, not
  from running one, and a timestamp `.pyc` in `__pycache__` with the size and mtime of its source ran in its place.
  A path hook limited to the engine and extension folders loads only their `.py` files, compiled from the source (no
  `.pyc`, no extension module); `extensions.entry` loads the entry module the same way. The standard library keeps
  its own cached bytecode. Every module loads `compat.py` from its source before anything else.
- `swarmer.sh help` runs `engine/swarmer.py` from its source (it imported the module); `generate_agents.py` runs the
  engine with `-B`, so it no longer writes `engine/__pycache__`.

### The tests
- `tests/test_engine532.py` plants a stdlib-named file, and a `.pyc` of the same size and mtime as its source, in the
  engine and extension folders, and checks that neither runs and that the outputs do not change, in every launch form
  (swarmer.sh, a command through `extensions.entry`, the module scripts and the installed wrappers, crossroads run
  directly, the repository, and across swarms), on python3.8, 3.10 and 3.14 when they are in the PATH; and that a
  clean run of every form writes no `.pyc`.

## 5.3.1

A patch release: four engine defects that the ECC act (D5) assigns to 5.3 or 5.3.1, and two tests that gave a false
failure. Backward compatible: no gate, manifest or file format changes, and the engine's version stays 5.3.

### The engine
- G5 with `f5/CLOSURE.md` missing, or with no outcome line, reports only that; it no longer adds «Outcome: closed but
  no H# proven», which named an outcome nobody wrote.
- Every id regex of the engine reads ASCII digits only (`[0-9]`, or `re.ASCII` where the regex has no `\s`, `\b` or
  `\w`): `H-٠٣٥` and the fullwidth `H-０３５` are no longer `H-035`, nor `D١` a jury's `D1`, `K-٠٠١` a K#, `agent-٣`,
  `round_٢` or `AMENDMENT_١.md` the names of a convening's or a jury's files. `norm_id` refuses them as malformed, so
  `select`, `fund`, `close-branch` and `repin` do too. Where 5.3.0 read such a number, 5.3.1 refuses it with an error
  and never skips it: a role folder `٠٣-statistico` under `f3` or `f4`, an H# of a selection or a triage, a K# of a
  closure, an amendment, gate or outcome file, a 4.0 seal line on `giro_١`, a local card `### ٢.` and the swarm's
  `VERSION` are errors, a K# token such as `K-٠٠٧` is still warned as not allocated, and the privacy check still
  reports a machine path written with non-ASCII digits. Spaces and word boundaries stay Unicode, as in 5.3.0: a jury
  line such as «VOTE D1 no» with a non-breaking space, or «PREFER D١ (c)», is still a near-conforming line and an
  error of the count, and «Results: <to fill in>» with a non-breaking space is still a field left to fill in.
- `INPUTS.md` and `ASSEMBLY.json` beside a brief's `TASK.md` are derived views (H-042, row 24 of its revision): under
  the rules 2 and 3 G4 no longer counts them as the role's deliverable (ENG-7a), and an early closure removes a brief
  folder that holds only them beside the unchanged `TASK.md`. Without an extension that writes them nothing changes.

### The tests
- `tests/test_crossroads.py` no longer copies `ROOT` and `FACTORY.json` into its toy swarm, so the suite run from an
  installed swarm gives all its checks, not 179/180. Its scale check A22 times each size in 5 interleaved rounds and
  counts the fastest, so a loaded machine no longer fails it; the threshold stays 2.5.
- `tests/test_skill.py` builds the copies of the repository (the ZIP of G3, the publication check of Y6, …) from the
  files git tracks or would track, never from the ignored ones, such as the `.claude/` an installation writes at the
  root of a checkout.
- `tests/test_engine531.py` covers the three engine fixes, in English and in Italian, and the non-ASCII spaces and
  digits that the near detectors and the placeholder check must still catch.
- `tests/test_engine531_diff.py` runs every regex this release changed in the engine, and every one built from them,
  against 5.3.0's engine (read with `git show` from the history of the source tree; without it the test checks
  nothing), on numbers in ASCII, Arabic-Indic, Extended Arabic-Indic, fullwidth, Devanagari and superscript digits and
  on Unicode spaces: 5.3.1 gives 5.3.0's result on ASCII digits, and refuses the others where 5.3.0 read them.

## 5.3.0

Backward compatible: every gate is recomputed under the rules it was approved with, so every gate approved before
stays valid. The gate rules 3 apply only to a new convening and to a gate run with `--rules 3`. The `hooks` key is not
part of 5.3.

### The gate rules 3: the order of f4 read from the seals (ENG-19, COORD-1, ENG-21, COORD-2)
- A new convening is born with `gate_rules` 3; `gate C PHASE --rules 3` applies them to one gate of an older one.
- Under the rules 3, G4 orders f4 by the seal times of `SEALS.jsonl`, never by an mtime, which a copy or a touch moves:
  - a `PREDICTIONS.md` of the counterchecks' folder (`01-`) is sealed before `COUNTERCHECKS.md` is first sealed;
  - one of a role that works after the counterchecks (the owner's revision, the debugger, the measurements, V2, the
    arbiter) is sealed before that role's own output is first sealed;
  - every block of a `PREDICTIONS.md` has a seal of its own, the outputs it is ordered against are sealed, and two
    seals in the same second show no order.
- Under the rules 3, G4 refuses a `REVISION.md` that is not first sealed after every `COUNTERCHECKS.md` and
  `DEFECTS.md` of its round.
- The briefs of f4 name the kind of each role's predictions. Under the rules 1 and 2, which order every
  `PREDICTIONS.md` of f4 before the counterchecks, the roles that work after them are asked for their predictions at
  the top of their output instead, and the owner's brief no longer asks for a `PREDICTIONS.md` it could not seal.

### The rounds of a branch (ENG-18, ENG-22)
- `repin C H-00x [--owner ID]` (Italian: `rifissa`) opens round 2, then 3, …, of the f4 of a funded branch, in
  `f4_2/<H#>/`. It writes every brief of f4 again, with the previous round among the inputs, and a dossier of its own.
  No file of an earlier round changes, nor `f3/<H#>/<H#>.md`, nor a seal or a gate.
- `gate C f4/H-00x` is then the G4 of the branch's latest round, `GATE_f4_2_<H#>.json`. It runs only under the rules 3
  and binds and counts only the round's own files. G5 and `status` read the latest round.
- A second `select` is refused: it wrote the empty card over a completed dossier and replaced the recorded selection.

### A later closure after a G5 «not closed» (E12)
- After a G5 that holds and records a non-closure, `fund`, `close-branch` and `repin` act again. A non-closure is
  «closed» false under the rules 2 and 3, or a closure that says «not closed» under the rules 1.
- They brief the next closure beside the first, in `f5_2/` (then `f5_3/`, …). Once that folder exists, `gate C f5`
  checks `f5_2/CLOSURE.md` and its sentinel `f5_2/00-sentinel/SENTINEL.md`, binds every file of `f5_2/`, and writes
  `GATE_f5_2.json`, created exclusively. `GATE_f5.json` and every file it binds stay byte-identical, and the first G5
  still holds.
- The latest G5 is the one of the highest ordinal in its file name, ASCII digits read as an integer; never the newest
  mtime, the gate's time or the last of the sorted names.
- Every reader of G5 reads the latest: `fund`, `close-branch`, `repin`, `select`, `status` and `gate f5`. The lock
  opens only on a latest G5 that holds and records a non-closure.
- A gate file of f5 that is empty, starts with a BOM, is not UTF-8 or is not JSON stops every reader with exit 1 and
  nothing written. So does a second name for one ordinal (`GATE_f5_02.json`).
- Before the next closure is briefed, `gate C f5 --verify` checks the latest G5 again, as in 5.2, and a gate f5 that
  would write over a recorded non-closure is refused.

### The chain to the contract (ENG-26)
- Under the rules 3 every gate checks G0 again, not only the gate just before it: a contract or a file of `f0/`
  changed after G1 refuses every later gate. An amendment's gate checks the other gated amendments again, as every
  other gate already did under the rules 2; an amendment without a gate is not waited for.
- Under the rules 1 and 2 a gate checks only the gate just before it, as in 5.2. `--rules` only raises the rules of
  a gate, never below those of its convening.

### Robustness (ENG-13, ENG-24, ENG-25)
- A file name that is not UTF-8 is bound by its own bytes, as a file of a phase and inside a workspace, where `_tree`,
  `_bind` and the gate's JSON used to stop with a UnicodeEncodeError. The JSON files of a convening write such a name
  as its JSON escape (`\udcff`), so they stay UTF-8; every other byte is written as before, and every tree entry of a
  UTF-8 name keeps its fingerprint.
- Gates, the snapshot, the map, an early closure and the manifest are written to a temporary file beside them and
  moved into place, so a write that fails leaves the old file as it was, never a gate file of 0 bytes. A later gate f5,
  created exclusively, is removed if its write fails.
- `jury.py count .` (or `..`) reads the previous juries beside the jury folder, not inside it: the folder is made
  absolute before its parent is taken. An absolute folder reads them where it did.
- A deliverable, a closure or a contract that only quotes the placeholder `<to fill in>` (in a code span, a fenced
  or indented code block or a sentence) is filled. The placeholder alone on a line, as the whole value of a field
  (`- Results: <to fill in>`, `Slice 1 of 14: <to fill in>`) or as a whole table cell still leaves it unfilled, also
  when a punctuation mark follows it (`- Goal: <to fill in>.`) and when it is indented as the content of a list item.
  This is a relaxation, so it holds under every rule.

### The version (ENG-14)
- The version of swarmer is written in one place, `engine/generate.py` (5.3); the swarm's `VERSION`, the catalog,
  the manifest of a new convening and `convene --help` read it from there. `plugin.json`, from which the Claude Code
  plugin and the Agensi package take theirs, is 5.3.0. The wrappers, the alias stubs and the docstrings of the engine
  no longer state a version, and `tests/test_robustness.py` checks that every document that states one agrees.
- The manifest's `version` is not a format version: no engine reads it. It records the swarmer that prepared the
  convening; 5.0, 5.1 and 5.2 all wrote 5.0 there, and 5.3 writes 5.3.

### The sentinels of f2, f3 and f4, and their draw (ENG-17, ENG-16)
- Chosen with the evidence: PIPELINE is kept, and the engine briefs the sentinels it describes, rather than PIPELINE
  being reduced to f5. Four classic convenings of the lab ran sentinels of f2, f3 and f4 by hand, in
  `<phase>/00-sentinel/` with no brief on disk (so their draw could not be audited), and the f4 sentinel of one of them
  refuted its three G4s as they stood.
- `prepare` briefs the sentinel of f2 in every classic and full, `f2/00-sentinel/TASK.md`: the branches are not known
  before the selection, and the cards and the triage are what every branch inherits. Under the rules 3, G2 wants its
  `SENTINEL.md`, or `--not-delivered <role>`: G2 binds every file of f2, so a sentinel delivered later would
  invalidate it.
- Under the rules 3, with at least two funded branches, `select` and `fund` brief the sentinels of f3 and f4,
  `f3/00-sentinel/` and `f4/00-sentinel/`, once and before any G5. G3 and G4 warn while theirs is missing. The first G5
  wants both, or «Declared missing: sentinel: <reason>», and binds their folders, which no gate of a branch binds. A
  later closure, and a round opened by `repin`, get no new phase sentinel: the closure's own sentinel reads them.
  `sentinel_found` accepts the sentinel of a phase, and the closure brief lists their deliverables.
- Under the rules 3 every sentinel (f2, f3, f4 and each closure's) is drawn with the convening's seed among the free
  roles: named by no brief of the convening and not convened by its profile. Of those, the roles fit for the question
  come first (a keyword of their own in it, as `roles --question` finds them), professionals before sub-professionals;
  all the free roles when none is fit. The brief records the draw: the seed, the pool and the keywords of the role
  drawn, or that no free role was fit. `fund` and `repin` refuse a sentinel as `--owner`. Under the rules 1 and 2 the
  closure's sentinel is drawn as in 5.2.

### The K# of a convening (ENG-15)
- `contradiction C FILE… --question TEXT` (Italian: `contraddizione … --domanda`) allocates the next K# of the
  convening, `K-001`, `K-002`, …, in `CONTRADICTIONS.jsonl` at its root (`CONTRADDIZIONI.jsonl` in an Italian one), with
  the binary question and the files of its two sides. There is one numbering for every branch, where numbering per
  branch verdict had given one K# to two questions. One writer at a time, as for `SEALS.jsonl`: the coordinator.
- The engine reads it. `status` lists the K#. A line that is not a K# record, or a K# written twice, stops every
  reader with exit 1. Under the rules 3, G5 wants every allocated K# named in the closure, resolved or open, and G4 and
  G5 warn on a K# cited and never allocated; the briefs of the verdict, the closure, the consolidation and the
  sentinels name the registry.

### The briefs (ENG-20, ENG-23, ENG-12)
- Every f3 brief asks for the line «decides: yes|no» that G3 wants in every `PREDICTIONS.md` of f3: the companions'
  (proof, measurement plan, attack) as the owner's. A classic whose f3 roles follow their briefs passes G3 with no line
  appended afterwards.
- The closure brief says what G5 checks of a non-closure: every branch without a valid G4 of its latest round nor an
  early closure, and a radical never funded nor closed. It names the branches it checks it on, where it used to say
  «every branch without a verdict» and name none.
- In a fan-out race, and in a mixed one, every arm's brief starts with a canary of its own, recorded in the lane map.
  G1 checks it as it checks the lanes of a classic: a deliverable without its canary or with another arm's is
  refused, and the snapshot of the reads is required. A fan-out of slices has none, as before. The map of an Italian
  convening writes `agente-<k>`, as its manifest does.

### What a 5.2 engine sees
- The rounds are read from the folders and the gate files, and the manifest keeps the keys of 5.2, so a 5.2 engine
  still loads a convening of 5.3.
- It reads G5 from `GATE_f5.json` alone. A convening closed again by a later closure is still «not closed» for it,
  and `fund` and `close-branch` stay refused. A branch closed after the first G5 shows as closed early, and it ignores
  `f5_<n>/` and `f4_<n>/`, so a re-pinned branch shows its round 1.
- 5.3 opens the lock after a G5 of the rules 1 whose closure says «not closed», where 5.2 refuses after any G5.
- On a convening born with the rules 3, a 5.2 engine checks a gate with the conditions of the rules 2 but records
  `rules` 3 in it, and 5.3 then reads that gate as approved. Gate such a convening with 5.3 only.
- 5.2 reads a gate file that 5.3 wrote over a name that is not UTF-8 bound as a file, and holds it; a workspace that
  holds such a name still stops 5.2 with exit 1, as before. 5.2 still refuses a deliverable that only quotes the
  placeholder, and does not check G0 again from a later gate.
- It ignores the sentinels of f3 and f4 and the K# registry, and has no `contradiction`; its G2 binds the folder of the
  sentinel of f2 without requiring it. A G5 that 5.2 approves on a convening born with the rules 3 binds f5 alone, so
  5.3 reads it as no longer holding once the sentinels of f3 and f4 exist (read from the code, not run).
- It checks the canary of every arm of a race in an English convening, from the lane map. In an Italian one it does
  not read back the keys `agente-<k>` of the map, so it checks only the snapshot of the reads (read from the code, not
  run).
