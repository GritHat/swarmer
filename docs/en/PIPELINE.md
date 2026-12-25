# Swarm convenings: eight strategies

**Status.** Version 6.0: English ids for every role and core, and the rules 4 of the gates (§«What changes»). Version 5.4 (swarmer) adds the cost items of cost-policy-design as requirements, not as proven savings: the fast lane, the criteria snapshot, the cost lines of a replay round and the revision after its counterchecks (§«The fast lane, the criteria snapshot and the cost lines»). Version 5.3: the rules 3 of the gates, which read the order of f4 from the seals, and the
rounds of a branch and of the closure (§«The rules of the gates», §«Branches, workspaces and the closure»); the
sentinels of f2, f3 and f4 briefed by the engine (§«The sentinel»), one registry of the K# of a convening, and a
canary per arm of a race. Version 5.2:
the rules 2 of the gates, with every gate approved before still valid. Version 5.0 of 16 November 2026: the strategies and rules of 4.0, with English names for
commands, files and protocol lines (§«What changes»). Version 4.0 added to the four strategies of 3.1 (single,
classic, full, auto):
- the **jury**, which decides a proposal by vote;
- the **plenary**, for phase transitions and choices of enormously important impact;
- the **fan-out**, which splits a job into parallel slices or puts several agents in a race on the same brief;
- the **new expert**, which convenes a competence the swarm does not have yet and grows it when it is truly needed.

The roles are **professionals** (the general competences) and **sub-professionals** (their specializations), in a
single database, `db/professionals.json`. Its public form is English: every entry has complete English texts, the
other languages are optional. An entry without the language of the installation is generated from the English text
and marked `translation-pending: <language>`; the coordinator translates it the first time it convenes it
(`bash swarmer/swarmer.sh translate <id> <file.json>`), and the translation stays in the local overlay
of the swarm folder, `local/translations/<language>/<id>.json`, never distributed nor published, which survives the updates.
When the public database later brings its own translation, the public one wins, unless the local one was modified
by hand.

| strategy | what it does | when | how many agents | cost |
|---|---|---|---|---|
| **single** | one specialist, the best suited | clear question in one field, small task, named role | 1 | low |
| **fan-out** | N agents in parallel: slices of a job, or a race with the selection rule declared beforehand | broad coverage, divisible jobs, several independent attempts | 2–16 | low or medium |
| **classic** | the graph pipeline: contract, two blind lanes, triage, tournament, teams per hypothesis, tests, verdicts | decision, design, defect, proof, alternatives, risk | 6–15 | medium |
| **jury** | one proposal, a jury that votes: consensus approves, majority revises, minority rejects | deciding among options already prepared, the text of an act, a rule | 7–11 | medium |
| **full** | the whole swarm together in one blind round, without a vote; the consolidation feeds into the classic | strategic or open question, many fields, "every point of view" | all the professionals plus the classic | high |
| **plenary** | full, usual convening, critical pass, two arbiters, final vote with consensus | phase transitions, enormously important choices, irreversible ones | 60–80 and more | very high |
| **expert** | an expert that does not exist yet, with a provisional card; the request is recorded | a competence is missing | 1 plus the card | low |
| **auto** | the coordinator chooses among the others, and the roles | always, when unsure | depends on the choice | depends on the choice |

The blocks between the `<!-- strategy:… -->` markers are the text the generator copies into the convening skills and
into the catalog: they must be kept complete and short. The rest of the document explains and motivates them.

<!-- brief -->
## The brief, in every strategy

Every agent starts from zero: the brief must be enough on its own. It always contains:
- **the role** and the phase;
- **the purpose**, in one sentence, and the **done criterion**: the check that says whether the work is finished and good,
  written beforehand;
- **the inputs**: the full text of the request and the absolute paths of the files to read;
- **the write scope**: the only folder the agent writes to, different for each agent that writes;
- **the forbidden scope**: what it does not touch, read or run;
- **the verification**: the command or check the agent runs before delivering, if it has the tools;
- **the shape of the answer**, headed by one of the three outcome words:
  - **DONE**: the done criterion is met, with the evidence;
  - **ISSUES**: the work is there, but with listed defects, one per line, each with its evidence;
  - **BLOCKED**: it cannot go on, with the cause and what would be needed;
- **the limits**: time, length, resources.

An agent's report is evidence, not proof: the coordinator reruns the promised checks on the integrated result
before declaring it. An agent that stops or does not answer is declared as such: the work goes on without it and
its part stays uncovered, written down as uncovered. Never say that an agent, a review or a test has worked
if the environment has not reported it.
<!-- /brief -->

<!-- strategy:single -->
## Single, in brief

When: the request belongs to one field and is clear (an explanation, a review, a translation, a calculation, a
small task), or the user names the role.
1. Choose the best-suited role, from its "in brief" and its keywords. If the user names one, that is the one.
2. Write a complete brief, because the specialist sees nothing else:
   - the question;
   - the inputs, including the full text of the request;
   - the expected result and its shape;
   - the limits and the prohibitions.
3. The specialist works and rereads its work with its "questions it always asks itself".
4. You check the result against the question. If something is missing or there is an obvious error, do a single retry,
   with the precise request.
5. Answer with the result, with the outcome word (DONE, ISSUES, BLOCKED) and what is not verified.
<!-- /strategy:single -->

<!-- strategy:fan-out -->
## Fan-out, in brief (N agents in parallel)

When: the job splits into independent parts (files, modules, chapters, cases, sources), or several independent
attempts at the same task are needed to choose one.
1. **The form**, written before launching:
   - **slices** (`slices`): each agent has a different part; coverage requires an outcome for every slice;
   - **race** (`race`): all have the same brief; the **selection rule** is declared beforehand: the first that meets
     the done criterion (`first`), the ranking of all with the written criterion (`ranking`), or the best of N (`best`);
   - **mixed** (`mixed`): slices, with a race on some of them.
2. **N** is the total number of agents, not how many run together: at most five at a time. Each agent's role
   comes from the profile, or is the one named; in a race between different roles or models, each arm is declared beforehand.
3. **The briefs** follow "The brief, in every strategy", with the slice or the arm of the race. Each agent that
   writes has its own folder, `.swarmer/<convening>/agent-<n>/`, or a branch or working copy of its own. In a race
   (and in a mixed fan-out) each arm's brief starts with a canary of its own, which only the lane map knows: G1 refuses
   a deliverable that does not start with its canary or holds another arm's, and wants the snapshot of the reads
   (`snapshot C`) taken as soon as the arms have delivered, before reading them.
4. **The collection.** Read only the final outcomes:
   - in slices, every slice must have an outcome; those without an outcome are uncovered and you say so;
   - in a race you apply the declared rule, never a different choice afterwards.
5. **The answer** is a table, one row per slice or per arm (outcome, evidence, file); then the issues, one per line
   with the evidence; then the uncovered parts; then, in a race, the rule applied. No copy of the raw reports.
6. **The final verification** is yours, on the integrated result: the agents' evidence is not proof.
<!-- /strategy:fan-out -->

<!-- strategy:classic -->
## Classic, in brief (the graph pipeline, extended)

When: something must be decided, designed, fixed, proved or measured; there are alternatives; an error is costly; there is a
risk to control. The roles of each phase come from the task profile (table "Profiles").

**f0, the contract (yours).** It contains:
- the question, a single one;
- the criterion that decides whether the answer is good: a measure or a check, never a mechanism;
- the inputs;
- the principles and constraints of the project, and the exclusions;
- the quota of agents and time, split into three thirds;
- the profile.

If the request is ambiguous, the requirements analyst clarifies it. If the criterion is a measure, the metrologist checks
that it measures what it claims.

**f1, two blind lanes, in parallel.** Each role receives only its own brief and the contract.
- Lane A, conservative, has one or two specialists of the profile: diagnosis, constraints, two proposals with the
  possible counterexamples.
- Lane B, divergent, has the creative (at most four translated ideas) and the inverter (at most two inversions).
- Every idea carries the statement, the expected gain, the constraints, who can test it and the cheapest falsifier:
  at most five minutes, with the expected outcome written beforehand.
