#!/usr/bin/env python3
"""Number theory toolkit for big integers: primality, factoring, modular arithmetic.

  is_prime(n)         Miller-Rabin; deterministic for n < 3.3 * 10**24, and for larger
                      n it adds 12 more fixed bases (no known counterexample, but not a proof)
  factorize(n)        {prime: exponent} by trial division, then Pollard's rho (Brent)
  next_prime(n)       smallest prime > n
  egcd(a, b)          (g, x, y) with a*x + b*y == g
  modinv(a, m)        inverse of a modulo m (ValueError if gcd != 1)
  crt(residues, mods) x modulo lcm(mods), for compatible congruences, or ValueError
  totient(n), divisors(n)
  sqrt_mod(a, p)      a square root of a modulo an odd prime p (Tonelli-Shanks), or None
  jacobi(a, n)        Jacobi symbol

Pure stdlib; Python integers are unbounded, so everything works on huge inputs.
The CLI answers one question per command."""

import argparse
import math
import random
import sys

_SMALL_PRIMES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97)
_DETERMINISTIC_BASES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41)  # enough below 3.3e24
_EXTRA_BASES = (43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97)


def _check_int(n, name="n"):
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError(f"{name} must be an integer, got {n!r}")
    return n


def is_prime(n):
    _check_int(n)
    if n < 2:
        return False
    for p in _SMALL_PRIMES:
        if n == p:
            return True
        if n % p == 0:
            return False
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    bases = _DETERMINISTIC_BASES if n < 3_317_044_064_679_887_385_961_981 else _DETERMINISTIC_BASES + _EXTRA_BASES
    for a in bases:
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def next_prime(n):
    _check_int(n)
    n = max(n, 1) + 1
    if n <= 2:
        return 2
    if n % 2 == 0:
        n += 1
    while not is_prime(n):
        n += 2
    return n


def _rho(n, rng):
    """A non-trivial factor of the odd composite n (Brent's cycle detection)."""
    while True:
        y, c, m = rng.randrange(1, n), rng.randrange(1, n), 128
        g = r = q = 1
        x = ys = y
        while g == 1:
            x = y
            for _ in range(r):
                y = (y * y + c) % n
            k = 0
            while k < r and g == 1:
                ys = y
                for _ in range(min(m, r - k)):
                    y = (y * y + c) % n
                    q = q * abs(x - y) % n
                g = math.gcd(q, n)
                k += m
            r *= 2
        if g == n:
            g = 1
            while g == 1:  # the batch overshot: redo it one step at a time
                ys = (ys * ys + c) % n
                g = math.gcd(abs(x - ys), n)
        if g != n:
            return g


