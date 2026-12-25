# swarmer: the universal agent swarm for coding agents (version 6.0)

A swarm of specialist professionals and sub-professionals, which a coordinator convenes for a request with
one of eight strategies. The coordinator is the session of the coding agent open in the project (Claude Code, Codex,
Antigravity, Gemini CLI, or another tool that reads `AGENTS.md` and Agent Skills); the agents are its
`swarmer-<id>` subagents.

**Setup and launch all live in `swarmer.sh`:** `bash swarmer/swarmer.sh help` prints them. In short:

```
bash swarmer.sh install [--language en|it]           # once per project
bash swarmer/swarmer.sh single     "request"         # single expert
bash swarmer/swarmer.sh fan-out    "request"         # N agents in parallel: slices or a race
bash swarmer/swarmer.sh classic    "request"         # the graph pipeline
bash swarmer/swarmer.sh jury       "request"         # one proposal, one vote
bash swarmer/swarmer.sh light-jury "request"         # three jurors, the test before the vote
bash swarmer/swarmer.sh full       "request"         # the whole swarm, no vote, then the classic
bash swarmer/swarmer.sh plenary    "request"         # the gravest choices: five levels and the final vote
bash swarmer/swarmer.sh expert     "request"         # a skill the swarm does not have yet
bash swarmer/swarmer.sh auto       "request"         # the coordinator chooses
```

From the shell, `--cli claude|codex|agy|gemini` chooses the tool to open (default: the `cli` key of
`.swarmer/config.json`, otherwise the first one in that order whose target is active and that is found in the PATH).
The options go before or after the request; only what follows `--` is passed to the tool. Inside the tool the same
convenings are the skills `swarmer-single`, `swarmer-fan-out`, `swarmer-classic`, `swarmer-jury`,
`swarmer-light-jury`, `swarmer-full`, `swarmer-plenary`, `swarmer-expert` and `swarmer` (in Claude Code also as
slash commands, `/swarmer-single` …).

## The targets

The agents and the skills are generated for the targets of the project (`bash swarmer/swarmer.sh targets`):

| target | agents | skills | instructions |
|---|---|---|---|
| `claude` | `.claude/agents/swarmer-<id>.md` | `.claude/skills/` | `CLAUDE.md` |
| `codex` | `.codex/agents/swarmer-<id>.toml` | `.agents/skills/` | `AGENTS.md` |
| `antigravity` | `.agents/agents/swarmer-<id>.md` | `.agents/skills/` | `AGENTS.md` |
| `gemini` | `.gemini/agents/swarmer-<id>.md` | `.agents/skills/` | `GEMINI.md` |
| `agents` | — | `.agents/skills/` | `AGENTS.md` |

A new installation takes the targets it finds in the project (`.claude/`, `.codex/`, `.gemini/`, `.agents/`,
`CLAUDE.md`, `AGENTS.md`, `GEMINI.md`) plus `agents`, or every target if it finds none; `--targets` chooses them.
An update of an installation without the `targets` key stays Claude Code only. `targets --add X`, `--remove X` or a
list change them: the generated files of a removed target go, the project's own files never.

## The strategies

They are defined in `PIPELINE.md`; the jury, new experts and the plenary are detailed in `JURY.md`.

| strategy | for | agents |
|---|---|---|
| single | a clear question in one field | 1 |
| fan-out | divisible work, or several attempts racing under a selection rule declared in advance | 2–16 |
| classic | deciding, designing, fixing, proving, measuring | 6–15 |
| jury | deciding a proposal already prepared: consensus approves, majority revises, minority rejects | 7–11 |
| light-jury | small decisions, or ones a quick test can check: three jurors, the test before the vote, one round | 5 |
| full | strategic or open questions, every point of view, no vote | all professionals plus the classic |
| plenary | phase transitions and choices of enormously important impact | 60–80 and more |
| expert | a missing skill: provisional card, recorded request, creation at the threshold | 1 |
| auto | unknown which: the coordinator chooses the cheapest one that suffices | — |

Every brief follows the same template (`PIPELINE.md`, «The brief, in every strategy»): goal and done criterion,
inputs, write scope and forbidden scope, verification, a response with DONE, ISSUES or BLOCKED at the top.

## The roles: professionals and sub-professionals

The single database is `db/professionals.json`: each entry has the role id, the type, the parent (for a
sub-professional), the core, the version and the texts: English always and complete, the other languages optional.
A role without the language of the installation is generated from English with the mark `translation-pending:
<language>`, and the coordinator translates it at its first convening with `bash swarmer/swarmer.sh translate <id>
<file.json>` (local overlay `local/translations/`, never published: `local/LOCAL_README.md` of this folder). `AGENTS.md`, the agents, the skills and the
catalog are generated from it, in the chosen language: they are not edited by hand. The role ids are data and are the
same in every language (`arbiter`, `adversary`, `debugger`, …).

