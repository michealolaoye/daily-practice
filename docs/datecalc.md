# datecalc.py

Calendar arithmetic on the proleptic Gregorian calendar, written from the
formulas and checked against `datetime`: days since 1970, weekdays, ISO week
dates, day of the year, adding months, differences and Easter. Pure stdlib.

## Why

I always reach for a library for dates, and I could not have said how one turns
a day number back into a year, month and day without a table. The trick is to
start the year in March, so the leap day comes last, and to count in 400-year
cycles of 146,097 days.

## API

Dates are `(year, month, day)` tuples, years 1 to 9999 (the range of `datetime.date`).
Invalid dates raise `ValueError`.

```python
from datecalc import *

days_from_civil((2026, 12, 23))     # 20810, days since 1970-01-01
civil_from_days(20810)              # (2026, 12, 23)
weekday((2026, 12, 23))             # 2 (Monday is 0)
iso_week((2026, 12, 28))            # (2026, 53, 1)
from_iso_week(2026, 53, 1)          # (2026, 12, 28)
ordinal((2024, 12, 31))             # 366
add_months((2026, 1, 31), 1)        # (2026, 2, 28), clamped
diff((2024, 2, 29), (2026, 12, 23)) # (2, 9, 24): years, months, days
easter(2027)                        # (2027, 3, 28)
```

`diff` returns the most whole months that fit when added with `add_months`
(clamping included), and then the days left. So Jan 31 to Feb 28 is one
month and no days, because Jan 31 plus one month is Feb 28. Adding the result
back always gives the end date.

## Command line

```
python scripts/datecalc.py weekday 2026-12-23
python scripts/datecalc.py iso 2026-12-28
python scripts/datecalc.py ordinal 2024-12-31
python scripts/datecalc.py add-months 2026-01-31 1
python scripts/datecalc.py diff 2024-02-29 2026-12-23
python scripts/datecalc.py days 2026-01-01 2026-12-23
python scripts/datecalc.py easter 2027
```

Exit code 0 on success, 2 for a bad date or bad usage.

## How it was checked

- About 400,000 days against `datetime`: every day of the first two 400-year cycles,
  plus the days around every month start and every year start up to 9999. Each is
  checked for day count, the reverse conversion, weekday, ISO week, day of the
  year and both round trips.
- Months against a plain "step the day down until the date exists" loop, and `diff`
  by adding the answer back and checking that one more month would overshoot.
- Easter against thirteen known dates and against Gauss's older method (a
  second algorithm, written differently) for every year from 1583 to 9999, and
  that it is always a Sunday between March 22 and April 25.

## Mutation checks

Twenty changes, nineteen caught. The survivor changes the ISO week-count test from
December 28 to December 31, which gives the same answer: a year has 53 weeks only
when December 31 is a Thursday or a Friday, and then it is in week 53 too.

## Two mistakes of mine the tests found

- An infinite loop in my own month test, which stepped a date to before year 1.
- I expected January 31 to February 28 to be 28 days, not one month. It is one month
  under the rule above, and the doc now says so.
