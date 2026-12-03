import math
import os
import random
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from kdtree import KDTree  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "kdtree.py")


def d2(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b))


def brute_knn(pts, q, k):
    return sorted(((d2(p, q), p) for p in pts))[:k]


def brute_radius(pts, q, r):
    return sorted((d2(p, q), p) for p in pts if d2(p, q) <= r * r)


def brute_box(pts, lo, hi):
    return sorted(p for p in pts if all(l <= c <= h for l, c, h in zip(lo, p, hi)))


def rand_points(rng, n, dims, lo=0, hi=20, integer=True):
    if integer:
        return [tuple(rng.randint(lo, hi) for _ in range(dims)) for _ in range(n)]
    return [tuple(rng.uniform(lo, hi) for _ in range(dims)) for _ in range(n)]


class BasicTests(unittest.TestCase):
    PTS = [(2, 3), (5, 4), (9, 6), (4, 7), (8, 1), (7, 2)]

    def test_nearest(self):
        t = KDTree(self.PTS)
        point, dist = t.nearest((9, 2))
        self.assertEqual(point, (8, 1))
        self.assertAlmostEqual(dist, math.sqrt(2))
        self.assertEqual(t.nearest((2, 3)), ((2, 3), 0.0))  # exact hit

    def test_k_nearest_is_ordered_and_sized(self):
        t = KDTree(self.PTS)
        got = t.k_nearest((5, 5), 3)
        self.assertEqual([p for p, _ in got], [(5, 4), (4, 7), (7, 2)])
        self.assertEqual([round(d, 4) for _, d in got], [1.0, 2.2361, 3.6056])
        self.assertEqual(len(t.k_nearest((0, 0), 100)), 6)  # k larger than the tree
        self.assertEqual(t.k_nearest((0, 0), 0), [])

    def test_within_radius_includes_the_boundary(self):
        t = KDTree([(0, 0), (3, 4), (6, 8), (1, 1)])
        got = t.within_radius((0, 0), 5)
        self.assertEqual([p for p, _ in got], [(0, 0), (1, 1), (3, 4)])  # (3,4) is exactly 5 away
        self.assertEqual(t.within_radius((0, 0), 0), [((0, 0), 0.0)])

    def test_in_box_is_inclusive(self):
        t = KDTree(self.PTS)
        self.assertEqual(t.in_box((3, 1), (8, 5)), [(5, 4), (7, 2), (8, 1)])
        self.assertEqual(t.in_box((5, 4), (5, 4)), [(5, 4)])
        self.assertEqual(t.in_box((100, 100), (200, 200)), [])
        self.assertEqual(t.in_box((5, 5), (3, 3)), [])  # an inverted box is empty

    def test_len_points_and_height(self):
        t = KDTree(self.PTS)
        self.assertEqual(len(t), 6)
        self.assertEqual(sorted(t.points()), sorted(self.PTS))
        self.assertEqual(t.height(), 3)  # 6 points balance into 3 levels

    def test_one_dimensional_and_high_dimensional(self):
        t = KDTree([(5,), (1,), (9,), (3,)])
        self.assertEqual(t.nearest((4,))[0] in {(3,), (5,)}, True)
        self.assertEqual(t.in_box((2,), (6,)), [(3,), (5,)])
        t5 = KDTree([(1, 2, 3, 4, 5), (5, 4, 3, 2, 1)])
        self.assertEqual(t5.nearest((1, 2, 3, 4, 4))[0], (1, 2, 3, 4, 5))

    def test_input_is_not_mutated_and_lists_work(self):
        pts = [[3, 1], [1, 2], [2, 3]]
        copy = [list(p) for p in pts]
        t = KDTree(pts)
        self.assertEqual(pts, copy)
        self.assertEqual(t.nearest([1, 2])[0], (1, 2))  # points come back as tuples

    def test_duplicates_are_kept(self):
        t = KDTree([(1, 1), (1, 1), (1, 1), (5, 5)])
        self.assertEqual(len(t), 4)
        self.assertEqual(len(t.within_radius((1, 1), 0)), 3)
        self.assertEqual(len(t.k_nearest((1, 1), 3)), 3)
        self.assertEqual(len(t.in_box((1, 1), (1, 1))), 3)