- The lanes do not read each other, and you read nothing until they have all delivered.

**f2, translation, signatures, triage, tournament, selection.**
1. A role with no ideas in the competition (the profile's translator) writes one card per idea:
   - the object;
   - the precise statement;
   - the type;
   - the risks;
   - the critical hypothesis and the candidate counterexample;
   - how it is verified.

   No merging: two ideas are the same only if statement and type coincide.
2. Each author signs the cards of their ideas: "faithful" or "lost: …", and an author who marks "lost" gets their version
   as a separate card.
3. The arbiter does the triage: assigns the H# with a class among TEST, REFORMULATE, OPEN and REFUTED (only with
   evidence), and ranks the top three.
4. The adversary runs the falsifier of every H# marked TEST or OPEN (without tools, it carries it out by reasoning).
   A refutation counts for the idea only if a check that does not share the prototype decides it.
5. The arbiter proposes at most three H# plus one radical one, and you decide.

**f3, one team per chosen H#.** Each branch is independent of the others.
- The lead writes the solution: steps, invariants, cost, "depends on", "invalidated if it changes".
- Another role writes the proof or the verification.
- The metrologist writes the measurement plan, with the thresholds, before the tests.
- The adversary prepares the attack.
- If needed, the cost is estimated (economic analyst, performance engineer).

**f4, the tests, cheapest first.** The test classes:
1. by hand, or exhaustive on a small case (at most five minutes);
2. with an independent oracle;
3. a realistic test;
4. a test at scale;
5. a paid or irreversible test, only with the user's yes.

Class k starts only after the outcome of class k−1. The order of the tasks:
- first the adversary's counter-tests;
- then the debugger on the anomalies and, if the counter-tests hold, the measurements;
- then the statistician on the numbers.

A failure stops the branch and preserves its counterexample.

**The predictions of f4** go in the `PREDICTIONS.md` of the role's folder, sealed (`seal C FILE`) before the test
they decide. They are of two kinds, and under the rules 3 G4 orders each by the seal times of `SEALS.jsonl`, never by
a file's mtime, which a copy or a touch moves:
- **before the counterchecks:** those of the adversary's folder (`01-`), sealed before `COUNTERCHECKS.md` is first
  sealed;
- **after the counterchecks:** those of every role that works after them (the owner's revision, the debugger, the
  measurements, V2, the arbiter), each sealed before that role's own output (`REVISION.md`, `DEFECTS.md`,
  `MEASUREMENTS.md`, `HIDDEN_ASSUMPTIONS.md`, `VERDICT.md`) is first sealed.

Every block added to a `PREDICTIONS.md` later has its own seal before that output, and the outcomes go in the output,
not in `PREDICTIONS.md`. The outputs that the predictions and the revision are ordered against are sealed too, and two
seals in the same second show no order. Under the rules 1 and 2 G4 wants every `PREDICTIONS.md` born in f4 sealed
before the counterchecks, so the briefs of the roles that work after them ask for their predictions at the top of
their output instead, with the time.

**f5, verdicts and closure.**
- For each H#, the dossier with the status per property: correctness, completeness, effectiveness, cost.
- Every foundational result passes four verifications:
  1. the reread;
  2. the hidden-assumption audit, by a role not involved;
  3. the counterexamples;
  4. the arbiter's consolidation.
- The arbiter closes only if these three conditions hold:
  - at least one H# proved (Correctness proven or verified in its verdict);
  - no open contradiction on an adopted conclusion;
  - every prediction resolved, or declared unresolved with the test that would decide it.

**f6, the integration (yours).** You integrate only what the request permits, and bring the user at most three
high-leverage decisions.

**Always.**
- An anomaly goes to the debugger before being used.
- A K# contradiction goes to the two roles that hold it and to the adversary, with a binary question and at most two
  passes. Its number comes from the convening's registry: `contradiction C FILE… --question TEXT` allocates the next
  K#, so two branches never give one number to two contradictions.
- At most five agents at a time.
- Once the first third of the quota is spent, you move to the verdict with what there is.
<!-- /strategy:classic -->

<!-- strategy:full -->
## Full, in brief (the whole swarm, then the classic)

When: the question is strategic or open, touches many fields, asks for every point of view, or a classic has not
been enough.
1. **f0, the contract**, as in the classic.
2. **Wide f1, the global round.**
   - All the roles of the swarm take part, except the arbiter, in waves of at most five.
   - Each is blind to the others and has the same brief: the contract, and a contribution from its own point of view of at
     most half a page. That is one to three observations or proposals, each with its evidence or its falsifier.
   - A role that has nothing to say writes "not relevant: …" in one line, and that is fine.
3. **f1c, the arbiter's consolidation.** First per core, then overall:
   - the facts F#, with their status;
   - the contradictions K#;
   - the candidate ideas, with their origin;
   - the open questions.

   There is no vote.
4. **The graft onto the classic.** The candidate ideas enter f2 as input cards, and from there it proceeds as
   in the classic: translation, signatures, triage, tournament, selection, f3, f4, f5, f6. Lane A and lane B are not
   redone: the global round contains them.
<!-- /strategy:full -->

<!-- strategy:auto -->
## Auto, in brief (the coordinator's choice)

Choose before launching agents, and write the choice in one line at the top of the answer, for example: "Swarm: auto,
chose classic, profile code (there are two fixes to choose between)."
- **single:** the request is clear, belongs to one field, and an error is visible and cheap; or it asks for an
  explanation, a translation, a review, a summary, a calculation.
- **classic:** something must be decided, designed, fixed, proved or measured; there are alternatives; an error is costly;
  there is a risk to control.
- **full:** the question is strategic or open, touches at least three cores, asks for every point of view, or a
  previous classic has not been enough.
- **fan-out:** the job splits into independent parts, or several attempts at the same task are needed.
- **jury:** there is a proposal already prepared, with clear options, to decide; the outcome is a recommendation, unless the
  user has delegated in writing.
- **light jury:** the decision is small and of little influence, or a mistake shows up with a quick test: three
  jurors, the test before the vote, a single round, then the ordinary jury if needed.
- **plenary:** only for a transition from one major phase to another or for a choice of enormously important
  impact (it changes a goal, opens or closes a line, is irreversible, commits resources beyond the given limits); the
  coordinator proposes it, the user confirms it.
- **expert:** the request asks for a competence no role has (as the search through the keywords and the
  "in brief" shows).

When in doubt between two strategies, choose the cheapest one that meets the success criterion. Never the full for a
request of a few lines with a verifiable answer.

The roles are those of the profile, plus those whose keywords appear in the request. A sub-professional
is convened instead of its professional when the request falls within its specialization; otherwise the
professional is convened.
<!-- /strategy:auto -->

<!-- strategy:jury -->
## Jury, in brief (one proposal, one vote)

When: a proposal already prepared must be decided: a choice among options, the text of an act, a rule. The
complete rules are in `JURY.md`; here is what is needed to convene it.
1. **The authority.** Normally the outcome is a **recommendation** to the user. It becomes **binding** only if the user has
   delegated in writing, item by item. Paid, irreversible or outward-facing actions always remain
   with the user.
2. **The jury**, written in `jury.json` before the proposal is opened, sealed (`SEAL jury.json <sha>` in `SEALS.md`, G2 protocol of `JURY.md` §10) and unchanged from then on:
   - from 5 to 9 jurors, an odd number, at least half of them new instances on the subject;
   - always the goal guarantor and an adversary; the debugger if the decision touches code, the statistician if it
     touches numbers; in a binding jury also the logician and the debugger;
   - a rapporteur who writes the proposal and does not vote; an arbiter as clerk, who counts and does not vote.
3. **The proposal**, sealed, has for each decision `Dk` the lines `OPTIONS`, `OPTION` (the proposed option),
   `OPERATIVE` (the operative text) and possibly `DEPENDS`, the text of the act, the **goal clause** (target, chain, counterfactual,
   cost, each with evidence) and the line `PLENARY no|yes` with the reason.
