#!/usr/bin/env python3
"""Calendar arithmetic on the proleptic Gregorian calendar, from the formulas.

Day counts, weekdays, ISO week dates, ordinal dates, month arithmetic with
clamping, calendar differences and Easter, for years 1 to 9999 (the range of
datetime.date, which the tests use as the judge). Dates are (year, month, day).

    datecalc.py weekday 2026-12-23
    datecalc.py iso 2026-12-28
    datecalc.py add-months 2026-01-31 1
    datecalc.py diff 2024-02-29 2026-12-23
    datecalc.py days 2026-01-01 2026-12-23
    datecalc.py easter 2027
"""

import sys

MIN_YEAR, MAX_YEAR = 1, 9999
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def is_leap(year):
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def days_in_month(year, month):
    if not 1 <= month <= 12:
        raise ValueError(f"month {month} is not between 1 and 12")
    return 29 if month == 2 and is_leap(year) else (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[month - 1]


def check(date):
    year, month, day = date
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise ValueError(f"year {year} is outside {MIN_YEAR}..{MAX_YEAR}")
    if not 1 <= day <= days_in_month(year, month):
        raise ValueError(f"{year:04d}-{month:02d}-{day:02d} is not a date")
    return date


def days_from_civil(date):
    """Days since 1970-01-01, which is day 0. Years run from March so that the leap day is last."""
    year, month, day = check(date)
    if month <= 2:
        year -= 1
    era = year // 400
    year_of_era = year - era * 400
    shifted = (month + 9) % 12  # March is 0
    day_of_year = (153 * shifted + 2) // 5 + day - 1
    day_of_era = year_of_era * 365 + year_of_era // 4 - year_of_era // 100 + day_of_year
    return era * 146097 + day_of_era - 719468


def civil_from_days(days):
    days += 719468
    era = days // 146097
    day_of_era = days - era * 146097
    year_of_era = (day_of_era - day_of_era // 1460 + day_of_era // 36524 - day_of_era // 146096) // 365
    day_of_year = day_of_era - (365 * year_of_era + year_of_era // 4 - year_of_era // 100)
    shifted = (5 * day_of_year + 2) // 153
    day = day_of_year - (153 * shifted + 2) // 5 + 1
    month = shifted + 3 if shifted < 10 else shifted - 9
    year = year_of_era + era * 400 + (month <= 2)
    return check((year, month, day))


def weekday(date):
    """0 is Monday, 6 is Sunday. 1970-01-01 was a Thursday."""
    return (days_from_civil(date) + 3) % 7


def ordinal(date):
    """The day of the year, 1 to 366."""
    year = check(date)[0]
    return days_from_civil(date) - days_from_civil((year, 1, 1)) + 1


def from_ordinal(year, day_of_year):
    if not 1 <= day_of_year <= (366 if is_leap(year) else 365):
        raise ValueError(f"day {day_of_year} is not in year {year}")
    return civil_from_days(days_from_civil((year, 1, 1)) + day_of_year - 1)


def iso_week(date):
    """(ISO year, week 1..53, weekday 1..7 with 1 = Monday). Week 1 holds the year's first Thursday."""
    days = days_from_civil(date)
    thursday = civil_from_days(days - weekday(date) + 3)  # the Thursday of this week
    year = thursday[0]
    return year, (ordinal(thursday) - 1) // 7 + 1, weekday(date) + 1


def from_iso_week(year, week, day):
    if not 1 <= day <= 7:
        raise ValueError(f"weekday {day} is not between 1 and 7")
    # January 4th is always in week 1.
    jan4 = days_from_civil((year, 1, 4))
    monday_of_week_1 = jan4 - (jan4 + 3) % 7
    weeks = 53 if iso_week((year, 12, 28))[1] == 53 else 52
    if not 1 <= week <= weeks:
        raise ValueError(f"year {year} has {weeks} ISO weeks, not {week}")
    return civil_from_days(monday_of_week_1 + (week - 1) * 7 + day - 1)


def add_days(date, n):
    return civil_from_days(days_from_civil(date) + n)


def add_months(date, n):
    """Move by n months; a day that does not exist in the target month becomes its last day."""
    year, month, day = check(date)
    index = year * 12 + (month - 1) + n
    year, month = index // 12, index % 12 + 1
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise ValueError(f"year {year} is outside {MIN_YEAR}..{MAX_YEAR}")
    return (year, month, min(day, days_in_month(year, month)))


def diff(start, end):
    """(years, months, days) from start to end: whole months as far as they fit, then the days left over."""
    if days_from_civil(start) > days_from_civil(end):
        raise ValueError("start is after end")
    months = (end[0] - start[0]) * 12 + end[1] - start[1]
    if add_months(start, months) > end:
        months -= 1
    rest = days_from_civil(end) - days_from_civil(add_months(start, months))
    return months // 12, months % 12, rest


def easter(year):
    """Gregorian Easter Sunday (the Meeus/Jones/Butcher algorithm)."""
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise ValueError(f"year {year} is outside {MIN_YEAR}..{MAX_YEAR}")
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return (year, month, day)


def parse(text):
    parts = text.split("-")
    if len(parts) != 3 or not all(p.isascii() and p.isdigit() for p in parts):
        raise ValueError(f"{text!r} is not a date written YYYY-MM-DD")
    return check(tuple(int(p) for p in parts))


def fmt(date):
    return "%04d-%02d-%02d" % date


def main(argv):
    usage = ("usage: datecalc.py weekday D | iso D | ordinal D | add-months D N | "
             "diff A B | days A B | easter YEAR\n")
    try:
        command, *args = argv
        if command == "weekday" and len(args) == 1:
            print(WEEKDAYS[weekday(parse(args[0]))])
        elif command == "iso" and len(args) == 1:
            print("%04d-W%02d-%d" % iso_week(parse(args[0])))
        elif command == "ordinal" and len(args) == 1:
            print(ordinal(parse(args[0])))
        elif command == "add-months" and len(args) == 2:
            print(fmt(add_months(parse(args[0]), int(args[1]))))
        elif command == "diff" and len(args) == 2:
            print("%d years, %d months, %d days" % diff(parse(args[0]), parse(args[1])))
        elif command == "days" and len(args) == 2:
            print(days_from_civil(parse(args[1])) - days_from_civil(parse(args[0])))
        elif command == "easter" and len(args) == 1:
            print(fmt(easter(int(args[0]))))
        else:
            raise ValueError("bad command or wrong number of arguments\n" + usage.strip())
    except ValueError as error:
        print(f"datecalc.py: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
