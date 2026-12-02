import os
import random
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import bktree  # noqa: E402
from bktree import BKTree, levenshtein  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "bktree.py")


def full_matrix(a, b):
    """The textbook full table, written separately from the two-row version."""
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
    return d[-1][-1]


def random_word(rng, alphabet="abcd", max_len=7):
    return "".join(rng.choice(alphabet) for _ in range(rng.randint(0, max_len)))


class DistanceTests(unittest.TestCase):
    def test_known_values(self):
        cases = [
            ("kitten", "sitting", 3),
            ("flaw", "lawn", 2),
            ("", "", 0),
            ("", "abc", 3),
            ("abc", "", 3),
            ("same", "same", 0),
            ("a", "b", 1),
            ("ab", "ba", 2),  # no transposition shortcut in plain Levenshtein
            ("intention", "execution", 5),
        ]
        for a, b, want in cases:
            self.assertEqual(levenshtein(a, b), want, (a, b))

    def test_unicode_counts_code_points(self):
        self.assertEqual(levenshtein("café", "cafe"), 1)
        self.assertEqual(levenshtein("日本語", "日本"), 1)

    def test_matches_the_full_matrix_and_is_a_metric(self):
        rng = random.Random(7)
        words = [random_word(rng) for _ in range(40)]
        for a in words:
            for b in words:
                d = levenshtein(a, b)
                self.assertEqual(d, full_matrix(a, b))
                self.assertEqual(d, levenshtein(b, a))
                self.assertEqual(d == 0, a == b)
        for _ in range(500):
            a, b, c = rng.choice(words), rng.choice(words), rng.choice(words)
            self.assertLessEqual(levenshtein(a, c), levenshtein(a, b) + levenshtein(b, c))


class TreeTests(unittest.TestCase):
    def test_add_and_size(self):
        t = BKTree()
        self.assertEqual(len(t), 0)
        self.assertTrue(t.add("book"))
        self.assertTrue(t.add("books"))
        self.assertFalse(t.add("book"))
        self.assertEqual(len(t), 2)

    def test_contains(self):
        t = BKTree(["apple", "apply", "ape"])
        self.assertIn("apple", t)
        self.assertNotIn("appl", t)

    def test_empty_string_is_a_word(self):
        t = BKTree(["", "a"])
        self.assertEqual(len(t), 2)
        self.assertIn("", t)
        self.assertEqual(t.search("", 0), [(0, "")])

    def test_empty_tree(self):
        t = BKTree()
        self.assertEqual(t.search("x", 3), [])
        self.assertEqual(t.nearest("x", 2), [])
        self.assertNotIn("x", t)

    def test_search_results_are_sorted_by_distance_then_word(self):
        t = BKTree(["book", "books", "boo", "cake", "cape", "boon", "cook"])
        self.assertEqual(
            t.search("book", 1),
            [(0, "book"), (1, "boo"), (1, "books"), (1, "boon"), (1, "cook")],
        )

    def test_nearest(self):
        t = BKTree(["book", "books", "boo", "cake", "cape", "boon", "cook"])
        self.assertEqual(t.nearest("cakes", 2), [(1, "cake"), (2, "cape")])
        self.assertEqual(t.nearest("book", 1), [(0, "book")])
        self.assertEqual(len(t.nearest("zzzz", 100)), len(t))

    def test_bad_arguments(self):
        t = BKTree(["a"])
        with self.assertRaises(ValueError):
            t.search("a", -1)
        with self.assertRaises(ValueError):
            t.nearest("a", 0)
        with self.assertRaises(TypeError):
            t.add(5)

    def test_search_agrees_with_a_linear_scan(self):
        rng = random.Random(20261125)
        for _ in range(60):
            words = {random_word(rng, "abcde", 8) for _ in range(rng.randint(1, 80))}
            tree = BKTree(sorted(words))
            self.assertEqual(len(tree), len(words))
            for _ in range(15):
                q = random_word(rng, "abcdef", 9)
                r = rng.randint(0, 4)
                want = sorted((levenshtein(q, w), w) for w in words if levenshtein(q, w) <= r)
                self.assertEqual(tree.search(q, r), want, (q, r))

    def test_nearest_agrees_with_a_linear_scan_including_ties(self):
        rng = random.Random(99)
        for _ in range(60):
            words = {random_word(rng, "abc", 6) for _ in range(rng.randint(1, 60))}
            tree = BKTree(sorted(words))
            for _ in range(15):
                q = random_word(rng, "abcd", 7)
                k = rng.randint(1, 8)
                want = sorted((levenshtein(q, w), w) for w in words)[:k]
                self.assertEqual(tree.nearest(q, k), want, (q, k))

    def test_the_tree_really_skips_work(self):
        # Count distance calls: a search with a small radius over many words
        # should look at far fewer nodes than a linear scan would.
        rng = random.Random(5)
        words = {"".join(rng.choice("abcdefghij") for _ in range(8)) for _ in range(1500)}
        tree = BKTree(sorted(words))
        calls = 0
        real = bktree.levenshtein

        def counting(a, b):
            nonlocal calls
            calls += 1
            return real(a, b)

        bktree.levenshtein = counting
        try:
            tree.search("abcdefgh", 1)
        finally:
            bktree.levenshtein = real
        self.assertLess(calls, len(words) // 2)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.words = os.path.join(self.dir.name, "words.txt")
        with open(self.words, "w", encoding="utf-8", newline="\n") as f:
            f.write("book\nbooks\n\nboo\ncake\ncape\n  cook  \n")

    def run_cli(self, *args):
        r = subprocess.run([sys.executable, "-I", SCRIPT, *args], capture_output=True, text=True, encoding="utf-8")
        return r.returncode, r.stdout.replace("\r\n", "\n"), r.stderr

    def test_search_prints_query_distance_word(self):
        code, out, _ = self.run_cli(self.words, "bok", "-d", "1")
        self.assertEqual(code, 0)
        self.assertEqual(out, "bok\t1\tboo\nbok\t1\tbook\n")

    def test_several_queries_and_blank_lines_skipped(self):
        code, out, _ = self.run_cli(self.words, "cook", "cakes", "-d", "1")
        self.assertEqual(out.splitlines(), ["cook\t0\tcook", "cook\t1\tbook", "cakes\t1\tcake"])

    def test_nearest_mode(self):
        code, out, _ = self.run_cli(self.words, "cakes", "-k", "2")
        self.assertEqual(out, "cakes\t1\tcake\ncakes\t2\tcape\n")

    def test_no_match_exits_1(self):
        code, out, _ = self.run_cli(self.words, "zzzzzzzz", "-d", "1")
        self.assertEqual((code, out), (1, ""))

    def test_missing_file_exits_1(self):
        code, _, err = self.run_cli(os.path.join(self.dir.name, "nope.txt"), "x")
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("bktree: "))

    def test_usage_errors_exit_2(self):
        self.assertEqual(self.run_cli(self.words)[0], 2)
        self.assertEqual(self.run_cli(self.words, "x", "-d", "-1")[0], 2)
        self.assertEqual(self.run_cli(self.words, "x", "-k", "0")[0], 2)


if __name__ == "__main__":
    unittest.main()
