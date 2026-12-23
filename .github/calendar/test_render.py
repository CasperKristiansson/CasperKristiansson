import unittest
from datetime import date
from xml.etree import ElementTree

import render


def sample(start, stop):
    return [
        {"date": (start + i * render.DAY).isoformat(),
         "contributionCount": 1, "contributionLevel": "FIRST_QUARTILE"}
        for i in range((stop - start).days)
    ]


class CalendarTests(unittest.TestCase):
    def test_complete_days_sunday_alignment_and_leap_year(self):
        for today, expected in [
            (date(2026, 12, 22), date(2025, 12, 21)),
            (date(2024, 2, 29), date(2023, 2, 26)),
            (date(2025, 1, 1), date(2023, 12, 31)),
        ]:
            with self.subTest(today=today):
                spans = []

                def record(start, stop):
                    spans.append((start, stop))
                    return sample(start, stop)

                days = render.load_calendar(today, record)
                self.assertEqual(len(days), (today - expected).days)
                self.assertEqual(spans[0][0], expected)
                self.assertEqual(spans[-1][1], today)
                self.assertEqual(len(spans), 14)
                self.assertTrue(all((b - a).days == 28 for a, b in spans[:-1]))
                for previous, following in zip(spans, spans[1:]):
                    self.assertEqual(previous[1], following[0])

    def test_bad_input_never_replaces_calendar(self):
        today = date(2026, 12, 22)
        for field, value in [
            ("date", "2025-12-22"),
            ("contributionCount", -1),
            ("contributionCount", True),
            ("contributionLevel", '<script>'),
        ]:
            def bad(start, stop):
                rows = sample(start, stop)
                rows[0][field] = value
                return rows

            with self.subTest(value=value), self.assertRaises((ValueError, KeyError)):
                render.load_calendar(today, bad)
        with self.assertRaises(ValueError):
            render.load_calendar(today, lambda start, stop: sample(start, stop)[:-1])
        with self.assertRaises(ValueError):
            render.load_calendar(today, lambda a, b: [
                dict(row, contributionCount=0, contributionLevel="NONE") for row in sample(a, b)
            ])

    def test_streaks_and_scaling(self):
        days = [(n, "#40c463") for n in (0, 3, 4, 2, 0, 6)]
        self.assertEqual(render.statistics(days), (1, 3, 6, 2.5))
        self.assertEqual(render.statistics(days[:-1]), (0, 3, 4, 1.8))
        self.assertIn("M0 -24.0", render.column(5, 6, 6, "#40c463"))
        self.assertIn("M0 -12.0", render.column(1, 3, 6, "#40c463"))

    def test_full_year_svg(self):
        days = render.load_calendar(date(2026, 12, 22), sample)
        svg = render.render(days)
        self.assertEqual(svg, render.render(days))
        root = ElementTree.fromstring(svg)
        self.assertEqual(root.get("viewBox"), "0 0 480 330")
        self.assertEqual(len(root.findall(".//*[@class='left']")), 366)
        self.assertIn("Current streak 366 days", svg)
        self.assertNotIn("foreignObject", svg)
        self.assertNotIn("<script", svg)


if __name__ == "__main__":
    unittest.main()
