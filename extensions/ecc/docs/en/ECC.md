# swarmer-ecc

ECC ([affaan-m/ECC](https://github.com/affaan-m/ECC), MIT, © its authors) for swarmer: a verified pin, the
disposition ledger, the install on request through ECC's official path, the bridge and the updates. swarmer never
runs ECC's code; an installed ECC runs only as the user installed it.

State, under the project's state folder: `ecc/pins/` (one folder per verified pin: MANIFEST.tsv, PIN.json),
`ecc/DISPOSITIONS.tsv` (the generated ledger), `ecc/state/` (the snapshots of an install, for the restore) and
`ecc/packs/`, `ecc/references/` (`ecc pack ITEM --from DIR`: one E02, E14 or E09 item of the verified pin, as data;
a brief serves it only with a certificate and the owner's record).

The snapshot store `ecc/state/` holds plaintext copies of the files under the roots (the values of secret keys are
replaced by their sha256): never commit it. `ecc snapshot` writes a `.gitignore` holding `*` in it, so git ignores
it, and says so. `ecc snapshot` refuses, by name and before any write, a symlink under the roots whose target leaves
every root and a hard link: replace it by a plain copy of the file or folder, then snapshot again. ecc keeps its
state only in plain folders: a state folder, or a file in one, that is a symlink is refused by name (exit 2). Every
state file is written by rename. `ecc ledger` stores the ledger's sha256 beside it (`DISPOSITIONS_SHA256.txt`), and
route, check and pack refuse a ledger whose bytes differ, or with no such file beside it: a ledger of an earlier
swarmer-ecc is not read, so after upgrading the extension run `swarmer ecc ledger --from DIR` once (status says it).
The store records the sha256 of SNAPSHOT.tsv, ROOTS.json, POST.tsv and U0.tsv (`STORE_SHA256.txt`), and a later step
refuses a changed one by name. It also records the install interval (`INTERVAL.json`: `ecc snapshot` opens it,
`ecc record-install` records the install, `ecc restore --yes` closes it), and each of these steps appends it to the
interval history `ecc/INTERVALS.tsv`, beside the stores: no later step rewrites a row, so a second snapshot and the
deletion of a store keep every past interval. `swarmer ecc affected` lists the convenings and gates of the project's
swarm that fall inside any of them (`--since T --until T` gives another interval), and names a store that records none.
A snapshot left without an install keeps its interval open, so `affected` lists every later convening. `status` names
such a store (`interval_open`) when its store folder no longer exists, whatever the plan; when its `record-install`
recorded nothing installed; or when its snapshot is another plan's (a re-plan with another profile or target) and no
install was recorded in it. `--since T --until T` gives the bounded answer. `--until` before `--since` is refused, as
is a `--seed` opening in the future; there is no command that corrects an opening `--seed` recorded wrong or that
closes an abandoned snapshot: `--since T --until T` gives the interval you know.

**The clock.** The times of an interval come from the host clock, from file times (`--seed`) and from what you type,
so `affected` does not trust their order. An interval whose times all parse and are in order (opening ≤ record-install
≤ close ≤ now) is read as recorded. Any other one (a time that does not parse; a reversed order, from a clock set back; a time
in the future) is read as open from the earliest time it records to
now (to its latest time when that is in the future; with no end when it records no close), and named in `unreadable` and by `status` (`interval_suspect`): it lists more, the safe side. A later `restore
--yes` of the same store closes it there only when it comes at or after every other time of that interval and not
after now: a restore earlier than a recorded time, a future one included, leaves it open, so it lists more until that
time has passed. `--seed` never carries a time that does not parse. Rows of a store with no readable opening row before
them are read the same way, and so is a `record-install` typed after its store's interval closed.
A clock set back, after the install, by more than the whole interval puts the convenings made after the step before
every recorded time: no reading of the recorded times lists them; `affected --since T --until T` with the times you
know does. The history is kept as written: no row is corrected. The history is written by one
command at a time; a history that is a folder is refused by name, one that cannot be read is named, and nothing is
written.

**Three limits of the reading (1.0.1).** Each is a stated limit, with what you do instead; a later version removes them.
(1) A `record-install` typed after its store's interval closed opens its suspect interval from its own time, not from
the close before it: the convenings between the two are not listed (for example, ECC's files put back by hand after a
`restore`, and the row typed later). Use `affected --since T` with the time the files came back. 1.0 does not list
them either. (2) A time that does not parse is never carried: its row opens no interval and is named only by its line
in `unreadable`; `status` does not name it. Which times parse depends on Python: a trailing `Z` and the basic form
(20261213T100000+0100) parse on 3.11 and later, not on 3.8-3.10. Type times as `date -Is` prints them
(YYYY-MM-DDTHH:MM:SS+HH:MM). Use `affected --since T --until T` for an interval whose row is in `unreadable`. (3) The
suspect reading does not cover a store copied without its file times: `--seed` records the copy's times, in order, so
the interval reads from the copy time. Use `--seed STORE --since T` with the real opening, or `affected --since T
--until T`.

**Upgrading the extension** (from an earlier swarmer-ecc, such as 912ba348 or 1.0): delete the old folder first,
`rm -rf swarmer/extensions/ecc`, then copy the new one, `cp -R PACKAGE/ecc swarmer/extensions/ecc` (step 1 below; swarmer
5.3.3 ships the folder, and a copy into a folder that exists nests the new one inside it), then `bash swarmer/swarmer.sh regenerate`: this guide (`swarmer/ECC.md`) and the
swarmer-ecc skill are generated copies, which keep the earlier text until then, and `status` names a guide that is not
the extension's (`guide`). From 912ba348, then, once, `swarmer ecc ledger --from DIR` (the ledger and its sha256 file
are written again) and `swarmer ecc affected --seed`. A store written before 1.0 records no interval: `--seed` records it in the history
from the store's own file times (SNAPSHOT.tsv's for the opening, POST.tsv's for record-install), or from `--seed STORE
--since T` when you know the opening; check the times it prints. A `record-install` or `restore` typed before
`--seed` records the store's interval the same way first. `status` names each step until it is done. **A store
written before 1.0** records no sha256 of its SNAPSHOT.tsv, ROOTS.json and POST.tsv, so 1.0 checked only U0.tsv
there: the first 1.0.1 step that reads the store (`ledger --from DIR`,
findings or not; `affected --seed`; `status`; or a step of the store) records the three and prints them (`store_recorded`), and every later step refuses a changed one by name.
Compare them with a value you recorded earlier: they guard what follows, not the time before. So on such a store
`status` and `affected` are not read-only: the first `status` writes STORE_SHA256.txt and prints the three sha256
(`store_recorded`), and the first `affected` writes `.swarmer/ecc/state/.gitignore` (`affected --seed` writes both);
compare the printed sha256 with your own record before any other step.

Exit codes of every command: 0 done (a printed plan counts), 1 cannot run (usage, or a missing pin, ledger,
disclosure or snapshot), 2 refused or found (a refused clone or update, a pin that does not verify, conflicts,
check or audit findings, DRIFTED or refused paths in a restore). A command that stops because an earlier step is
missing names that step and the command that provides it: no clone (exit 1 without `--from`; exit 2, a refused
clone, when the `--from` folder is no git clone), no active pin, no ledger, no disclosure, no snapshot (exit 1).

## What swarmer-ecc 1.0 holds

- The verified pin of the user's ECC clone (`ecc sync`, `ecc pin`), the ledger (`ecc ledger`, `ecc check`), the
  bridge (`ecc status`, `ecc route ITEM`), the disclosure of what ECC's official installer would execute and
  change (`ecc install --plan`), the snapshot and the restore around an install the user runs (`ecc snapshot`,
  `ecc record-install`, `ecc uninstall --plan`, `ecc restore`), the update check (`ecc update --check`), the audit
  (`ecc audit`), the name collisions (`ecc names`) and packs as data (`ecc pack`).
- The bridge advises and decides nothing. `ecc route ITEM` prints `native`, `ecc` or `unavailable` for one item.
  `ecc route never-adopt-06` answers for a never-adopt item by its number, so a deny of yours on a file name does not
  block the query, and a bare word that a swarmer or crossroads command owns (`ecc route plan`) says so
  (`bare_word`), as `ecc names` does.
  swarmer does not consult it by itself, and no convening changes because of it. Without a ledger it says that the
  bridge is unavailable and gives no advice.
- Installing ECC is the user's own commands. swarmer never launches ECC's installer or its uninstaller: `ecc
  install --plan` prints the official commands, and the user runs them.
- Verified on Linux only (CPython 3.8 to 3.14, the claude and claude-project targets, ECC 2.2.3 at commit
  4adeee67). It is not verified on macOS or Windows.
- What `route`, `status` and `names` say is «installed» is verified for an install made by ECC's own installer, as
  the plan prints it. For an ECC installed through Claude Code's plugin route (`/plugin install`) it is not verified.

## What arrives later

- Owner records and opt-ins. A crossroads record that names an item as ecc-first is listed by `ecc route` and
  never applied: `ecc route` reads no owner channel.
- Certificates. `ecc pack` writes a pack; a brief serves it only with a certificate and an owner record
  that you approved with `owner approve` (swarmer 6.0); 1.0 writes no certificate.
- The brief assembler and the learned gate checks (H-042 and H-049 of the design): in the 5.5 step of swarmer.
- The provider layer. ECC's `src/llm` is kept through swarmer's own provider layer, each provider by the user's
  opt-in. The layer is not built in 1.0; its design comes after the agent-uid design.
- A guided install. In 1.0 the install is the commands below, typed by the user.

## Install the extension

swarmer 5.3.2 loads an extension from `<swarm>/extensions/<name>/`, where `<swarm>` is the swarm folder of the
project (`swarmer/` by default); crossroads sits there. No file of swarmer changes.

1. Copy the folder `ecc/` of the swarmer-ecc package there: `cp -R PACKAGE/ecc swarmer/extensions/ecc`, typed in the project
   folder (PACKAGE: the folder where the swarmer-ecc package was unpacked). When `swarmer/extensions/ecc` exists already
   (swarmer 5.3.3 ships it), type `rm -rf swarmer/extensions/ecc` first.
2. Enable it: `bash swarmer/swarmer.sh extensions --add ecc`.
3. Check it: `bash swarmer/swarmer.sh ecc status` prints «absent» and exits 0.

`swarmer.sh ecc …` then runs `extensions/ecc/engine/ecc.py` through swarmer's own loader. `swarmer.sh update`
keeps the folder. To remove it: `bash swarmer/swarmer.sh extensions --remove ecc`, then delete the folder. Change
nothing inside the folder: the engine refuses to run (`engine-unpinned`, exit 2) when a file is added, changed or
missing. To repair it, delete the folder and copy it again (step 1).

**Where the package comes from.** Until the user decides how swarmer-ecc ships (swarmer's repository or the Agensi
edition), PACKAGE is the candidate's folder that holds `ecc/`, the README and `tests/`. Check it before step 1: in
PACKAGE, `LC_ALL=C bash tests/pinrule.sh` must print the sha256 that line 1 of its README names. The engine then
checks the copied folder at every run (`engine-unpinned`).

**An Italian installation** (`swarmer.sh install --language it`) names the swarm folder `sciame/`, its command
`sciame/sciame.sh` and the state folder `.sciame/`: type `sciame` where this guide says `swarmer` (the Italian guide,
`ecc/docs/it/ECC.md`, is written for it).

## First use

Every `swarmer ecc …` below is typed in the project folder as `bash swarmer/swarmer.sh ecc …`: an installation puts
no `swarmer` command on PATH. C is the full 40-digit commit id, never a short form: for ECC 2.2.3 it is
`4adeee6732a12d1540f49a4d50a38ce8c97f9a53`, and `git -C DIR rev-parse HEAD` prints the one of the clone.

1. `git clone https://github.com/affaan-m/ECC DIR`: the user's own command. swarmer never clones or runs ECC.
2. `swarmer ecc sync --from DIR --commit C` verifies the clone at the commit C (its 40 hex digits).
3. `swarmer ecc pin --move C --yes` makes C the active pin.
4. `swarmer ecc ledger --from DIR` writes the ledger. The research tables it reads are shipped in the extension
   (`data/research/`; `data/RESEARCH_PROVENANCE.tsv` names each source file, its sha256 and its convening).
   `--research DIR` reads another folder instead.
5. `swarmer ecc check`, then `swarmer ecc route ITEM`.
6. `swarmer ecc install --plan --from DIR`, then `swarmer ecc snapshot`. The user then runs ECC's official command,
   the dry run first, and `swarmer ecc record-install`. The plan's `run` prints these commands with your paths:
   - the fresh copy, never the verified clone (npm adds `node_modules/` and rewrites `yarn.lock` where it runs, and
     the clone would then be refused): `cp -a DIR DIR_run`, with no DIR_run yet (`cp -a` into a folder that exists
     nests the copy inside it; the plan says `copy_exists` then);
   - npm's step, as Q2 ran it (it downloads from the hosts the plan names; `install.sh` runs it itself when
     `node_modules` is absent): `cd DIR_run && npm install --ignore-scripts --no-audit --no-fund --loglevel=error`;
   - the dry run, then the install, typed in the project folder with the copy's absolute path (for claude-project ECC
     takes the project from the folder it runs in): `cd PROJECT && node DIR_run/scripts/ecc.js install --profile
     minimal --target T --dry-run`, then `cd PROJECT && DIR_run/install.sh --profile minimal --target T`.

   **The install window.** Between `swarmer ecc snapshot` and `swarmer ecc record-install` nothing but ECC's
   installer may change the roots: no edit of yours and no Claude Code session in the project (an «always allow»
   writes its settings), and `record-install` is typed once. The restore takes every change of that window as ECC's
   and puts back the snapshot's state, so a change of yours made there is lost (K-120). For target claude the roots are
   your `~/.claude`, which every project shares: no Claude Code session at all, in any project, and no edit under
   `~/.claude`. The plan (`run.premise`) and `snapshot` print this, for the plan's target. `snapshot` also says when it finds ECC already installed (`ecc_found`): if ECC's installer
   ran after your last snapshot, type `record-install`, not `snapshot`.

   A profile with ECC's hook runtime (core and above) needs the user's hook decision: ECC's installer refuses the
   plain command (its consent rule, `scripts/lib/install/hook-consent.js`). swarmer-ecc 1.0 supports `--no-hooks`
   only, and the plan prints that command and its write set as a bound, «at most» (for core, minimal's: no hook and
   no `hooks` key; Q2 saw ECC write 11 paths fewer); the disclosure names the command too
   (`official_command_no_hooks`). `--enable-hooks` is not supported, since 1.0 is verified without ECC's hook runtime.

   What an install puts in every session: ECC's common rules, `rules/ecc/README.md` and `AGENTS.md` load into every
   session and every subagent of the project, before any brief, and the language rules on a read of a matching file
   (the python rules on a read of a .py). Their orders (proactive agents, parallel tasks, web search, commit and push)
   contradict swarmer's briefs; `install --plan` and `status` list them (`context`). Measured once (f5_27, model
   claude-opus-5-5, Claude Code 2.1.337, claude-project minimal): they cost 15 176 tokens at every session start, and
   about 1 400 more at the first read of a .py. The python rules load once per session, at the first Read, Edit or
   Write of a .py, or at a Bash read of one .py (cat, sed -n, head, tail or nl, with no pipe, redirect or second
   command). Your own switch: `claudeMdExcludes` in your Claude Code settings, with `<project>/.claude/rules/**` and
   `<project>/.claude/AGENTS.md`, drops them all (verified for claude-project). swarmer never writes it. These figures
   do not count ECC's session-start listings: the harness also lists every installed skill, agent and command with
   its description, counted on the lab's claude-project install as 54 skills (17 684 B of descriptions), 72 agents
   (15 022 B) and 99 commands (14 348 B), 47 054 B in all; `claudeMdExcludes` does not remove them, and their tokens
   are not measured (a later measurement, with your yes).

   `status` also lists the installed commands whose usual invocation runs a file of a never-adopt item (auto-update
   runs `scripts/auto-update.js`; evolve, instinct-status, projects, promote and prune run `instinct-cli.py`: the
   pin's `data/INVOKES.tsv`). instinct-export is not among them: its text runs no file (it describes the steps a
   session carries out). The ledger's other code-running commands («as never-adopt-10») run your project's tools or
   ECC's ordinary scripts, not a never-adopt file, so status does not list them.
