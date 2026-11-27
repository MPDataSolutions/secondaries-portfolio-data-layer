
"""Read-only access to validated portfolio reporting models."""

from pathlib import Path

import duckdb
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reporting import queries


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_ROOT / "portfolio.duckdb"


def query(sql, parameters=None):
    """Execute a parameterised read-only reporting query."""

    if not DATABASE_PATH.is_file():
        raise FileNotFoundError(
            "Database not found. Run ingestion and dbt build."
        )

    with duckdb.connect(
        str(DATABASE_PATH),
        read_only=True,
    ) as connection:

        return connection.execute(
            sql,
            parameters or [],
        ).fetchdf()


def get_reporting_dates():
    """Return available financial observation dates."""

    return query(queries.REPORTING_DATES_SQL)


def get_fund_history(reporting_date):
    """Return fund NAV history through the reporting cutoff."""

    return query(queries.FUND_HISTORY_SQL, [reporting_date])


def get_fund_snapshot(reporting_date):
    """Return the latest available NAV per fund."""

    return query(queries.FUND_SNAPSHOT_SQL, [reporting_date])


def get_company_snapshot(reporting_date):
    """Return each fund's latest reported company snapshot."""

    return query(queries.COMPANY_SNAPSHOT_SQL, [reporting_date])


def get_company_history(reporting_date):
    """Return historical fund-company valuation observations."""

    return query(queries.COMPANY_HISTORY_SQL, [reporting_date])


def get_capital_activity(reporting_date):
    """Return cumulative capital activity by fund."""

    return query(queries.CAPITAL_ACTIVITY_SQL, [reporting_date])


def get_restatements(reporting_date):
    """Return known historical transaction corrections."""

    return query(queries.RESTATEMENTS_SQL, [reporting_date])


def get_quality_exceptions(reporting_date):
    """Return unresolved historical company NAV records."""

    return query(queries.QUALITY_EXCEPTIONS_SQL, [reporting_date])
