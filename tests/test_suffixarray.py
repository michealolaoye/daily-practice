import os
import random
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from suffixarray import SuffixArray, build_lcp, build_suffix_array, longest_common_substring  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "suffixarray.py")


def naive_sa(s):
    return sorted(range(len(s)), key=lambda i: s[i:])


def naive_find(s, p):
    return [i for i in range(len(s)) if s.startswith(p, i)] if p else []


def naive_repeat_length(s):
    best = 0
    for i in range(len(s)):
        for j in range(i + 1, len(s)):
            k = 0
            while j + k < len(s) and s[i + k] == s[j + k]:
                k += 1
            best = max(best, k)
    return best


def naive_lcs_length(a, b):
    best = 0
    for i in range(len(a)):
        for j in range(len(b)):
            k = 0
            while i + k < len(a) and j + k < len(b) and a[i + k] == b[j + k]:
                k += 1
            best = max(best, k)
    return best


def random_text(rng, alphabet, n):
    return "".join(rng.choice(alphabet) for _ in range(n))


class BuildTests(unittest.TestCase):
    def test_banana(self):
        s = SuffixArray("banana")
        self.assertEqual(s.sa, [5, 3, 1, 0, 4, 2])
        self.assertEqual(s.lcp, [0, 1, 3, 0, 0, 2])

    def test_empty_and_single(self):
        e = SuffixArray("")
        self.assertEqual((e.sa, e.lcp, len(e)), ([], [], 0))
        self.assertEqual(e.find("a"), [])
        self.assertEqual(e.longest_repeat(), ("", []))
        self.assertEqual(e.distinct_substrings(), 0)
        one = SuffixArray("x")
        self.assertEqual((one.sa, one.lcp), ([0], [0]))
        self.assertEqual(one.longest_repeat(), ("", []))
        self.assertEqual(one.distinct_substrings(), 1)

    def test_text_must_be_a_string(self):
        for bad in (b"abc", ["a"], None, 5):
            with self.assertRaises(TypeError):
                SuffixArray(bad)

    def test_degenerate_texts(self):
        # All-equal text is the slow case for doubling: it needs the most rounds.
        for text in ("a" * 50, "ab" * 40, "abc" * 25, "a" * 31 + "b"):
            s = SuffixArray(text)
            self.assertEqual(s.sa, naive_sa(text), text)

    def test_matches_naive_sorting_on_random_texts(self):
        rng = random.Random(1)
        for alphabet in ("a", "ab", "abc", "abcdefgh", "abé中\U0001F600"):
            for _ in range(150):
                text = random_text(rng, alphabet, rng.randint(0, 60))
                self.assertEqual(SuffixArray(text).sa, naive_sa(text), text)

    def test_lcp_matches_direct_comparison(self):
        rng = random.Random(2)
        for _ in range(300):
            text = random_text(rng, "abc", rng.randint(0, 50))
            s = SuffixArray(text)
            for pos in range(1, len(text)):
                a, b = text[s.sa[pos - 1] :], text[s.sa[pos] :]
                k = 0
                while k < min(len(a), len(b)) and a[k] == b[k]:
                    k += 1
                self.assertEqual(s.lcp[pos], k, (text, pos))

    def test_works_on_plain_int_lists(self):
        seq = [3, 1, 3, 1, 2, -1, 3, 1]
        sa = build_suffix_array(seq)
        self.assertEqual(sa, sorted(range(len(seq)), key=lambda i: seq[i:]))
        self.assertEqual(len(build_lcp(seq, sa)), len(seq))


class SearchTests(unittest.TestCase):
    def test_find_and_count(self):
        s = SuffixArray("banana")
        self.assertEqual(s.find("ana"), [1, 3])  # overlapping matches both count
        self.assertEqual(s.find("a"), [1, 3, 5])
        self.assertEqual(s.find("banana"), [0])
        self.assertEqual(s.find("bananas"), [])
        self.assertEqual(s.find("x"), [])
        self.assertEqual(s.find("nan"), [2])
        self.assertEqual((s.count("a"), s.count("na"), s.count("zzz")), (3, 2, 0))

    def test_empty_pattern_matches_nowhere(self):
        s = SuffixArray("abc")
        self.assertEqual((s.find(""), s.count("")), ([], 0))

    def test_patterns_before_and_after_every_suffix(self):
        s = SuffixArray("mississippi")
        for p in ("a", "zzz", "i", "ii", "ssi", "ssip", "mississippi", "mississippia", "p", "pi", "pp"):
            self.assertEqual(s.find(p), naive_find("mississippi", p), p)

    def test_find_against_naive_on_random_texts(self):
        rng = random.Random(3)
        for _ in range(300):
            text = random_text(rng, "abc", rng.randint(0, 80))
            s = SuffixArray(text)
            for _ in range(10):
                p = random_text(rng, "abc", rng.randint(0, 5))
                self.assertEqual(s.find(p), naive_find(text, p), (text, p))
                self.assertEqual(s.count(p), len(naive_find(text, p)))
            if text:
                i = rng.randrange(len(text))
                p = text[i : i + rng.randint(1, 6)]
                self.assertIn(i, s.find(p))

    def test_unicode_offsets_are_string_indices(self):
        s = SuffixArray("éa\U0001F600aéa")
        self.assertEqual(s.find("a"), [1, 3, 5])
        self.assertEqual(s.find("\U0001F600"), [2])


