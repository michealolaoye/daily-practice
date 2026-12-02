import os
import random
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from fenwick import Fenwick, RangeFenwick, ScriptError, run_script  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "fenwick.py")


class FenwickBasics(unittest.TestCase):
    def test_prefix_and_range_sums(self):
        f = Fenwick([3, 1, 4, 1, 5, 9, 2, 6])
        self.assertEqual([f.prefix(i) for i in range(8)], [3, 4, 8, 9, 14, 23, 25, 31])
        self.assertEqual(f.range_sum(2, 5), 4 + 1 + 5 + 9)
        self.assertEqual(f.range_sum(0, 7), 31)
        self.assertEqual(f.range_sum(3, 3), 1)
        self.assertEqual(f.total(), 31)

    def test_empty_and_reversed_ranges_are_zero(self):
        f = Fenwick([1, 2, 3])
        self.assertEqual(f.range_sum(2, 1), 0)
        self.assertEqual(f.prefix(-1), 0)
        e = Fenwick([])
        self.assertEqual((len(e), e.total()), (0, 0))
        self.assertEqual(e.lower_bound(1), 0)

    def test_add_and_set(self):
        f = Fenwick([1, 1, 1, 1])
        f.add(2, 5)
        self.assertEqual(f.to_list(), [1, 1, 6, 1])
        f.set(0, -3)
        self.assertEqual(f.to_list(), [-3, 1, 6, 1])
        self.assertEqual(f.get(2), 6)

    def test_bad_indices(self):
        f = Fenwick([1, 2, 3])
        for bad in (-2, 3, 100):
            with self.assertRaises(IndexError):
                f.prefix(bad)
            with self.assertRaises(IndexError):
                f.add(bad, 1)
        with self.assertRaises(IndexError):
            f.range_sum(0, 3)
        with self.assertRaises(IndexError):
            f.range_sum(-1, 1)
        for bad in (1.5, "1", None, True):
            with self.assertRaises(TypeError):
                f.add(bad, 1)

    def test_negative_index_is_not_python_style_wraparound(self):
        with self.assertRaises(IndexError):
            Fenwick([1, 2, 3]).add(-1, 5)

    def test_build_matches_repeated_adds(self):
        rng = random.Random(1)
        for n in list(range(0, 40)) + [63, 64, 65, 127, 128, 129]:
            vals = [rng.randint(-50, 50) for _ in range(n)]
            built = Fenwick(vals)
            slow = Fenwick([0] * n)
            for i, v in enumerate(vals):
                slow.add(i, v)
            self.assertEqual(built._tree, slow._tree, n)

    def test_floats_and_big_ints(self):
        f = Fenwick([0.5, 0.25, 2 ** 70])
        self.assertEqual(f.prefix(2), 0.75 + 2 ** 70)


class LowerBound(unittest.TestCase):
    def test_examples(self):
        f = Fenwick([1, 2, 3, 4])  # prefixes 1 3 6 10
        self.assertEqual([f.lower_bound(t) for t in (0, 1, 2, 3, 4, 6, 7, 10, 11)], [0, 0, 1, 1, 2, 2, 3, 3, 4])

    def test_zeros_resolve_to_the_first_index_that_reaches_it(self):
        f = Fenwick([0, 0, 5, 0, 0, 3])
        self.assertEqual([f.lower_bound(t) for t in (1, 5, 6, 8, 9)], [2, 2, 5, 5, 6])

    def test_against_bisect_for_every_size_and_target(self):
        rng = random.Random(2)
        for n in list(range(1, 40)) + [63, 64, 65, 100, 128, 129]:
            vals = [rng.choice([0, 0, 1, 2, 7]) for _ in range(n)]
            f = Fenwick(vals)
            prefixes = [sum(vals[: i + 1]) for i in range(n)]
            for target in range(-1, sum(vals) + 3):
                want = next((i for i, p in enumerate(prefixes) if p >= target), n) if target > 0 else 0
                self.assertEqual(f.lower_bound(target), want, (n, target, vals))


class AgainstNaive(unittest.TestCase):
    def test_random_operations_match_a_plain_list(self):
        rng = random.Random(3)
        for _ in range(300):
            n = rng.randint(1, 60)
            ref = [rng.randint(-20, 20) for _ in range(n)]
            f = Fenwick(ref)
            for _ in range(60):
                op = rng.choice(["add", "set", "sum", "prefix"])
                if op == "add":
                    i, d = rng.randrange(n), rng.randint(-9, 9)
                    f.add(i, d)
                    ref[i] += d
                elif op == "set":
                    i, v = rng.randrange(n), rng.randint(-9, 9)
                    f.set(i, v)
                    ref[i] = v
                elif op == "sum":
                    a, b = sorted((rng.randrange(n), rng.randrange(n)))
                    self.assertEqual(f.range_sum(a, b), sum(ref[a : b + 1]))
                else:
                    i = rng.randrange(n)
                    self.assertEqual(f.prefix(i), sum(ref[: i + 1]))
            self.assertEqual(f.to_list(), ref)