4. **The votes**, blind and sealed: for each `Dk` the lines `VOTE`, `REVISION` (for a no) or `CONDITION` (for a yes),
   `CLASS ordinary|plenary`, and optionally `PREFER`. Each juror reports their own seals in the final
   answer, and the clerk writes them into `SEALS.md`. The Italian forms of the lines are accepted too (`JURY.md` §11).
5. **The count** is done by `python3 -I -B swarmer/jury.py count <folder> <round>`:
   - full consensus: APPROVED, or RECOMMENDED if the authority is a recommendation;
   - majority: REVISION, that is a round with a small revision that does not touch the CONDITION lines of the yes votes;
   - minority or consensus on no: REJECTED.
6. **At most three revision rounds.** A revision that loses a yes is discarded; one that puts the yes votes in the minority
   rejects; after the third round the decision is NOT_CONVERGED and goes back to the user.
7. **The answer**: the decisions with their outcome, the votes, the revisions, the declared limits of the procedure.
<!-- /strategy:jury -->

<!-- strategy:light-jury -->
## Light jury, in short (small decisions, test before the vote)

When: a small decision with little influence (reversible, local, no reserved items), or a choice where a mistake shows
up with a quick test, five minutes at most. Testing first with little coordination is preferred.
1. **The jury**, in `jury.json` with `"form": "light"`: three jurors, that is the role most competent for the
   feature, a critic (adversary, inverter or debugger) and the goal guarantor; plus the rapporteur and the clerk.
2. **The test before the vote.** For each `Dk` the proposal carries, besides `OPTIONS`, `OPTION`, `OPERATIVE` and
   the goal clause in brief:
   - `TEST Dk <command or check>`, with the expected result written first;
   - `TEST-OUTCOME Dk pass|fail`, after running it and before the vote.
3. **The votes** as in the jury, with `CLASS Dk light|ordinary|plenary`.
4. **The outcomes** (`jury.py count`):
   - unanimity and a passing test: APPROVED, or RECOMMENDED;
   - a failing test: REJECTED, even with unanimity;
   - majority: a single revision round, then **TO_JURY**, that is the ordinary jury;
   - a juror who writes `CLASS ordinary` sends it to the ordinary jury at once (TO_JURY); `plenary`, to the
     plenary.
5. **The cost** is five agents. Not for reserved items in binding form, nor for a plenary.
<!-- /strategy:light-jury -->

<!-- strategy:plenary -->
## Plenary, in brief (for the gravest choices)

When: only for the transition from one major phase of a project to another, or for a choice of enormously important
impact. The coordinator proposes it with the reason, and the user confirms it. It costs from 60 to 80 agents and more:
declare it beforehand.
1. **Level 1, the full:** all the professionals, in waves, blind, with a short opinion and the requests for
   experts; those not concerned write "not relevant".
2. **Level 2, the usual convening** for the subject: the classic, or the jury if the question is a proposal already
   prepared. If it does not converge, the plenary stops and goes back to the user with the causes.
3. **Level 3, the critical pass:** adversary, inverter, debugger, creative, guarantor and the experts of the systems
   affected, on the outcome of level 2.
4. **Level 4, two independent arbiters** each write a convergence; where they disagree on a fact, a test
   separates them, otherwise the disagreement becomes a declared risk or two options.
5. **Level 5, the final vote** with the jury's rules and consensus among the voters: the voters are new instances of the
   professionals that did not write "not relevant" at level 1; a sub-professional votes only on delegation from its
   professional, and never together with it.
<!-- /strategy:plenary -->

<!-- strategy:expert -->
## New expert, in brief (a competence the swarm does not have)

When: the request asks for a competence that no professional or sub-professional covers.
1. **Search first**: `bash swarmer/swarmer.sh roles "<the request>"` and the "in brief" texts. If a role covers it, use
   that one.
2. **The provisional card**, written before reading the question in detail, in the card format: name,
   in brief, parent (the closest professional, if it is a specialization), keywords, mission,
   competences, questions, limits. It is sealed.
3. **Launch** a generic agent with the preamble and the card; its contribution is marked [provisional].
4. **Record the request** in `swarmer/EXPERT_REQUESTS.md`, with the reason: which roles you looked at and why they are not
   enough. Agents that, during a convening, ask for an expert that does not exist do the same.
5. **The threshold.** `bash swarmer/swarmer.sh requests` says which competences have reached the threshold: three roles in the
   same convening (five in a plenary), or three requests in two convenings from two roles.
6. **The approval.** At the threshold, propose the creation to the user, with the final card in English (mandatory for the public database) and, if you want, in the language of the
   installation.
   Once approved, `bash swarmer/swarmer.sh approve <card file>` adds it to the database, regenerates agents, skills and
   `swarmer.sh`, and prepares the proposal for the public repository.
<!-- /strategy:expert -->

<!-- profiles -->
## Profiles by task type

| profile | for | f1, lane A | f1, lane B | f2, translates | f3, per H# | f4, per H# |
|---|---|---|---|---|---|---|
| `code` | writing or changing code | architect, developer | creative, inverter | logician | developer (solution), tester (verification), adversary | adversary, debugger, tester |
| `defect` | bugs, errors, anomalies | debugger, developer | inverter | logician | debugger (cause), tester (test that fails first), adversary | adversary, debugger, performance if it is slowness |
| `architecture` | design of a system, technical choices | architect, requirements | creative, inverter | logician | architect (solution), security-analyst, optimization, adversary | adversary, performance, economic-analyst |
| `test` | mathematics, logic, correctness | formalist, mathematical-analyst | inverter | logician | formalist (proof), logician (reread), adversary | adversary |
| `data` | analysis, statistics, measurements, experiments | statistician, metrologist | creative, inverter | logician | data-engineer (solution), metrologist (plan), statistician, adversary | adversary, debugger, statistician |
| `ai` | models, prompts, agents, training | llm, ml | creative, inverter | logician | llm or ml (solution), metrologist, security-analyst, adversary | adversary, statistician, debugger |
| `research` | state of the art, comparisons | researcher, domain-expert | creative, machine-intelligence | logician | researcher (synthesis), sources, adversary | sources, adversary |
| `writing` | texts, documents, letters | editor, domain-expert | creative, inverter | requirements | editor (text), critical-reader, sources, adversary | critical-reader, sources |
| `study` | explaining, learning, revising | teacher, domain-expert | creative, information-designer | editor | teacher (explanation), information-designer, critical-reader | critical-reader, adversary |
| `decision` | choosing among options, purchases, investments | requirements, economic-analyst | inverter, creative | logician | economic-analyst (comparison), regulatory, planner, adversary | adversary, statistician |
| `plan` | projects, organization, calendars | planner, requirements | inverter | logician | planner (plan), economic-analyst, adversary | adversary |
| `security` | risks, privacy, permissions | security-analyst, infrastructure | inverter, creative | logician | security-analyst (countermeasures), regulatory, adversary | adversary, debugger |
| `device` | hardware, firmware, tablets, protocols | embedded, infrastructure | creative, inverter | logician | embedded (procedure), security-analyst, metrologist, adversary | adversary, debugger, metrologist |
| `interface` | UX, panels, flows, interface copy | interaction, requirements | creative, inverter | logician | interaction (proposal), critical-reader, editor, adversary | critical-reader, adversary |
| `perception` | detecting, segmenting and recognizing from images and point clouds | vision, point-clouds | creative, inverter | logician | vision (solution), perception-validation, metrologist, adversary | adversary, debugger, perception-validation, statistician |
| `motion` | scenes that change with motion: moving objects, changes, events | dynamic-scenes, slam | creative, inverter | logician | dynamic-scenes (solution), perception-validation, object-tracking, metrologist, adversary | adversary, debugger, perception-validation, statistician |
| `estimation` | state estimators, Kalman filters, measurement fusion | kalman, sensor-fusion | inverter, creative | logician | kalman (solution), mathematical-analyst, metrologist, adversary | adversary, debugger, statistician |
| `tracking` | following multiple objects over time: association, identity, prediction | object-tracking, kalman | creative, inverter | logician | object-tracking (solution), perception-validation, metrologist, adversary | adversary, debugger, statistician |
| `localization` | ego-motion, odometry, SLAM, maps | slam, kalman | creative, inverter | logician | slam (solution), sensor-fusion, metrologist, adversary | adversary, debugger, statistician |
| `sensors` | selection, mounting, synchronization and calibration of LiDAR, cameras, radar, inertial units | lidar, perception-sensors | inverter, creative | logician | lidar (solution), sensor-fusion, metrologist, adversary | adversary, debugger, metrologist |
| `latency` | real-time perception: latency, stream synchronization, onboard computation | real-time, performance | creative, inverter | logician | real-time (solution), optimization, metrologist, adversary | adversary, debugger, performance |
| `general` | everything else | logician, machine-intelligence | creative, inverter | formalist | as the case requires, metrologist, logician (proof), adversary | adversary, debugger, statistician |