`bash swarmer/swarmer.sh professionals` prints the tree; `bash swarmer/swarmer.sh roles "question"` the roles that a
question calls up.

## Languages

`bash swarmer/swarmer.sh language it` switches to Italian, `language en` to English: agents, skills and documents
are regenerated, with the names of the language. At installation: `--language`. For a single convening:
`language=it` at the start of the request, or `--language`. The Italian names of the commands and options
(`installa`, `--cartella`, …) are accepted in every installation. A new language is added with a pull request to the
swarm repository (`CONTRIBUTING.md`).

## Local overrides

A project's own cards live in `swarmer/local/AGENTS.md`. For the same role id a local card **always** takes
priority over the generic role; an id that exists only there is a local-only role. The `local/` folder may
contain project details and never goes into the public repository: `build`, `approve`, `propose` and
`verify` do not distribute it, and they reject any public text containing the words in `local/FORBIDDEN.txt`. In a
project that already has its own swarm:

```
bash swarmer.sh install --folder swarmer/skill --local swarmer --project-managed
```

installs the skill in a folder of its own, takes the project's cards as overrides, and neither writes nor deletes the
agents that the project generates itself in `.claude/agents/`; in the other targets (Codex, Antigravity, Gemini CLI)
it generates them from the local cards, unless the project has its own file there without the note. `check` reports
an override the project has not generated. The local cards reach the agents of every target: those files have the
confidentiality of `local/`.

## New experts

A missing skill is requested: in briefs with the `MISSING-EXPERT` line, by the coordinator with the expert
strategy. Requests go into `swarmer/EXPERT_REQUESTS.md`; `bash swarmer/swarmer.sh requests` tells which have reached
the threshold. Once creation is approved, `bash swarmer/swarmer.sh approve <card.json>`:
1. adds it to the database;
2. regenerates agents, skills and documents;
3. rebuilds `swarmer.sh`, so the portable copy is always up to date;
4. writes the proposal in `swarmer/proposals/`.

`bash swarmer/swarmer.sh propose <id> --send` opens the pull request to the public swarm repository (requires `gh`),
always in English: an entry without complete English texts is refused until `translate <id> <file.json> --language en`.

## Extensions
An extension adds commands, a skill, documents and a block of instructions for the coordinator, and keeps its own
state under `.swarmer/`. Every extension ships inside `swarmer.sh` (folder `extensions/`); enabling one is a choice of
the project: `bash swarmer/swarmer.sh extensions` lists them, `extensions --add <name>` enables one (key `extensions`
of `.swarmer/config.json`, then regenerate), `extensions --remove <name>` disables it and leaves its state folder,
which is the project's. The first one is **crossroads** (`bash swarmer/swarmer.sh crossroads …`, skill
`swarmer-crossroads`, documents `CROSSROADS.md` and `CROSSROADS_FORMATS.md`): the decisions of the user, the swarm and
the juries as a graph, commits by concern, and the way back to an upstream fork on a new branch.

## The files in this folder

| file | what it contains |
|---|---|
| `swarmer.sh` | a single file: installs, launches, updates; carries all the others with it |
| `db/` | the single database of professionals and cores (`professionals.json`, `cores.json`) |
| `docs/<language>/` | the documents in the skill's languages |
| `i18n/<language>.json` | the texts of the generator and of the commands, and the names of each language |
| `engine/` | the code: `swarmer.py` (the command line), `generate.py` (the generators of every target), `professionals.py`, `convene.py`, `jury.py`, `compat.py` (the Italian names of 4.0) |
| `tests/` | the test batteries: `bash swarmer/swarmer.sh tests`: one line per suite, PASS, FAIL, ERROR or SKIP; a skipped check is never a pass; exit 1 on FAIL or ERROR, and with `--strict` also on SKIP |
| `AGENTS.md`, `PIPELINE.md`, `PREAMBLE.md`, `JURY.md`, `ENVIRONMENT.md`, `COORDINATOR_INSTRUCTIONS.md`, `HYPOTHESIS_CARD.md` | generated in the chosen language |
| `convene.py`, `jury.py`, `generate_agents.py` | the usual commands, which hand over to the engine |
| `catalog.json`, `VERSION`, `LANGUAGE`, `ROOT`, `FACTORY.json` | generated and state files |
| `local/`, `EXPERT_REQUESTS.md`, `proposals/` | the project's own: never distributed |

