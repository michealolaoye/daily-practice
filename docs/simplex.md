# simplex.py

Linear programming by the two-phase simplex method, in exact rational
arithmetic. Maximise or minimise a linear objective over `x >= 0` subject to
`<=`, `>=` and `=` constraints, and get back `optimal`, `infeasible` or
`unbounded`. Pure stdlib.

## Why

Linear programming is the first "real" optimisation algorithm people meet and I
had only ever used it as a black box. Using `fractions.Fraction` throughout was
the interesting choice: with exact numbers there is no epsilon to tune, so a
reduced cost is negative or it is not, and every answer can be checked with
`==`. The cost is speed, which is fine at this size.

## API

```python
from simplex import solve

r = solve([3, 2], [([1, 1], "<=", 4), ([1, 3], "<=", 6)])
r.status, r.value, r.x          # ('optimal', Fraction(12, 1), [Fraction(4, 1), Fraction(0, 1)])

solve([2, 3], [([1, 2], ">=", 4), ([3, 1], ">=", 6)], maximize=False)
# Result(status='optimal', value=Fraction(34, 5), x=[Fraction(8, 5), Fraction(6, 5)])
```

- `solve(c, constraints, maximize=True)` where each constraint is
  `(coefficients, op, rhs)` with `op` one of `"<="`, `">="`, `"="`.
- Variables are all non-negative. A free variable needs the usual trick of
  writing it as the difference of two non-negative ones.
- Numbers may be `int`, `Fraction` or `str` (`"1/3"`, `"0.5"`). Floats and bools
  raise `TypeError`, so no binary rounding sneaks in.
- Returns `Result(status, value, x)`; `value` and `x` are `None` unless the
  status is `optimal`.
- Wrong operator or a wrong number of coefficients raises `ValueError`.
- `parse_lp(text)` reads the text format below and returns
  `(names, c, constraints, maximize)`.

## CLI usage

```
simplex.py FILE        ('-' reads stdin)
```

The file format is an objective line followed by one constraint per line.
`#` starts a comment, variables are named by letters, digits and underscores,
and coefficients can be integers, decimals or fractions:

```
max: 3 chairs + 2 tables
  chairs + tables <= 4
  chairs + 3 tables <= 6
```

Constants on the left side are rejected, so write `x + y <= 4`, not
`x + y - 4 <= 0`.

## Real example

```
$ python scripts/simplex.py factory.lp
status: optimal
objective: 12
chairs = 4
tables = 0

$ python scripts/simplex.py diet.lp        # min: 2 x + 3 y with x + 2 y >= 4, 3 x + y >= 6
status: optimal
objective: 34/5
x = 8/5
y = 6/5

$ python scripts/simplex.py open.lp        # max: x with x - y <= 1
status: unbounded
$ echo $?
1
```

The 8-dimensional Klee-Minty cube (a classic stress test for simplex rules)
solves in about 30 ms, and a random 40-variable, 40-constraint problem in about
0.6 s with exact fractions.

## Exit codes

- `0` - an optimal solution was found.
- `1` - the problem is infeasible or unbounded.
- `2` - unreadable file, not UTF-8, a parse error (the message names the line),
  or a usage error.

## Design notes

- **Tableau, with a basis list.** Each row is `[coefficients..., rhs]`; `pivot`
  divides the pivot row and eliminates the column from every other row. The
  reduced costs are recomputed from the basis each iteration rather than being
  kept as an extra row, which is slower but cannot drift out of sync.
- **Two phases.** Rows are first flipped so every right-hand side is
  non-negative. `<=` gets a slack variable that can start in the basis; `>=`
  gets a surplus plus an artificial; `=` gets an artificial. Phase 1 minimises
  the sum of the artificials: if the minimum is positive the problem is
  infeasible. Artificials that stay in the basis at value zero are pivoted out,
  and a row with no usable column is redundant and dropped. That is why
  duplicated equalities are harmless.
- **Bland's rule.** The entering variable is the lowest-numbered one with a
  negative reduced cost, and the leaving variable breaks ratio ties by lowest
  index. This cannot cycle. Dantzig's "most negative" rule is faster in
  practice but cycles on Beale's classic example; I tried it as a mutation and
  that test never finishes.
- **Unbounded** means a column with a negative reduced cost and no positive
  entry, so the ratio test has nothing to choose.
- **Degeneracy** (several constraints meeting at one vertex) just means some
  pivots do not change the objective; with Bland's rule they still terminate.
- **No duals or sensitivity output.** The tests check strong duality by solving
  the dual as a separate problem instead.

## Running the tests

```
python -I tests/test_simplex.py
```

28 tests, about 15 s. The main reference is vertex enumeration: for 600 random
problems with mixed `<=`, `>=` and `=` rows (bounded by an extra constraint so
the answer is a vertex), every choice of `n` active constraints is solved
exactly and the best feasible vertex is compared with the simplex result,
including which problems have no feasible point. Strong duality is checked on
500 random primal/dual pairs: equal optimal values, or an unbounded primal
paired with an infeasible dual. Returned points are checked for feasibility, 60
random feasible probes per problem must not beat the answer, and scaling a
problem by `k` scales the answer by `k`. Hard cases are Beale's cycling
example, the Klee-Minty cube, duplicated equalities, a degenerate vertex and a
balanced transportation problem. The parser and CLI are covered, including the
line number in error messages.

Mutation checks: ignoring the right-hand-side sign flip fails 4 tests. Removing
the leaving-variable tie-break (keeping Bland's entering rule) fails none,
because Beale's example does not need it, so that tie-break is not pinned down
by a test. Swapping the entering rule for Dantzig's hangs the Beale test.
In the first draft of the tests I had miscalculated an objective by hand
(28/5 instead of 34/5); the solver was right.
