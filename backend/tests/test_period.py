from datetime import date, datetime, timezone
from unittest.mock import patch

from django.http import QueryDict
from django.test import SimpleTestCase

from src.services import period, statistics_service


class PeriodUnitTests(SimpleTestCase):
    def test_today_uses_the_sao_paulo_date_across_utc_midnight(self):
        instant = datetime(2026, 1, 15, 1, 30, tzinfo=timezone.utc)

        with patch.object(period, "datetime") as clock:
            clock.now.side_effect = instant.astimezone
            local_date = period.today()

        self.assertEqual(local_date.isoformat(), "2026-01-14")

    def test_inclusive_days_counts_both_dates(self):
        # Arrange
        start = date(2025, 4, 10)
        end = date(2025, 4, 14)

        # Act
        result = period.inclusive_days(start, end)

        # Assert
        self.assertEqual(result, 5)


class StatisticsPeriodTests(SimpleTestCase):
    def setUp(self):
        clock = patch.object(
            statistics_service,
            "today",
            return_value=date(2026, 1, 15),
        )
        clock.start()
        self.addCleanup(clock.stop)

    def test_valid_ranges_preserve_both_dates(self):
        for start, end in (
            ("2026-01-15", "2026-01-15"),
            ("2025-12-31", "2026-01-01"),
            ("2024-02-29", "2024-03-01"),
        ):
            with self.subTest(start=start, end=end):
                params = QueryDict(f"start={start}&end={end}")
                _, scope = statistics_service.filtered_processes(params)

                self.assertEqual(scope["start"], start)
                self.assertEqual(scope["end"], end)

    def test_february_29_is_rejected_in_a_non_leap_year(self):
        with self.assertRaises(statistics_service.InvalidQuery):
            statistics_service.filtered_processes(
                QueryDict("start=2023-02-29&end=2023-03-01")
            )

    def test_end_after_today_is_rejected(self):
        with self.assertRaises(statistics_service.InvalidQuery):
            statistics_service.filtered_processes(
                QueryDict("start=2026-01-15&end=2026-01-16")
            )