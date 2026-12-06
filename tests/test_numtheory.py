import math
import os
import random
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "numtheory.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

import numtheory as nt  # noqa: E402


def run(*args):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], capture_output=True)
    return p.returncode, p.stdout.decode().replace("\r\n", "\n"), p.stderr.decode()


def sieve(limit):
    flags = bytearray([1]) * (limit + 1)
    flags[0:2] = b"\x00\x00"
    for i in range(2, math.isqrt(limit) + 1):
        if flags[i]:
            flags[i * i :: i] = bytearray(len(flags[i * i :: i]))
    return flags


def trial_factor(n):
    out, p = {}, 2
    while p * p <= n:
        while n % p == 0:
            out[p] = out.get(p, 0) + 1
            n //= p
        p += 1 if p == 2 else 2
    if n > 1:
        out[n] = out.get(n, 0) + 1
    return out


def product(f):
    r = 1
    for p, e in f.items():
        r *= p ** e
    return r


class PrimalityTest(unittest.TestCase):
    def test_matches_a_sieve(self):
        flags = sieve(300000)
        for n in range(-5, 300001):
            self.assertEqual(nt.is_prime(n), n >= 2 and bool(flags[n]), n)

    def test_known_values(self):
        for p in (2, 3, 97, 7919, 2**31 - 1, 2**61 - 1, 2**89 - 1, 2**127 - 1, 2**521 - 1, 1000000007):
            self.assertTrue(nt.is_prime(p), p)
        for c in (0, 1, 4, 91, 2**32 + 1, 2**64 + 1, 2**67 - 1, (2**31 - 1) * (2**61 - 1)):
            self.assertFalse(nt.is_prime(c), c)

    def test_carmichael_and_strong_pseudoprimes(self):
        carmichael = [561, 1105, 1729, 2465, 2821, 6601, 8911, 41041, 825265, 321197185, 5394826801]
        # Strong pseudoprimes to several fixed bases: the ones that trip a too-small base set.
        strong = [2047, 1373653, 25326001, 3215031751, 2152302898747, 3474749660383, 341550071728321,
                  3825123056546413051, 318665857834031151167461, 3317044064679887385961981]
        for n in carmichael + strong:
            self.assertFalse(nt.is_prime(n), n)
        # ... and every one of them is correctly factorised.
        for n in carmichael + strong:
            f = nt.factorize(n)
            self.assertEqual(product(f), n)
            self.assertTrue(all(nt.is_prime(p) for p in f))

    def test_beyond_the_deterministic_range(self):
        big_prime = 2**255 - 19
        self.assertTrue(nt.is_prime(big_prime))
        self.assertFalse(nt.is_prime(big_prime * 3))
        self.assertFalse(nt.is_prime((2**89 - 1) * (2**127 - 1)))
        self.assertTrue(nt.is_prime(2**607 - 1))

    def test_input_checks(self):
        for bad in (1.5, "7", None, True):
            with self.assertRaises(TypeError):
                nt.is_prime(bad)

    def test_next_prime(self):
        flags = sieve(5000)
        for n in range(-3, 4000):
            expect = next(k for k in range(max(n, 1) + 1, 5001) if flags[k])
            self.assertEqual(nt.next_prime(n), expect, n)
        self.assertEqual(nt.next_prime(2**61 - 1), 2305843009213693967)


