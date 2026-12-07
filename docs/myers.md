# myers.py

Edit distance and approximate string search with bit-parallel dynamic
programming (Myers 1999, in Hyyro's formulation). A whole column of the usual
table is updated with a few big-integer operations. Pure stdlib.

## Why

The textbook edit-distance table is O(m * n) cell updates. Myers' trick stores
one column as two bit vectors (cells that are +1 and cells that are -1 compared
with the cell above) and moves it forward with additions and masks, so a
pattern of 64 symbols costs about the same as one. Python integers have no word
limit, so the pattern can be any length and the code needs no block logic. I
wanted to get the carry-propagation step right, and to see how far a
straightforward implementation gets against the table it replaces.

## API

```python
from myers import levenshtein, within, search, best_matches

levenshtein("kitten", "sitting")            # 3
within("kitten", "sitting", 2)              # None   (distance 3 > 2)
within("kitten", "sitting", 3)              # 3

search("abc", "xxabdxxabcx", 1)
# [(4, 1), (5, 1), (9, 1), (10, 0), (11, 1)]
best_matches("hello", "say helo there")     # (1, [8])
```

- Edits are single insertions, deletions or substitutions, all cost 1.
- Inputs can be strings or any sequences of hashable items (lists of ints,
  tuples, bytes objects). Comparison is exact: no case folding or Unicode
  normalisation, so `"ß"` and `"ss"` differ by two edits.
- `search(pattern, text, k)` returns `(end, distance)` pairs: `end` is how many
  symbols of `text` have been consumed, and some substring of `text` ending
  there is within `distance <= k` edits of the pattern. It reports end
  positions, not start positions; a substring is a match if it is close, so
  several neighbouring ends usually light up around a real hit.
- `end == 0` appears only when the pattern is short enough to delete entirely
  (`len(pattern) <= k`).
- `best_matches` returns the smallest distance anywhere and every end position
  that reaches it. An empty pattern matches everywhere at distance 0.
- `within` returns `None` as soon as the lengths alone rule it out.
- Negative `k` raises `ValueError`.

## CLI usage

```
myers.py dist A B
myers.py search [-k K] [-i] PATTERN FILE
```

`search` prints `LINE:DISTANCE:text` for every line containing a substring within
`K` edits of the pattern (default 1; `-i` ignores case; `-` reads stdin). Input
and output are UTF-8.

## Real example

```
$ python scripts/myers.py dist kitten sitting
3

$ cat lines.txt
the quick brown fox
the quik brown fox
something else

$ python scripts/myers.py search quick lines.txt -k 1
1:0:the quick brown fox
2:1:the quik brown fox
$ echo $?
0

$ python scripts/myers.py search zebra lines.txt; echo $?
1
```

On this machine, the distance between two 20,000-symbol DNA-like strings that
differ at 400 places takes about 0.4 s, and searching a 200,000-symbol text for
a 20-symbol pattern with up to 3 edits takes about 0.4 s. A table of 400 million
cells would take minutes in pure Python.

## Exit codes

- `0` - `dist` succeeded, or `search` found at least one line.
- `1` - `search` found nothing, the file couldn't be read, or it isn't UTF-8.
- `2` - usage error.

## Design notes

- **Two vectors per column.** `Pv` has bit `i` set where the cell is one more
  than the cell above it, `Mv` where it is one less. The score of the bottom
  row is tracked separately by looking only at the top bit of the horizontal
  deltas `Ph` and `Mh`.
- **One addition does the carry.** `(((Eq & Pv) + Pv) ^ Pv) | Eq` is the heart of
  it: the carry of a binary addition runs along a stretch of cells exactly the
  way a diagonal match propagates down the table.
- **Global versus substring.** For edit distance between whole strings the top
  row is 0, 1, 2, ..., so a 1 is shifted into `Ph` at each step. For searching,
  the top row is all zeros (a match may start anywhere), so nothing is shifted
  in. That single `| 1` is the whole difference; removing it makes six
  distance tests fail.
- **Mask everything to `m` bits.** Python's `~` gives a negative number, so every
  complement is ANDed with a mask of the pattern length.
- **The shorter string is the pattern** in `levenshtein`, which keeps the vectors
  small and the loop over the longer one.
- **No traceback.** This answers "how far" and "where", not "which edits". For
  an edit script you need the full table (or Hirschberg's trick).

## Running the tests

```
python -I tests/test_myers.py
```

18 tests, about 4 s. Distances are compared with the plain table on 3,000
random pairs over four alphabets and on pairs around the word sizes 63, 64, 65,
127, 128, 129 and 300; metric properties (symmetry, triangle inequality, bounds
from the lengths, zero only for equal strings) hold on 500 triples; `search`
is compared with the table for every end position on 2,500 random cases, and
`best_matches` for its minimum and positions; exact search (`k = 0`) agrees with
`str.startswith` scanning; raising `k` never loses a match; and a 200,000-symbol
text with planted, edited copies of the pattern must report each one within a
few positions of where it was planted. The CLI is covered for `dist`, `search`,
`-i`, CRLF input, non-ASCII text and errors. The UTF-8 test caught the CLI
printing in the console code page.
