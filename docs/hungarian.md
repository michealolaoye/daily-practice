# hungarian.py

The assignment problem: give every row its own column so that the total cost is
as small (or large) as possible. The Hungarian algorithm with potentials, exact
for integers and `Fraction`s. Pure stdlib.

## Why

I had used "assign workers to jobs" as an example of max flow earlier this
month (`maxflow.py`). The weighted version needs something else, and the
potentials trick (`u`, `v`) is one of those pieces of code that is short, works,
and is not obvious why. The tests had to convince me it works.

## API

```python
from hungarian import assign

total, cols = assign([[4, 1, 3], [2, 0, 5], [3, 2, 2]])
# (5, [1, 0, 2])        row 0 -> column 1, row 1 -> column 0, row 2 -> column 2

assign(cost, maximize=True)
```

- At most as many rows as columns; extra columns stay unused. More rows than
  columns raises `ValueError` (transpose it).
- Costs are `int` or `Fraction`; floats and bools raise `TypeError`, so the
  answer is exact. Negative costs are fine.
- `parse_matrix(text)` reads whitespace-separated numbers (`3`, `0.5`, `2/3`),
  one row per line, `#` for comments.

## CLI usage

```
hungarian.py [--max] FILE        ('-' reads stdin)
```

## Real example

```
$ printf '4 1 3\n2 0 5\n3 2 2\n' | python scripts/hungarian.py -
total: 5
row 1 -> column 2  (1)
row 2 -> column 1  (2)
row 3 -> column 3  (2)
```

A 200 by 200 matrix of random costs up to a million takes about 0.13 s.

## Exit codes

- `0` - solved.
- `2` - unreadable file, not UTF-8, bad number (the message names the line),
  more rows than columns, or a usage error.

## Design notes

- **Rows are added one at a time.** For each new row, the algorithm grows a set
  of reachable columns, lowering the "price" `u` of reached rows and raising
  `v` of reached columns by the smallest slack `delta`, until a free column is
  reached; then the path found is flipped.
- **Potentials keep reduced costs non-negative.** `cost[i][j] - u[i] - v[j]` is
  never negative and is zero on matched pairs, which is what proves the final
  answer is optimal.
- **Exact numbers.** "Not yet seen" is a `None` flag, not an infinity, so
  `Fraction` and huge integers work with no float anywhere.
- **Maximise by negating.** Not separately implemented.

## Running the tests

```
python -I tests/test_hungarian.py
```

11 tests, about 6 s. The reference is trying every assignment: 4,000 random
matrices (square and wide, negative and repeated costs) in both directions, plus
500 matrices of random `Fraction`s. Shifting a row by a constant must shift the
answer by the same amount. A 120 by 120 matrix is checked for being a valid
matching where no swap of two rows improves it. Edge cases, bad input, parser
and CLI.

Mutation checks: never raising `u` fails 5 tests; never touching `u` and `v` for
visited nodes fails 4; ignoring `maximize` fails 2.