class ErrorTests(unittest.TestCase):
    def test_empty_tree(self):
        t = KDTree()
        self.assertEqual((len(t), t.height(), t.points()), (0, 0, []))
        with self.assertRaises(ValueError):
            t.nearest((0, 0))
        self.assertEqual(t.k_nearest((0, 0), 3), [])
        self.assertEqual(t.within_radius((0, 0), 5), [])
        self.assertEqual(t.in_box((0, 0), (1, 1)), [])

    def test_bad_points(self):
        for bad in ([(1, 2), (1,)], [()], ["ab"], [(1, "x")], [(1, None)], [(True, 2)], [(float("nan"), 1)], [(float("inf"), 1)], [5]):
            with self.assertRaises((ValueError, TypeError), msg=bad):
                KDTree(bad)

    def test_bad_queries(self):
        t = KDTree([(1, 2), (3, 4)])
        with self.assertRaises(ValueError):
            t.nearest((1, 2, 3))
        with self.assertRaises(ValueError):
            t.k_nearest((1, 2), -1)
        for bad_k in (1.5, "2", True, None):
            with self.assertRaises(ValueError):
                t.k_nearest((1, 2), bad_k)
        for bad_r in (-1, float("nan"), "3", True):
            with self.assertRaises(ValueError):
                t.within_radius((1, 2), bad_r)
        with self.assertRaises(ValueError):
            t.in_box((0, 0), (1,))


class InsertTests(unittest.TestCase):
    def test_insert_into_empty_and_existing(self):
        t = KDTree()
        for p in [(5, 5), (1, 1), (9, 9), (5, 1)]:
            t.insert(p)
        self.assertEqual(len(t), 4)
        self.assertEqual(t.nearest((8, 8))[0], (9, 9))
        with self.assertRaises(ValueError):
            t.insert((1, 2, 3))

    def test_inserts_agree_with_brute_force(self):
        rng = random.Random(1)
        for _ in range(60):
            dims = rng.randint(1, 4)
            base = rand_points(rng, rng.randint(0, 30), dims, 0, 8)
            extra = rand_points(rng, rng.randint(1, 30), dims, 0, 8)
            t = KDTree(base)
            for p in extra:
                t.insert(p)
            pts = base + extra
            q = tuple(rng.randint(-2, 10) for _ in range(dims))
            self.assertEqual([round(d * d, 6) for _, d in t.k_nearest(q, 5)], [round(d, 6) for d, _ in brute_knn(pts, q, 5)])
            lo = tuple(rng.randint(0, 4) for _ in range(dims))
            hi = tuple(c + rng.randint(0, 5) for c in lo)
            self.assertEqual(t.in_box(lo, hi), brute_box(pts, lo, hi))

    def test_a_sorted_insert_sequence_still_answers_correctly(self):
        t = KDTree()
        pts = [(i, i) for i in range(400)]  # the worst case: a long chain
        for p in pts:
            t.insert(p)
        self.assertEqual(t.height(), 400)  # and height() doesn't recurse
        self.assertEqual(t.nearest((200.4, 200.4))[0], (200, 200))


class AgainstBruteForce(unittest.TestCase):
    def check(self, rng, pts, dims, trials):
        t = KDTree(pts)
        for _ in range(trials):
            q = tuple(rng.uniform(-3, 23) if rng.random() < 0.5 else rng.randint(-3, 23) for _ in range(dims))
            for k in (1, 2, 5, len(pts) + 3):
                got = t.k_nearest(q, k)
                want = brute_knn(pts, q, k)
                self.assertEqual(len(got), len(want))
                # Distances must match exactly; the points may differ only among exact ties.
                for (p, dist), (wd2, wp) in zip(got, want):
                    self.assertAlmostEqual(dist * dist, wd2, places=6)
                    self.assertAlmostEqual(d2(p, q), wd2, places=6)
            r = rng.uniform(0, 12)
            self.assertEqual(
                [round(dd * dd, 6) for _, dd in t.within_radius(q, r)],
                [round(w, 6) for w, _ in brute_radius(pts, q, r)],
            )
            self.assertEqual(sorted(p for p, _ in t.within_radius(q, r)), sorted(p for _, p in brute_radius(pts, q, r)))
            lo = tuple(rng.randint(0, 12) for _ in range(dims))
            hi = tuple(c + rng.randint(0, 10) for c in lo)
            self.assertEqual(t.in_box(lo, hi), brute_box(pts, lo, hi))

    def test_integer_points_with_many_ties_and_duplicates(self):
        rng = random.Random(2)
        for dims in (1, 2, 3, 4):
            for _ in range(25):
                pts = rand_points(rng, rng.randint(1, 60), dims, 0, 6)  # tiny range: lots of ties
                self.check(rng, pts, dims, 6)

    def test_float_points(self):
        rng = random.Random(3)
        for dims in (2, 3, 5):
            for _ in range(15):
                pts = rand_points(rng, rng.randint(1, 120), dims, 0, 20, integer=False)
                self.check(rng, pts, dims, 6)

    def test_points_on_a_line_and_all_equal(self):
        rng = random.Random(4)
        self.check(rng, [(i, 5) for i in range(40)], 2, 20)
        self.check(rng, [(5, 5)] * 20, 2, 10)

    def test_negative_coordinates(self):
        rng = random.Random(5)
        pts = [(rng.randint(-50, 50), rng.randint(-50, 50)) for _ in range(200)]
        t = KDTree(pts)
        for _ in range(100):
            q = (rng.randint(-60, 60), rng.randint(-60, 60))
            self.assertAlmostEqual(t.nearest(q)[1] ** 2, brute_knn(pts, q, 1)[0][0], places=6)