In every profile:
- in f2, the authors' signatures, the arbiter's triage and selection, the adversary's tournament;
- in f4, the debugger on every anomaly from any phase;
- in f5, the arbiter for the closure.

The translator must not have ideas in the competition: if it is already in lane A, the formalist translates, or the logician if the formalist is
in the competition. Every role whose keywords appear in the request is added, within the quota. The domain expert
has in its brief the field it speaks about.

In the perception profiles (`perception`, `motion`, `estimation`, `tracking`, `localization`, `sensors`,
`latency`) the lead of f3 is the first role listed. If the task belongs to another field (a point cloud in the
`perception` profile, a camera in the `sensors` profile), change it with `select --owner`.
<!-- /profiles -->

---

## Why eight strategies

The first versions of the swarm knew two modes.
- **The v1 rounds**: all the roles on the same question, and an arbiter who reads everything. They were costly: a single open
  point made everyone redo the round.
- **The v2 graph convening**: a few separate hypotheses, stopped early when they fall, with checkable gates.

The two serve different purposes, and most everyday requests need neither: the
right specialist is enough.
- **Single:** for small requests, one well-written brief to the right specialist is worth more than a swarm.
- **Classic:** it is v2 made general. It separates the hypotheses, tests them cheapest first and declares what
  is proved.
- **Full:** it is the v1 global round, without a vote. It serves when it is not yet known where to look, and its
  result is not a conclusion: it enters the classic as material to be screened.
- **Auto:** it makes the choice in the user's place, with the rules written above, and declares it.
- **Fan-out:** when the job is large but divisible, or when it pays to compare independent attempts. The
  selection rule written beforehand prevents choosing, afterwards, the result one likes.
- **Jury:** a decision already prepared does not call for more hypotheses, but for an independent and verifiable judgment. The vote
  with consensus, the small revisions without regression and the limit on rounds make it so.
- **Plenary:** the gravest choices deserve every point of view, a critical test and a vote, in that order.
- **New expert:** a fixed swarm ages. Missing competences are requested with a reason, and become roles
  only when several convenings ask for them.

## Non-negotiable principles

- **The criterion before the mechanism.** The contract says how a good answer is recognized, never which solution
  to adopt.
- **Evidence before conclusions.** The rules of `PREAMBLE.md`: distinct states, predictions timestamped before the
  tests, numbers with their file.
- **Independence by error class.** Every check declares what it shares with what it checks. Only a
  check that does not share the defect can rule it out. A common mode (two checks that fail in the same
  way) is closed on the class, not on the single witness.
- **Frozen predictions.**
  - They are written before the test that decides them, with the time and the threshold.
  - If the premise changes (version, data, configuration), the prediction stays, marked "premise changed", and tests
    the model, not the mechanism.
  - A test decides only if it starts after the recording.
- **Writes.**
  - Agents write only in the convening's space.
  - The coordinator integrates, and only what the request permits.
  - Irreversible, paid or outward-facing actions are decided by the user.
- **Convergence is not forced.** An incomplete solution is declared with its causes. An acceptance by default
  (time is up, take what there is) is not an "unresolved": it is a missing decision, and it is declared.

## The classic strategy in detail

The graph is f0 → f1 → f2 → one f3 → f4 branch for each chosen H# → f5 → f6. The dependencies are between files and gates, not
between role names: a task starts as soon as its inputs are frozen. The H# branches do not wait for each other;
only f5 waits for all the branches.

### The gates

Every phase ends with a gate, which the coordinator approves after reading the files. With files, it is checked by
`convene.py gate`, which binds the phase's files with sha256: a file changed after
approval makes the gate invalid. A gate is not approved because the files exist.

| gate | conditions |
|---|---|
| G0 | complete contract: question, criterion, inputs, constraints, quota, profile |
| GA (per amendment) | after G0, the amendment sealed and, under the rules 2, with the line «Amends: <fields of the contract>» (under the rules 1 its absence is a warning); it binds the amendment alone, so the contract and G0 stay as they are |
| G1 | deliverables from all the lanes (or "not delivered" after two stops), no canary of one lane in the other, the snapshot of the reads taken before reading |
| G2 | authors' signatures before the triage seal, seal before the tournament, selection only among the triage's H#, the arbiter's countersignature; under the rules 3, the deliverable of the sentinel of f2 (or its "not delivered"), which G2 binds |
| G3 (per H#) | solution, verification, measurement plan and predictions frozen; the thresholds reachable and with a test that can decide them; the dossier excluded (it is bound at G4) |
| G4 (per H#) | counter-tests before any cost; classes in order; predictions sealed before their tests; anomalies explained or declared; dossier complete and bound; under the rules 2, the line «Correctness: …» in the verdict, a deliverable from every role with a brief (the statistician too) or its "not delivered", and V2 (`HIDDEN_ASSUMPTIONS.md`) in the folder of a role outside the f3 team when correctness is proven or verified; the line only in the arbiter's verdict; under the rules 3, the order of f4 read from the seals: each prediction before what it must precede (§«f4» above) and `REVISION.md` sealed after `COUNTERCHECKS.md` and `DEFECTS.md` |
| G5 | the arbiter's closure conditions and the four verifications of the foundational results. «Outcome: closed» needs at least one H# proven (Correctness proven or verified in the arbiter's verdict) and every branch with a G4 or an early closure (under the rules 2 a radical never funded too: closed as "not funded"); «Outcome: not closed» is approved as a recorded non-closure that names the open branches, and the convening stays not closed. Under the rules 2, also the sentinel (or «Declared missing: sentinel: <reason>») and the deciding test of every branch declared unresolved. Under the rules 3, also the sentinels of f3 and f4 where they were briefed (the same line declares one missing), whose folders the first G5 binds, and every K# of `CONTRADICTIONS.jsonl` named in the closure, resolved or open. After a recorded non-closure that holds, the next closure (`f5_2/CLOSURE.md`, …) has a G5 of its own (§«Branches, workspaces and the closure») |

**The rules of the gates.** The conditions and the files a gate binds have a version, the `gate_rules` key of the
manifest: a new convening is born with the rules 4, and a missing key means 1 (the convenings of 4.0 and of 5.0).
The manifest's `version` is not a format version: it records the swarmer that prepared the convening (5.0 to 5.2
wrote 5.0 there), and no engine reads it.
Each gate records its rules and is always recomputed under them, so an approved gate never becomes invalid because
the engine was upgraded. `gate C PHASE --rules 2` (or `--rules 3`) applies those rules to one new gate of an older
convening. The rules 3 add to the rules 2 the order of f4 read from the seals (§«f4» above), the rounds (the G4 of
a round opened by `repin` runs only under the rules 3 or higher, `--rules 3` in an older convening, and binds and counts only
the round's own files) and the chain to the contract: every gate checks G0 again, not only the gate just before it, so
a contract or a file of `f0/` changed after G1 stops every later gate, and an amendment's gate checks the other gated
amendments again; and the sentinels of f2, f3 and f4 (§«The sentinel») and the K# named in the closure (§«Dossiers and
briefs»). `--rules` only raises the rules of a gate, never below those of the convening. The relaxations (a
field continued on the next lines, the copies inside a workspace, a placeholder `<to fill in>` only quoted in a code
span, a code block or a sentence) hold under every rule; the stricter conditions only under the rules 2 and higher, with one exception: «Outcome: closed» needs an H# proven under every rule. Under the
rules 1 a valid G4 whose verdict has no Correctness line still counts as proven, with a warning; under the rules 2 it
does not, and the way out is to add the line and gate that G4 again with `--rules 2`. An amendment written without
the line «Amends:» passes its gate under the rules 1, with a warning, so that the later gates of an older convening
can be checked with `--rules 2`.

