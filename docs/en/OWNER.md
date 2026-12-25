# The owner and the agent user (swarmer 6.0)

The coding agents can run under their own Unix user, `swarmer-agent`, so that what they do (and what a page or a
document fed to them makes them do) cannot read or change your files. You stay the owner: you set it up once, you
launch the agents, you bring their work back, and you approve the records that only you may decide. Every one of these
steps is a command you type at your own terminal: `bash swarmer/swarmer.sh owner …`. Nothing goes over the network.

## Setup: one root step, yours
- `owner setup --dry-run` prints the whole plan and writes nothing: the checks it made as you (your home's mode, the
  engine folders owned by you and writable by no other user, your cache, bwrap, git), the root step line by line with
  its sha256, the one line you will type, and the uninstall plan.
- `owner setup` writes that root step to `~/.local/state/swarmer-owner/` (0600) and prints the same line. You type it:
  `/usr/bin/sudo /bin/sh -c '…'` (fish: `command /usr/bin/sudo …`). Root checks the file's sha256 against the one you
  read before it runs it. swarmer never runs sudo itself.
- The root step creates the user `swarmer-agent` (no extra group), the launcher `/usr/local/libexec/swarmer/agent-launch`
  and `lane-run` (root, 0755), `/var/lib/swarmer-agent/{exchange,outbox}`, your owner store
  `/var/lib/swarmer/<you>/owner/` (yours, 0700) with the setup record `setup.json` (root, 0644), and one sudoers rule
  checked by `visudo -c` first: you may run the launcher, with no argument, as `swarmer-agent`, without a password.
- Every `owner` command except the two dry runs refuses, before it writes anything, under any uid but the one the setup
  recorded: the agent user can never approve.
- `owner uninstall --dry-run` prints the undo, in this order: the sudoers rule first (no rule outlives the user), the
  launcher, the agent's processes (by uid), its crontab and mail, the user and its subuid/subgid lines, the exchange,
  a list of what the agent left in /tmp, /var/tmp and /dev/shm, and the setup record last. Your owner store is kept.

## Daily work
- `owner launch` hands your project to the agent as a git bundle in the exchange (it cannot read your home), then starts
  the agent session as `swarmer-agent` through the one rule, with its own Chrome profile (never your logins).
- Lane code (tests, scripts the agents run) goes through `lane-run`: `bwrap --unshare-net`, its own network, IPC and
  session, the system read-only, a private /tmp and HOME. This closes ECC K-115 (a Python excepthook that opens a socket
  under 3.14) for lane code: in a lane no connection is possible. The agents themselves keep the network they need.
- When bwrap cannot make the namespace, the lane does not start: it never runs with the network. On Ubuntu with
  `kernel.apparmor_restrict_unprivileged_userns = 1`, bwrap needs the AppArmor profile that allows it; the tests name
  that case «SKIP AppArmor userns restricted», never a pass.

## Bringing the work back: `owner import`
- The agent leaves one git bundle in its outbox. The import opens it without following links, checks it is the agent's
  file, copies it, and lets git read only the copy (git 2.38 or newer: older is refused).
- The work comes in as **one new commit of yours**, whose parent is your HEAD and whose tree is the merge of the agent's
  tip into it. The agent's history stays in its clone: nothing it deleted reaches your repository.
- Only the paths you list in `.swarmer/owner_allow.txt` (one pattern per line) come in without a question. Every other
  path waits, and control paths always wait (`.swarmer/`, `.claude/`, `swarmer/`, `.git*`, `.envrc`, links, submodules,
  a changed executable bit, …): you approve them at your terminal by typing the challenge, or nothing is imported.
- What you import is data. A gate certificate or a record in the agent's tree is never authority: recompute it as you.

## Approving a record: `owner approve <U-id>`
- The record is shown whole, every line numbered. Control characters, bidirectional and invisible code points, and words
  that mix scripts are shown as `\u{…}`. A leading newline and a missing final newline are marked. The last line says the
  line count and the sha256; the question comes after it and repeats both.
- You type `yes` and six characters of the hash that the prompt names, at your terminal (`/dev/tty`); input from a pipe
  is refused. Then the record's bytes go into your owner store, `records/<U-id>.md`, and one line into `approved.jsonl`.
- `owner page <U-id>` shows the same page and writes nothing.

## Moving to 6.0
- You run `update` and `restore`, at your own uid and in your own copy of the project, never the agent user.
- Import or drop the agent's outbox first: `update` refuses while one waits. Never import, after the update, a bundle the
  agent made before it: it would bring back the agents and the engine of 5.x.
- The update changes no record and no approval, and needs no new `owner setup`.

## What the trust rests on (K-013)
There is no secret to protect in 6.0 (no passkey, no key): the trust root is (a) the uid split, so that only the owner
uid recorded at setup runs `owner approve`; (b) the write-integrity of the owner store, which the agent user can neither
write nor replace; (c) the integrity of the engine you run, owned by you and writable by no other user; and (d) what you
see and type at your own terminal. Registration does not exist in 6.0; it comes back with the remote approvals, after 6.0.

## Limits
- Code you run as yourself is outside the boundary, including imported code you run: run it in a lane.
- Root, the kernel and sudo-rs are trusted. /proc shows every user's command lines: never put a secret in an argument.
- When /tmp/.X11-unix/X0 is world-writable, any local user can reach your X display.
- A record that SUPERSEDES an owner-approved one, even one an agent wrote, makes checks call the approved record
  superseded, so `gate --checks` says «rows not certified»: an agent can withdraw a check you admitted. It fails
  closed and is visible, never open.
- The two-uid checks (the agent cannot read your home, write your store, or approve) run only in your own real-uid run
  (`tests/real_uid/`, never shipped and never run by a role).