7. Optional: `swarmer ecc pack ITEM --from DIR` writes one item as data when the ledger disposes it «as E02»,
   «as E09» or «as E14» (for example `rules/golang/testing.md`). Any other item is refused by name (`pack-family`).

**A clone that is not at C.** swarmer-ecc 1.0 is verified with ECC 2.2.3 at 4adeee67 only: at another pin `sync`,
`status` and `install --plan` say so, and the plan marks its `programs` table unverified when the sources it cites
differ. A fresh `git clone` sits at upstream's HEAD: put it at C with `git -C DIR checkout C` (the refused `sync`
names that command). When files were changed or added in the clone (npm run there adds `node_modules/`, which git
ignores), the refusal names them (`changed`, `extra`) and gives, each whole in `commands`:
`git -C DIR checkout C --force`, then `git -C DIR clean -xdffn`, which lists what the next command removes, then
`git -C DIR clean -xdff` (the second `f` also removes a git repository nested in the clone), then
`git -C DIR status --ignored --short`, which must list nothing; or clone ECC again into a new folder. A key another
tool wrote in the clone's `.git/config` is refused by name, with the command that removes it.

**`ecc status` with ECC absent** prints «absent» and exits 0, or exits 2 when your own settings have a `hooks` key or
MCP servers: each such conflict says that these are your own settings and names no ECC command. Both exit 0 or 2
with «absent» are a correct install of the extension.

