"""Smoke test for the portfolio monitoring application."""

from pathlib import Path
import sys
import unittest

from streamlit.testing.v1 import AppTest


DASHBOARD_DIR = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(DASHBOARD_DIR))


class DashboardTests(unittest.TestCase):

    def test_dashboard_loads(self):

        app = AppTest.from_file(
            str(DASHBOARD_DIR / "app.py"),
            default_timeout=30,
        )

        app.run()

        self.assertEqual(len(app.exception), 0)

        self.assertTrue(
            any(
                title.value == "SecCapital"
                for title in app.title
            )
        )

        self.assertEqual(len(app.tabs), 5)

    def test_empty_fund_selection(self):

        app = AppTest.from_file(
            str(DASHBOARD_DIR / "app.py"),
            default_timeout=30,
        )

        app.run()

        app.sidebar.multiselect[0].set_value([]).run()

        self.assertEqual(len(app.exception), 0)

        self.assertTrue(
            any(
                "Select at least one fund" in item.value
                for item in app.info
            )
        )


if __name__ == "__main__":
    unittest.main()