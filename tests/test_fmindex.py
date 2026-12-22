import itertools
import os
import random
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "fmindex.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from fmindex import CHECKPOINT, FMIndex, suffix_array  # noqa: E402


def run(*args):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], capture_output=True)
    return p.returncode, p.stdout, p.stderr.decode()


def brute_locate(text, pattern):
    """Every start, overlapping ones too; the empty pattern matches at 0..len."""
    return [i for i in range(len(text) + 1) if text.startswith(pattern, i)]


def rotations_bwt(text):
    """The transform from its definition: sort all rotations of text + marker."""
    symbols = [b + 1 for b in text] + [0]
    rows = sorted(symbols[i:] + symbols[:i] for i in range(len(symbols)))
    return [None if r[-1] == 0 else r[-1] - 1 for r in rows]


class SuffixArrayTest(unittest.TestCase):
    def test_against_sorting_the_suffixes(self):
        rng = random.Random(1)
        for _ in range(300):
            n = rng.randrange(0, 60)
            alphabet = rng.choice([1, 2, 3, 200])
            symbols = [rng.randrange(1, alphabet + 1) for _ in range(n)] + [0]
            want = sorted(range(len(symbols)), key=lambda i: symbols[i:])
            self.assertEqual(suffix_array(symbols), want)


class TransformTest(unittest.TestCase):
    def test_banana(self):
        self.assertEqual(FMIndex(b"banana").transform(), [0x61, 0x6E, 0x6E, 0x62, None, 0x61, 0x61])

    def test_matches_the_definition(self):
        rng = random.Random(2)
        for _ in range(300):
            text = bytes(rng.choice(b"ab\x00\xff") for _ in range(rng.randrange(0, 40)))
            self.assertEqual(FMIndex(text).transform(), rotations_bwt(text))


class SearchTest(unittest.TestCase):
    def test_every_short_pattern_in_many_small_texts(self):
        rng = random.Random(3)
        for _ in range(150):
            text = bytes(rng.choice(b"ab") for _ in range(rng.randrange(0, 70)))
            index = FMIndex(text, sample=rng.randrange(1, 9))
            for length in range(0, 6):
                for pattern in itertools.product(b"abc", repeat=length):
                    pattern = bytes(pattern)
                    want = brute_locate(text, pattern)
                    self.assertEqual(index.count(pattern), len(want), (text, pattern))
                    self.assertEqual(index.locate(pattern), want, (text, pattern))

    def test_substrings_that_are_really_there(self):
        rng = random.Random(4)
        for _ in range(60):
            text = bytes(rng.choice(b"abcd\x00") for _ in range(rng.randrange(1, 400)))
            index = FMIndex(text, sample=rng.choice([1, 3, 16, 100]))
            for _ in range(30):
                i = rng.randrange(len(text))
                pattern = text[i : i + rng.randrange(1, 12)]
                self.assertEqual(index.locate(pattern), brute_locate(text, pattern))

    def test_text_sizes_around_the_checkpoint_spacing(self):
        for n in range(CHECKPOINT - 3, 3 * CHECKPOINT + 3):
            text = (b"abc" * n)[:n]
            index = FMIndex(text, sample=5)
            for pattern in (b"a", b"ab", b"ca", b"abcabc", b"cab", b"c"):
                self.assertEqual(index.locate(pattern), brute_locate(text, pattern), (n, pattern))

    def test_overlapping_matches_and_missing_bytes(self):
        index = FMIndex(b"aaaaa")
        self.assertEqual(index.locate(b"aa"), [0, 1, 2, 3])
        self.assertEqual(index.count(b"aaaaaa"), 0)
        self.assertEqual(index.count(b"b"), 0)
        self.assertEqual(index.locate(b""), [0, 1, 2, 3, 4, 5])
        empty = FMIndex(b"")
        self.assertEqual((len(empty), empty.count(b""), empty.locate(b"a"), empty.extract(0, 0)), (0, 1, [], b""))

    def test_binary_text_with_zero_and_ff(self):
        text = bytes([0, 255, 0, 0, 255, 255, 0])
        index = FMIndex(text, sample=2)
        for pattern in (b"\x00", b"\x00\x00", b"\xff\xff", b"\x00\xff", b"\xff\x00"):
            self.assertEqual(index.locate(pattern), brute_locate(text, pattern))

    def test_a_larger_text(self):
        rng = random.Random(5)
        text = bytes(rng.choice(b"acgt") for _ in range(20000))
        index = FMIndex(text, sample=32)
        for k in (1, 2, 3, 5, 8, 12):
            for _ in range(10):
                i = rng.randrange(len(text) - k)
                pattern = text[i : i + k]
                self.assertEqual(index.locate(pattern), brute_locate(text, pattern))


class ExtractTest(unittest.TestCase):
    def test_every_slice_for_every_sampling(self):
        rng = random.Random(6)
        for sample in range(1, 10):
            text = bytes(rng.choice(b"abc") for _ in range(rng.randrange(0, 45)))
            index = FMIndex(text, sample)
            for i in range(len(text) + 1):
                for j in range(i, len(text) + 1):
                    self.assertEqual(index.extract(i, j), text[i:j], (sample, i, j))

    def test_bad_ranges(self):
        index = FMIndex(b"abc")
        for args in ((-1, 2), (2, 1), (0, 4), (4, 4)):
            with self.assertRaises(ValueError):
                index.extract(*args)
        with self.assertRaises(ValueError):
            FMIndex(b"abc", 0)


class CliTest(unittest.TestCase):
    def test_commands(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "t.txt")
            with open(path, "wb") as handle:
                handle.write("banana é banana".encode("utf-8"))
            self.assertEqual(run("count", path, "ana")[1].decode().strip(), "4")
            self.assertEqual(run("locate", path, "ana")[1].decode().split(), ["1", "3", "11", "13"])  # the accented letter is two bytes
            self.assertEqual(run("count", path, "é")[1].decode().strip(), "1")
            self.assertEqual(run("extract", path, "2", "6")[1], b"nana\n")
            self.assertEqual(run("count", path, "zzz", "--sample", "3")[1].decode().strip(), "0")
            self.assertTrue(run("bwt", path)[1].decode().count("$") == 1)
            for args in (("count", os.path.join(folder, "missing"), "a"), ("extract", path, "5", "2"),
                         ("count", path, "a", "--sample", "0")):
                code, out, err = run(*args)
                self.assertEqual((code, out), (2, b""), args)
                self.assertTrue(err)
            self.assertNotEqual(run("count", path)[0], 0)


class SpeedTest(unittest.TestCase):
    def test_hundred_thousand_bytes_build_in_reasonable_time(self):
        rng = random.Random(7)
        text = bytes(rng.choice(b"acgt") for _ in range(100000))
        start = time.perf_counter()
        index = FMIndex(text, sample=32)
        built = time.perf_counter() - start
        self.assertLess(built, 20)
        pattern = text[5000:5016]
        self.assertEqual(index.locate(pattern), brute_locate(text, pattern))


if __name__ == "__main__":
    unittest.main()
