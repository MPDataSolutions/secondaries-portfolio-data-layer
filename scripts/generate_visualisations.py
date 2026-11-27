
"""Generate investment analytics from validated financial data marts."""

from pathlib import Path
from collections import defaultdict
from datetime import date
import argparse

import duckdb
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_ROOT / "portfolio.duckdb"
IMAGE_DIR = PROJECT_ROOT / "docs" / "images"

NAVY = "#142D4E"
TEAL = "#168578"
BLUE = "#527DA5"
GOLD = "#C49A53"
GREY = "#94A3B8"
TEXT = "#334155"
GRID = "#E2E8F0"

PALETTE = [
    NAVY, TEAL, BLUE, GOLD,
    "#8064A2", "#64748B", "#B45353"
]


# ---------------------------------------------------------
# Reporting queries
# ---------------------------------------------------------

LATEST_FUND_NAV_SQL = """
    with ranked_nav as (
        select
            fund_name,
            nav_date,
            fund_nav,
            row_number() over (
                partition by fund_name
                order by nav_date desc
            ) as observation_rank
        from main_marts.fct_fund_nav
        where nav_date <= ?
    )

    select
        fund_name,
        nav_date,
        fund_nav
    from ranked_nav
    where observation_rank = 1
    order by fund_nav desc, fund_name
"""


COMPANY_SNAPSHOT_SQL = """
    with latest_snapshots as (
        select
            fund_name,
            max(valuation_date) as snapshot_date
        from main_marts.fct_company_nav
        where valuation_date <= ?
        group by fund_name
    )

    select
        company.fund_name,
        company.company_name,
        company.valuation_date,
        company.look_through_nav,
        coalesce(company.sector, 'Unclassified') as sector,
        coalesce(company.country, 'Unclassified') as country,
        company.calculation_status
    from main_marts.fct_company_nav as company
    inner join latest_snapshots as snapshot
        on company.fund_name = snapshot.fund_name
        and company.valuation_date = snapshot.snapshot_date
    order by
        company.fund_name,
        company.company_name
"""


# ---------------------------------------------------------
# Shared chart utilities
# ---------------------------------------------------------

def configure_style():
    """Apply consistent investment reporting styling."""

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.titlecolor": NAVY,
        "axes.titlesize": 16,
        "axes.titleweight": "bold",
        "axes.labelcolor": TEXT,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.spines.bottom": False,
        "xtick.color": TEXT,
        "ytick.color": TEXT,
        "legend.frameon": False,
        "grid.color": GRID,
        "grid.alpha": 0.8,
        "axes.axisbelow": True,
    })


def millions(value, position=None):
    """Display financial amounts in millions."""

    return f"{value / 1_000_000:,.1f}m"


def reporting_title(ax, title, reporting_date):
    """Add a consistent title and reporting cutoff."""

    ax.set_title(
        title,
        loc="left",
        pad=25,
    )

    ax.text(
        0,
        1.015,
        f"Reporting cutoff: {reporting_date:%d %B %Y}",
        transform=ax.transAxes,
        fontsize=9,
        color=TEXT,
    )


def save_chart(fig, filename, note=None):
    """Save a publication-ready chart."""

    if note:
        fig.text(
            0.02,
            0.015,
            note,
            fontsize=9,
            color=TEXT,
            wrap=True,
        )

    fig.tight_layout(
        rect=(0, 0.09 if note else 0, 1, 1)
    )

    fig.savefig(
        IMAGE_DIR / filename,
        dpi=180,
        bbox_inches="tight",
        pad_inches=0.25,
        facecolor="white",
    )

    plt.close(fig)

    print(f"Generated: {filename}")


def empty_chart(ax, message):
    """Handle an empty reporting dataset."""

    ax.text(
        0.5,
        0.5,
        message,
        ha="center",
        va="center",
        transform=ax.transAxes,
        color=TEXT,
    )

    ax.set_axis_off()


def horizontal_bars(ax, labels, values, colour=TEAL):
    """Draw consistently formatted exposure charts."""

    bars = ax.barh(
        labels,
        values,
        color=colour,
        height=0.6,
    )

    ax.invert_yaxis()

    ax.bar_label(
        bars,
        labels=[millions(value) for value in values],
        padding=5,
        fontsize=9,
        color=TEXT,
    )

    ax.xaxis.set_major_formatter(
        FuncFormatter(millions)
    )

    ax.grid(axis="x")
    ax.margins(x=0.2)


def format_date_axis(ax):
    """Use actual observation dates."""

    ax.xaxis.set_major_locator(
        mdates.AutoDateLocator()
    )

    ax.xaxis.set_major_formatter(
        mdates.DateFormatter("%b %Y")
    )

    ax.tick_params(axis="x", rotation=25)


