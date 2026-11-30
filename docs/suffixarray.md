# suffixarray.py

A suffix array with an LCP array, and the things you can do with the pair:
find every occurrence of a pattern, find the longest repeated substring, count
the distinct substrings, and find the longest substring two texts share. Pure
stdlib.

## Why

A suffix array is the compact cousin of a suffix tree: sort every suffix of a
text, and "where does this pattern occur?" becomes a binary search. The LCP
array (how much each suffix shares with its neighbour in sorted order) then
answers repeat questions almost for free. I wanted to build both and check them
against the obvious slow versions.

## API

```python
from suffixarray import SuffixArray, longest_common_substring

s = SuffixArray("banana")
s.sa                      # [5, 3, 1, 0, 4, 2]   suffixes in sorted order
s.lcp                     # [0, 1, 3, 0, 0, 2]
s.find("ana")             # [1, 3]              overlapping matches count
s.count("a")              # 3
s.longest_repeat()        # ("ana", [1, 3])
s.distinct_substrings()   # 15

longest_common_substring("xabcdy", "zabcdw")   # "abcd"
```

- Offsets are 0-based indices into the Python string, not bytes.
- `find("")` is `[]` and `count("")` is 0: an empty pattern matches nowhere
  rather than everywhere.
- `longest_repeat()` returns `("", [])` when nothing repeats. Overlapping
  repeats count, so `"aaaa"` gives `"aaa"` at offsets 0 and 1.
- `build_suffix_array(seq)` and `build_lcp(seq, sa)` work on any list of ints
  if you want to use them directly.
- `SuffixArray` raises `TypeError` for anything that isn't a `str`.

## CLI usage

```
suffixarray.py find PATTERN [FILE]
suffixarray.py repeat [FILE]
suffixarray.py distinct [FILE]
suffixarray.py common FILE_A FILE_B
```

`FILE` defaults to stdin (`-` also means stdin). Files and stdin are read as
UTF-8 with no newline translation, so offsets are the same on every platform
and a `\r\n` counts as two characters.

## Real example

```
$ printf 'banana' | python scripts/suffixarray.py find ana
1
3

$ printf 'to be or not to be, that is the question: to be or' | python scripts/suffixarray.py repeat
'to be or'
offsets: 0 42

$ printf 'banana' | python scripts/suffixarray.py distinct
15
```

## Exit codes

- `0` - success, including a search with no matches.
- `1` - a file could not be read, or was not valid UTF-8.
- `2` - usage error.

## Design notes

- **Prefix doubling.** Rank each suffix by its first character, then repeatedly
  re-rank by the pair (rank of the first `k` characters, rank of the next `k`),
  doubling `k` until every suffix has its own rank. A suffix that has run out
  gets the key `-1`, so shorter suffixes sort first. It is O(n log^2 n) because
  each round sorts, which is plenty for text files. All-equal text is the worst
  case (it needs the most rounds) and is tested.
- **Kasai's LCP.** Process suffixes in text order, not sorted order. If suffix
  `i` shares `h` characters with its sorted predecessor, suffix `i+1` shares at
  least `h-1` with its own, so `h` only ever drops by one per step and the total
  work is linear.
- **Search is two binary searches.** Compare only the first `len(pattern)`
  characters of each suffix: the first position whose prefix is `>=` the
  pattern, and the first whose prefix is `>` it. Everything between matches,
  and the offsets are sorted back into text order.
- **Distinct substrings.** There are `n(n+1)/2` substring occurrences, and each
  repeat is counted once per shared prefix with the previous suffix, so the
  answer is `n(n+1)/2 - sum(lcp)`.
- **Common substring.** Join the texts with a separator that is *below every
  character* (the integer -1, not a character), build one array, and look at
  neighbouring suffixes that come from different texts. The separator means a
  match can't run across the join, and the texts can contain any character,
  even `\x00`.
- **Sequences of ints.** The builders take lists of ints rather than strings
  so the separator can be a value no text can contain.

## Running the tests

```
python tests/test_suffixarray.py
```

27 tests: `banana` by hand, empty and one-character texts, degenerate texts,
the sorted order against `sorted(range(n), key=lambda i: s[i:])` on random
texts over alphabets from one to eight characters, including non-BMP ones,
LCP against direct comparison, `find` and `count` against a scan for random
patterns, repeats and distinct-substring counts against brute force,
common-substring length against brute force (plus the cases where gluing
without a separator would give a wrong answer), a 10,000-character build, and
the CLI for stdin, files, `\r\n`, UTF-8, bad UTF-8, a missing file and bad
usage.