**The rules 4 (6.0)** are the rules 3 with one change, how an absolute symbolic link is bound; what these documents say
of the rules 3 holds for them too. A link whose target lies inside the convening is bound by its place in the
convening, and is always checked against the file of the copy at hand. A link that leaves the convening is bound by
the text of its target, as before, and is named «not relocatable». The gate records the folder of the convening at
approval (`root`). Only a convening born on 6.0 has the rules 4: elsewhere `--rules 4` is refused.

**What a gate binds.** Under the rules 1, the `.md` files of the phase, and the `.json` files of f3 and f4. Under the
rules 2, every file of the phase, of any kind (code, raw outputs, archives), except `GATE_*`, `__pycache__`, `*.pyc`
and `.git`; a symbolic link is bound by its target (the sha256 of the file, or the tree of the folder, it points to).
A role's workspace (a `work/` folder), a nested convening (a folder with the manifest of a convening; the `NN-<role>`
folder of a branch never is one) or state folder, and a crowded folder are each bound as a single entry, the sha256
of their tree. A folder is crowded with more than 200 files in its whole subtree; the folder of the phase and its
`NN-<role>` folders only with more than 200 files of their own. The files
under a workspace or a nested convening are not the branch's own: a `PREDICTIONS.md` copied into a corpus is not
taken as born in f4.

**Known limit: shared formats.** The formats frozen in `SELECTION.md` (a record, a line, a file that several branches
share) have no record of their own and no propagation: a change made by one branch is not told to the others, and no
gate notices it. The crossroads extension handles this, not the engine.

### Lane blindness

- Each lane writes in a randomly named folder. Only the coordinator knows the folder map.
- Every deliverable begins with its lane's canary: G1 rejects if the canary of one lane appears in the other.
  The canary detects a copy, not a read.
- As soon as the lanes have delivered, before reading, `convene.py snapshot` records for each file whether it was read
  after its last write. It is a clue, not proof.
- The agents all run as the same user: permissions do not prevent reading, so blindness lies
  in the briefs, in the canaries and in the coordinator's discipline.
- Without files (agents without tools), blindness comes from each agent receiving only its own brief.

### The sentinel

In classics and fulls, in f2, f3 and f4 a role that was not convened works, drawn at random (in f3 and f4 with at
least two branches). It has twenty minutes in read-only mode and delivers:
- a shared assumption, put to the test with an external check;
- the figures and identifiers of the phase, recounted from the files.

A K# of its own enters only with a file. It serves to find what no profile would have convened.

Under the rules 3 the engine briefs each of them, and the brief records how its role was drawn:
- **f2.** `prepare` writes `f2/00-sentinel/TASK.md`: the branches are not known before the selection, and the cards
  and the triage are what every branch inherits. It delivers `f2/00-sentinel/SENTINEL.md` before G2, which binds it
  with the rest of f2 and is refused without it, unless `--not-delivered <role>`.
- **f3 and f4.** With at least two funded branches, `select` (or `fund`) writes `f3/00-sentinel/TASK.md` and
  `f4/00-sentinel/TASK.md`, once and before any G5. G3 and G4 warn while theirs is missing, since a branch does not wait
  for a sentinel of the whole convening; the first G5 is refused without them, unless `CLOSURE.md` has the line
  «Declared missing: sentinel: <reason>», and binds their folders.
- **The draw.** With the convening's seed, among the free roles (named by no brief of the convening and not convened
  by its profile) that are fit for the question, with a keyword of their own in it as `roles --question` finds them;
  among all the free roles when none is fit. Each sentinel is a different role, and `fund` and `repin` refuse a
  sentinel as an owner.

`select` (and `fund`) also writes the brief of the closure's sentinel in `f5/00-sentinel/TASK.md`, for a role drawn
with the convening's seed among those in no lane and in no team (under the rules 3, by the draw above); it delivers `f5/00-sentinel/SENTINEL.md`, and only there: f5 is bound by G5 alone, so
the sentinel invalidates no earlier gate. Under the rules 2, G4 warns while it is missing and G5 refuses without it, unless
`CLOSURE.md` has the line «Declared missing: sentinel: <reason>». A branch never funded does not count among the two.
A later closure has its sentinel beside it, `f5_2/00-sentinel/SENTINEL.md`: the one of an earlier closure does not
count, and the role drawn is none of the earlier sentinels. A round opened by `repin` has no sentinel of its own: the
next closure's reads it. Under the rules 1 and 2 the engine briefs the closure's sentinel alone, as in 5.2.

### Anomalies: the debugger

- **What an anomaly is:**
  - an outcome that contradicts a prediction;
  - a time or a memory use out of scale with respect to a nearby case;
  - a divergence between two implementations or with an oracle;
  - an error, an "undecided" or a default value that nobody explains.
- **It goes to the debugger** before entering a verdict, with only the files involved, the symptom with its figure and the
  nearby case that works.
- **The debugger delivers** the proven cause: a minimal reproduction that fails before the fix and passes after.
  It also delivers the class of the defect, where else it may be, and the fix with its test.
- **Without a proven cause** the anomaly stays "unexplained", and supports no claim.

### Contradictions: the local cycles

- A K# goes to the two roles that hold it and to the adversary, with only the files involved, a binary question and the test
  that decides it. If it is an anomaly in the code, the third is the debugger.
- At most two passes are made; then the K# stays OPEN, with the cost of the decisive experiment.
- If it touches an adopted conclusion, the adoption is suspended and the K# goes to the user.

### The hidden-assumption audit

It applies to every **foundational result**, that is a statement on which a certification, an adoption or a
closure rests. The four verifications are distinct:

| | verification | who | what |
|---|---|---|---|
| V1 | the reread | a non-author role | the validity of the steps with respect to the declared premises |
| V2 | the hidden-assumption audit | a role involved neither in the construction nor in V1 (normally the inverter or a new instance of the debugger) | the unstated necessary conditions: versions, data representations, encodings, caches and state, call order, edges, empty domains, operational limits, differences between the theory and the behavior of the system |
| V3 | the counterexamples | a non-author adversary | minimal and limit cases, metamorphic and differential tests, with the predictions beforehand |
| V4 | the consolidation | the arbiter | the status, among five: unconditional proof; conditional proof, with the premises and the domain; experimental evidence, with the set examined; certified counterexample; open question |

Independence is per instance: a new instance of a role, which has not read the others' judgments, counts as
independent. A negative audit ("no hidden assumption found") is a procedural requirement, not a guarantee.

In each branch `select` writes the V2 brief in `f4/<H#>/08-<role>/`: the inverter, if it is not in the f3 team,
otherwise a new instance of the debugger. It delivers `HIDDEN_ASSUMPTIONS.md`; under the rules 2, G4 requires it, in
the `NN-<role>/` folder of a role outside the f3 team, whenever the verdict says correctness proven or verified.

### The dossier

Every H# has a stable ID (H-001) and a dossier based on the `HYPOTHESIS_CARD.md` template, which the arbiter completes with the verdict,
field by field, with references to the branch's files. An empty field is written "missing".
- **Fields on several lines.** A field may continue on the indented lines below it (a list, a table): it is not empty.
  Under the rules 2 a field left exactly as in the template is empty.
- **Bound at G4.** The arbiter completes the dossier in f4, so G3 does not bind it and G4 does.
- **Proven.** The arbiter's verdict, `f4/<H#>/09-arbiter/VERDICT.md`, carries the line «Correctness: proven»,
  «verified», «supported», «refuted» or «unresolved». For the gates, «proven» means proven or verified, and only the
  arbiter's line counts: under the rules 2 the line in another `VERDICT.md` of the branch refuses G4.

### Amendments

