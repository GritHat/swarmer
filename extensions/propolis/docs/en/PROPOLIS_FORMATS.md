# PROPOLIS_FORMATS

The formats are SF/2 of propolis-design (SHARED_FORMATS_2 of its f4: SHARED_FORMATS + NOTE_1 +
the rulings SF2-2..SF2-10); this page names them.

<!-- addr -->
`repo:<pct(path)>@<sha12>` · `repo:<pct(path)>#L<a>-<b>@<sha12>` · `sym:<pct(path)>#<pct(qual)>[~k]@<sha12>`;
sha12 = sha256(file bytes)[:12]; lines are LF segments, an empty file has 0; pct is pct/2 (SF2-3: a non-ASCII
character is kept iff its Unicode 3.2.0 category is not C* or Z* and it is not U+00AD), canonical and shell-safe; the
legacy git-blob row form is refused with exit 2 LEGACY-ADDR.
<!-- /addr -->

<!-- state -->
`<state>/propolis/` ignores itself (`.gitignore` = `*`): `index/files.tsv`, `index/x/<key>.json` (key = sha256 of
`pnav-x4` TAB class TAB content sha256, SF2-2; the entry holds its own key in the field `key`, and an entry whose
`key` differs from its file name is treated as missing and re-extracted),
`index/postings.tsv` (pnav-p4, disposable), `index/JOIN_STAMP`, `index/.lock`; `log/reads.jsonl`; `trace/TRACE.tsv` + `trace/SOURCES.tsv`; the codec registry
ships as `engine/registry/codecs.tsv`. `extensions --remove propolis` keeps the folder; `propolis purge` deletes it.
A folder is a propolis store only if it holds both `.gitignore` = `*` and `index/files.tsv` with its header;
the corpus drops such folders. A denied path (DENY_FLOOR + `nav.deny`) is listed by name and size only:
its files.tsv sha256 field is `sha256("DENIED\0" + path + "\0" + size)`, not a content hash, and its bytes are
never opened (not by `show`, `map`, `find`, `check`, `audit` or `why`, nor by a git call: `why` keeps denied paths,
current or historical, out of git's rename detection). A path that is a hard link of a denied file (same device and
inode, more than one link, seen by lstat) is denied too; so is a hard link whose other names could not all be found
because a folder or a name under the outermost work tree (git's work tree for `--root`, widened past every enclosing
repository: a nested repository or a submodule counts its superproject; without git, `--root`) could not be listed or
lstat'ed (refused rather than served); a file's names are searched again when its link count or change time changes,
and once per command (one walk for all such files) when one of its names was not found under that work tree, every
folder of that walk being re-checked (lstat) before each later read and walked again if it changed, so a link or a
rename of the file, or a folder moved into the work tree, made during a command is refused too; and a file named by `--files`, `--policy` or `--realized`
whose name is denied, or which is such a hard link, is refused with exit 3 before it is opened. The current codec is us3: line 2 is `sha256 <original>`, checked at every expand;
us1 and us2 stay registered and frozen.
Offered to other extensions (`provides`, canonical names): `propolis/index/files.tsv`, `propolis/index/x`, `propolis/index/postings.tsv`, `propolis/log/reads.jsonl`, `propolis/trace/TRACE.tsv`.
<!-- /state -->
