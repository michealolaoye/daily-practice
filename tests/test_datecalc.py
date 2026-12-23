import datetime
import os
import random
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "datecalc.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from datecalc import (  # noqa: E402
    add_days, add_months, civil_from_days, days_from_civil, days_in_month, diff, easter, from_iso_week,
    from_ordinal, is_leap, iso_week, ordinal, parse, weekday,
)

EPOCH_ORDINAL = datetime.date(1970, 1, 1).toordinal()
FIRST = datetime.date.min.toordinal()
LAST = datetime.date.max.toordinal()


def run(*args):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], capture_output=True)
    return p.returncode, p.stdout.decode().replace("\r\n", "\n"), p.stderr.decode()


def triple(d):
    return (d.year, d.month, d.day)


def days_to_check():
    """Every day of the first two 400-year cycles, and around every month and year end up to 9999."""
    yield from range(FIRST, FIRST + 2 * 146097)
    for year in range(1, 10000):
        for month in range(1, 13):
            first = datetime.date(year, month, 1).toordinal()
            for offset in (-2, -1, 0, 1, 2):
                yield first + offset
        jan1 = datetime.date(year, 1, 1).toordinal()
        yield from range(jan1 - 5, jan1 + 6)


class EveryDayTest(unittest.TestCase):
    """About 400,000 days, against datetime."""

    def test_day_counts_weekdays_and_iso_weeks(self):
        checked = 0
        for ordinal_day in days_to_check():
            if not FIRST + 5 <= ordinal_day <= LAST - 5:
                continue
            d = datetime.date.fromordinal(ordinal_day)
            date = (d.year, d.month, d.day)
            n = days_from_civil(date)
            if n != ordinal_day - EPOCH_ORDINAL:
                self.fail(f"days_from_civil{date} = {n}")
            if civil_from_days(n) != date:
                self.fail(f"civil_from_days({n})")
            if weekday(date) != d.weekday():
                self.fail(f"weekday{date}")
            if iso_week(date) != tuple(d.isocalendar()):
                self.fail(f"iso_week{date}: {iso_week(date)} != {tuple(d.isocalendar())}")
            if ordinal(date) != d.timetuple().tm_yday:
                self.fail(f"ordinal{date}")
            if from_iso_week(*iso_week(date)) != date:
                self.fail(f"from_iso_week{date}")
            if from_ordinal(d.year, ordinal(date)) != date:
                self.fail(f"from_ordinal{date}")
            checked += 1
        self.assertGreater(checked, 400000)

    def test_the_ends_of_the_range(self):
        self.assertEqual(civil_from_days(FIRST - EPOCH_ORDINAL), (1, 1, 1))
        self.assertEqual(civil_from_days(LAST - EPOCH_ORDINAL), (9999, 12, 31))
        with self.assertRaises(ValueError):
            civil_from_days(FIRST - EPOCH_ORDINAL - 1)
        with self.assertRaises(ValueError):
            civil_from_days(LAST - EPOCH_ORDINAL + 1)
        self.assertEqual(weekday((1, 1, 1)), 0)
        self.assertEqual(iso_week((9999, 12, 31))[0], 9999)


