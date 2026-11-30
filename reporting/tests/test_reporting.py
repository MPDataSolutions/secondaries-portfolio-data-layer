
"""Integration tests for the shared investment reporting layer."""

import sys
import unittest
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from dashboard import data_access


class TestReportingQueries(unittest.TestCase):
    """Validate reporting semantics against the built financial marts."""

    @classmethod
    def setUpClass(cls):
        dates = data_access.get_reporting_dates()

        if dates.empty:
            raise AssertionError("No reporting dates available.")

        cls.reporting_dates = (
            pd.to_datetime(dates["observation_date"])
            .dt.date
            .sort_values()
            .unique()
        )

        cls.latest_date = cls.reporting_dates[-1]

        cls.fund_history = data_access.get_fund_history(
            cls.latest_date
        )

        cls.company_history = data_access.get_company_history(
            cls.latest_date
        )

    def test_fund_snapshot_grain(self):
        """Each fund has exactly one latest NAV observation."""

        snapshot = data_access.get_fund_snapshot(
            self.latest_date
        )

        self.assertFalse(snapshot.empty)
        self.assertFalse(snapshot["fund_name"].isna().any())
        self.assertFalse(
            snapshot.duplicated(["fund_name"]).any()
        )

    def test_company_snapshot_grain(self):
        """Each fund-company position appears at most once."""

        snapshot = data_access.get_company_snapshot(
            self.latest_date
        )

        self.assertFalse(snapshot.empty)

        keys = ["fund_name", "company_name"]

        self.assertFalse(snapshot[keys].isna().any().any())
        self.assertFalse(snapshot.duplicated(keys).any())

    def test_reporting_cutoffs(self):
        """Reporting queries must exclude future observations."""

        queries = [
            (data_access.get_fund_history, "nav_date"),
            (data_access.get_fund_snapshot, "nav_date"),
            (data_access.get_company_history, "valuation_date"),
            (data_access.get_company_snapshot, "valuation_date"),
            (data_access.get_restatements, "transaction_date"),
            (data_access.get_quality_exceptions, "valuation_date"),
        ]

        for cutoff in self.reporting_dates:
            for query, date_column in queries:
                with self.subTest(
                    cutoff=cutoff,
                    query=query.__name__,
                ):
                    result = query(cutoff)

                    if not result.empty:
                        dates = pd.to_datetime(
                            result[date_column]
                        ).dt.date

                        self.assertFalse(dates.isna().any())
                        self.assertTrue((dates <= cutoff).all())

    def test_latest_fund_observation(self):
        """Snapshots must select the latest eligible NAV per fund."""

        for cutoff in self.reporting_dates:
            with self.subTest(cutoff=cutoff):
                history = self.fund_history.copy()

                eligible = history[
                    pd.to_datetime(history["nav_date"]).dt.date
                    <= cutoff
                ]

                expected = (
                    eligible
                    .sort_values("nav_date")
                    .drop_duplicates("fund_name", keep="last")
                    [["fund_name", "nav_date", "fund_nav"]]
                    .sort_values("fund_name")
                    .reset_index(drop=True)
                )

                actual = (
                    data_access.get_fund_snapshot(cutoff)
                    [["fund_name", "nav_date", "fund_nav"]]
                    .sort_values("fund_name")
                    .reset_index(drop=True)
                )

                pd.testing.assert_frame_equal(
                    expected,
                    actual,
                    check_dtype=False,
                )

    def test_latest_company_snapshot(self):
        """Select complete latest reported snapshots per fund."""

        columns = [
            "fund_name",
            "company_name",
            "valuation_date",
            "look_through_nav",
        ]

        for cutoff in self.reporting_dates:
            with self.subTest(cutoff=cutoff):
                history = self.company_history.copy()

                eligible = history[
                    pd.to_datetime(
                        history["valuation_date"]
                    ).dt.date <= cutoff
                ].copy()

                latest_dates = (
                    eligible.groupby("fund_name")["valuation_date"]
                    .transform("max")
                )

                expected = (
                    eligible[
                        eligible["valuation_date"] == latest_dates
                    ][columns]
                    .sort_values(["fund_name", "company_name"])
                    .reset_index(drop=True)
                )

                actual = (
                    data_access.get_company_snapshot(cutoff)
                    [columns]
                    .sort_values(["fund_name", "company_name"])
                    .reset_index(drop=True)
                )

                pd.testing.assert_frame_equal(
                    expected,
                    actual,
                    check_dtype=False,
                )

    def test_capital_activity_reconciliation(self):
        """Capital activity must reconcile to fund history."""

        for cutoff in self.reporting_dates:
            with self.subTest(cutoff=cutoff):
                history = self.fund_history.copy()

                eligible = history[
                    pd.to_datetime(history["nav_date"]).dt.date
                    <= cutoff
                ]

                expected = (
                    eligible.groupby("fund_name", as_index=False)
                    .agg(
                        committed_capital=(
                            "commitment_amount", "sum"
                        ),
                        called_capital=(
                            "capital_call_amount", "sum"
                        ),
                        distributions_received=(
                            "distribution_amount", "sum"
                        ),
                    )
                )

                expected["distributions_received"] *= -1

                actual = data_access.get_capital_activity(cutoff)

                pd.testing.assert_frame_equal(
                    expected.sort_values("fund_name")
                    .reset_index(drop=True),
                    actual.sort_values("fund_name")
                    .reset_index(drop=True),
                    check_dtype=False,
                    check_exact=False,
                    rtol=0,
                    atol=0.01,
                )

    def test_missing_ownership_preserves_null_nav(self):
        """Missing ownership must not become zero exposure."""

        history = self.company_history

        missing = history[
            history["ownership_percentage"].isna()
        ]

        self.assertTrue(
            missing["look_through_nav"].isna().all()
        )

        self.assertFalse(
            missing["calculation_status"]
            .eq("calculated")
            .any()
        )

    def test_quality_exceptions_match_history(self):
        """Exception reporting must include unresolved records."""

        columns = [
            "fund_name",
            "company_name",
            "valuation_date",
            "calculation_status",
        ]

        expected = self.company_history[
            self.company_history["calculation_status"]
            != "calculated"
        ][columns]

        actual = data_access.get_quality_exceptions(
            self.latest_date
        )[columns]

        sort_columns = [
            "fund_name",
            "company_name",
            "valuation_date",
        ]

        pd.testing.assert_frame_equal(
            expected.sort_values(sort_columns)
            .reset_index(drop=True),
            actual.sort_values(sort_columns)
            .reset_index(drop=True),
            check_dtype=False,
        )


if __name__ == "__main__":
    unittest.main()
