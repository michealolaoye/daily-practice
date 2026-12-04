import itertools
import os
import random
import subprocess
import sys
import unittest
from fractions import Fraction as F

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "fracmatrix.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from fracmatrix import Matrix, read_matrix  # noqa: E402


def run(*args, stdin=None):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=stdin, capture_output=True)
    return p.returncode, p.stdout.decode().replace("\r\n", "\n"), p.stderr.decode()


def rand_matrix(rng, r, c, lo=-4, hi=4):
    return Matrix([[rng.randint(lo, hi) for _ in range(c)] for _ in range(r)])


def sign(perm):
    s, seen = 1, [False] * len(perm)
    for i in range(len(perm)):
        if not seen[i]:
            j, length = i, 0
            while not seen[j]:
                seen[j] = True
                j = perm[j]
                length += 1
            if length % 2 == 0:
                s = -s
    return s


def leibniz(m):
    n = m.n_rows
    total = F(0)
    for perm in itertools.permutations(range(n)):
        term = F(sign(perm))
        for i in range(n):
            term *= m.rows[i][perm[i]]
        total += term
    return total


def minor(m, rows, cols):
    return leibniz(Matrix([[m.rows[i][j] for j in cols] for i in rows]))


def brute_rank(m):
    for k in range(min(m.shape), 0, -1):
        for rows in itertools.combinations(range(m.n_rows), k):
            for cols in itertools.combinations(range(m.n_cols), k):
                if minor(m, rows, cols) != 0:
                    return k
    return 0


def times(m, v):
    return [sum(a * b for a, b in zip(r, v)) for r in m.rows]


class BasicsTest(unittest.TestCase):
    def test_construction(self):
        m = Matrix([[1, "1/2"], [F(3, 4), "-2"]])
        self.assertEqual(m.shape, (2, 2))
        self.assertEqual(m.rows[0][1], F(1, 2))
        self.assertEqual(Matrix.identity(2), Matrix([[1, 0], [0, 1]]))

    def test_bad_construction(self):
        for bad in ([], [[]], [[1, 2], [3]]):
            with self.assertRaises(ValueError):
                Matrix(bad)
        with self.assertRaises(TypeError):
            Matrix([[1.5]])  # floats are inexact
        with self.assertRaises(TypeError):
            Matrix([[True]])
        with self.assertRaises(ValueError):
            Matrix([["abc"]])
        with self.assertRaises(ValueError):
            Matrix([["1/0"]])
        with self.assertRaises(ValueError):
            Matrix.identity(0)

    def test_equality_hash_and_repr(self):
        a, b = Matrix([[1, 2], [3, 4]]), Matrix([["1", "4/2"], [F(6, 2), 4]])
        self.assertEqual(a, b)
        self.assertEqual(hash(a), hash(b))
        self.assertNotEqual(a, Matrix([[1, 2], [3, 5]]))
        self.assertNotEqual(a, [[1, 2], [3, 4]])
        self.assertEqual(eval(repr(a)), a)
        self.assertEqual(str(Matrix([[1, "1/2"], [-10, 3]])), "  1 1/2\n-10   3")

    def test_arithmetic(self):
        a, b = Matrix([[1, 2], [3, 4]]), Matrix([[0, 1], [1, 0]])
        self.assertEqual(a + b, Matrix([[1, 3], [4, 4]]))
        self.assertEqual(a - b, Matrix([[1, 1], [2, 4]]))
        self.assertEqual(-a, Matrix([[-1, -2], [-3, -4]]))
        self.assertEqual(a @ b, Matrix([[2, 1], [4, 3]]))
        self.assertEqual(a * b, a @ b)
        self.assertEqual(a * "1/2", Matrix([["1/2", 1], ["3/2", 2]]))
        self.assertEqual(2 * a, a + a)
        self.assertEqual(a.transpose(), Matrix([[1, 3], [2, 4]]))
        self.assertEqual(Matrix([[1, 2, 3]]).transpose().shape, (3, 1))
        with self.assertRaises(ValueError):
            a + Matrix([[1, 2, 3]])
        with self.assertRaises(ValueError):
            a @ Matrix([[1, 2, 3]])
        with self.assertRaises(TypeError):
            a + 1

    def test_power(self):
        a = Matrix([[1, 1], [1, 0]])
        self.assertEqual(a ** 0, Matrix.identity(2))
        self.assertEqual(a ** 10, Matrix([[89, 55], [55, 34]]))  # Fibonacci
        self.assertEqual(a ** -1, a.inverse())
        self.assertEqual((a ** 5) @ (a ** -5), Matrix.identity(2))
        with self.assertRaises(ValueError):
            Matrix([[1, 2, 3]]) ** 2
        with self.assertRaises(ValueError):
            Matrix([[1, 1], [1, 1]]) ** -1