class RepeatTests(unittest.TestCase):
    def test_longest_repeat_examples(self):
        self.assertEqual(SuffixArray("banana").longest_repeat(), ("ana", [1, 3]))
        self.assertEqual(SuffixArray("abcdef").longest_repeat(), ("", []))
        self.assertEqual(SuffixArray("aaaa").longest_repeat(), ("aaa", [0, 1]))
        self.assertEqual(SuffixArray("abcabcabc").longest_repeat(), ("abcabc", [0, 3]))

    def test_longest_repeat_length_matches_brute_force(self):
        rng = random.Random(4)
        for _ in range(300):
            text = random_text(rng, rng.choice(["ab", "abc", "abcdef"]), rng.randint(0, 40))
            sub, offsets = SuffixArray(text).longest_repeat()
            self.assertEqual(len(sub), naive_repeat_length(text), text)
            if sub:
                self.assertEqual(offsets, naive_find(text, sub))
                self.assertGreaterEqual(len(offsets), 2)

    def test_distinct_substrings(self):
        self.assertEqual(SuffixArray("banana").distinct_substrings(), 15)
        self.assertEqual(SuffixArray("aaaa").distinct_substrings(), 4)
        self.assertEqual(SuffixArray("abc").distinct_substrings(), 6)
        rng = random.Random(5)
        for _ in range(200):
            text = random_text(rng, "abc", rng.randint(0, 30))
            want = len({text[i:j] for i in range(len(text)) for j in range(i + 1, len(text) + 1)})
            self.assertEqual(SuffixArray(text).distinct_substrings(), want, text)


class CommonSubstringTests(unittest.TestCase):
    def test_examples(self):
        self.assertEqual(longest_common_substring("xabcdy", "zabcdw"), "abcd")
        self.assertEqual(longest_common_substring("abc", "xyz"), "")
        self.assertEqual(longest_common_substring("", "abc"), "")
        self.assertEqual(longest_common_substring("abc", ""), "")
        self.assertEqual(longest_common_substring("same", "same"), "same")
        self.assertEqual(longest_common_substring("abcde", "cd"), "cd")

    def test_a_match_cannot_straddle_the_join(self):
        # "ab" + "cd" would read "abcd" if the texts were glued without a separator.
        self.assertEqual(longest_common_substring("ab", "cdab"), "ab")
        self.assertEqual(longest_common_substring("xab", "cdxab"), "xab")
        self.assertEqual(longest_common_substring("ab", "ba"), "a")

    def test_inputs_may_contain_any_character_including_null(self):
        self.assertEqual(longest_common_substring("a\x00b", "z\x00bq"), "\x00b")

    def test_length_matches_brute_force_and_result_is_a_common_substring(self):
        rng = random.Random(6)
        for _ in range(400):
            a = random_text(rng, "abc", rng.randint(0, 25))
            b = random_text(rng, "abc", rng.randint(0, 25))
            got = longest_common_substring(a, b)
            self.assertEqual(len(got), naive_lcs_length(a, b), (a, b))
            if got:
                self.assertIn(got, a)
                self.assertIn(got, b)

    def test_symmetric_in_length(self):
        rng = random.Random(7)
        for _ in range(100):
            a = random_text(rng, "ab", rng.randint(0, 20))
            b = random_text(rng, "ab", rng.randint(0, 20))
            self.assertEqual(len(longest_common_substring(a, b)), len(longest_common_substring(b, a)))


class ScaleTests(unittest.TestCase):
    def test_ten_thousand_characters_builds_and_searches(self):
        rng = random.Random(8)
        text = random_text(rng, "ab", 10000)
        s = SuffixArray(text)
        self.assertEqual(s.sa, naive_sa(text))
        self.assertEqual(s.find("abba"), naive_find(text, "abba"))


class CliTests(unittest.TestCase):
    def run_cli(self, *args, input=b""):
        r = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=input, capture_output=True)
        return r.returncode, r.stdout.decode().replace("\r\n", "\n"), r.stderr.decode()

    def test_find_from_stdin(self):
        self.assertEqual(self.run_cli("find", "ana", input=b"banana"), (0, "1\n3\n", ""))

    def test_no_match_is_still_exit_0(self):
        self.assertEqual(self.run_cli("find", "zzz", input=b"banana"), (0, "", ""))

    def test_repeat_distinct_and_common(self):
        self.assertEqual(self.run_cli("repeat", input=b"banana"), (0, "'ana'\noffsets: 1 3\n", ""))
        self.assertEqual(self.run_cli("distinct", input=b"banana"), (0, "15\n", ""))
        with tempfile.TemporaryDirectory() as d:
            a, b = os.path.join(d, "a"), os.path.join(d, "b")
            with open(a, "w") as f:
                f.write("xabcdy")
            with open(b, "w") as f:
                f.write("zabcdw")
            self.assertEqual(self.run_cli("common", a, b), (0, "'abcd'\n", ""))
            self.assertEqual(self.run_cli("find", "bc", a), (0, "2\n", ""))

    def test_crlf_is_not_translated_so_offsets_are_raw(self):
        self.assertEqual(self.run_cli("find", "b", input=b"a\r\nb"), (0, "3\n", ""))

    def test_utf8_from_stdin(self):
        self.assertEqual(self.run_cli("find", "b", input="é中b".encode("utf-8")), (0, "2\n", ""))

    def test_errors(self):
        code, out, err = self.run_cli("find", "x", "no-such-file")
        self.assertEqual((code, out), (1, ""))
        self.assertTrue(err.startswith("suffixarray: "))
        code, _, err = self.run_cli("find", "x", input=b"\xff\xfe")
        self.assertEqual(code, 1)
        self.assertIn("UTF-8", err)
        self.assertEqual(self.run_cli("common", "-", "-")[0], 2)
        self.assertEqual(self.run_cli()[0], 2)
        self.assertEqual(self.run_cli("nope")[0], 2)


if __name__ == "__main__":
    unittest.main()