class RangeFenwickTests(unittest.TestCase):
    def test_example(self):
        r = RangeFenwick([1, 2, 3, 4])
        r.range_add(1, 3, 10)
        self.assertEqual([r.get(i) for i in range(4)], [1, 12, 13, 14])
        self.assertEqual(r.range_sum(0, 3), 40)
        self.assertEqual(r.range_sum(1, 2), 25)

    def test_updates_that_touch_the_last_element(self):
        r = RangeFenwick([0] * 5)
        r.range_add(4, 4, 7)
        r.range_add(0, 4, 1)
        self.assertEqual([r.get(i) for i in range(5)], [1, 1, 1, 1, 8])

    def test_empty_and_single_element(self):
        e = RangeFenwick([])
        self.assertEqual(len(e), 0)
        s = RangeFenwick([5])
        s.range_add(0, 0, -2)
        self.assertEqual(s.range_sum(0, 0), 3)
        s.range_add(1, 0, 99)  # reversed range does nothing
        self.assertEqual(s.range_sum(0, 0), 3)

    def test_bad_ranges(self):
        r = RangeFenwick([1, 2, 3])
        with self.assertRaises(IndexError):
            r.range_add(0, 3, 1)
        with self.assertRaises(IndexError):
            r.range_sum(-1, 2)
        self.assertEqual(r.range_sum(2, 1), 0)

    def test_random_operations_match_a_plain_list(self):
        rng = random.Random(4)
        for _ in range(300):
            n = rng.randint(1, 50)
            ref = [rng.randint(-20, 20) for _ in range(n)]
            r = RangeFenwick(ref)
            for _ in range(50):
                a, b = sorted((rng.randrange(n), rng.randrange(n)))
                if rng.random() < 0.5:
                    d = rng.randint(-9, 9)
                    r.range_add(a, b, d)
                    for i in range(a, b + 1):
                        ref[i] += d
                else:
                    self.assertEqual(r.range_sum(a, b), sum(ref[a : b + 1]), (n, a, b))
            self.assertEqual([r.get(i) for i in range(n)], ref)


class ScriptTests(unittest.TestCase):
    def test_run_script(self):
        text = "# demo\n1 2 3 4\n\nprefix 2\nsum 1 3\nadd 0 10\nsum 0 3\nset 3 0\nprefix 3\nfind 13\nfind 99\n"
        self.assertEqual(run_script(text), ["6", "9", "20", "16", "1", "4"])

    def test_script_errors_name_the_line(self):
        cases = [
            ("", "empty script"),
            ("# only a comment\n", "empty script"),
            ("1 2 x\n", "line 1: initial values"),
            ("1 2\nfly 1\n", "line 2: unknown command 'fly'"),
            ("1 2\nsum 1\n", "line 2: sum takes 2"),
            ("1 2\n\nadd a 1\n", "line 3: arguments must be integers"),
            ("1 2\nprefix 5\n", "line 2: index 5 out of range"),
            ("1 2\nsum 0 2\n", "line 2: index 2 out of range"),
        ]
        for text, want in cases:
            with self.assertRaises(ScriptError) as ctx:
                run_script(text)
            self.assertIn(want, str(ctx.exception), text)

    def test_crlf_scripts(self):
        self.assertEqual(run_script("1 2 3\r\nsum 0 2\r\n"), ["6"])


class CliTests(unittest.TestCase):
    def run_cli(self, *args, input=b""):
        r = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=input, capture_output=True)
        return r.returncode, r.stdout.decode().replace("\r\n", "\n"), r.stderr.decode()

    def test_stdin(self):
        self.assertEqual(self.run_cli(input=b"5 5 5\nsum 0 1\nfind 11\n"), (0, "10\n2\n", ""))

    def test_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "s.txt")
            with open(p, "w") as f:
                f.write("2 4 6\nprefix 1\n")
            self.assertEqual(self.run_cli(p), (0, "6\n", ""))

    def test_script_error_exits_1_with_no_partial_output(self):
        code, out, err = self.run_cli(input=b"1 2 3\nsum 0 1\nbogus\n")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("line 3", err)

    def test_missing_file_exits_1(self):
        code, _, err = self.run_cli("no-such-file")
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("fenwick: "))

    def test_unknown_option_exits_2(self):
        self.assertEqual(self.run_cli("--nope")[0], 2)


if __name__ == "__main__":
    unittest.main()