class EliminationTest(unittest.TestCase):
    def test_textbook_system(self):
        m = Matrix([[2, 1, -1], [-3, -1, 2], [-2, 1, 2]])
        self.assertEqual(m.solve([8, -11, -3]), [2, 3, -1])
        self.assertEqual(m.det(), -1)
        self.assertEqual(m.rank(), 3)
        self.assertEqual(m.inverse(), Matrix([[4, 3, -1], [-2, -2, 1], [5, 4, -1]]))

    def test_rref_example(self):
        m = Matrix([[1, 2, 3], [2, 4, 7], [3, 6, 10]])
        reduced, pivots = m.rref()
        self.assertEqual(pivots, [0, 2])
        self.assertEqual(reduced, Matrix([[1, 2, 0], [0, 0, 1], [0, 0, 0]]))

    def test_rref_does_not_change_the_original(self):
        m = Matrix([[1, 2], [3, 4]])
        before = m.copy()
        m.rref(), m.det(), m.inverse(), m.rank()
        self.assertEqual(m, before)

    def test_rref_is_idempotent_and_in_normal_form(self):
        rng = random.Random(3)
        for _ in range(200):
            m = rand_matrix(rng, rng.randint(1, 5), rng.randint(1, 5), -3, 3)
            reduced, pivots = m.rref()
            again, pivots2 = reduced.rref()
            self.assertEqual(again, reduced)
            self.assertEqual(pivots, pivots2)
            for r, p in enumerate(pivots):
                self.assertEqual(reduced.rows[r][p], 1)
                for i in range(reduced.n_rows):
                    if i != r:
                        self.assertEqual(reduced.rows[i][p], 0)
            for r in range(len(pivots), reduced.n_rows):
                self.assertTrue(all(x == 0 for x in reduced.rows[r]))

    def test_known_determinants(self):
        self.assertEqual(Matrix([[5]]).det(), 5)
        self.assertEqual(Matrix([[1, 2], [3, 4]]).det(), -2)
        self.assertEqual(Matrix([[0, 1], [1, 0]]).det(), -1)  # needs a row swap
        self.assertEqual(Matrix([[1, 2], [2, 4]]).det(), 0)
        self.assertEqual(Matrix([[0, 0], [0, 0]]).det(), 0)
        # Vandermonde: product of (x_j - x_i)
        xs = [F(1), F(2), F(5), F(-3)]
        v = Matrix([[x ** k for k in range(4)] for x in xs])
        expect = F(1)
        for i in range(4):
            for j in range(i + 1, 4):
                expect *= xs[j] - xs[i]
        self.assertEqual(v.det(), expect)
        with self.assertRaises(ValueError):
            Matrix([[1, 2, 3]]).det()

    def test_hilbert_matrix_is_exact(self):
        n = 8
        h = Matrix([[F(1, i + j + 1) for j in range(n)] for i in range(n)])
        inv = h.inverse()
        self.assertEqual(h @ inv, Matrix.identity(n))
        self.assertTrue(all(x.denominator == 1 for r in inv.rows for x in r))  # the inverse is all integers
        self.assertEqual(inv.rows[0][0], 64)
        self.assertEqual(inv.rows[0][1], -2016)  # -n^2 (n^2 - 1) / 2 for n = 8

    def test_singular_matrices(self):
        for m in (Matrix([[1, 2], [2, 4]]), Matrix([[0]]), Matrix([[1, 0, 0], [0, 0, 0], [0, 0, 1]])):
            with self.assertRaises(ValueError):
                m.inverse()
        with self.assertRaises(ValueError):
            Matrix([[1, 2, 3], [4, 5, 6]]).inverse()


