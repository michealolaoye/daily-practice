# numtheory.py

Primality testing, factoring and modular arithmetic for integers of any size:
Miller-Rabin, Pollard's rho, extended gcd, modular inverses, the Chinese
remainder theorem, Euler's totient, divisors, the Jacobi symbol and modular
square roots. Pure stdlib.

## Why

Python's big integers make number theory pleasant: `pow(a, d, n)` is already
fast modular exponentiation, so the interesting part is the algorithms around
it. I wanted to write Miller-Rabin and Pollard's rho from the descriptions, then
try to break them with the numbers that are known to fool naive versions
(Carmichael numbers and strong pseudoprimes) and with prime squares and prime
powers, the classic awkward inputs for rho.

## API

```python
from numtheory import *

is_prime(2**127 - 1)                 # True
factorize(600851475143)              # {71: 1, 839: 1, 1471: 1, 6857: 1}
factorize(2**64 + 1)                 # {274177: 1, 67280421310721: 1}
next_prime(100)                      # 101

egcd(240, 46)                        # (2, -9, 47):  240*-9 + 46*47 == 2
modinv(3, 11)                        # 4
crt([2, 3, 2], [3, 5, 7])            # (23, 105)
totient(36), divisors(28)            # 12, [1, 2, 4, 7, 14, 28]
jacobi(5, 21)                        # 1
sqrt_mod(10, 13)                     # 7      (7*7 % 13 == 10); None if not a square
```

- `is_prime` is **deterministic for n < 3.3 * 10^24** (the first 13 primes as
  bases are proven enough). Above that it adds 12 more fixed bases. No composite
  is known that passes them, but that is not a proof, so treat a "prime" answer
  for huge numbers as overwhelmingly likely rather than certain. A "composite"
  answer is always certain.
- `factorize(n)` returns `{prime: exponent}` sorted by prime; `factorize(1)` is
  `{}`. It strips primes below 100, then splits what is left with Pollard's rho
  (Brent's variant). The random choices are seeded from `n`, so the same input
  takes the same path every time.
- Rho finds a factor in roughly the square root of the smallest prime factor
  in steps. A product of two 40-bit primes takes a fraction of a second; two
  64-bit primes would take hours, and this is not a quadratic sieve.
- `modinv`, `crt` and the totient/divisor functions raise `ValueError` for
  impossible input (no inverse, inconsistent congruences, non-positive `n`).
  `crt` handles moduli that are not coprime, and returns the smallest solution
  with the combined modulus.
- Non-integers, including floats and booleans, raise `TypeError`.

## CLI usage

```
numtheory.py isprime N | factor N | totient N | divisors N | nextprime N
numtheory.py modinv A M | sqrtmod A P | crt R:M [R:M ...]
```

## Real example

```
$ python scripts/numtheory.py factor 600851475143
600851475143 = 71 * 839 * 1471 * 6857
$ python scripts/numtheory.py factor 18446744073709551617
18446744073709551617 = 274177 * 67280421310721
$ python scripts/numtheory.py isprime 3215031751; echo $?
composite
1
$ python scripts/numtheory.py crt 2:3 3:5 2:7
x = 23 (mod 105)
$ python scripts/numtheory.py sqrtmod 10 13
7
$ python scripts/numtheory.py crt 1:2 0:4; echo $?
numtheory: inconsistent congruences: x = 1 (mod 2) and x = 0 (mod 4)
2
```

`3215031751` is a strong pseudoprime to the bases 2, 3, 5 and 7, so a
Miller-Rabin using only those would call it prime.

## Exit codes

- `0` - success (`isprime`: the number is prime; `sqrtmod`: a root exists).
- `1` - `isprime`: composite; `sqrtmod`: not a square.
- `2` - bad input (zero for `factor`, no inverse, inconsistent congruences,
  malformed `R:M`) or a usage error.

## Design notes

- **Miller-Rabin.** Write `n - 1 = 2^s * d`; a witness `a` proves `n` composite
  unless `a^d` is 1 or some square along the way reaches `n - 1`. Small primes
  are tried as divisors first, which also settles every `n` below 100.
- **Brent's rho.** Instead of comparing the tortoise and hare every step, it
  multiplies the differences together and takes one gcd per batch of 128 steps.
  If the batch overshoots (the gcd comes out as `n`), it replays the batch one
  step at a time.
- **Perfect squares are split before rho.** A number that is a perfect square
  is divided by its integer square root directly. I expected rho to fail on
  `p^2` (the sequence can cycle modulo `p` and modulo `p^2` together) and it
  turned out not to with this implementation, but the shortcut is cheap, avoids
  depending on that, and the tests cover squares and fourth powers of primes up
  to 2^61 - 1.
- **A stack, not recursion.** Factors go on a stack; each is either prime
  (recorded) or split again.
- **Extended gcd is iterative** and normalises the sign, so `g` is never
  negative.
- **CRT combines one congruence at a time**, using `egcd` on the running modulus
  and the new one. If their gcd does not divide the difference of residues, the
  system has no solution.
- **Tonelli-Shanks only when needed.** For `p = 3 (mod 4)` the root is a single
  `pow`. Otherwise it finds a non-residue and corrects the candidate step by
  step; primes like 998244353 (`119 * 2^23 + 1`) are the slow case and are
  tested.

## Running the tests

```
python -I tests/test_numtheory.py
```

26 tests (about 35 s; the CLI cases start a Python process each). `is_prime`
is compared with a sieve for every integer from -5 to 300,000; Carmichael
numbers and ten strong pseudoprimes (including ones that fool the first 12
primes as bases) are rejected and then factorised; Mersenne primes up to
2^607 - 1 are accepted. `factorize` is compared with trial division for every
n up to 20,000 and 300 random numbers up to 10^12, run on hard semiprimes, prime
powers and squares, and checked on random products of random primes.
`egcd`, `modinv`, `crt`, `totient`, `divisors` and `jacobi` are all compared
with brute-force definitions; `sqrt_mod` is checked on every residue of 17
primes (both `3 mod 4` and `1 mod 4`) and on random squares modulo 255-bit
primes. Cutting the Miller-Rabin bases down to 2, 3, 5, 7 makes the
pseudoprime test fail.
