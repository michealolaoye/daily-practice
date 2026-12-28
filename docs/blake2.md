# blake2.py

BLAKE2b and BLAKE2s (RFC 7693) in sequential mode, written out from the spec:
keyed hashing, salt, personalization and any digest length.

## Why

BLAKE2 is SHA-3-era design with a much smaller description than SHA-2: one mixing
function `G`, ten message schedules, and a parameter block XORed into the start
state. That parameter block is where the interesting options (key length, digest
length, salt, personalization) live, and it is easy to get one of them subtly
wrong. `hashlib` makes a perfect reference.

For real use, `hashlib.blake2b` / `blake2s`. Tree hashing is not implemented.

## API

```python
from blake2 import blake2b, blake2s, Blake2

h = blake2b(b"data", digest_size=32, key=b"secret", salt=b"...", person=b"app")
h.update(b"more"); h.digest(); h.hexdigest(); h.copy()
```

`Blake2(data, alg="b" | "s", ...)` is the underlying class. Limits are the
standard ones (b: digest/key 64, salt/person 16; s: 32, 32, 8, 8) and
`ValueError` is raised outside them. `update` after `digest` raises `ValueError`.

## Command line

```
blake2.py [--alg b|s] [--len N] [--key HEX] [--salt HEX] [--person HEX] [FILE ...]
```

Prints `digest  name` per file (`-` for standard input). Exit codes: 0 ok, 1 a file
could not be read, 2 bad arguments.

## How it is tested

`python -I tests/test_blake2.py` (12 tests, about 3 s):

- RFC 7693 appendix A and B "abc", and the empty message.
- Every length from 0 to three blocks plus a few, for both variants.
- Every digest size, every key length (0 to the maximum), every split of the
  salt/person budget, and 300 random combinations of everything at once.
- Chunked `update` calls in awkward sizes equal one-shot hashing; `copy` is
  independent; the limits agree with what `hashlib` refuses.

Mutation check: 26 mutants, 24 caught. Two survive: dropping the high word of the
byte counter (it only matters beyond 2^64 bytes for BLAKE2b and 4 GiB for BLAKE2s,
which no test should hash), and `copy` not copying the state list (harmless,
because `_compress` replaces the list instead of changing it in place).
