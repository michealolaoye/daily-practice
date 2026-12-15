# fracmatrix.py

Exact linear algebra on matrices of fractions: row reduction, rank,
determinant, inverse, linear systems and null spaces, with no rounding. Pure
stdlib (`fractions`).

## Why

With floats, "is this matrix singular?" turns into "is this number small enough
to call zero?", and the answer depends on a tolerance you have to pick. With
`Fraction` entries the pivot is either zero or it isn't. The classic example is
the Hilbert matrix, which floating point handles badly and which has an
all-integer inverse that falls straight out here. I also wanted to check the
elimination against definitions (Leibniz determinant, largest non-zero minor)
rather than trusting it.

## API

```python
from fracmatrix import Matrix

m = Matrix([[2, 1, -1], [-3, -1, 2], [-2, 1, 2]])

m.det()                    # Fraction(-1, 1)
m.rank()                   # 3
m.inverse()                # Matrix, exact
m.solve([8, -11, -3])      # [Fraction(2), Fraction(3), Fraction(-1)]
m.rref()                   # (reduced row echelon form, pivot columns)
m.nullspace()              # basis of {x : m x = 0}
m.solve_all(b)             # (particular solution, null-space basis) or None
m @ m.inverse() == Matrix.identity(3)      # True
m ** 5, m ** -2, m.transpose(), m + m, m - m, 3 * m
```

- Entries may be ints, `Fraction`s or strings such as `"3/4"` or `"0.1"`.
  **Floats are rejected** (`TypeError`): `Fraction(0.1)` is not one tenth, and the
  whole point is exactness. Booleans are rejected too.
- `det`, `inverse`, `**` need a square matrix; `inverse` of a singular matrix
  raises `ValueError`.
- `solve` sets free variables to 0 and raises `ValueError` if the system has no
  solution. `solve_all` returns `None` for an inconsistent system, otherwise a
  particular solution plus a null-space basis, so every solution is the
  particular one plus a combination of the basis.
- Operations never change the matrix they are called on.
- `str(m)` right-aligns columns; `repr(m)` can be passed back to `eval`.

## CLI usage

```
fracmatrix.py {show,rank,det,inverse,rref,solve,nullspace} FILE [B]
```

`FILE` has one row per line, entries separated by spaces or commas (`#`
comments and blank lines are skipped; `-` reads stdin). Entries may be
fractions or decimals. `solve` takes the right-hand side as `B`, written like
`8,-11,-3`.

## Real example

```
$ cat sys.txt
2 1 -1
-3 -1 2
-2 1 2

$ python scripts/fracmatrix.py det sys.txt
-1
$ python scripts/fracmatrix.py inverse sys.txt
 4  3 -1
-2 -2  1
 5  4 -1
$ python scripts/fracmatrix.py solve sys.txt 8,-11,-3
x = 2 3 -1

$ printf '1 2 3\n2 4 7\n3 6 10\n' | python scripts/fracmatrix.py rref -
1 2 0
0 0 1
0 0 0
pivots: 0 2

$ printf '1 2 3\n2 4 6\n' | python scripts/fracmatrix.py solve - 1,2
x = 1 0 0
+ t * (-2 1 0)
+ t * (-3 0 1)
```

## Exit codes

- `0` - success.
- `1` - unreadable file, malformed or non-square input where square is needed,
  a singular matrix for `inverse`, or a system with no solution.
- `2` - usage error.

## Design notes

- **One elimination routine.** `rref` does Gauss-Jordan with row swaps and
  returns the pivot columns. Rank is the number of pivots, `inverse` reduces
  `[A | I]`, `solve` reduces `[A | b]`, and the null space is read off the free
  columns, so there is a single place for the logic to be wrong.
- **Determinant is separate.** It uses forward elimination only and tracks the
  sign of each row swap, which is cheaper than a full reduction. Dropping the
  sign flip makes five tests fail.
- **Pivoting is about zero, not size.** With exact arithmetic any non-zero pivot
  is as good as any other, so the first one found is used. The cost is that
  fractions can grow, which is fine at these sizes.
- **Inconsistency is a pivot in the last column.** When reducing `[A | b]`, a
  pivot in the `b` column means a row reads `0 = 1`.
- **Null-space vectors from the reduced form.** For a free column `f`, set
  `x_f = 1`, the other free variables 0, and each pivot variable to minus the
  matching entry of column `f`.

## Running the tests

```
python -I tests/test_fracmatrix.py
```

28 tests: construction and bad input, equality and `repr`, arithmetic, powers
(including Fibonacci through `[[1,1],[1,0]]^10` and negative exponents),
RREF normal form and idempotence, known determinants (including a Vandermonde),
the 8x8 Hilbert matrix with its all-integer inverse, and singular cases. The
reference comparisons are the interesting part: the determinant against the
Leibniz permutation sum, rank against the largest non-zero minor, `solve`
against Cramer's rule, `det(AB) = det(A) det(B)`, `det(A^T) = det(A)`, rank plus
nullity equal to the number of columns, null-space vectors really mapping to
zero, and consistency decided independently from the rank of the augmented
matrix. The CLI is covered for each command, stdin, CRLF, decimals and errors.
