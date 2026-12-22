# fmindex.py

An FM-index: find where a pattern occurs in a text using only its
Burrows-Wheeler transform plus some small tables, then read slices of the text
back out of the same structure. Pure stdlib.

## Why

`suffixarray.py` answers the same questions with the whole text and an array of
n positions. The FM-index keeps the transform, a table of counts every 32 places,
and only every `sample`-th position, and still answers. That trade of space for
a few extra steps per answer is the whole idea behind tools like bowtie and bwa.

## API

```python
from fmindex import FMIndex

index = FMIndex(b"banana", sample=16)
index.count(b"ana")      # 2
index.locate(b"ana")     # [1, 3], sorted, overlapping matches included
index.extract(1, 4)      # b"ana"
len(index)               # 6
```

- The text is bytes, so offsets are byte offsets (an accented letter in UTF-8 is
  two).
- The empty pattern matches at every offset from 0 to `len(text)`, like
  `str.count("")`.
- A smaller `sample` makes `locate` and `extract` faster and the index larger.

## How it works

1. Sort every suffix of the text plus an end marker (doubling the compared length
   each round).
2. Write the byte before each suffix: that column is the transform.
3. To find a pattern, walk it backwards from its last byte, narrowing a range of
   rows with `first[b] + occ(b, row)` at each step.
4. To turn a row into a text offset, step to the previous suffix with the same
   formula until a row whose offset was kept; the number of steps is added back.
5. To extract, start at the first kept offset at or after the end and step
   backwards, collecting bytes.

The construction is the slow and memory-hungry part (100,000 random bytes takes
about 2 s). Queries do not touch the text.

## Command line

```
python scripts/fmindex.py count FILE PATTERN
python scripts/fmindex.py locate FILE PATTERN
python scripts/fmindex.py extract FILE START END
python scripts/fmindex.py bwt FILE            # the transform in hex, $ for the marker
```

`--sample N` sets the sampling. Exit code 0 on success, 2 for bad input.

## How it was checked

- The suffix array against sorting the suffixes, and the transform against sorting
  all rotations, on texts with one, two, three and 200 distinct bytes.
- Every pattern up to length 5 over a small alphabet, against a scan that also
  finds overlapping matches, on 150 texts with sampling from 1 to 8.
- Real substrings of larger texts, texts whose length is around the 32-place
  spacing, bytes `00` and `ff`, and a 20,000 byte text.
- Every possible slice of texts for every sampling from 1 to 9.

Twenty-one deliberate changes were made to the code. Eighteen are caught. The other three
cannot change any answer: growing the compared length by one instead of doubling
only slows the sort, the end marker is never compared past the end of the text,
and continuing after the range is empty keeps it empty.
