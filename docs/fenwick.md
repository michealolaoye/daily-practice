# fenwick.py

Fenwick (binary indexed) trees: running sums with point updates in O(log n),
a first-index-reaching-a-total search, and a second variant that handles range
updates and range sums together. Pure stdlib.

## Why

"Update one number, ask for the sum of a range" shows up all the time, and a
plain list makes one of the two operations O(n). A Fenwick tree is about
fifteen lines and makes both O(log n), which makes it a good thing to write out
and then check against the naive list.

## API

```python
from fenwick import Fenwick, RangeFenwick

f = Fenwick([3, 1, 4, 1, 5])
f.prefix(2)            # 8   (values[0..2])
f.range_sum(1, 3)      # 6   (inclusive on both ends)
f.add(2, 10)           # values[2] += 10
f.set(0, 7)            # values[0] = 7
f.lower_bound(15)      # smallest index whose prefix sum is >= 15

r = RangeFenwick([1, 2, 3, 4])
r.range_add(1, 3, 10)  # add 10 to values[1..3]
r.range_sum(0, 3)      # 40
```

- Indices are 0-based and ranges are inclusive. Out-of-range indices raise
  `IndexError` (negative indices do not wrap), and non-ints raise `TypeError`.
- A reversed range such as `range_sum(2, 1)` is empty and gives 0.
- `lower_bound` is only meaningful when every value is non-negative. It returns
  `len(f)` when the total never reaches the target and 0 for a target <= 0.
- Values can be ints, floats or anything that supports `+` and `-`.

## CLI usage

```
fenwick.py [FILE]
```

Reads a script from `FILE` or stdin. The first line holds the initial values.
After that, one command per line: `add I D`, `set I V`, `prefix I`, `sum L R`,
`find T`. Blank lines and `#` comments are skipped. `prefix`, `sum` and `find`
print one result each.

## Real example

```
$ printf '3 1 4 1 5\nprefix 2\nsum 1 3\nadd 2 10\nsum 1 3\nfind 19\n' | python scripts/fenwick.py
8
6
16
3
```

After the `add`, the prefix sums are 3, 4, 18, 19, 24, so 19 is first reached
at index 3.

## Exit codes

- `0` - success.
- `1` - the script was bad (the message names the line) or a file could not be
  read. Nothing is printed in that case, even if earlier lines would have
  produced output.
- `2` - usage error.

## Design notes

- **Why it works.** Slot `i` (1-based) stores the sum of the `i & -i` values
  ending at `i`: the lowest set bit is the length of the stretch it covers. A
  query walks down by clearing the lowest bit; an update walks up by adding it.
- **Linear build.** Instead of `n` separate adds, each node pushes its total to
  its parent (`i + (i & -i)`) once. A test checks the result is identical to
  building with adds.
- **`lower_bound` descends the tree.** It tries the largest power-of-two steps
  first and takes a step only if the node's sum is still below the target,
  subtracting it as it goes. That finds the answer in O(log n) instead of a
  binary search that does an O(log n) query at every step.
- **Range updates with two trees.** Store the differences `d[i] = a[i] - a[i-1]`
  and `i * d[i]`. Then the prefix sum up to `p` is
  `(p + 1) * sum(d[0..p]) - sum(i * d[i])`. A range add is two point updates on
  each tree, and the one past the end is skipped when the range reaches the
  last element.
- **Exact numbers.** Python ints don't overflow, so nothing is masked or
  clamped.

## Running the tests

```
python tests/test_fenwick.py
```

24 tests: sums, set and add, bad and negative indices, the linear build against
repeated adds for sizes around powers of two, `lower_bound` against a linear
scan for every target (with zeros in the data), and 300 random operation
sequences each for `Fenwick` and `RangeFenwick` checked against a plain list.
The script runner and the CLI are covered for errors naming the line, CRLF
input, files, stdin and exit codes.