class ScaleTests(unittest.TestCase):
    def test_a_balanced_tree_and_pruned_queries_on_20000_points(self):
        rng = random.Random(6)
        pts = rand_points(rng, 20000, 3, 0, 1000, integer=False)
        t = KDTree(pts)
        self.assertLessEqual(t.height(), 16)  # ceil(log2(20001)) = 15, plus a little for ties
        for _ in range(20):
            q = tuple(rng.uniform(0, 1000) for _ in range(3))
            self.assertAlmostEqual(t.nearest(q)[1] ** 2, brute_knn(pts, q, 1)[0][0], places=6)


class CliTests(unittest.TestCase):
    def run_cli(self, *args, input=b""):
        r = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=input, capture_output=True)
        return r.returncode, r.stdout.decode().replace("\r\n", "\n"), r.stderr.decode()

    def with_file(self, text, fn):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "pts.txt")
            with open(path, "w", newline="") as f:
                f.write(text)
            return fn(path)

    DATA = "# x,y\n2,3\n5,4\n9,6\n4,7\n8,1\n7,2\n"

    def test_nearest_and_knn(self):
        self.assertEqual(self.with_file(self.DATA, lambda p: self.run_cli("nearest", p, "9,2")), (0, "8,1\t1.41421\n", ""))
        code, out, _ = self.with_file(self.DATA, lambda p: self.run_cli("knn", p, "2", "5,5"))
        self.assertEqual((code, out), (0, "5,4\t1\n4,7\t2.23607\n"))

    def test_radius_and_box(self):
        out = self.with_file(self.DATA, lambda p: self.run_cli("radius", p, "3", "5,5"))
        self.assertEqual(out, (0, "5,4\t1\n4,7\t2.23607\n", ""))
        out = self.with_file(self.DATA, lambda p: self.run_cli("box", p, "3,1", "8,5"))
        self.assertEqual(out, (0, "5,4\n7,2\n8,1\n", ""))

    def test_no_results_is_still_success(self):
        out = self.with_file(self.DATA, lambda p: self.run_cli("radius", p, "0.1", "100,100"))
        self.assertEqual(out, (0, "", ""))

    def test_negative_coordinates_need_a_double_dash(self):
        out = self.with_file("1,1\n-2,3\n", lambda p: self.run_cli("nearest", p, "--", "-1,2"))
        self.assertEqual(out, (0, "-2,3\t1.41421\n", ""))

    def test_stdin_and_crlf(self):
        self.assertEqual(self.run_cli("nearest", "-", "0,0", input=b"1,1\r\n5,5\r\n"), (0, "1,1\t1.41421\n", ""))

    def test_errors(self):
        code, _, err = self.with_file("1,2\n3,x\n", lambda p: self.run_cli("nearest", p, "0,0"))
        self.assertEqual(code, 1)
        self.assertIn("not a point", err)
        code, _, err = self.with_file("1,2\n3,4,5\n", lambda p: self.run_cli("nearest", p, "0,0"))
        self.assertEqual(code, 1)
        self.assertIn("expected 2 coordinates", err)
        self.assertEqual(self.with_file("1,2\n", lambda p: self.run_cli("nearest", p, "0,0,0"))[0], 1)
        self.assertEqual(self.with_file("", lambda p: self.run_cli("nearest", p, "0,0"))[0], 1)  # empty tree
        self.assertEqual(self.run_cli("nearest", "no-such-file", "0,0")[0], 1)
        self.assertEqual(self.with_file("nan,1\n", lambda p: self.run_cli("nearest", p, "0,0"))[0], 1)
        self.assertEqual(self.run_cli()[0], 2)
        self.assertEqual(self.run_cli("knn", "f", "two", "0,0")[0], 2)


if __name__ == "__main__":
    unittest.main()
