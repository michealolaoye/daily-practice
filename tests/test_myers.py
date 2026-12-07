import os
import random
import subprocess
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "myers.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from myers import best_matches, levenshtein, search, within  # noqa: E402


def run(*args, stdin=None):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=stdin, capture_output=True)
    return p.returncode, p.stdout.decode().replace("\r\n", "\n"), p.stderr.decode()


def dp_distance(a, b):
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def dp_search_scores(pattern, text):
    """Score of the last table row after each text symbol, first row all zeros (index 0 = nothing consumed)."""
    col = list(range(len(pattern) + 1))
    scores = [col[-1]]
    for ch in text:
        new = [0]
        for i in range(1, len(pattern) + 1):
            new.append(min(col[i] + 1, new[i - 1] + 1, col[i - 1] + (pattern[i - 1] != ch)))
        col = new
        scores.append(col[-1])
    return scores


def rand_string(rng, n, alphabet):
    return "".join(rng.choice(alphabet) for _ in range(n))


class DistanceTest(unittest.TestCase):
    def test_classics(self):
        for a, b, d in [("kitten", "sitting", 3), ("flaw", "lawn", 2), ("saturday", "sunday", 3), ("", "", 0), ("", "abc", 3),
                        ("abc", "", 3), ("abc", "abc", 0), ("a", "b", 1), ("abc", "cba", 2), ("intention", "execution", 5)]:
            self.assertEqual(levenshtein(a, b), d, (a, b))

    def test_matches_the_table_on_random_strings(self):
        rng = random.Random(1)
        for _ in range(3000):
            alpha = rng.choice(["ab", "abc", "abcdefgh", "ab "])
            a = rand_string(rng, rng.randint(0, 14), alpha)
            b = rand_string(rng, rng.randint(0, 14), alpha)
            self.assertEqual(levenshtein(a, b), dp_distance(a, b), (a, b))

    def test_patterns_longer_than_a_machine_word(self):
        rng = random.Random(2)
        for n in (63, 64, 65, 127, 128, 129, 300):
            for _ in range(5):
                a = rand_string(rng, n, "abcd")
                b = list(a)
                for _ in range(rng.randint(0, 8)):  # a few random edits
                    op, i = rng.randrange(3), rng.randrange(len(b) + 1)
                    if op == 0 and i < len(b):
                        b[i] = rng.choice("abcd")
                    elif op == 1:
                        b.insert(i, rng.choice("abcd"))
                    elif i < len(b):
                        del b[i]
                b = "".join(b)
                self.assertEqual(levenshtein(a, b), dp_distance(a, b), (n,))

    def test_metric_properties(self):
        rng = random.Random(3)
        for _ in range(500):
            a, b, c = (rand_string(rng, rng.randint(0, 10), "abc") for _ in range(3))
            self.assertEqual(levenshtein(a, b), levenshtein(b, a))
            self.assertEqual(levenshtein(a, a), 0)
            self.assertLessEqual(levenshtein(a, c), levenshtein(a, b) + levenshtein(b, c))
            d = levenshtein(a, b)
            self.assertGreaterEqual(d, abs(len(a) - len(b)))
            self.assertLessEqual(d, max(len(a), len(b)))
            self.assertEqual(d == 0, a == b)

    def test_unicode_and_other_sequences(self):
        self.assertEqual(levenshtein("café", "cafe"), 1)
        self.assertEqual(levenshtein("\U0001F600\U0001F601", "\U0001F600"), 1)
        self.assertEqual(levenshtein([1, 2, 3, 4], [1, 3, 4]), 1)
        self.assertEqual(levenshtein(("a", "b"), ("a", "c")), 1)
        self.assertEqual(levenshtein([b"x", b"y"], [b"x", b"y"]), 0)
        self.assertEqual(levenshtein("ß", "ss"), 2)  # no case or normalisation tricks

    def test_a_long_pair_is_fast(self):
        rng = random.Random(4)
        a = rand_string(rng, 20000, "acgt")
        b = list(a)
        for i in range(0, 20000, 50):
            b[i] = "t" if b[i] != "t" else "a"
        b = "".join(b)
        start = time.time()
        self.assertEqual(levenshtein(a, b), 400)
        self.assertLess(time.time() - start, 5.0)

    def test_within(self):
        self.assertEqual(within("kitten", "sitting", 3), 3)
        self.assertIsNone(within("kitten", "sitting", 2))
        self.assertEqual(within("abc", "abc", 0), 0)
        self.assertIsNone(within("a", "abcdef", 2))  # rejected from the length difference alone
        with self.assertRaises(ValueError):
            within("a", "b", -1)
        rng = random.Random(5)
        for _ in range(800):
            a, b = rand_string(rng, rng.randint(0, 9), "abc"), rand_string(rng, rng.randint(0, 9), "abc")
            k = rng.randint(0, 6)
            d = dp_distance(a, b)
            self.assertEqual(within(a, b, k), d if d <= k else None)


