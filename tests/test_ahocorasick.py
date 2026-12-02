import os
import random
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from ahocorasick import AhoCorasick  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "ahocorasick.py")


def naive_search(patterns, text):
    found = []
    for p in dict.fromkeys(patterns):
        i = text.find(p)
        while i != -1:
            found.append((i, i + len(p), p))
            i = text.find(p, i + 1)
    return sorted(found)


def naive_leftmost_longest(patterns, text):
    out = []
    pos = 0
    while pos < len(text):
        best = None
        for p in set(patterns):
            if text.startswith(p, pos) and (best is None or len(p) > len(best)):
                best = p
        if best is None:
            pos += 1
        else:
            out.append((pos, pos + len(best), best))
            pos += len(best)
    return out


def rand_text(rng, alphabet, n):
    return "".join(rng.choice(alphabet) for _ in range(n))


class ExampleTests(unittest.TestCase):
    def test_the_textbook_example(self):
        ac = AhoCorasick(["he", "she", "his", "hers"])
        self.assertEqual(list(ac.search("ushers")), [(1, 4, "she"), (2, 4, "he"), (2, 6, "hers")])

    def test_overlapping_and_nested_matches_are_all_reported(self):
        ac = AhoCorasick(["aa", "a", "aaa"])
        got = sorted(ac.search("aaaa"))
        self.assertEqual(got, naive_search(["aa", "a", "aaa"], "aaaa"))
        self.assertEqual(len(got), 4 + 3 + 2)

    def test_no_match_and_empty_text(self):
        ac = AhoCorasick(["abc"])
        self.assertEqual(list(ac.search("")), [])
        self.assertEqual(list(ac.search("abxabyab")), [])

    def test_no_patterns_matches_nothing(self):
        ac = AhoCorasick([])
        self.assertEqual(list(ac.search("anything")), [])
        self.assertEqual(ac.replace("anything", {}), "anything")

    def test_duplicate_patterns_report_once(self):
        ac = AhoCorasick(["ab", "ab", "b"])
        self.assertEqual(ac.patterns, ["ab", "b"])
        self.assertEqual(sorted(ac.search("ab")), [(0, 2, "ab"), (1, 2, "b")])

    def test_bad_patterns(self):
        with self.assertRaises(ValueError):
            AhoCorasick(["ok", ""])
        for bad in ([b"x"], [None], [5]):
            with self.assertRaises(TypeError):
                AhoCorasick(bad)

    def test_same_end_longest_first(self):
        ac = AhoCorasick(["c", "bc", "abc"])
        self.assertEqual(list(ac.search("abc")), [(0, 3, "abc"), (1, 3, "bc"), (2, 3, "c")])

    def test_unicode_offsets_are_string_indices(self):
        ac = AhoCorasick(["é", "\U0001F600a", "中"])
        text = "xé\U0001F600a中"
        self.assertEqual(sorted(ac.search(text)), [(1, 2, "é"), (2, 4, "\U0001F600a"), (4, 5, "中")])

    def test_fallback_links_across_a_long_partial_match(self):
        # After matching "abcabc" the automaton must fall back to "abc" and keep going.
        ac = AhoCorasick(["abcabcd", "bcabce", "abcabcabce"])
        text = "abcabcabce"
        self.assertEqual(sorted(ac.search(text)), naive_search(["abcabcd", "bcabce", "abcabcabce"], text))


class AgainstNaiveTests(unittest.TestCase):
    def test_search_matches_a_naive_scan_on_random_inputs(self):
        rng = random.Random(1)
        for alphabet in ("a", "ab", "abc", "abcd"):
            for _ in range(250):
                pats = [rand_text(rng, alphabet, rng.randint(1, 5)) for _ in range(rng.randint(0, 8))]
                text = rand_text(rng, alphabet, rng.randint(0, 60))
                ac = AhoCorasick(pats)
                got = list(ac.search(text))
                self.assertEqual(sorted(got), naive_search(pats, text), (pats, text))
                # No match is reported twice, and the order is by end position.
                self.assertEqual(len(got), len(set(got)))
                self.assertEqual([m[1] for m in got], sorted(m[1] for m in got))

    def test_leftmost_longest_matches_a_naive_version(self):
        rng = random.Random(2)
        for _ in range(500):
            pats = [rand_text(rng, "abc", rng.randint(1, 4)) for _ in range(rng.randint(1, 6))]
            text = rand_text(rng, "abc", rng.randint(0, 40))
            got = AhoCorasick(pats).leftmost_longest(text)
            self.assertEqual(got, naive_leftmost_longest(pats, text), (pats, text))
            ends = [m[1] for m in got]
            starts = [m[0] for m in got]
            self.assertTrue(all(s >= e for s, e in zip(starts[1:], ends)))  # non-overlapping

    def test_patterns_that_are_substrings_of_each_other(self):
        rng = random.Random(3)
        for _ in range(200):
            base = rand_text(rng, "ab", 8)
            pats = {base[i:j] for i in range(len(base)) for j in range(i + 1, len(base) + 1) if rng.random() < 0.4} or {"a"}
            text = rand_text(rng, "ab", 50)
            self.assertEqual(sorted(AhoCorasick(pats).search(text)), naive_search(list(pats), text))