class FieldsTest(unittest.TestCase):
    def test_leap_years_and_month_lengths(self):
        for year in range(1, 10000):
            self.assertEqual(is_leap(year), datetime.date(year, 3, 1).toordinal() - datetime.date(year, 2, 1).toordinal() == 29)
        self.assertEqual([is_leap(y) for y in (1900, 2000, 2024, 2100, 2400)], [False, True, True, False, True])
        self.assertEqual([days_in_month(2023, m) for m in range(1, 13)], [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
        self.assertEqual(days_in_month(2024, 2), 29)

    def test_invalid_dates_are_refused(self):
        for date in ((2023, 2, 29), (2024, 2, 30), (2024, 4, 31), (2024, 0, 1), (2024, 13, 1),
                     (2024, 1, 0), (0, 1, 1), (10000, 1, 1), (1900, 2, 29)):
            with self.assertRaises(ValueError, msg=str(date)):
                days_from_civil(date)
        for text in ("2024-2-30", "2024/01/01", "20240101", "2024-01", "a-b-c", "2024-01-+1", "2024-01-1١"):
            with self.assertRaises(ValueError, msg=text):
                parse(text)
        self.assertEqual(parse("0001-01-01"), (1, 1, 1))

    def test_iso_week_edges(self):
        self.assertEqual(iso_week((2021, 1, 3)), (2020, 53, 7))
        self.assertEqual(iso_week((2026, 12, 28)), (2026, 53, 1))
        self.assertEqual(iso_week((2024, 12, 30)), (2025, 1, 1))
        self.assertEqual(from_iso_week(2026, 53, 1), (2026, 12, 28))
        for args in ((2025, 53, 1), (2025, 0, 1), (2025, 1, 0), (2025, 1, 8)):
            with self.assertRaises(ValueError):
                from_iso_week(*args)
        with self.assertRaises(ValueError):
            from_ordinal(2023, 366)


class MonthsTest(unittest.TestCase):
    def test_clamping_known_cases(self):
        self.assertEqual(add_months((2026, 1, 31), 1), (2026, 2, 28))
        self.assertEqual(add_months((2024, 1, 31), 1), (2024, 2, 29))
        self.assertEqual(add_months((2024, 2, 29), 12), (2025, 2, 28))
        self.assertEqual(add_months((2024, 3, 31), -1), (2024, 2, 29))
        self.assertEqual(add_months((2026, 12, 23), 1), (2027, 1, 23))
        self.assertEqual(add_months((2026, 1, 15), -13), (2024, 12, 15))
        self.assertEqual(add_months((2026, 5, 5), 0), (2026, 5, 5))
        for date, n in (((9999, 12, 1), 1), ((1, 1, 1), -1)):
            with self.assertRaises(ValueError):
                add_months(date, n)

    def test_against_a_day_by_day_walk(self):
        rng = random.Random(1)
        for _ in range(3000):
            d = datetime.date.fromordinal(rng.randrange(FIRST + 30000, LAST - 30000))
            n = rng.randrange(-300, 300)
            index = d.year * 12 + d.month - 1 + n
            year, month = index // 12, index % 12 + 1
            day = d.day
            while True:
                try:
                    want = datetime.date(year, month, day)
                    break
                except ValueError:
                    day -= 1
            self.assertEqual(add_months(triple(d), n), triple(want))

    def test_diff_adds_back_and_is_the_largest_that_fits(self):
        rng = random.Random(2)
        for _ in range(5000):
            a = rng.randrange(FIRST, LAST - 30000)
            b = a + rng.choice([0, 1, 27, 28, 29, 30, 31, 32, 365, 366, rng.randrange(0, 30000)])
            start, end = triple(datetime.date.fromordinal(a)), triple(datetime.date.fromordinal(b))
            years, months, days = diff(start, end)
            self.assertTrue(0 <= months < 12 and days >= 0)
            self.assertEqual(add_days(add_months(start, years * 12 + months), days), end)
            total = years * 12 + months
            try:
                self.assertGreater(add_months(start, total + 1), end)
            except ValueError:
                pass  # past year 9999
            self.assertLess(days, 32)

    def test_diff_known_cases(self):
        self.assertEqual(diff((2024, 2, 29), (2026, 12, 23)), (2, 9, 24))
        self.assertEqual(diff((2026, 1, 31), (2026, 3, 1)), (0, 1, 1))
        self.assertEqual(diff((2026, 1, 31), (2026, 2, 28)), (0, 1, 0))  # Jan 31 + 1 month clamps to Feb 28
        self.assertEqual(diff((2026, 1, 31), (2026, 2, 27)), (0, 0, 27))
        self.assertEqual(diff((2020, 2, 29), (2024, 2, 29)), (4, 0, 0))
        self.assertEqual(diff((2026, 5, 5), (2026, 5, 5)), (0, 0, 0))
        with self.assertRaises(ValueError):
            diff((2026, 5, 6), (2026, 5, 5))


class EasterTest(unittest.TestCase):
    def test_known_dates(self):
        known = {1818: (3, 22), 1943: (4, 25), 1961: (4, 2), 1999: (4, 4), 2000: (4, 23), 2008: (3, 23),
                 2019: (4, 21), 2024: (3, 31), 2025: (4, 20), 2026: (4, 5), 2027: (3, 28), 2038: (4, 25),
                 2285: (3, 22)}
        for year, (month, day) in known.items():
            self.assertEqual(easter(year), (year, month, day), year)

    def test_against_the_older_gauss_computation(self):
        """Gauss's rules with the two exceptions, written another way, for 1583 to 9999."""
        for year in range(1583, 10000):
            a, b, c = year % 19, year % 4, year % 7
            k = year // 100
            p = (13 + 8 * k) // 25
            q = k // 4
            m = (15 - p + k - q) % 30
            n = (4 + k - q) % 7
            d = (19 * a + m) % 30
            e = (2 * b + 4 * c + 6 * d + n) % 7
            march = 22 + d + e
            if march > 31:
                month, day = 4, march - 31
                if (d == 29 and e == 6):
                    day = 19
                elif d == 28 and e == 6 and (11 * m + 11) % 30 < 19:
                    day = 18
            else:
                month, day = 3, march
            self.assertEqual(easter(year), (year, month, day), year)

    def test_always_a_sunday_in_the_allowed_window(self):
        for year in range(1, 10000):
            _, month, day = easter(year)
            self.assertEqual(weekday((year, month, day)), 6, year)
            self.assertTrue((3, 22) <= (month, day) <= (4, 25), year)


class CliTest(unittest.TestCase):
    def test_commands(self):
        for args, want in ((("weekday", "2026-12-23"), "Wednesday"), (("iso", "2026-12-28"), "2026-W53-1"),
                           (("ordinal", "2024-12-31"), "366"), (("add-months", "2026-01-31", "1"), "2026-02-28"),
                           (("diff", "2024-02-29", "2026-12-23"), "2 years, 9 months, 24 days"),
                           (("days", "2026-01-01", "2026-12-23"), "356"), (("easter", "2027"), "2027-03-28")):
            self.assertEqual(run(*args), (0, want + "\n", ""), args)
        for args in ((), ("weekday",), ("weekday", "2026-02-30"), ("diff", "2026-05-06", "2026-05-05"),
                     ("easter", "x"), ("add-months", "2026-01-01", "1.5"), ("nope", "1"), ("easter", "10000")):
            code, out, err = run(*args)
            self.assertEqual((code, out), (2, ""), args)
            self.assertTrue(err)


if __name__ == "__main__":
    unittest.main()
