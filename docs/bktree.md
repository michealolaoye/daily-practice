# bktree.py

A BK-tree for fuzzy word lookup: "which words in this list are within two typos
of `recieve`?" Pure stdlib.

## Why

Scanning a whole dictionary and computing an edit distance for every entry is
fine for a thousand words and miserable for a million. A BK-tree is a tiny data
structure that makes the same question cheap by leaning on one fact about edit
distance, the triangle inequality. It is short, and the pruning logic is easy
to get subtly wrong, which makes it a good thing to test against a brute-force
scan.

## API

```python
from bktree import BKTree, levenshtein

levenshtein("kitten", "sitting")                  # 3

tree = BKTree(["book", "books", "boo", "cake", "cape", "boon", "cook"])
tree.search("book", 1)    # [(0, 'book'), (1, 'boo'), (1, 'books'), (1, 'boon'), (1, 'cook')]
tree.nearest("cakes", 2)  # [(1, 'cake'), (2, 'cape')]
"cake" in tree            # True
tree.add("bake")          # True (False if it was already there)
len(tree)                 # 8
```

Results are `(distance, word)` pairs sorted by distance, then by word, so ties
come out the same every time. `search(q, r)` returns everything within `r`;
`nearest(q, k)` returns the `k` closest. Distance is plain Levenshtein
(insert, delete, substitute), counted in code points, so `ab` to `ba` is 2.
`search` with a negative radius and `nearest` with `k < 1` raise `ValueError`;
adding a non-string raises `TypeError`.

## CLI usage

```
bktree.py WORDLIST QUERY... [-d N] [-k K]

  -d, --distance N   largest distance to report (default 2)
  -k, --nearest K    report the K closest words instead
```

`WORDLIST` has one word per line; blank lines are skipped and surrounding
spaces trimmed. Output is tab-separated: query, distance, word.

## Real example

```
$ printf 'book\nbooks\nboo\ncake\ncape\ncook\n' > words.txt
$ python scripts/bktree.py words.txt bok -d 1
bok     1       boo
bok     1       book
$ python scripts/bktree.py words.txt cakes -k 2
cakes   1       cake
cakes   2       cape
```

## Exit codes

- `0` - at least one result was printed.
- `1` - nothing matched, or the word list could not be read.
- `2` - usage error.

## Design notes

- **Why it prunes.** Each child hangs off its parent under their distance `d`.
  If the query is at distance `D` from a node, any word within `r` of the query
  is at a distance between `D - r` and `D + r` from that node (triangle
  inequality), so only children stored under those distances can contain
  matches. The rest of the tree is never touched.
- **Nearest as a shrinking radius.** `nearest` keeps its best `k` so far and
  uses the worst of them as the radius. The bound is inclusive, so words that
  tie with the current worst are still visited and the tie-break by word is
  correct. With fewer than `k` found the radius is infinite.
- **Duplicates.** A word at distance 0 from a node is that node, so `add` just
  returns `False`. The empty string is a legal word.
- **Plain Levenshtein, not Damerau.** Swapped letters cost 2. Adding
  transpositions breaks the triangle inequality for the simple "optimal string
  alignment" variant, which would make the pruning wrong, so I kept the metric
  honest.
- **Two rows, not the whole table.** The distance function keeps only the
  previous row, and shortens the work by making the shorter string the inner
  loop.

## Running the tests

```
python tests/test_bktree.py
```

19 tests: known distances, Unicode, the two-row function against a separate
full-matrix version, symmetry, identity and the triangle inequality over
random words, tree basics and edge cases (empty tree, empty word, duplicates),
`search` against a linear scan on 60 random word sets, `nearest` against a
linear scan including ties, a test that counts distance calls to show the tree
skips most of a 1,500-word list, and the CLI output and exit codes.