class ReferenceTest(unittest.TestCase):
    def test_det_matches_leibniz(self):
        rng = random.Random(1)
        for _ in range(300):
            n = rng.randint(1, 5)
            m = rand_matrix(rng, n, n, -3, 3)
            self.assertEqual(m.det(), leibniz(m), repr(m))

    def test_det_with_fractions(self):
        rng = random.Random(2)
        for _ in range(100):
            n = rng.randint(1, 4)
            m = Matrix([[F(rng.randint(-5, 5), rng.randint(1, 6)) for _ in range(n)] for _ in range(n)])
            self.assertEqual(m.det(), leibniz(m))

    def test_rank_matches_largest_nonzero_minor(self):
        rng = random.Random(4)
        for _ in range(300):
            r, c = rng.randint(1, 4), rng.randint(1, 4)
            m = rand_matrix(rng, r, c, -1, 1)  # small range makes rank-deficient matrices common
            self.assertEqual(m.rank(), brute_rank(m), repr(m))

    def test_det_identities(self):
        rng = random.Random(5)
        for _ in range(100):
            n = rng.randint(1, 5)
            a, b = rand_matrix(rng, n, n), rand_matrix(rng, n, n)
            self.assertEqual((a @ b).det(), a.det() * b.det())
            self.assertEqual(a.transpose().det(), a.det())
            k = rng.randint(-3, 3)
            self.assertEqual((a * k).det(), F(k) ** n * a.det())

    def test_inverse_is_two_sided_and_matches_the_singular_test(self):
        rng = random.Random(6)
        inv_count = sing_count = 0
        for _ in range(300):
            n = rng.randint(1, 5)
            m = rand_matrix(rng, n, n, -2, 2)
            if m.det() == 0:
                sing_count += 1
                with self.assertRaises(ValueError):
                    m.inverse()
            else:
                inv_count += 1
                inv = m.inverse()
                self.assertEqual(m @ inv, Matrix.identity(n))
                self.assertEqual(inv @ m, Matrix.identity(n))
                self.assertEqual(inv.inverse(), m)
        self.assertGreater(inv_count, 50)
        self.assertGreater(sing_count, 20)

    def test_solve_matches_cramers_rule(self):
        rng = random.Random(7)
        done = 0
        for _ in range(300):
            n = rng.randint(1, 4)
            m = rand_matrix(rng, n, n)
            d = m.det()
            if d == 0:
                continue
            b = [rng.randint(-5, 5) for _ in range(n)]
            expect = []
            for j in range(n):
                cols = [[b[i] if k == j else m.rows[i][k] for k in range(n)] for i in range(n)]
                expect.append(Matrix(cols).det() / d)
            self.assertEqual(m.solve(b), expect)
            done += 1
        self.assertGreater(done, 100)

    def test_rank_nullity_and_nullspace_vectors(self):
        rng = random.Random(8)
        for _ in range(300):
            r, c = rng.randint(1, 5), rng.randint(1, 5)
            m = rand_matrix(rng, r, c, -1, 1)
            null = m.nullspace()
            self.assertEqual(m.rank() + len(null), c)
            for v in null:
                self.assertEqual(len(v), c)
                self.assertTrue(all(x == 0 for x in times(m, v)), repr(m))
            # The basis must be independent.
            if null:
                self.assertEqual(Matrix(null).rank(), len(null))

    def test_solve_all_consistent_and_inconsistent(self):
        rng = random.Random(9)
        consistent = inconsistent = 0
        for _ in range(400):
            r, c = rng.randint(1, 4), rng.randint(1, 4)
            m = rand_matrix(rng, r, c, -2, 2)
            if rng.random() < 0.5:
                x0 = [rng.randint(-3, 3) for _ in range(c)]
                b = times(m, x0)
            else:
                b = [rng.randint(-3, 3) for _ in range(r)]
            augmented_rank = Matrix([row + [bi] for row, bi in zip(m.rows, b)]).rank()
            found = m.solve_all(b)
            if augmented_rank > m.rank():
                inconsistent += 1
                self.assertIsNone(found)
                with self.assertRaises(ValueError):
                    m.solve(b)
            else:
                consistent += 1
                x, null = found
                self.assertEqual(times(m, x), [F(v) for v in b])
                for v in null:  # particular + any null-space combination still solves it
                    shifted = [a + 7 * c2 for a, c2 in zip(x, v)]
                    self.assertEqual(times(m, shifted), [F(v2) for v2 in b])
        self.assertGreater(consistent, 100)
        self.assertGreater(inconsistent, 30)

    def test_bad_rhs(self):
        with self.assertRaises(ValueError):
            Matrix([[1, 2], [3, 4]]).solve([1, 2, 3])