A change to the contract after G0 is not written into `CONTRACT.md`: it is an amendment, `AMENDMENT_<n>.md` at the
root of the convening (`AMENDMENT_A1.md` is accepted too), with the line «Amends: Constraints, Budget» that names the
fields of the contract it changes. The coordinator seals it (`seal C AMENDMENT_1.md`) and approves its gate,
`gate C A1`, which binds the amendment alone: the contract and G0 stay valid. Under the rules 2 no later gate passes
while an amendment has no valid gate, or while a gate binds an amendment whose file is gone; the briefs written
afterwards read the gated amendments.

### The fast lane, the criteria snapshot and the cost lines

Version 5.4 carries four requirements of cost-policy-design (AMENDMENT_4). None is a proven saving.

- **The fast lane** (`convene.py lane check|record DIFF`) is a pre-filter, never a judge. It lanes automatically
  (`auto`) only whitespace and layout changes of Markdown prose, given as a diff with full context
  (`git diff -U100000`), outside any heading named Limits, Guarantees or a sealed statement, and never under the
  engine, the db, the records (`.swarmer/`), the agent cards, the rules, PREAMBLE, CLAUDE.md or AGENTS.md. A change of at most
  40 lines on no such path is `user`: it enters the lane only with the user's explicit yes, a U record (KIND user,
  BY user) that names the diff's sha256. Everything else, and anything the pre-filter cannot parse (a rename, a
  binary, a mode change, a path outside the project), is `convene`. `lane record DIFF --pin COMMIT [--user U-…]`
  appends one row to `.swarmer/LANE_LEDGER.jsonl` with the rollback pin and an open debt, paid later by a fresh
  non-owner with predictions sealed first. The lane never writes a verdict, a gate or a seal: a diff that touches a
  gate, SEALS.jsonl, a VERDICT.md or a CLOSURE.md is refused, and every refusal changes 0 files.
- **The criteria snapshot** (`convene.py criteria C [BRANCH] [--marks TSV]`, `criteria C --check SNAPSHOT`) prints
  the binding text of a branch: the contract and every amendment, each sealed with its current sha256, verbatim.
  An amendment leaves the text only through a later sealed amendment with the line
  «Supersedes: AMENDMENT_<k>.md <sha256 prefix, 12+ hex>»; an unknown, later or self target, or a wrong hash, is
  refused with file:line. The coordinator redirects the output into `CRITERIA_<branch>.md` and seals it; `--check`
  re-derives it and fails on any difference. It is a correctness device only; `--as-of` is not part of 5.4.
- **The cost lines of a replay round.** A round whose brief (a TASK.md of its folder) holds the line `Replay: yes`
  replays recorded work to measure a cost. Under the rules 3 its gate is refused unless every PREDICTIONS.md of the
  round holds the three lines `Metric:`, `Weights:` and `Same-rule control:`, and is first sealed before every
  other sealed file of its folder: the metric, its weights and the control are fixed before the run, never after.
- **The revision after its counterchecks.** Under the rules 3 `seal` refuses a REVISION.md of `f4[_k]/H-xxx/` while
  the round's counterchecks folder has no sealed COUNTERCHECKS.md: the rule 3 order is read from the first seal, so a
  revision sealed early can never be repaired (cost-policy f4_2/H-028). A brief cannot order it otherwise.

### Branches, workspaces and the closure

- **The radical branch.** Under the rules 2 `select` records the radical H# without briefing it, and
  `fund C H-00x` gives it its dossier and its briefs. A radical never funded is closed with `close-branch` as "not
  funded", with no test; under the rules 2, G5 does not close while it is neither funded nor closed. After a G5 that
  closes, or that no longer holds, neither `fund`, `close-branch` nor `repin` runs; after a G5 «not closed» that holds
  they act, and brief the next closure (below).
- **The early closure** of a funded branch is "declared unresolved" and, under the rules 2, needs
  `--deciding-test TEXT`, the test that would decide it, and the folders of the branch that hold only their untouched
  brief are removed (under the rules 1 they stay, as in 5.0). A closure declared unresolved without its test (5.0)
  gets it with `close-branch C H-00x --reason … --deciding-test TEXT`.
- **The owner's revision.** In f4 the owner of the branch has a brief in `f4/<H#>/00-<owner>/`, and delivers
  `REVISION.md` after the counterchecks and the defects. Under the rules 3 G4 checks that order by the seals:
  `COUNTERCHECKS.md` and `DEFECTS.md` are sealed before `REVISION.md`.
- **One selection.** `select` runs once: a second one is refused, since it would write the empty card over a
  completed dossier and the briefs over the branches' work.
- **A new round of a branch.** `repin C H-00x` opens round 2 of the f4 of a branch on a revised pin (then 3, …), in
  `f4_2/<H#>/`: every brief of f4 again, the previous round among the inputs, and a dossier of its own,
  `f4_2/<H#>/<H#>.md`, from the card. No file of round 1, nor `f3/<H#>/<H#>.md`, nor a seal or a gate changes.
  `gate C f4/H-00x` is then the G4 of the branch's latest round, `GATE_f4_2_<H#>.json`, under the rules 3 or higher: it binds
  and counts only the round's own files, and the branch's state (G5, `status`) is that of its latest round.
- **The workspace.** A role keeps its scratch files, copies and corpora in a `work/` folder inside its own folder: the
  gates bind it as one entry, and its files are not read as the branch's own.
- **The closure.** The arbiter's brief, `f5/01-arbiter/TASK.md`, names as its output `f5/CLOSURE.md`, the file G5
  reads. Its inputs are the contract with its gated amendments, the selection, the dossier, the revision and the verdict
  of every branch (or its early closure), the sentinels and the gates; the revision and the sentinels where they were
  briefed. It says what G5 checks of a non-closure and names the branches it checks it on: every funded branch not
  closed early and a radical neither funded nor closed, each unless its G4 holds by then. `select`, `fund`,
  `close-branch` and `repin` rewrite it.
- **A later closure.** After a G5 that holds and records «Outcome: not closed», `fund`, `close-branch` and `repin` act
  again and write the briefs of the next closure beside the first, in `f5_2/` (then `f5_3/`, …), never in `f5/`,
  which the first G5 binds. Once that folder exists, `gate C f5` checks `f5_2/CLOSURE.md` and its sentinel
  `f5_2/00-sentinel/SENTINEL.md`, binds every file of `f5_2/`, and writes `GATE_f5_2.json`, created exclusively:
  `GATE_f5.json` and every file it binds stay byte-identical. Until then `gate C f5 --verify` checks the first G5
  again, and a gate f5 that would write is refused: the record of a non-closure is never written over. The latest G5
  is the one of the highest ordinal in its file name (ASCII digits, read as an integer), never the newest mtime; a
  gate file that cannot be read, or two names for one ordinal, stop every reader.

## The full strategy in detail

- **The waves.** At most five agents at a time, core by core, in this order:
  1. the critical core (without the arbiter);
  2. the profile's cores;
  3. the others.

  Each agent sees only its own brief.
- **The brief** is the same for all, only the role changes: the contract, the request, and "from your point of view:
  at most three observations or proposals, each with its evidence or its falsifier; if your field is not concerned,
  "not relevant" and why, in one line".
- **The arbiter's consolidation** is done per core and then overall. It contains:
  - the facts with their status;
  - the contradictions;
  - the candidate ideas with their origin (role and file);
  - the open questions;
  - the roles to call in the following phases.
- **The graft.** The candidate ideas become input cards for f2, and their authors sign them as in the classic.
  The translator must be a role with no ideas among the candidates: normally a new instance of the logician.
- **The costs.** A full costs as much as a v1 round plus a classic. That is why "auto" chooses it only in the cases
  written above.

## Resources

- **The quota.** The contract sets the number of agents and the time, and splits them into three thirds:
  1. the phases up to f3;
  2. verdict and answer;
  3. a reserve for retries and stopped agents.

  Once the first third is spent, you move to the verdict with what there is.
- **The reference maximum times:** single 15 minutes, classic 60, full 120 (eleven waves, then the classic).
  The contract sets them, and the user can stop at any moment.
- **The agents** are at most five at a time. A stopped agent is relaunched with only its brief and its
  `status.md`; after two stops its brief is "not delivered".