# ---------------------------------------------------------
# 1. Historical fund NAV
# ---------------------------------------------------------

def plot_fund_nav(connection, reporting_date):
    """Track the historical value of each fund position."""

    rows = connection.execute("""
        select
            fund_name,
            nav_date,
            fund_nav
        from main_marts.fct_fund_nav
        where nav_date <= ?
        order by fund_name, nav_date
    """, [reporting_date]).fetchall()

    funds = defaultdict(list)

    for fund, observation_date, nav in rows:
        funds[fund].append(
            (observation_date, float(nav))
        )

    fig, ax = plt.subplots(figsize=(12, 6))

    reporting_title(
        ax,
        "Fund NAV over time",
        reporting_date,
    )

    if not funds:
        empty_chart(ax, "No fund NAV observations")

    else:
        for index, (fund, observations) in enumerate(
            funds.items()
        ):
            dates, values = zip(*observations)

            ax.plot(
                dates,
                values,
                label=fund,
                color=PALETTE[index % len(PALETTE)],
                linewidth=2.5,
                marker="o",
                markersize=4,
            )

        ax.set_ylabel("Fund NAV")
        ax.yaxis.set_major_formatter(
            FuncFormatter(millions)
        )

        format_date_axis(ax)
        ax.grid(axis="y")
        ax.legend(loc="best")

    save_chart(
        fig,
        "fund_nav_history.png",
        "Source: fct_fund_nav. Lines connect reported "
        "transaction-date observations; NAV changes "
        "are not investment returns.",
    )


# ---------------------------------------------------------
# 2. Fund allocation and concentration
# ---------------------------------------------------------

def plot_fund_allocation(connection, reporting_date):
    """Show the latest available NAV of each fund."""

    rows = connection.execute(
        LATEST_FUND_NAV_SQL,
        [reporting_date],
    ).fetchall()

    fig, ax = plt.subplots(figsize=(11, 5.5))

    reporting_title(
        ax,
        "Portfolio allocation by fund",
        reporting_date,
    )

    if not rows:
        empty_chart(ax, "No fund positions available")

    else:
        total_nav = sum(row[2] for row in rows)

        labels = [
            f"{fund}\nNAV date: {nav_date:%d %b %Y}"
            for fund, nav_date, nav in rows
        ]

        values = [
            float(nav)
            for fund, nav_date, nav in rows
        ]

        horizontal_bars(
            ax, labels, values, NAVY
        )

        ax.set_xlabel(
            f"Fund NAV | Total latest available NAV: "
            f"{millions(float(total_nav))}"
        )

    save_chart(
        fig,
        "fund_allocation.png",
        "Latest available NAV per fund at the reporting "
        "cutoff. Observation dates may differ.",
    )


# ---------------------------------------------------------
# 3. Largest underlying company holdings
# ---------------------------------------------------------

def plot_company_exposure(snapshot, reporting_date):
    """Identify the largest calculated fund-company positions."""

    valid_rows = [
        row for row in snapshot
        if row[6] == "calculated"
        and row[3] is not None
    ]

    ranked = sorted(
        valid_rows,
        key=lambda row: (-row[3], row[0], row[1]),
    )[:10]

    fig, ax = plt.subplots(figsize=(12, 7))

    reporting_title(
        ax,
        "Largest underlying company exposures",
        reporting_date,
    )

    if not ranked:
        empty_chart(ax, "No calculated company exposures")

    else:
        labels = [
            f"{row[1]}\n{row[0]} | {row[2]:%b %Y}"
            for row in ranked
        ]

        values = [
            float(row[3])
            for row in ranked
        ]

        horizontal_bars(ax, labels, values)

        ax.set_xlabel("SecCapital look-through NAV")

    save_chart(
        fig,
        "company_exposure.png",
        "Top 10 fund-company positions from each fund's "
        "latest reported snapshot. Unresolved valuations "
        "are excluded. Companies are not consolidated "
        "across funds.",
    )


# ---------------------------------------------------------
# 4. Historical company NAV
# ---------------------------------------------------------