class CliTest(unittest.TestCase):
    M = "# a matrix\n2 1 -1\n-3 -1 2\n-2 1 2\n"

    def test_ops(self):
        self.assertEqual(run("rank", "-", stdin=self.M.encode())[1], "3\n")
        self.assertEqual(run("det", "-", stdin=self.M.encode())[1], "-1\n")
        self.assertEqual(run("inverse", "-", stdin=self.M.encode())[1], " 4  3 -1\n-2 -2  1\n 5  4 -1\n")
        self.assertEqual(run("show", "-", stdin=self.M.encode())[1], " 2  1 -1\n-3 -1  2\n-2  1  2\n")

    def test_commas_fractions_and_crlf(self):
        code, out, _ = run("det", "-", stdin=b"1/2, 1\r\n0, 4\r\n")
        self.assertEqual((code, out), (0, "2\n"))

    def test_solve(self):
        code, out, _ = run("solve", "-", "8,-11,-3", stdin=self.M.encode())
        self.assertEqual((code, out), (0, "x = 2 3 -1\n"))
        code, out, _ = run("solve", "-", "1,2", stdin=b"1 2 3\n2 4 6\n")
        self.assertEqual(code, 0)
        self.assertEqual(out, "x = 1 0 0\n+ t * (-2 1 0)\n+ t * (-3 0 1)\n")
        code, _, err = run("solve", "-", "1,3", stdin=b"1 2 3\n2 4 6\n")
        self.assertEqual(code, 1)
        self.assertIn("no solution", err)

    def test_rref_and_nullspace(self):
        code, out, _ = run("rref", "-", stdin=b"1 2 3\n2 4 7\n3 6 10\n")
        self.assertEqual(out, "1 2 0\n0 0 1\n0 0 0\npivots: 0 2\n")
        self.assertEqual(run("nullspace", "-", stdin=b"1 2 3\n2 4 7\n3 6 10\n")[1], "-2 1 0\n")
        self.assertEqual(run("nullspace", "-", stdin=b"1 0\n0 1\n")[1], "trivial (only the zero vector)\n")

    def test_errors(self):
        code, _, err = run("inverse", "-", stdin=b"1 2\n2 4\n")
        self.assertEqual(code, 1)
        self.assertIn("singular", err)
        self.assertEqual(run("det", "-", stdin=b"1 2\n3\n")[0], 1)
        self.assertEqual(run("det", "-", stdin=b"1 x\n3 4\n")[0], 1)
        self.assertEqual(run("det", "-", stdin=b"1.5 2\n3 4\n")[0], 0)  # decimals parse exactly via Fraction
        self.assertEqual(run("det", "-", stdin=b"1 2 3\n4 5 6\n")[0], 1)  # not square
        self.assertEqual(run("det", "-", stdin=b"\n# nothing\n")[0], 1)
        self.assertEqual(run("det", "-", stdin=b"\xff\xfe\n")[0], 1)
        self.assertEqual(run("det", os.path.join(HERE, "no-such-file"))[0], 1)
        self.assertEqual(run("solve", "-", stdin=b"1\n")[0], 2)
        self.assertEqual(run("det", "-", "1", stdin=b"1\n")[0], 2)
        self.assertEqual(run("bogus", "-")[0], 2)

    def test_decimal_entries_are_exact(self):
        self.assertEqual(run("det", "-", stdin=b"0.1 0\n0 0.3\n")[1], "3/100\n")

    def test_read_matrix_helper(self):
        self.assertEqual(read_matrix("1 2 # tail\n\n3,4\n"), Matrix([[1, 2], [3, 4]]))


if __name__ == "__main__":
    unittest.main()