## Updating

`bash swarmer.sh -C <project> update`, with the new `swarmer.sh`. Factory files that the project has not changed are
updated. Those it has changed stay as they were, and the new version goes alongside them with the `.new` suffix. The
database is merged: new entries are added and the project's entries remain. From a 3.x the cards are kept in a backup
copy, and `import-cards` brings into the database those that the project had added.

**From 4.0 (`sciame`).** The same command updates an installation of the 4.0: the internal state, the engine and the
database take their 5.0 names, while the project's files (configuration, local cards, expert register, forbidden
words, convenings and juries) are never renamed. An Italian 4.0 stays Italian, with the same agents and skills
(`sciame-*`); an English 4.0 moves to `swarmer-*`, with `sciame.sh`, `convoca.py` and `giuria.py` kept as aliases.
Going back to 4.0 is not supported.

**From 5.0.** The update to 5.1 or later keeps a 5.0 installation as it was: Claude Code only, the same agents byte for
byte, the same skills (with the new section on delegating in each tool). Other targets are added on request: `bash swarmer/swarmer.sh targets --add codex,gemini`.

**From 5.1.** The update to 5.2 enables no extension (`bash swarmer/swarmer.sh extensions --add crossroads` when you
want it) and leaves every gate already approved valid: a convening started before keeps the rules 1 of its gates, a
new one is born with the rules 2 (`PIPELINE.md`, §«The rules of the gates»).

**From 5.2.** The update to 5.3 leaves every gate already approved valid: a convening keeps the rules of its gates, a
new one is born with the rules 3, which read the order of f4 from the seals, and `gate C PHASE --rules 3` applies them
to one new gate of an older convening. `repin` opens a new round of a branch, and after a G5 «not closed» the next
closure goes in `f5_2/` (`PIPELINE.md`, §«Branches, workspaces and the closure»; `CHANGELOG.md`).

**From 5.x to 6.0.** 99 roles and 7 cores change their id from Italian to English (`arbitro` → `arbiter`), in every
language of the installation; `PIPELINE.md`, §«What changes», says what this means for convenings. Use the `swarmer.sh`
of 6.0, as yourself, in your own copy of the project:
1. `bash swarmer.sh -C <project> update --dry-run` runs every check, prints the plan and writes nothing. It exits with 0
   if the update would start, with 1 if something stops it.
2. `bash swarmer.sh -C <project> update` saves a restore point, `<swarm folder>.before-6.0/`, then renames the agents and
   maps the database and the models of `.swarmer/config.json`. It changes no convening, jury or record. The restore
   point holds copies of your files: do not commit it.
3. `bash swarmer/swarmer.sh restore` goes back to what you had before; `restore --dry-run` only checks.

If something stops the update, it prints the reasons and writes nothing. Symbolic links come first, on their own; then the
names the restore point cannot hold, on their own; then the others together, except a changed file of crossroads and a
folder it cannot write, which show when the rest is clear. Repair, then run `update --dry-run` again:

| the message says | what to do |
|---|---|
| pending briefs name an agent of 5.x | for each brief run the command printed beside it, in the project folder, also after `update -C` (one that clears several is printed once): deliver it, close its branch or its convening, or record a yes that names it. Only a clear yes frees it: see below |
| import or drop the agent's outbox first | `owner import`, or remove the bundle (`docs/en/OWNER.md`) |
| a file overrides «old», which is «new» in 6.0 | your local card or agent file has a 5.x id: rename it as printed, and it overrides the same role. An agent file of yours under the other prefix (`sciame-logico.md`), beside the generated agent of that role, is then asked for a second name, such as `logician-local`: rename it again. Your text is kept |
| a file has the id that «old» takes in 6.0 | rename your file, for instance `<id>-local` |
| a path is a symbolic link | it is on a path swarmer writes, or its name begins as those of swarmer's agents do (`swarmer-`, `sciame-`, your prefix): replace the link with the file or folder itself. Your own links beside the agents and skills of swarmer do not stop the update: they are listed and left as they are |
| the restore point cannot hold this name | a file or folder beside swarmer's has a name that is not UTF-8, or too long: move it out of the project |
| a folder cannot be written by this user | make it writable |
| `….before-6.0`, `MIGRATION_6.0.json` or `MIGRATION_6.0.swarmer.sh` is there already | another installation left it, it is a file of yours, or you changed a file after a run that was stopped: move it out of the project |
| a file of crossroads was changed in the project | move your copy away: with two versions side by side crossroads refuses every owner record |
| this is the agent's uid | run the command as yourself, in your own tree |
| another migration of this project is running | wait until it ends |
| an earlier migration did not finish, or the update stopped half of the way | run the printed `restore`, from the project folder, then update again. Until it ends the command is `<swarm folder>/MIGRATION_6.0.swarmer.sh`: the installed `swarmer.sh` may be the older one. If the message says that no script there can do it (that file was changed or removed), run `restore` with the 6.0 `swarmer.sh` you updated with |