def plot_company_nav_history(
    connection, snapshot, reporting_date
):
    """Track historical NAV of the largest current holdings."""

    valid_rows = [
        row for row in snapshot
        if row[6] == "calculated"
        and row[3] is not None
    ]

    ranked = sorted(
        valid_rows,
        key=lambda row: (-row[3], row[0], row[1]),
    )[:5]

    fig, ax = plt.subplots(figsize=(12, 6.5))

    reporting_title(
        ax,
        "Historical NAV of largest company holdings",
        reporting_date,
    )

    if not ranked:
        empty_chart(ax, "No company NAV history available")

    else:
        for index, holding in enumerate(ranked):

            fund_name = holding[0]
            company_name = holding[1]

            history = connection.execute("""
                select
                    valuation_date,
                    look_through_nav,
                    calculation_status
                from main_marts.fct_company_nav
                where fund_name = ?
                    and company_name = ?
                    and valuation_date <= ?
                order by valuation_date
            """, [
                fund_name,
                company_name,
                reporting_date,
            ]).fetchall()

            dates = [row[0] for row in history]

            values = [
                float(row[1])
                if row[2] == "calculated"
                and row[1] is not None
                else float("nan")
                for row in history
            ]

            ax.plot(
                dates,
                values,
                label=f"{company_name} | {fund_name}",
                color=PALETTE[index % len(PALETTE)],
                linewidth=2.2,
                marker="o",
                markersize=4,
            )

        ax.set_ylabel("Look-through NAV")
        ax.yaxis.set_major_formatter(
            FuncFormatter(millions)
        )

        format_date_axis(ax)
        ax.grid(axis="y")
        ax.legend(fontsize=8, loc="best")

    save_chart(
        fig,
        "company_nav_history.png",
        "Five largest calculated holdings at the reporting "
        "cutoff. This is a current-holdings view, not a "
        "historical portfolio performance measure. "
        "Missing ownership values are not treated as zero.",
    )


# ---------------------------------------------------------
# 5. Sector and country concentration
# ---------------------------------------------------------

def plot_exposure_breakdown(
    snapshot,
    reporting_date,
    dimension,
    dimension_index,
    filename,
):
    """Aggregate calculated exposures by a reporting dimension."""

    exposures = defaultdict(int)

    for row in snapshot:

        if row[6] == "calculated" and row[3] is not None:
            exposures[row[dimension_index]] += row[3]

    ranked = sorted(
        exposures.items(),
        key=lambda item: (-item[1], item[0]),
    )

    fig, ax = plt.subplots(
        figsize=(11, max(5, len(ranked) * 0.45 + 2))
    )

    reporting_title(
        ax,
        f"Look-through exposure by {dimension}",
        reporting_date,
    )

    if not ranked:
        empty_chart(ax, "No calculated exposures available")

    else:
        labels = [item[0] for item in ranked]
        values = [float(item[1]) for item in ranked]

        horizontal_bars(ax, labels, values)

        ax.set_xlabel("Calculated look-through NAV")

    save_chart(
        fig,
        filename,
        "Latest reported company snapshot per fund. "
        "Unresolved NAVs excluded; missing classifications "
        "retained as Unclassified. Country represents "
        "reported company location, not revenue exposure.",
    )


# ---------------------------------------------------------
# 6. Capital deployment and distributions
# ---------------------------------------------------------

def plot_capital_activity(connection, reporting_date):
    """Compare committed, deployed and returned capital."""

    rows = connection.execute("""
        select
            fund_name,
            sum(commitment_amount) as committed_capital,
            sum(capital_call_amount) as called_capital,
            -sum(distribution_amount) as distributions_received
        from main_marts.fct_fund_nav
        where nav_date <= ?
        group by fund_name
        order by fund_name
    """, [reporting_date]).fetchall()

    fig, ax = plt.subplots(figsize=(12, 6))

    reporting_title(
        ax,
        "Capital commitments, calls and distributions",
        reporting_date,
    )

    if not rows:
        empty_chart(ax, "No capital activity available")

    else:
        positions = list(range(len(rows)))
        width = 0.24

        series = [
            ("Committed capital", 1, NAVY),
            ("Capital called", 2, TEAL),
            ("Distributions received", 3, GOLD),
        ]

        for index, (label, column, colour) in enumerate(
            series
        ):
            values = [
                float(row[column])
                for row in rows
            ]

            bars = ax.bar(
                [
                    position + (index - 1) * width
                    for position in positions
                ],
                values,
                width=width,
                label=label,
                color=colour,
            )

            ax.bar_label(
                bars,
                labels=[millions(value) for value in values],
                padding=3,
                fontsize=8,
            )

        ax.set_xticks(
            positions,
            [row[0] for row in rows],
            rotation=15,
            ha="right",
        )

        ax.yaxis.set_major_formatter(
            FuncFormatter(millions)
        )

        ax.set_ylabel("Cumulative capital activity")
        ax.grid(axis="y")
        ax.legend()
        ax.margins(y=0.2)

    save_chart(
        fig,
        "capital_activity.png",
        "Cumulative activity within the supplied transaction "
        "history. Distributions are displayed as positive "
        "cash received. Commitments are not cash flows.",
    )


# ---------------------------------------------------------
# 7. Historical valuation corrections
# ---------------------------------------------------------