class ReplaceTests(unittest.TestCase):
    def test_replace_with_dict(self):
        ac = AhoCorasick(["cat", "dog"])
        self.assertEqual(ac.replace("a cat and a dog", {"cat": "feline", "dog": "canine"}), "a feline and a canine")

    def test_replace_with_function(self):
        ac = AhoCorasick(["he", "she", "hers"])
        self.assertEqual(ac.replace("ushers", str.upper), "uSHErs")

    def test_replacements_are_not_rescanned(self):
        ac = AhoCorasick(["a"])
        self.assertEqual(ac.replace("aaa", {"a": "aa"}), "aaaaaa")

    def test_longest_wins_at_the_same_start(self):
        ac = AhoCorasick(["ab", "abcd", "abc"])
        self.assertEqual(ac.replace("abcd abc ab", lambda p: f"[{p}]"), "[abcd] [abc] [ab]")

    def test_replace_when_nothing_matches_or_everything_does(self):
        self.assertEqual(AhoCorasick(["z"]).replace("abc", {"z": "y"}), "abc")
        self.assertEqual(AhoCorasick(["abc"]).replace("abc", {"abc": ""}), "")

    def test_replace_matches_a_chain_of_naive_replacements_when_patterns_dont_overlap(self):
        rng = random.Random(4)
        words = ["foo", "bar", "baz", "quux"]
        ac = AhoCorasick(words)
        for _ in range(100):
            text = " ".join(rng.choice(words + ["xx", "yy"]) for _ in range(20))
            want = text
            for w in words:
                want = want.replace(w, w.upper())
            self.assertEqual(ac.replace(text, str.upper), want)


class ScaleTests(unittest.TestCase):
    def test_thousands_of_patterns_over_a_large_text(self):
        rng = random.Random(5)
        pats = {rand_text(rng, "abcdefgh", rng.randint(4, 9)) for _ in range(3000)}
        text = rand_text(rng, "abcdefgh", 60000)
        ac = AhoCorasick(pats)
        start = time.perf_counter()
        got = sorted(ac.search(text))
        elapsed = time.perf_counter() - start
        # Spot check against str.find for a sample of the patterns.
        for p in rng.sample(sorted(pats), 25):
            want = [m for m in naive_search([p], text)]
            self.assertEqual([m for m in got if m[2] == p], want)
        self.assertLess(elapsed, 10)

    def test_a_long_run_of_one_character_reports_every_nested_match(self):
        ac = AhoCorasick(["a" * k for k in range(1, 30)])
        n = 2000
        count = sum(1 for _ in ac.search("a" * n))
        # Each end position i ends min(i, 29) patterns.
        self.assertEqual(count, sum(min(i, 29) for i in range(1, n + 1)))


class CliTests(unittest.TestCase):
    def run_cli(self, *args, input=b""):
        r = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=input, capture_output=True)
        return r.returncode, r.stdout.decode().replace("\r\n", "\n"), r.stderr.decode()

    def with_patterns(self, text, fn):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "pats.txt")
            with open(p, "wb") as f:
                f.write(text)
            return fn(p)

    def test_matches_are_printed_sorted_with_offsets(self):
        out = self.with_patterns(b"he\nshe\nhers\n", lambda p: self.run_cli(p, input=b"ushers"))
        self.assertEqual(out, (0, "1\t4\tshe\n2\t4\the\n2\t6\thers\n", ""))

    def test_longest_flag(self):
        out = self.with_patterns(b"he\nshe\nhers\n", lambda p: self.run_cli("--longest", p, input=b"ushers"))
        self.assertEqual(out, (0, "1\t4\tshe\n", ""))

    def test_count_flag(self):
        out = self.with_patterns(b"a\nb\nzz\n", lambda p: self.run_cli("--count", p, input=b"abaab"))
        self.assertEqual(out, (0, "3\ta\n2\tb\n0\tzz\n", ""))

    def test_no_match_exits_1(self):
        self.assertEqual(self.with_patterns(b"zz\n", lambda p: self.run_cli(p, input=b"abc")), (1, "", ""))

    def test_blank_lines_and_crlf_in_the_pattern_file_are_ignored(self):
        out = self.with_patterns(b"\r\nab\r\n\r\n", lambda p: self.run_cli(p, input=b"xab"))
        self.assertEqual(out, (0, "1\t3\tab\n", ""))

    def test_text_offsets_are_raw_with_crlf(self):
        out = self.with_patterns(b"b\n", lambda p: self.run_cli(p, input=b"a\r\nb"))
        self.assertEqual(out, (0, "3\t4\tb\n", ""))

    def test_errors_exit_2(self):
        self.assertEqual(self.with_patterns(b"\n\n", lambda p: self.run_cli(p, input=b"x"))[0], 2)
        code, _, err = self.run_cli("no-such-patterns", input=b"x")
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("ahocorasick: "))
        self.assertEqual(self.with_patterns(b"a\n", lambda p: self.run_cli(p, input=b"\xff\xfe"))[0], 2)
        self.assertEqual(self.run_cli()[0], 2)


if __name__ == "__main__":
    unittest.main()