- **Heavy processes** run one at a time per agent, with `timeout`. GPUs and paid services only with the
  user's yes.

## How it runs in different environments

- **In a project, with files.** The coordinator is the session of the coding agent (Claude Code, Codex,
  Antigravity, Gemini CLI, …) opened at the root of the project, and the agents are its `swarmer-<id>` subagents.
  - The convening lives in `.swarmer/<YYYYMMDD-HHMM>-<name>/` inside the project.
  - `swarmer/convene.py` prepares the skeleton and checks the gates.
  - The complete documents are in `swarmer/`.
- **Without a shell or without writes.** The phases are the same. The briefs live in the prompts, the agents' answers
  are the deliverables, and the coordinator checks the gates with the conditions written above.
- **With a model reached through an API,** which does not launch agents: a program of your own acts as the coordinator, one call
  per role, with the texts of `swarmer/catalog.json` (`COORDINATOR_INSTRUCTIONS.md` says which calls). Phases f3 and
  f4 are condensed: no executions, only critiques and verifications by reasoning.
- **Isolation.** The agents work with the permissions of the session that launches them. Where a task runs untrusted
  code, installs packages or touches a device, the session must be opened in an isolated environment (a container,
  a disposable machine): the swarm does not do this by itself.

## Dossiers and briefs

- Briefs do not say "examine the project". They give:
  - the inputs, with the absolute path or the text;
  - the output file;
  - the minimal test, the threshold and the time;
  - the maximum test class;
  - the prohibitions and the recipient.
- Provisional IDs carry the role's prefix (`creative-2`); the final H#, F# and K# are assigned by the arbiter, the
  numbers of the K# from the convening's registry: `contradiction C FILE… --question TEXT` writes the next one, with the
  question and the files of its two sides, in `CONTRADICTIONS.jsonl`, which `status` lists; under the rules 3 G5 wants
  every K# of it named in the closure, and G4 warns on a K# cited and never allocated.
- The answer to the user begins with a line "Swarm: <strategy>. Roles: <roles>.". Then comes the result, with
  the status of what it claims, the open items and at most three decisions that are theirs to make.

## Earlier rounds, the arbiter's folder, the criteria as of a time (5.5)

- `gate C f4_<k>/H-NNN --verify` and `gate C f5_<k> --verify` verify an earlier round (f4_1/H-NNN is round 1); without
  `--verify` an earlier round is refused. Declared limit: an earlier closure is checked against today's convening-wide
  conditions (for example a K# allocated after it), not as of its own time.
- `gate C X --verify` is a recheck of X itself: it replays the rules and the roles not delivered recorded in X's gate
  (an explicit `--rules` or `--not-delivered`, even empty, wins), it refuses when X's own files differ from its record,
  and it refuses a fingerprint of the record that contradicts the last seal of that file in `SEALS.jsonl` (a file with
  no seal cannot be cross-checked). Under the rules 1 to 3 a gate fingerprint of a symbolic link holds the text of its
  target, so a convening whose gated files hold an absolute link cannot be moved or copied elsewhere and still verify:
  the recheck names each such entry «not relocatable». Under the rules 4 only a link that leaves the convening does this.
- A convening copied elsewhere verifies only after a rebase: its .json and .jsonl files hold absolute paths, so replace
  the old path of the folder with the new one in those at its top level. A plain copy does not verify, under any rules.
- The arbiter's folder in two spellings is repaired with `merge-arbiter C H` (5.4's printed `mkdir -p … && mv -n …` line
  is gone): every check comes first, and a collision is refused with 0 files changed.
- `criteria C --as-of T` (T an ISO time with its ±HH:MM offset) is a replay snapshot; `criteria C --check SNAPSHOT` names
  the sources it leaves out.
- The whole Countersigns line is ASCII-only: a U+00A0 before or after it is refused.
- `tests [--strict]`: one line per suite, PASS, FAIL, ERROR or SKIP; a skipped check is never a pass; exit 1 on FAIL or
  ERROR, and with `--strict` also on SKIP and on a suite that declares no check (M = 0). The total line counts every
  check: `(n checks, k skipped)`, n the sum of the suites' M.
- A G5 checks every earlier gate of its chain (f0, f1, f2; f0, f1 for single and fan-out): a new G5 refuses if one no
  longer holds; `gate f5 --verify` names it on a warning line, its exit code unchanged.
- A seal or gate time without its offset fails closed.

## CHECKS (5.5): learned gate checks, `gate C <phase> --notes … --checks ROWS`

`--checks ROWS` runs the check rows of a CHECKS.tsv over the lane folders of the phase (engine/ecc_core/checks.py,
H-049, pin bbc31c90). A row is data in a closed vocabulary (`id kind scope arg1 arg2 from since`); it never reaches a
brief. Findings are gate warnings; the exit code of the gate does not change. Without `--checks` nothing of this runs.

- **Only certified rows run** (H-049 §6 proposal 1): every row needs a CHECKCERT.json written by
  `checks.py cert ROWS LAB <folder of ROWS> --conv C --created T`, admissible, admitted, and an owner record of the
  U-2 channel that names `ADMITS <id>`, attested again at the gate. Otherwise the gate prints `checks: rows not
  certified` and runs nothing.
- `--checks ""` prints `checks: rows not read`, and the gate's log line says the checks did not run (proposal 5).
- An approved gate appends one chained line to `<state>/checks/FIRES.jsonl` and seals it; `seal` refuses files under
  `<state>/checks/`. A failed log step prints one line `checks: not logged (<Word>)` and logs nothing (K-117). A convening
  outside the state folder logs no fire: one line `checks: not logged (Outside)`, 0 bytes written (6.0).
- Python 3.10 or later: below it `gate --checks` is refused (rc 1, nothing written).
- **The statement and its grammar (X-7):** H-049's statement is f3/H-049/H-049.md as AMENDMENT_26 restates it; every
  line `--checks` prints matches `checks.GRAMMAR` (fullmatch).

### Row fidelity: the known misses of c-stdlib and c-no-network (declared, printed as `declared miss`)
| K# | row(s) | what is missed | printed |
|---|---|---|---|
| K-111 | c-stdlib (`stdlib-imports-only`) | a non-stdlib import served by a `.py` of the same name in the file's folder (the exemption) | `check <id> (…) declared miss: K-111 <path>` |
| K-112 | c-stdlib, c-no-network | a sourceless `.pyc` outside `__pycache__` (the rows read `**/*.py` only) | `… declared miss: K-112 <path>` |
| K-114 | c-stdlib, c-no-network | a subfolder holding a non-empty TASK.md that is not an enumerated lane is pruned, nothing in it is read | `… declared miss: K-114 <folder>` |
No «0 fail-open» claim is made without this set.

### Declared limits (H-049 §6 proposals 2, 3, 4, 6, 7, 8; U-c3ccc34f3134)
2. «0 bytes reach a brief» does not cover the files a brief names (GATE_*.json holds the findings).
3. AT-049-5 stays an 8 s wall on one host state (the budget is 15 s by construction).
4. Named refusals and the «error», «withheld» and «line refused» lines have no cap.
6. A rules-1 gate file under `--checks` may differ from 5.0's keys (it keeps the warnings).
7. The gate does not read a seal file outside the state folder.
8. No floor for k in admission; `replay --unbound` is unchanged.

## ASSEMBLY (5.6): the brief assembler, `assemble.py lock`

engine/ecc_core/assemble.py (H-042; engine-only in 5.5) gives each brief a sealed input file, built from a lock that G0
binds. A convening without `f0/ASSEMBLY_LOCK.json` gets 5.4's briefs byte for byte: the assembler is not even loaded.

1. **Policy** (`.swarmer/assemble/policy.json`, `"format": "swarmer-assembly-policy/2"`): a `default` and a list of
   `rules`, each with `kind`, `tier` (T0-T3), `class` (L or U), `render` (`pointer` or `verbatim`) and `cap` (bytes); a
   rule adds `re`, a path pattern in which `{state}`, `{contract}`, `{ecc}` and `{crossroads}` stand for those names in
   every language and `<AMEND>` for the amendments. A path no rule matches takes the default.
