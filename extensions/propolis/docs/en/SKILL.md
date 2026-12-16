Use propolis to locate code and text: `bash swarmer/swarmer.sh propolis find "<question>"`, then
`propolis show <addr>` for the exact bytes. Exit 5: the file changed, run find again. Exit 2 or 3: the path is outside
the corpus or denied. grep stays allowed.

<!-- usage -->
find, show, map, check.
<!-- /usage -->