class FactorTest(unittest.TestCase):
    def test_small_numbers_match_trial_division(self):
        for n in range(1, 20001):
            self.assertEqual(nt.factorize(n), trial_factor(n), n)

    def test_random_mid_size_numbers(self):
        rng = random.Random(1)
        for _ in range(300):
            n = rng.randrange(10**6, 10**12)
            f = nt.factorize(n)
            self.assertEqual(f, trial_factor(n), n)

    def test_hard_semiprimes_and_powers(self):
        cases = [
            (2**31 - 1) * (2**61 - 1),
            1000000007 * 998244353,
            18446744073709551557 * 4294967291,  # primes of 64 and 32 bits
            2**64 + 1,
            10**18 + 9,
            (10**9 + 7) ** 2,
            (2**31 - 1) ** 3,
            3**40 * 5**17 * 7,
            2**200,
            2**89 - 1,
            nt.next_prime(10**12) * nt.next_prime(10**12 + 1000),  # two 40-bit primes: about a million rho steps
        ]
        for n in cases:
            f = nt.factorize(n)
            self.assertEqual(product(f), n)
            self.assertTrue(all(nt.is_prime(p) for p in f), (n, f))

    def test_exact_squares_and_prime_powers(self):
        # Prime squares and fourth powers are the classic awkward inputs for rho.
        for p in (10007, 1000003, 1000000007, 2**31 - 1, 2**61 - 1):
            self.assertEqual(nt.factorize(p * p), {p: 2})
            self.assertEqual(nt.factorize(p ** 4), {p: 4})

    def test_edge_cases(self):
        self.assertEqual(nt.factorize(1), {})
        self.assertEqual(nt.factorize(2), {2: 1})
        self.assertEqual(nt.factorize(97), {97: 1})
        for bad in (0, -6):
            with self.assertRaises(ValueError):
                nt.factorize(bad)
        with self.assertRaises(TypeError):
            nt.factorize(6.0)

    def test_deterministic_and_sorted(self):
        n = 600851475143 * 1000003
        self.assertEqual(nt.factorize(n), nt.factorize(n))
        self.assertEqual(list(nt.factorize(n)), sorted(nt.factorize(n)))

    def test_random_products_of_random_primes(self):
        rng = random.Random(2)
        for _ in range(60):
            primes = [nt.next_prime(rng.getrandbits(rng.randint(8, 40))) for _ in range(rng.randint(1, 5))]
            n = 1
            for p in primes:
                n *= p
            expect = {}
            for p in primes:
                expect[p] = expect.get(p, 0) + 1
            self.assertEqual(nt.factorize(n), dict(sorted(expect.items())), n)