def plot_restatement_impact(connection, reporting_date):
    """Show the monetary impact of valuation corrections."""

    rows = connection.execute("""
        select
            fund_name,
            transaction_date,
            previous_transaction_amount,
            revised_transaction_amount,
            transaction_amount_change
        from main_audit.audit_fund_transaction_changes
        where transaction_type = 'valuation'
            and transaction_amount_change <> 0
            and transaction_date <= ?
        order by
            abs(transaction_amount_change) desc,
            fund_name,
            transaction_date,
            transaction_index,
            source_extract_date
        limit 10
    """, [reporting_date]).fetchall()

    fig, ax = plt.subplots(figsize=(11, 5.5))

    reporting_title(
        ax,
        "Financial impact of historical restatements",
        reporting_date,
    )

    if not rows:
        empty_chart(
            ax,
            "No historical valuation corrections detected",
        )

    else:
        positions = list(range(len(rows)))

        previous = [float(row[2]) for row in rows]
        revised = [float(row[3]) for row in rows]

        labels = [
            f"{row[0]}\n{row[1]:%d %b %Y}"
            f"\nRevision: {float(row[4]):+,.0f}"
            for row in rows
        ]

        original_bars = ax.bar(
            [position - 0.18 for position in positions],
            previous,
            width=0.36,
            color=GREY,
            label="Previously reported",
        )

        revised_bars = ax.bar(
            [position + 0.18 for position in positions],
            revised,
            width=0.36,
            color=TEAL,
            label="Restated valuation",
        )

        for bars, values in [
            (original_bars, previous),
            (revised_bars, revised),
        ]:
            ax.bar_label(
                bars,
                labels=[millions(value) for value in values],
                padding=4,
            )

        ax.set_xticks(positions, labels)

        ax.yaxis.set_major_formatter(
            FuncFormatter(millions)
        )

        ax.set_ylabel("Reported fund valuation")
        ax.grid(axis="y")
        ax.legend()
        ax.margins(y=0.25)

    save_chart(
        fig,
        "historical_restatements.png",
        "Largest detected corrections to historical valuation "
        "records, using the latest available extracts. "
        "These are valuation revisions, not investment returns.",
    )


# ---------------------------------------------------------
# Execution
# ---------------------------------------------------------

def get_reporting_date(connection, requested_date):
    """Resolve the reporting cutoff."""

    if requested_date is not None:
        return requested_date

    reporting_date = connection.execute("""
        select max(observation_date)
        from (
            select nav_date as observation_date
            from main_marts.fct_fund_nav

            union all

            select valuation_date as observation_date
            from main_marts.fct_company_nav
        ) as observations
    """).fetchone()[0]

    if reporting_date is None:
        raise ValueError(
            "No financial observations available."
        )

    return reporting_date


def main():
    """Generate the investment reporting visualisations."""

    parser = argparse.ArgumentParser(
        description="Generate investment analytics charts."
    )

    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        help="Reporting cutoff in YYYY-MM-DD format.",
    )

    args = parser.parse_args()

    if not DATABASE_PATH.is_file():
        raise FileNotFoundError(
            "Database not found. "
            "Run ingestion and dbt build first."
        )

    IMAGE_DIR.mkdir(parents=True, exist_ok=True)

    configure_style()

    with duckdb.connect(
        str(DATABASE_PATH),
        read_only=True,
    ) as connection:

        reporting_date = get_reporting_date(
            connection,
            args.as_of,
        )

        print(f"Reporting cutoff: {reporting_date}\n")

        snapshot = connection.execute(
            COMPANY_SNAPSHOT_SQL,
            [reporting_date],
        ).fetchall()

        plot_fund_nav(connection, reporting_date)

        plot_fund_allocation(
            connection, reporting_date
        )

        plot_company_exposure(
            snapshot, reporting_date
        )

        plot_company_nav_history(
            connection, snapshot, reporting_date
        )

        plot_exposure_breakdown(
            snapshot,
            reporting_date,
            dimension="sector",
            dimension_index=4,
            filename="sector_exposure.png",
        )

        plot_exposure_breakdown(
            snapshot,
            reporting_date,
            dimension="country",
            dimension_index=5,
            filename="country_exposure.png",
        )

        plot_capital_activity(
            connection, reporting_date
        )

        plot_restatement_impact(
            connection, reporting_date
        )

        unresolved = sum(
            row[6] != "calculated"
            for row in snapshot
        )

        print(f"\nSnapshot holdings: {len(snapshot)}")
        print(f"Unresolved snapshot holdings: {unresolved}")

    print(f"\nVisualisations completed: {IMAGE_DIR}")


if __name__ == "__main__":
    main()