class SearchTest(unittest.TestCase):
    def test_example(self):
        self.assertEqual(search("abc", "xxabdxxabcx", 1), [(4, 1), (5, 1), (9, 1), (10, 0), (11, 1)])
        self.assertEqual(search("abc", "xxabdxxabcx", 0), [(10, 0)])
        self.assertEqual(best_matches("hello", "say helo there"), (1, [8]))
        self.assertEqual(best_matches("hello", "say hello there"), (0, [9]))

    def test_matches_the_table_for_every_end_position(self):
        rng = random.Random(6)
        for _ in range(2500):
            alpha = rng.choice(["ab", "abc", "abcdef"])
            pattern = rand_string(rng, rng.randint(1, 9), alpha)
            text = rand_string(rng, rng.randint(0, 25), alpha)
            k = rng.randint(0, 4)
            scores = dp_search_scores(pattern, text)
            expect = [(j, s) for j, s in enumerate(scores) if s <= k]
            self.assertEqual(search(pattern, text, k), expect, (pattern, text, k))
            best = min(scores)
            self.assertEqual(best_matches(pattern, text), (best, [j for j, s in enumerate(scores) if s == best]))

    def test_long_patterns_across_word_boundaries(self):
        rng = random.Random(7)
        for m in (60, 64, 65, 130):
            pattern = rand_string(rng, m, "abc")
            text = rand_string(rng, 100, "abc") + pattern[:20] + "z" + pattern[20:] + rand_string(rng, 100, "abc")
            self.assertEqual(search(pattern, text, 2), [(j, s) for j, s in enumerate(dp_search_scores(pattern, text)) if s <= 2])
            self.assertEqual(best_matches(pattern, text)[0], 1 if m > 1 else 0)

    def test_empty_inputs(self):
        self.assertEqual(search("", "abc", 0), [(0, 0), (1, 0), (2, 0), (3, 0)])
        self.assertEqual(best_matches("", "ab"), (0, [0, 1, 2]))
        self.assertEqual(search("abc", "", 3), [(0, 3)])
        self.assertEqual(search("abc", "", 2), [])
        self.assertEqual(best_matches("abc", ""), (3, [0]))
        with self.assertRaises(ValueError):
            search("a", "a", -1)

    def test_exact_search_agrees_with_str_find(self):
        rng = random.Random(8)
        for _ in range(1000):
            pattern = rand_string(rng, rng.randint(1, 4), "ab")
            text = rand_string(rng, rng.randint(0, 30), "ab")
            ends = [j for j, _ in search(pattern, text, 0)]
            expect = [i + len(pattern) for i in range(len(text) - len(pattern) + 1) if text.startswith(pattern, i)]
            self.assertEqual(ends, expect)

    def test_more_edits_allowed_never_finds_fewer_matches(self):
        rng = random.Random(9)
        for _ in range(300):
            pattern = rand_string(rng, rng.randint(1, 8), "abc")
            text = rand_string(rng, 30, "abc")
            seen = set()
            for k in range(5):
                now = {j for j, _ in search(pattern, text, k)}
                self.assertTrue(seen <= now)
                seen = now

    def test_a_large_text(self):
        rng = random.Random(10)
        text = rand_string(rng, 200000, "abcdefghij")
        pattern = "abcdefghijabcdefghij"
        # Plant copies with 0 to 3 edits so there is something to find.
        planted = [(50000, pattern), (90000, pattern[:5] + pattern[6:]), (130000, pattern[:7] + "z" + pattern[8:]),
                   (170000, pattern[:3] + "zz" + pattern[4:15] + pattern[16:])]
        for pos, copy in sorted(planted, reverse=True):
            text = text[:pos] + copy + text[pos + len(copy):]
        start = time.time()
        hits = search(pattern, text, 3)
        self.assertLess(time.time() - start, 10.0)
        for pos, copy in planted:
            end = pos + len(copy)
            near = [d for j, d in hits if abs(j - end) <= 3]
            self.assertTrue(near and min(near) <= 3, (pos, near))
        self.assertEqual(min(d for j, d in hits if abs(j - 50000 - len(pattern)) <= 3), 0)
        self.assertGreaterEqual(len(hits), 4)
        for j, d in hits[:50]:
            self.assertLessEqual(d, 3)
            # some substring ending at j really is within d edits
            lo = max(0, j - len(pattern) - d)
            self.assertEqual(min(dp_distance(pattern, text[i:j]) for i in range(lo, j + 1)), d)


class CliTest(unittest.TestCase):
    def test_dist(self):
        self.assertEqual(run("dist", "kitten", "sitting"), (0, "3\n", ""))
        self.assertEqual(run("dist", "", "abc")[1], "3\n")
        self.assertEqual(run("dist", "café", "cafe")[1], "1\n")

    def test_search(self):
        data = b"the quick brown fox\nthe quik brown fox\nsomething else\nQUICK\n"
        code, out, _ = run("search", "quick", "-", "-k", "1", stdin=data)
        self.assertEqual((code, out), (0, "1:0:the quick brown fox\n2:1:the quik brown fox\n"))
        code, out, _ = run("search", "quick", "-", "-k", "0", stdin=data)
        self.assertEqual(out, "1:0:the quick brown fox\n")
        code, out, _ = run("search", "quick", "-", "-i", "-k", "0", stdin=data)
        self.assertEqual(out, "1:0:the quick brown fox\n4:0:QUICK\n")
        self.assertEqual(run("search", "zebra", "-", "-k", "1", stdin=data)[0], 1)

    def test_crlf_and_utf8(self):
        code, out, _ = run("search", "café", "-", "-k", "0", stdin="un café\r\nthe\r\n".encode("utf-8"))
        self.assertEqual((code, out), (0, "1:0:un café\n"))

    def test_errors(self):
        self.assertEqual(run("search", "a", os.path.join(HERE, "no-such-file"))[0], 1)
        code, _, err = run("search", "a", "-", stdin=b"\xff\xfe")
        self.assertEqual(code, 1)
        self.assertIn("UTF-8", err)
        self.assertEqual(run("search", "a", "-", "-k", "-1", stdin=b"a")[0], 2)
        self.assertEqual(run("bogus")[0], 2)
        self.assertEqual(run("dist", "onlyone")[0], 2)


if __name__ == "__main__":
    unittest.main()