class ArithmeticTest(unittest.TestCase):
    def test_egcd(self):
        rng = random.Random(3)
        for _ in range(2000):
            a, b = rng.randint(-10**6, 10**6), rng.randint(-10**6, 10**6)
            g, x, y = nt.egcd(a, b)
            self.assertEqual(g, math.gcd(a, b))
            self.assertEqual(a * x + b * y, g)
        self.assertEqual(nt.egcd(240, 46), (2, -9, 47))
        self.assertEqual(nt.egcd(0, 0)[0], 0)
        self.assertEqual(nt.egcd(0, 5)[0], 5)
        a, b = 3**500, 7**300
        g, x, y = nt.egcd(a, b)
        self.assertEqual((g, a * x + b * y), (1, 1))

    def test_modinv_matches_brute_force(self):
        for m in range(1, 60):
            for a in range(-70, 70):
                brute = next((x for x in range(m) if (a * x) % m == 1 % m), None)
                if brute is None:
                    with self.assertRaises(ValueError):
                        nt.modinv(a, m)
                else:
                    self.assertEqual(nt.modinv(a, m), brute, (a, m))
        self.assertEqual(pow(3, -1, 10**9 + 7), nt.modinv(3, 10**9 + 7))
        with self.assertRaises(ValueError):
            nt.modinv(3, 0)

    def test_crt_matches_brute_force(self):
        rng = random.Random(4)
        solved = failed = 0
        for _ in range(500):
            k = rng.randint(1, 4)
            mods = [rng.randint(1, 12) for _ in range(k)]
            res = [rng.randint(-20, 20) for _ in range(k)]
            lcm = 1
            for m in mods:
                lcm = lcm * m // math.gcd(lcm, m)
            brute = next((x for x in range(lcm) if all((x - r) % m == 0 for r, m in zip(res, mods))), None)
            if brute is None:
                failed += 1
                with self.assertRaises(ValueError):
                    nt.crt(res, mods)
            else:
                solved += 1
                self.assertEqual(nt.crt(res, mods), (brute, lcm), (res, mods))
        self.assertGreater(solved, 100)
        self.assertGreater(failed, 50)

    def test_crt_classic_and_big(self):
        self.assertEqual(nt.crt([2, 3, 2], [3, 5, 7]), (23, 105))
        primes = [nt.next_prime(10**k) for k in range(6, 12)]
        x = 123456789123456789123
        got, m = nt.crt([x % p for p in primes], primes)
        self.assertEqual(got, x % m)
        with self.assertRaises(ValueError):
            nt.crt([], [])
        with self.assertRaises(ValueError):
            nt.crt([1], [1, 2])
        with self.assertRaises(ValueError):
            nt.crt([1], [0])

    def test_totient_and_divisors_match_brute_force(self):
        for n in range(1, 2000):
            self.assertEqual(nt.totient(n), sum(1 for k in range(1, n + 1) if math.gcd(k, n) == 1), n)
            self.assertEqual(nt.divisors(n), [d for d in range(1, n + 1) if n % d == 0], n)
        self.assertEqual(nt.totient(2**61 - 1), 2**61 - 2)
        self.assertEqual(len(nt.divisors(2**10 * 3**5 * 5**3 * 7**2)), 11 * 6 * 4 * 3)
        for bad in (0, -1):
            with self.assertRaises(ValueError):
                nt.totient(bad)
            with self.assertRaises(ValueError):
                nt.divisors(bad)

    def test_jacobi(self):
        for n in range(1, 80, 2):
            for a in range(-30, 90):
                if n == 1:
                    self.assertEqual(nt.jacobi(a, n), 1)
                    continue
                # Jacobi is the product of Legendre symbols over the prime factors.
                expect = 1
                for p, e in nt.factorize(n).items():
                    if a % p == 0:
                        expect = 0
                    else:
                        leg = 1 if pow(a, (p - 1) // 2, p) == 1 else -1
                        expect *= leg ** e
                self.assertEqual(nt.jacobi(a, n), expect, (a, n))
        for bad in (0, 4, -3):
            with self.assertRaises(ValueError):
                nt.jacobi(2, bad)

    def test_sqrt_mod_every_residue_of_many_primes(self):
        # Covers p = 3 (mod 4) and p = 1 (mod 4), including p = 1 (mod 8) and 1 (mod 16), where Tonelli-Shanks loops.
        for p in (3, 5, 7, 11, 13, 17, 29, 37, 41, 97, 113, 193, 257, 401, 769, 7681, 12289):
            squares = {x * x % p for x in range(p)}
            for a in range(-3, p + 3):
                r = nt.sqrt_mod(a, p)
                if a % p in squares:
                    self.assertIsNotNone(r, (a, p))
                    self.assertEqual(r * r % p, a % p, (a, p))
                    self.assertTrue(0 <= r < p)
                else:
                    self.assertIsNone(r, (a, p))

    def test_sqrt_mod_big_primes(self):
        rng = random.Random(5)
        for p in (2**61 - 1, 2**255 - 19, 2**127 - 1, 998244353, 2**64 - 59, 3 * 2**30 + 1):
            self.assertTrue(nt.is_prime(p))
            for _ in range(20):
                x = rng.randrange(p)
                r = nt.sqrt_mod(x * x % p, p)
                self.assertIn(r, (x, p - x))
        # 998244353 = 119 * 2^23 + 1, a worst case for Tonelli-Shanks.
        self.assertEqual(nt.sqrt_mod(4, 998244353) ** 2 % 998244353, 4)

    def test_sqrt_mod_rejects_composites(self):
        for p in (1, 2, 4, 9, 15, 2**61):
            with self.assertRaises(ValueError):
                nt.sqrt_mod(1, p)


class CliTest(unittest.TestCase):
    def test_isprime(self):
        self.assertEqual(run("isprime", "97"), (0, "prime\n", ""))
        self.assertEqual(run("isprime", "561")[:2], (1, "composite\n"))
        self.assertEqual(run("isprime", str(2**127 - 1))[0], 0)

    def test_factor_and_friends(self):
        self.assertEqual(run("factor", "360")[1], "360 = 2^3 * 3^2 * 5\n")
        self.assertEqual(run("factor", "1")[1], "1 = 1\n")
        self.assertEqual(run("factor", "97")[1], "97 = 97\n")
        self.assertEqual(run("factor", str((2**31 - 1) * (2**61 - 1)))[1], f"{(2**31 - 1) * (2**61 - 1)} = 2147483647 * 2305843009213693951\n")
        self.assertEqual(run("totient", "36")[1], "12\n")
        self.assertEqual(run("divisors", "28")[1], "1 2 4 7 14 28\n")
        self.assertEqual(run("nextprime", "100")[1], "101\n")

    def test_modular(self):
        self.assertEqual(run("modinv", "3", "11")[1], "4\n")
        self.assertEqual(run("sqrtmod", "10", "13")[1], "7\n")
        self.assertEqual(run("sqrtmod", "5", "13")[:2], (1, "5 is not a square modulo 13\n"))
        self.assertEqual(run("crt", "2:3", "3:5", "2:7")[1], "x = 23 (mod 105)\n")

    def test_errors(self):
        for args in (["factor", "0"], ["modinv", "2", "4"], ["crt", "1:2", "0:4"], ["crt", "12"], ["crt", "a:b"],
                     ["sqrtmod", "1", "9"], ["totient", "-5"], ["divisors", "0"]):
            code, out, err = run(*args)
            self.assertEqual(code, 2, args)
            self.assertIn("numtheory:", err)
        self.assertEqual(run("factor", "abc")[0], 2)
        self.assertEqual(run("bogus")[0], 2)


if __name__ == "__main__":
    unittest.main()
