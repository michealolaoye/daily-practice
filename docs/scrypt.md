# scrypt.py

scrypt (RFC 7914), the password hash that is expensive in memory as well as time.
The Salsa20/8 core, BlockMix and ROMix are written out; only PBKDF2-HMAC-SHA256,
the outer layer, comes from `hashlib`.

## Why

PBKDF2 can be sped up a thousand times with a graphics card because it needs no
memory. scrypt fills a big table and then reads it in an order that depends on
the data, so a fast attacker needs the memory as well. Writing ROMix myself made
that idea concrete.

Pure Python is slow. `N = 1024, r = 8` takes about 1 s here, and the usual
`N = 16384` would take 15 s or more. Use `hashlib.scrypt` for anything real.

## API

```python
from scrypt import scrypt

key = scrypt(b"password", b"salt", n=1024, r=8, p=1, dklen=32)
```

`n` is a power of two of at least 2. `r` and `p` are at least 1. `maxmem` (default
32 MiB) refuses parameters that would need more table than that.
`ValueError` for any invalid parameter.

## Command line

```
printf %s secret | python scripts/scrypt.py 73616c74 --n 1024 --r 8 --p 1 --len 32
```

The salt is hex. The password comes from standard input, byte for byte (a trailing
newline is part of it), so it stays out of the process list. Exit code 0 on
success, 2 for invalid parameters.

## How it was checked

- Both RFC 7914 test vectors and the RFC's Salsa20/8 example.
- 30 random parameter sets against `hashlib.scrypt`: N from 2 to 256, r 1 to 4, p 1 to 3,
  output lengths from 1 to 100, passwords of 0, 1, 7, 64, 65 and 130 bytes (the HMAC key
  size boundary) and random salts. Every small N, r, p combination too, and a run with
  N = 512, r = 8.
- Invalid parameters are refused wherever `hashlib` refuses them.
- BlockMix's reordering is checked against the chain written out by hand.

## Mutation checks

Eighteen deliberate changes, fifteen caught. The three survivors cannot change an
answer in practice:

- Reading the table index from only the low 32 bits of the last block instead of
  64: the same when N is at most 2^32, and a larger table needs over a terabyte even at the
  smallest r.
- Not checking `p < 1`, and allowing `dklen = 0`: `hashlib.pbkdf2_hmac` refuses both with the
  same `ValueError`, so the result is the same.
