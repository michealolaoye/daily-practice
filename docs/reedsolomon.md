# reedsolomon.py

Reed-Solomon error correction over GF(256): add `nsym` parity bytes to a
message, then repair it after some bytes are damaged. Pure stdlib.

## Why

It is what lets a scratched QR code still scan. The pieces (a finite field,
Berlekamp-Massey, Chien search, Forney's formula) are each small, and I wanted
to see them fit together.

## API

```python
from reedsolomon import encode, decode, Uncorrectable

word = encode(b"hello", 4)                    # b"hello" + 4 parity bytes
message, positions = decode(damaged, 4)       # positions = bytes it changed
message, positions = decode(damaged, 4, [0, 3])  # 0 and 3 are known to be bad
```

Field polynomial `0x11d`, generator 2, first root `2^0`: the QR code choices. A
codeword is at most 255 bytes.

## What it can repair

`2 * errors + erasures <= nsym`. An erasure (damage at a known position) costs
half as much as an error.

Beyond that limit there are two outcomes. Usually `decode` raises
`Uncorrectable`. Sometimes the damaged word lies within the limit of a
*different* codeword, and that one is returned with no warning. This is a
property of the code, not of the decoder, so if wrong data matters, put a
checksum inside the message.

## Command line

```
python scripts/reedsolomon.py encode --nsym 4 68656c6c6f
python scripts/reedsolomon.py decode --nsym 4 <hex> --erase 0,3
```

Exit code 0 for success, 1 when the word cannot be repaired, 2 for bad input.

A full 255 byte word with 16 errors and 32 parity bytes took about 3.6 ms here.

## How it was checked

The multiplication tables against shift-and-add for all 65536 pairs, the parity
against the QR code "HELLO WORLD" example, and random damage up to the limit.
The strongest test uses 2 byte messages, where all 65536 codewords can be
listed: for received words with up to 5 parity bytes, `decode` has to return
exactly the codeword the search finds, or refuse when there is none.

## Redundant checks

Mutation testing showed that several safety checks overlap:

- The number-of-positions check does matter. Without it `9f426766d32a` with 6
  parity bytes divides by zero instead of being refused. No test caught that at
  first; there is one now.
- Removing the locator degree check, the final syndrome check, or the stripping
  of trailing zeros changed nothing, in the tests or on 200,000 random words.
  The position count already covers the first. I kept all three as cheap guards.
