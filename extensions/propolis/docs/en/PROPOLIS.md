# propolis: context tools for the swarm (extension 1.0)

propolis gives agents navigation over the unchanged files of the project: `find` ranks spans, `show` serves their exact
bytes after hashing them, `map` lists the spans of one file. Every row is an addr (`repo:<path>#L<a>-<b>@<sha12>`,
`sym:<path>#<qualname>[~k]@<sha12>`) that points back to the bytes; nothing an agent reads is summarised or rewritten
(class L-id by reference). grep and whole-file reads stay allowed. The canonical records of swarmer and crossroads are
never changed. Only files in the project's corpus are served (git: tracked and untracked not ignored; no symlinks, no
state folder); secret-looking names (keys, credentials, api-key and token files) are listed by name and size only, and their bytes
are never read (exit 3). propolis makes
no network or provider call.

<!-- push:coordinator-block --> <!-- push:brief-line -->
<!-- coordinator -->
**propolis is enabled** (`bash swarmer/swarmer.sh propolis …`, skill `swarmer-propolis`). Its navigation is opt-in and
off by default: only while an owner U record (a crossroads decision of the user) enables it, use the line of
PROPOLIS.md#navigation yourself and add it to briefs (uncertified, L-rec). Without that record, add nothing.
<!-- /coordinator -->

<!-- navigation -->
Locate code with `propolis find "<question>"`, read the exact lines with `propolis show <addr>` (exit 5: the file changed, run find again); grep stays allowed.
<!-- /navigation -->

<!-- commands -->
find, show, map, check, audit, refresh, why, index, trace, codec, measure, block, purge, choose. Exit codes: 0 ok, 1 negative,
2 usage or outside the corpus, 3 denied, 4 integrity, 5 stale, 6 tool missing, 7 internal. `why` outside a git work
tree gives 2 NO-REPOSITORY. `trace` takes its seven source files as arguments (`--gap3 --gap1 --slice14 --plan --closure
--acceptance --contract`); it reads no fixed path.
<!-- /commands -->

<!-- limits -->
Limits of 1.0, declared:
- **CJK**: terms are cut at word boundaries, so Chinese, Japanese and Korean text without spaces ranks poorly; `show`
  still serves its exact bytes.
- **Windows**: not supported and not tested (the read path relies on POSIX `O_NOFOLLOW` and `fstat`).
- **Python < 3.10**: not supported; the entry file exits 6 with one line.
- **Post-edit latency**: the first `find` after an edit re-hashes the changed files; at 20 000 files the engine
  (nav.py) took 0.46 s (p90 of 27 runs, one Linux machine). Through `bash swarmer/swarmer.sh propolis find` the core's
  start-up added about 0.2 s in 5.3.6 (p90 0.65 s); since swarmer 5.4 it adds about 0.05 s (p90 0.51-0.55 s
  measured by a non-author, load 1.0-2.8, same 20 000 files); the rest is nav.py itself, to be cut in propolis 1.1.
- **ECC 1.0.1**: its ledger names `ecc find` as the E09 fallback when `propolis find` fails, but ECC 1.0.1 ships no
  `ecc find`: there is no fallback, and propolis's exit codes stay as above.
- **Denied files by name**: the deny list matches names; a copy of a denied file under another name, or a hard
  link of a denied file that lies outside the project or inside `.git`, is not recognized and is indexed like any file.
  The project is the outermost work tree: the one git itself finds for `--root` (with `GIT_DIR`, `GIT_WORK_TREE` and
  `core.worktree`), widened past every enclosing repository, so a nested repository or a submodule counts its
  superproject (`GIT_CEILING_DIRECTORIES` stops the climb as in git); without git, `--root` itself. A very wide outermost
  tree (a home folder kept in git) is walked whole: nothing more is served, but the cost has no bound. A corpus file
  with hard links not all in the corpus makes a command walk the project's names (ignored folders included) until its
  other names are found; files whose other names are all outside are searched in one walk per command (the corpus
  listing), and every later read of such a file in that command first re-checks each folder the walk listed (one lstat
  per folder), walking again if one changed: with 300 such files and 20 000 ignored files, a `find` took 0.15 s against
  0.075 s with no links (one Linux machine; 1.98× on Python 3.10, 1.72× on 3.14).
- **Hard links, kernel and mounts**: a link or a rename of a file's name is seen through the file's change time, which
  assumes fine-grained (multigrain) ctime: Linux 6.13 or later on ext4, xfs, btrfs or tmpfs (tested on Linux 7.0,
  ext4). On a kernel with coarse ctime, a rename in the same clock tick as the corpus scan can go unseen for that
  command. A folder moved into the project is seen through the change time of the folder it lands in, or through the
  link count of the store's own `x/` folder, which btrfs does not keep (not seen there). Bind mounts (one file under
  two paths of the project) are not verified. A link or a rename made between the
  check and the read, or during the name walk, is not covered (a race).
- **Writes during a command**: the re-check above walks again whenever a listed folder changed, so if another process
  writes inside the project while a command runs, every later read of an outside-linked file walks the project's names
  again: with 300 such files and 20 000 ignored files, a `find` took 3.4 s against 0.14 s (one Linux machine).
- **Codec expansion (`expand`)**: a codec's decoder runs in a child interpreter under fixed limits (CPU time, 1 GiB of
  address space, bounded output); a decoder that exceeds them is refused with exit 4. If the limits the command
  inherits are already lower than these, every expansion is refused (safe, but nothing is served). The codec admission
  lint refuses the named escapes and the rebinding of builtins; it is not a sandbox: install only codecs you trust.
<!-- /limits -->