def factorize(n):
    """Prime factorisation as {prime: exponent}; factorize(1) == {}."""
    _check_int(n)
    if n < 1:
        raise ValueError("can only factorize positive integers")
    factors = {}
    for p in _SMALL_PRIMES:
        while n % p == 0:
            factors[p] = factors.get(p, 0) + 1
            n //= p
    rng = random.Random(n)  # seeded so the same input always takes the same path
    stack = [n] if n > 1 else []
    while stack:
        m = stack.pop()
        if m == 1:
            continue
        if is_prime(m):
            factors[m] = factors.get(m, 0) + 1
            continue
        root = math.isqrt(m)
        if root * root == m:
            stack += [root, root]
            continue
        d = _rho(m, rng)
        stack += [d, m // d]
    return dict(sorted(factors.items()))


def egcd(a, b):
    """(g, x, y) with a*x + b*y == g == gcd(a, b) >= 0."""
    _check_int(a, "a")
    _check_int(b, "b")
    x0, y0, x1, y1 = 1, 0, 0, 1
    while b:
        q, r = divmod(a, b)
        a, b = b, r
        x0, x1 = x1, x0 - q * x1
        y0, y1 = y1, y0 - q * y1
    if a < 0:
        a, x0, y0 = -a, -x0, -y0
    return a, x0, y0


def modinv(a, m):
    _check_int(a, "a")
    _check_int(m, "m")
    if m < 1:
        raise ValueError("modulus must be positive")
    g, x, _ = egcd(a % m, m)
    if g != 1:
        raise ValueError(f"{a} has no inverse modulo {m} (gcd is {g})")
    return x % m


def crt(residues, moduli):
    """Smallest non-negative x with x % m_i == r_i for all i, and the combined modulus."""
    residues, moduli = list(residues), list(moduli)
    if len(residues) != len(moduli) or not residues:
        raise ValueError("need the same non-zero number of residues and moduli")
    x, m = 0, 1
    for r, n in zip(residues, moduli):
        _check_int(r, "residue")
        _check_int(n, "modulus")
        if n < 1:
            raise ValueError("moduli must be positive")
        g, p, _ = egcd(m, n)
        if (r - x) % g:
            raise ValueError(f"inconsistent congruences: x = {x} (mod {m}) and x = {r % n} (mod {n})")
        lcm = m // g * n
        x = (x + m * ((r - x) // g * p % (n // g))) % lcm
        m = lcm
    return x, m


def totient(n):
    _check_int(n)
    if n < 1:
        raise ValueError("n must be positive")
    result = n
    for p in factorize(n):
        result = result // p * (p - 1)
    return result


def divisors(n):
    """All positive divisors, sorted."""
    _check_int(n)
    if n < 1:
        raise ValueError("n must be positive")
    divs = [1]
    for p, e in factorize(n).items():
        divs = [d * p ** k for d in divs for k in range(e + 1)]
    return sorted(divs)


def jacobi(a, n):
    _check_int(a, "a")
    _check_int(n, "n")
    if n < 1 or n % 2 == 0:
        raise ValueError("n must be a positive odd integer")
    a %= n
    result = 1
    while a:
        while a % 2 == 0:
            a //= 2
            if n % 8 in (3, 5):
                result = -result
        a, n = n, a
        if a % 4 == 3 and n % 4 == 3:
            result = -result
        a %= n
    return result if n == 1 else 0


def sqrt_mod(a, p):
    """A square root of a modulo the odd prime p, or None if a is not a square."""
    _check_int(a, "a")
    _check_int(p, "p")
    if p < 3 or not is_prime(p):
        raise ValueError("p must be an odd prime")
    a %= p
    if a == 0:
        return 0
    if pow(a, (p - 1) // 2, p) != 1:
        return None
    if p % 4 == 3:
        return pow(a, (p + 1) // 4, p)
    q, s = p - 1, 0
    while q % 2 == 0:
        q //= 2
        s += 1
    z = 2
    while pow(z, (p - 1) // 2, p) != p - 1:
        z += 1
    m, c, t, r = s, pow(z, q, p), pow(a, q, p), pow(a, (q + 1) // 2, p)
    while t != 1:
        i, t2 = 0, t
        while t2 != 1:
            t2 = t2 * t2 % p
            i += 1
        b = pow(c, 1 << (m - i - 1), p)
        m, c, t, r = i, b * b % p, t * b * b % p, r * b % p
    return r


def _format_factors(f):
    return " * ".join(str(p) if e == 1 else f"{p}^{e}" for p, e in f.items()) or "1"


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="numtheory.py",
        description="Primality, factoring and modular arithmetic for big integers.",
        epilog="Exit 0 on success (isprime exits 0 for prime, 1 for composite), 2 for usage errors or bad numbers.",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, helptext in (("isprime", "is N prime?"), ("factor", "prime factorisation of N"), ("totient", "Euler's phi of N"),
                           ("divisors", "all divisors of N"), ("nextprime", "smallest prime above N")):
        sub.add_parser(name, help=helptext).add_argument("n", type=int)
    p = sub.add_parser("modinv", help="inverse of A modulo M")
    p.add_argument("a", type=int)
    p.add_argument("m", type=int)
    p = sub.add_parser("sqrtmod", help="square root of A modulo the prime P")
    p.add_argument("a", type=int)
    p.add_argument("p", type=int)
    p = sub.add_parser("crt", help="solve x = R (mod M) for each R:M pair")
    p.add_argument("pairs", nargs="+", metavar="R:M")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "isprime":
            ok = is_prime(args.n)
            print("prime" if ok else "composite")
            return 0 if ok else 1
        if args.cmd == "factor":
            print(f"{args.n} = {_format_factors(factorize(args.n))}")
        elif args.cmd == "totient":
            print(totient(args.n))
        elif args.cmd == "divisors":
            print(" ".join(map(str, divisors(args.n))))
        elif args.cmd == "nextprime":
            print(next_prime(args.n))
        elif args.cmd == "modinv":
            print(modinv(args.a, args.m))
        elif args.cmd == "sqrtmod":
            root = sqrt_mod(args.a, args.p)
            if root is None:
                print(f"{args.a} is not a square modulo {args.p}")
                return 1
            print(root)
        else:
            try:
                pairs = [tuple(int(x) for x in s.split(":")) for s in args.pairs]
                if any(len(t) != 2 for t in pairs):
                    raise ValueError
            except ValueError:
                raise ValueError("write each congruence as R:M, e.g. 2:3") from None
            x, m = crt([r for r, _ in pairs], [n for _, n in pairs])
            print(f"x = {x} (mod {m})")
    except (ValueError, TypeError) as err:
        print(f"numtheory: {err}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