`ecc audit` reads the D7 channels: front-matter keys of agents, skills and commands, in every subfolder and in any
case (a key it cannot spell is `unparsable-key`, a TOML agent outside its strict reader `unparsable`, on
every Python), settings `hooks`, the settings keys Claude Code runs as commands
(`statusLine`, `apiKeyHelper` and the others), the names in settings `env`, a `headersHelper` and a `command` plugin
source (all `command`), plugin hooks, MCP and LSP servers, monitors, channels, workflows
(`.js`, also `.claude/workflows/`), themes and output styles, the skills ECC's installer writes under `.claude/.agents/skills` (no harness is known to
load that folder; it is read anyway), MCP servers in `.mcp.json` and
`~/.claude.json`, and git's `core.hooksPath`. A channel it cannot read («not
read») gives exit 2, never «clean». An ECC installed through Claude Code's plugin route (`/plugin install`) is outside
the snapshot: `ecc restore` does not reverse it.

## The way back

The order is fixed: U0, then ECC's official uninstaller, then the restore. You type every step, in the project folder;
`swarmer ecc …` stands for `bash swarmer/swarmer.sh ecc …`. swarmer runs only its own steps (1, 3, 4) and never ECC's.

1. You: `swarmer ecc uninstall --plan --from DIR` (exit 0 U0 written; 1 a missing step or an unreadable store file,
   named; 2 refused: the roots or a recorded store file changed). Despite its name it is a step that writes: `ecc uninstall --plan` writes U0.tsv (the
   state right before ECC's uninstall) into the store, runs nothing of ECC, and prints ECC's uninstall with the
   copy's absolute path. Take it right before the next step: only ECC's uninstaller runs between U0 and the restore,
   and the restore attributes every change in between to it (a settings change Claude Code makes meanwhile reads
   DRIFTED). If `install --plan` was run again with another profile or target after the install, `uninstall --plan`
   and `restore` stop and name the store that holds the install: run that install's plan again first.
2. You: ECC's own uninstaller (its exit codes are ECC's; swarmer neither runs nor reads them), the dry run first, typed in the project folder with the absolute path of
   the copy the install ran from: `cd PROJECT && node COPY/scripts/ecc.js uninstall --target T --dry-run`, then the
   same without `--dry-run` (COPY is `DIR_run` when the plan's `run` was followed). `uninstall --plan` prints only this
   absolute form (`type_in_project`): the disclosure's relative `node scripts/ecc.js …` works only inside the copy,
   which for claude-project is the wrong project.
3. You: `swarmer ecc restore`: the plan, read only (exit 0; 2 with the DRIFTED or refused paths named; 1 a missing step).
4. You: `swarmer ecc restore --yes` writes it and closes the install interval (exit 0 done; 2: every path is written
   but the DRIFTED or refused ones it names, which stay as they are; 1 a missing step, nothing restored).

**What restore recreates and what it leaves.** It puts back the files and folders the snapshot had (from the
store's copies) and removes what ECC added under the recorded roots, its state store `~/.claude/ecc/state.db`
included. A path that is neither the snapshot's, nor ECC's, nor U0's is DRIFTED: named with its four sha256 and left
as it is, exit 2; an empty folder you made after the install stays. A file of yours that you delete after U0 is
recreated from the snapshot, since the restore attributes the deletion to ECC's uninstaller. A settings.json that
was absent before and holds only the keys the disclosure names as ECC's is removed. `ecc restore --yes --force PATH`
writes PATH back from the snapshot anyway, and it loses every change made to PATH since the snapshot.

**What stays outside the restore.** The run copy (`DIR_run`, with `node_modules/`), the clone (DIR), `~/.npm`, and the
store itself (`.swarmer/ecc/state/`, which holds plaintext copies of your settings, CLAUDE.md, agents, commands and
skills): delete them yourself when the restore is done. Keep the interval history `.swarmer/ecc/INTERVALS.tsv`:
`affected` reads it. Observed once (Q2, f5_27): after ECC's uninstaller `~/.claude/ecc` holds `state.db` only, with
no SQLite file beside it, and the restore removes it; a lock that a crashed ECC process would leave there was not
exercised.

<!-- coordinator -->
**ecc**: only if the state folder holds `ecc/ACTIVE`, run `swarmer ecc status`; on exit 2 show its conflicts
and record the user's choice (`crossroads decide`). Never run ECC code.
<!-- /coordinator -->