2. **Candidates:** a file of lines `path<TAB>roles<TAB>phases` (LF, no quoting, `*` for every role or phase), each path
   relative to the project root.
3. **Lock, before G0:** `python3 -I -B swarmer/engine/ecc_core/assemble.py lock . .swarmer/<C> .swarmer/assemble/policy.json CANDIDATES`
   writes `f0/ASSEMBLY_LOCK.json` and `f0/blobs/<sha256>` and ends with `locked N sources; K admitted; admission: …`.
   `gate C f0` binds the lock.
4. **Briefs:** after G0 each brief the engine writes for a phase the lock serves gets `INPUTS.md` (the data inside a
   `--- data` … `--- end` fence) and `ASSEMBLY.json` beside `TASK.md`, and the line `- Inputs: …` in TASK.md.
5. **Checks** (exit 2 on a refusal or a finding): `assemble.py verify-brief . .swarmer/<C> BRIEF ROLE PHASE` prints the
   launch line rebuilt from the lock (BRIEF the TASK.md path inside the convening, PHASE its first folder);
   `assemble.py check-launch . .swarmer/<C> BRIEF "LINE"` accepts that line; `assemble.py verify . .swarmer/<C> BRIEFS`
   (lines `brief<TAB>role<TAB>phase`, one for every brief of the convening that has an INPUTS.md: an unlisted one is
   a finding) rebuilds every pair and prints `verify: 0 findings`.
- `engine/ecc_core/` must hold exactly what its MANIFEST.tsv lists: an extra file, or a pyc of an unlisted name, makes
  every convene command on a convening with a lock refuse before its first write.
- **Admission (6.0):** a class U source (an ECC pack) is served only when a user record that you approved with
  `owner approve` cites a certificate that admits it. The lock asks the owner store, and so does every brief built from
  the lock: an admission written by hand in `ASSEMBLY_LOCK.json`, or one whose record is no longer approved, is
  superseded or has changed, is `refused`. The agent's uid has no owner store and Python below 3.10 cannot read it: there
  everything is withheld, so a brief written by the agent has no admitted source. No option and no environment variable
  names the store. A sealed contract or amendment (class L) is served as a pointer.

## What changes

**The English ids (6.0).**
- **The names.** Every role and every core has an English id, in every language: `arbitro` is `arbiter`, the core
  `critico` is `critical`. 99 roles and 7 cores change; the others already had such a name.
- **The 5.x ids** are still accepted when you type them (`roles=`, `--roles`, `--owner`, `--not-delivered`, `models`,
  `translate`, `propose`), with a note that names the new one. They cannot name a new card.
- **The key `ids`.** A convening or a jury born on 6.0 carries `"ids": 2` (`"sigle": 2` in an Italian one).
- **Older convenings** keep their folders, their gates and their seals, and go on under 6.0. A new brief in one of them
  still names the agent by its new name, the only one installed.
- **No way back for new convenings.** swarmer 5.6 refuses a convening born on 6.0: finish it on 6.0.
- **The rules 4 of the gates** (§«The rules of the gates»).
- **The Agent line.** A gate refuses a brief whose Agent line is not `swarmer-<id>` of a known role, and prints the full
  name. It cannot see which agent the tool launches.
- **The update and the way back:** `README.md`, §«Updating».

**The rules 3 of the gates (5.3).**
- **The order of f4** is read from the seal times of `SEALS.jsonl`: the predictions before the counterchecks before
  `COUNTERCHECKS.md`, those of the roles that work after them before their own output, every block appended with its
  own seal; `REVISION.md` after `COUNTERCHECKS.md` and `DEFECTS.md`. The briefs of f4 name the kind of each role's
  predictions.
- **The rounds.** `repin` opens a new round of the f4 of a branch in `f4_<n>/<H#>/`; after a G5 «not closed» the next
  closure goes in `f5_<n>/`, with its gate `GATE_f5_<n>.json`. Neither touches a file of an earlier round.
- **One selection:** a second `select` is refused.
- **The chain to the contract.** Every gate checks G0 again, and an amendment's gate the other gated amendments, not
  only the gate just before it.
- **The sentinels of f2, f3 and f4** are briefed by the engine (`prepare`, `select`, `fund`), drawn among the free
  roles fit for the question, with the draw in the brief; G2 wants the one of f2, the first G5 those of f3 and f4, and
  binds them.
- **The K#** of a convening come from one registry, `CONTRADICTIONS.jsonl` (`contradiction C FILE… --question TEXT`);
  G5 wants each named in the closure.
- **Under every rule:** every f3 brief asks for the line «decides: yes|no» that G3 wants; the closure brief names the
  branches a non-closure must name; a race (and a mixed fan-out) has a canary per arm, checked by G1.
- **Compatibility.** A convening of 5.3 to 5.6 is born with the rules 3; every gate approved before keeps its rules. The rounds
  are read from the folders and the gate files, and the manifest keeps the keys of 5.2: an engine of 5.2 still loads
  a convening of 5.3, sees round 1 of each branch and `GATE_f5.json` alone, so it reports a convening closed again by
  a later closure as «not closed» and keeps `fund` and `close-branch` refused.

**The rules 2 of the gates.**
- **Versioned gates.** `gate_rules` in the manifest, `--rules` on one gate; every gate is recomputed under its own
  rules, and the convenings born before keep their approved gates.
- **The dossier** is bound at G4, where the arbiter completes it; a field continued on the next lines is not empty.
- **The files bound** are every file of the phase, with a workspace or a crowded folder as one tree entry; the copies
  of a convening inside a workspace are no longer read as the branch's own.
- **G4** wants the Correctness line of the verdict, the deliverable of every briefed role, V2 on a proven result.
- **G5** tells «Outcome: closed» (an H# proven by its verdict) from a recorded non-closure, and wants the sentinel and
  the deciding test of every branch declared unresolved.
- **New:** the amendments with their gate (GA), `fund` for the radical branch, the briefs of the owner's revision, of
  V2 and of the sentinel, the brief of the closure with all its inputs.

**Compared with 4.0.**
- **The name** is swarmer: the script is `swarmer.sh` (`sciame.sh` stays as an alias), the code is in `engine/`, the
  documents in `docs/<language>/`, the database in `db/professionals.json` (format 2; format 1 is still read).
- **Two full languages.** Every command, option and value has an English and an Italian name, and both work in every
  installation; abbreviated options are no longer accepted. English is the default; in an Italian installation
  everything written into the project is Italian (`sciame/`, `.sciame/`, `sciame-<id>`, `MANIFESTO.json`,
  `giuria.json`).
- **The protocol lines** are read in both languages (`JURY.md`, §11); juries already voted are recounted identical.
- **The profiles** have English ids (`code`, `defect`, …); the Italian names are accepted as aliases.

**Compared with 3.1.**
- **Professionals and sub-professionals** in a single database (`db/professionisti.json` in 4.0), in the languages of the skill;
  `AGENTS.md` is generated from it.
- **Four new strategies:** fan-out, jury, plenary, new expert; the full remains the exploration without a
  vote and becomes level 1 of the plenary.
- **The common brief** for all strategies, with the done criterion, the write scope and the forbidden scope, the
  verification and the three outcome words.
- **The languages:** Italian and English, chosen with `bash swarmer/swarmer.sh language <code>` or at installation; other
  languages are added with a proposal to the repository.
- **The overlay installation** in a project that already has its own swarm: it does not touch its files and its agents.
- **The environment** (`ENVIRONMENT.md`): what to do when an environment lacks subagents, the shell or writes.

**Compared with 3.0.**
- **It is portable.** Everything lives in the project's `swarmer/` folder. The agents and the skills are generated in `.claude/` (and, since 5.1, for the other targets too).
- **The perception core.** Eleven roles and seven profiles: `perception`, `motion`, `estimation`, `tracking`,
  `localization`, `sensors`, `latency`.
- **`convene.py`.** The `roles` command and the `--owner` option of `select`.

**Compared with v2.** Project-specific content has been removed: in its place are the principles that the contract
of every convening declares. The gates G0–G5, the blind lanes with the canaries, the seals and selection
only from the triage remain.