**The answer to a pending brief.** The printed `crossroads decide` records a yes, and that brief no longer stops the
update. Only a clear yes does this: the option chosen is «yes», «y», «si» or «sì» and no other word, as in «(a) yes»;
capitals and signs do not count. Its label is one letter from a to z other than `n`, a number, or one of those four
words, closed by a round bracket; a label that is one of those words needs no text, as in «(y) | (n)». Every other
answer keeps the brief waiting: a no, «wait», «(n) now», and also «yes, update» or «(y) update». If a yes in your own
words does not free the brief, run the printed command as it is. A record on another question that names the brief frees
it, whatever its answer. To take a yes back, run the command again with the no chosen and `--supersedes "<id of the
yes>"`; any answer that is not a clear yes does the same. Without `--supersedes` the yes still counts.

A convening whose closure has a gate G5 that holds stops nothing, unless the gate records «not closed». A G5 of the rules
1 (convenings born before 5.2) does not record it: such a convening lets its briefs through even when its closure says
«not closed».

`restore` stops, and writes nothing, when:
- **«nothing to restore»:** the restore point or its journal is missing.
- **«paths changed after the migration»:** you changed files that it would overwrite. Save your changes elsewhere, put
  those files back as they were, and run it again. After an update that did not finish it does not stop: it saves what
  they hold in `<swarm folder>.saved-6.0/`, names each copy, and puts them back. The copies have names
  that a coding agent does not load (`dot.claude/agents/x.md.<12 digits>`). It holds your
  own text: do not commit it. Take what you need from it, then remove it.
- **the same message, after a command of swarmer:** once the update to 6.0 is finished, a later `update` with another
  6.0, or `targets --add`, `extensions --add` or `language`, changes those files too. Keep the `swarmer.sh` of 6.0.0.
  After another 6.0, run `update` with that `swarmer.sh`, then `restore`. After the other commands (first set the language
  back, if you changed it), take each path that the message names: put back its copy from `<swarm folder>.before-6.0/`
  (there `.claude` is `dot.claude`, and `CLAUDE.md` is `CLAUDE.md.bak`), or remove it if it has no copy there. Then run
  `restore`; the message names twenty paths at most, so it may take more than one round. Files that the command added may
  stay.
- **«entries of the restore point are not as the migration wrote them»:** nothing is taken from it. It is
  damaged, or one of two harmless causes holds. A hard-linked copy of the project exists (`cp -al`, some snapshots): remove
  that copy, then run the same command again. Or a file name has accents and the command runs in a locale without UTF-8:
  run it in the locale of the update.
- **«some of these files are programs»:** the project had its own version of a program of swarmer before 6.0. Read the
  files it names, then repeat with `--yes`.
- **«is a folder, where swarmer has a file»:** move the folder out of the project, then run the same command again.
- a path it writes is a symbolic link, another command is running, or you are the agent's uid.

After an `update` or a `restore` that did not finish, run the printed command before any other command of swarmer. Most
of them do not stop: they read or write with an engine that is half of each version, and a convening made then may have to
be made again. The way back still works after them; files they made may stay.

A restore point without its journal is accepted when all it holds is the same, byte for byte, in this project, even if
another project made it: nothing is lost with it. One that differs is refused.

After a `restore`, convenings born on 6.0 stay in the project, but 5.6 refuses them: finish them on 6.0. The command names
them, and the briefs whose agent the restored installation does not have.

An older `swarmer.sh` must not be run over a 6.0 project. Over a finished 6.0 the `update` of 5.4 to 5.6 refuses and
changes nothing; 5.0 to 5.3 do not know the check (the repair is in `CHANGELOG.md`). Over an `update` or a `restore` of
6.0 that did not finish, 5.4 to 5.6 may go on: they leave a mix, and rename the restore point
`<swarm folder>.before-6.0.retired-<time>/`. Run the printed `restore` first. Their engine, run by hand from its own
source tree, can also `remove` a 6.0 installation. Their `gate` and `jury count` write their own records over a 6.0 project,
and 5.6 counts an English jury born on 6.0, with the same bytes as 6.0. All are declared limits, in `CHANGELOG.md` with the
way back.
