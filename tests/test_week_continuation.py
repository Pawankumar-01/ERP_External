import unittest

from app.casesheet.protocols import continue_last_week_dose


def item(weeks, **kw):
    return {"name": "APD", "frequency": "1-0-1", "weeks": weeks, **kw}


class WeekContinuationTests(unittest.TestCase):
    def test_last_dose_continues_to_week_8(self):
        items = continue_last_week_dose([item(["1/4", "1/2", "1", "", "", "", "", ""])])
        self.assertEqual(items[0]["weeks"], ["1/4", "1/2", "1", "1", "1", "1", "1", "1"])
        self.assertEqual(items[0]["weeks_continued_from"], 3)

    def test_later_start_keeps_dash_prefix(self):
        items = continue_last_week_dose([item(["--", "--", "1/2", "1", "", "", "", ""])])
        self.assertEqual(items[0]["weeks"], ["--", "--", "1/2", "1", "1", "1", "1", "1"])

    def test_not_applied_to_sos_duration_stop_or_empty(self):
        sos = item(["", "", "", "", "", "", "", ""], frequency="SOS")
        limited = item(["1/2", "1", "", "", "", "", "", ""], duration="2 weeks")
        stopped = item(["1", "", "", "", "", "", "", ""], remarks="stop after week 1")
        empty = item([""] * 8)
        for it in (sos, limited, stopped, empty):
            before = list(it["weeks"])
            continue_last_week_dose([it])
            self.assertEqual(it["weeks"], before)
            self.assertNotIn("weeks_continued_from", it)

    def test_full_schedule_untouched(self):
        it = item(["1"] * 8)
        continue_last_week_dose([it])
        self.assertNotIn("weeks_continued_from", it)

    def test_tolerates_bad_input(self):
        self.assertEqual(continue_last_week_dose("x"), "x")
        continue_last_week_dose([None, "a", {"weeks": "nope"}])


if __name__ == "__main__":
    unittest.main()
