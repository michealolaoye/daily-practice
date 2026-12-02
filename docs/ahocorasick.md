# ahocorasick.py

Search for many patterns in one pass over a text. Build an automaton from the
patterns once, then scan in time proportional to the text plus the matches, no
matter how many patterns there are. Includes a "replace all" built on the
same scan. Pure stdlib.

## Why

Looping `text.find` over a list of patterns costs one pass per pattern. For a
banned-word list, a set of log signatures or a dictionary of terms to link,
that adds up. Aho-Corasick is the classic fix: a trie of all the patterns plus
"failure" links that say where to fall back to after a mismatch, so the text is
read exactly once.

## API

```python
from ahocorasick import AhoCorasick

ac = AhoCorasick(["he", "she", "his", "hers"])

list(ac.search("ushers"))
# [(1, 4, 'she'), (2, 4, 'he'), (2, 6, 'hers')]      (start, end, pattern)

ac.leftmost_longest("ushers")      # [(1, 4, 'she')]  non-overlapping
ac.replace("ushers", str.upper)    # 'uSHErs'
ac.replace("a cat", {"cat": "feline"})   # 'a feline'
```

- `search(text)` is a generator of `(start, end, pattern)` with `end`
  exclusive. It reports every occurrence, including overlapping and nested
  ones, ordered by `end`; when several patterns end at the same place the
  longest comes first.
- `leftmost_longest(text)` picks non-overlapping matches: the earliest start
  wins, and on a tie the longest pattern. That is the usual rule for
  replacing.
- `replace(text, f)` takes a function or a dict (looked up with `[]`, so a
  missing key raises `KeyError`). Replacements are not rescanned.
- Duplicate patterns are collapsed (`ac.patterns` shows what is kept). An empty
  pattern raises `ValueError` and a non-string raises `TypeError`, since an
  empty pattern would match everywhere.
- Offsets are indices into the Python string, not bytes.

## CLI usage

```
ahocorasick.py [--longest] [--count] PATTERNS [FILE]
```

`PATTERNS` is a file with one pattern per line (blank lines ignored, CRLF
tolerated). `FILE` defaults to stdin. Output is `start<TAB>end<TAB>pattern`
per match, sorted by position. `--longest` prints only the non-overlapping
leftmost-longest matches; `--count` prints `count<TAB>pattern` for every
pattern instead.

## Real example

```
$ printf 'he\nshe\nhis\nhers\n' > words.txt
$ printf 'ushers' | python scripts/ahocorasick.py words.txt
1	4	she
2	4	he
2	6	hers

$ printf 'ushers' | python scripts/ahocorasick.py --longest words.txt
1	4	she

$ printf 'cat\ndog\ncatalog\n' > p.txt
$ printf 'a cat and a dog' | python scripts/ahocorasick.py --count p.txt
1	cat
1	dog
0	catalog
```

## Exit codes

- `0` - at least one match.
- `1` - no matches.
- `2` - usage error, an unreadable or non-UTF-8 file, or no patterns.

## Design notes

- **Trie, then failure links.** Every pattern is inserted into a trie. A node's
  failure link points to the node for the longest proper suffix of its string
  that is also a prefix of some pattern. On a mismatch the scan follows failure
  links until a node has the next character, or it reaches the root.
- **Built breadth first.** A node's failure target is always shallower than the
  node, so processing level by level guarantees the target is finished when it
  is needed.
- **Dictionary links for output.** Having reached a node, every pattern that is
  a suffix of its string also matches. Walking all failure links to find them
  would be slow, so each node stores a link to the nearest suffix node that ends
  a pattern, and the scan follows only those. That makes the cost proportional
  to the number of matches, which is why `"aaaa"` against `a`, `aa`, `aaa`
  reports exactly the nested matches and nothing more.
- **Output order falls out of the links.** The node reached ends the longest
  pattern ending here, and each dictionary link leads to a shorter one, so
  matches at the same end come longest first without sorting.
- **Replacement uses one sorted pass.** Sort the matches by (start, -length) and
  take each whose start is at or after the previous end. That is the same result
  a naive "try every pattern at every position" gives, and the tests compare the
  two.
- **Memory.** Each node keeps a dict of children, which is simple and fast
  enough here; a table over a fixed alphabet would trade memory for speed.

## Running the tests

```
python tests/test_ahocorasick.py
```

27 tests: the textbook example, nested and overlapping matches, same-end
ordering, duplicates and bad patterns, Unicode offsets, a long fall-back across
a partial match, `search` against a naive scan on random patterns and texts over
one- to four-letter alphabets, `leftmost_longest` against a naive version,
patterns that are substrings of each other, the replace variants, 3,000
patterns over a 60,000-character text, a long run of one character, and the
CLI (flags, CRLF, offsets, exit codes).
