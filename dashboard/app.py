
"""Interactive secondaries portfolio monitoring dashboard."""

import pandas as pd
import plotly.express as px
import streamlit as st

from data_access import (
    get_reporting_dates,
    get_fund_history,
    get_fund_snapshot,
    get_company_snapshot,
    get_company_history,
    get_capital_activity,
    get_restatements,
    get_quality_exceptions,
)


PALETTE = [
    "#142D4E",
    "#168578",
    "#527DA5",
    "#C49A53",
    "#8064A2",
    "#64748B",
    "#B45353",
]


st.set_page_config(
    page_title="SecCapital | Portfolio Intelligence",
    page_icon="📊",
    layout="wide",
)


def format_amount(value):
    """Format monetary values without assuming currency."""

    if pd.isna(value):
        return "Unavailable"

    return f"{value / 1_000_000:,.2f}m"


def filter_funds(frame, selected_funds):
    """Apply the current fund selection."""

    return frame[
        frame["fund_name"].isin(selected_funds)
    ].copy()


def display_chart(fig):
    """Apply consistent chart formatting."""

    fig.update_layout(
        font_family="Arial",
        font_size=12,
        margin=dict(l=20, r=20, t=50, b=20),
        legend_title_text="",
        hoverlabel=dict(namelength=-1),
        paper_bgcolor="white",
        plot_bgcolor="white",
    )

    fig.update_xaxes(
        gridcolor="#E2E8F0",
        showline=False,
    )

    fig.update_yaxes(
        gridcolor="#E2E8F0",
        showline=False,
    )

    st.plotly_chart(fig, use_container_width=True)


def display_table(frame, filename):
    """Display and download a reporting dataset."""

    st.dataframe(
        frame,
        use_container_width=True,
        hide_index=True,
    )

    st.download_button(
        label="Download CSV",
        data=frame.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
        key=filename,
    )


def exposure_chart(frame, dimension, title):
    """Display calculated exposure by reporting dimension."""

    if frame.empty:
        st.info("No calculated exposures available.")
        return

    exposure = (
        frame.groupby(
            dimension,
            as_index=False,
            dropna=False,
        )["look_through_nav"]
        .sum()
        .sort_values("look_through_nav")
    )

    fig = px.bar(
        exposure,
        x="look_through_nav",
        y=dimension,
        orientation="h",
        title=title,
        color_discrete_sequence=[PALETTE[1]],
        labels={
            "look_through_nav": "Look-through NAV",
            dimension: dimension.title(),
        },
    )

    display_chart(fig)


# ---------------------------------------------------------
# Reporting controls
# ---------------------------------------------------------

st.title("SecCapital")
st.subheader("Secondaries portfolio intelligence")

st.caption(
    "Investment monitoring using validated fund and "
    "look-through company valuations."
)

try:
    available_dates = get_reporting_dates()

except (FileNotFoundError, RuntimeError) as error:
    st.error(str(error))
    st.stop()

if available_dates.empty:
    st.warning("No financial observations available.")
    st.stop()

minimum_date = available_dates[
    "observation_date"
].min().date()

maximum_date = available_dates[
    "observation_date"
].max().date()


with st.sidebar:

    st.header("Reporting controls")

    reporting_date = st.date_input(
        "Reporting cutoff",
        value=maximum_date,
        min_value=minimum_date,
        max_value=maximum_date,
    )


fund_snapshot = get_fund_snapshot(reporting_date)

available_funds = sorted(
    fund_snapshot["fund_name"].unique().tolist()
)

with st.sidebar:

    selected_funds = st.multiselect(
        "Select funds",
        options=available_funds,
        default=available_funds,
    )

    st.divider()

    st.caption(
        "Historical figures reflect the latest available "
        "restated data, rather than information known "
        "at the original reporting date."
    )

    st.caption(
        "Currency is unspecified in the source extracts."
    )


if not selected_funds:
    st.info("Select at least one fund to continue.")
    st.stop()


fund_snapshot = filter_funds(
    fund_snapshot,
    selected_funds,
)

fund_history = filter_funds(
    get_fund_history(reporting_date),
    selected_funds,
)

company_snapshot = filter_funds(
    get_company_snapshot(reporting_date),
    selected_funds,
)

capital_activity = filter_funds(
    get_capital_activity(reporting_date),
    selected_funds,
)

valid_companies = company_snapshot[
    (company_snapshot["calculation_status"] == "calculated")
    & company_snapshot["look_through_nav"].notna()
].copy()

valid_companies["holding"] = (
    valid_companies["company_name"]
    + " | "
    + valid_companies["fund_name"]
)


st.caption(
    f"Reporting cutoff: {reporting_date:%d %B %Y} "
    f"| Selected funds: {len(selected_funds)}"
)


# ---------------------------------------------------------
# Dashboard navigation
# ---------------------------------------------------------

overview, funds, companies, capital, assurance = st.tabs([
    "Portfolio overview",
    "Fund analysis",
    "Company exposure",
    "Capital activity",
    "Reporting assurance",
])


# ---------------------------------------------------------
# Portfolio overview
# ---------------------------------------------------------

with overview:

    st.header("Portfolio overview")

    total_nav = fund_snapshot["fund_nav"].sum(min_count=1)

    total_committed = capital_activity[
        "committed_capital"
    ].sum(min_count=1)

    total_called = capital_activity[
        "called_capital"
    ].sum(min_count=1)

    total_distributed = capital_activity[
        "distributions_received"
    ].sum(min_count=1)

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Latest available fund NAV",
        format_amount(total_nav),
    )

    col2.metric(
        "Committed capital",
        format_amount(total_committed),
    )

    col3.metric(
        "Capital called",
        format_amount(total_called),
    )

    col4.metric(
        "Distributions received",
        format_amount(total_distributed),
    )

    st.caption(
        "NAV uses the latest available observation per fund. "
        "Observation dates may differ. Capital activity is "
        "cumulative within the supplied history."
    )

    left, right = st.columns(2)

    with left:

        allocation = fund_snapshot.sort_values("fund_nav")

        fig = px.bar(
            allocation,
            x="fund_nav",
            y="fund_name",
            orientation="h",
            title="Portfolio allocation by fund",
            color_discrete_sequence=[PALETTE[0]],
            hover_data=["nav_date"],
            labels={
                "fund_nav": "Fund NAV",
                "fund_name": "Fund",
            },
        )

        display_chart(fig)

    with right:

        exposure_chart(
            valid_companies,
            "sector",
            "Look-through sector exposure",
        )

    st.subheader("Fund valuation summary")

    display_table(
        fund_snapshot,
        "fund_valuation_summary.csv",
    )


# ---------------------------------------------------------
# Fund analysis
# ---------------------------------------------------------

with funds:

    st.header("Fund valuation analysis")

    fig = px.line(
        fund_history,
        x="nav_date",
        y="fund_nav",
        color="fund_name",
        markers=True,
        title="Historical fund NAV",
        color_discrete_sequence=PALETTE,
        hover_data=[
            "capital_call_amount",
            "distribution_amount",
            "valuation_amount",
            "nav_calculation_method",
        ],
        labels={
            "nav_date": "Observation date",
            "fund_nav": "Fund NAV",
            "fund_name": "Fund",
        },
    )

    display_chart(fig)

    st.caption(
        "NAV movements reflect both valuation changes "
        "and capital activity. They are not investment "
        "performance returns."
    )

    selected_fund = st.selectbox(
        "Inspect individual fund",
        selected_funds,
    )

    individual_history = fund_history[
        fund_history["fund_name"] == selected_fund
    ]

    st.subheader("Transaction-date NAV history")

    display_table(
        individual_history,
        "fund_nav_history.csv",
    )


# ---------------------------------------------------------
# Company exposure
# ---------------------------------------------------------

with companies:

    st.header("Underlying company exposure")

    calculated_count = len(valid_companies)
    snapshot_count = len(company_snapshot)

    calculated_exposure = valid_companies[
        "look_through_nav"
    ].sum(min_count=1)

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Calculated company exposure",
        format_amount(calculated_exposure),
    )

    col2.metric(
        "Reported fund-company holdings",
        snapshot_count,
    )

    col3.metric(
        "Calculated holdings",
        f"{calculated_count}/{snapshot_count}",
    )

    st.caption(
        "Company exposure is based on each fund's latest "
        "reported snapshot. It is not necessarily equal "
        "to total fund NAV."
    )

    if calculated_count < snapshot_count:
        st.warning(
            "Some holdings are excluded from exposure "
            "aggregations because their calculations "
            "require investigation."
        )

    if not valid_companies.empty:

        top_holdings = (
            valid_companies
            .sort_values(
                "look_through_nav",
                ascending=False,
            )
            .head(10)
            .sort_values("look_through_nav")
        )

        fig = px.bar(
            top_holdings,
            x="look_through_nav",
            y="holding",
            orientation="h",
            title="Largest underlying company holdings",
            color_discrete_sequence=[PALETTE[1]],
            hover_data=[
                "valuation_date",
                "sector",
                "country",
                "ownership_percentage",
            ],
            labels={
                "look_through_nav": "Look-through NAV",
                "holding": "Fund-company position",
            },
        )

        display_chart(fig)

    left, right = st.columns(2)

    with left:
        exposure_chart(
            valid_companies,
            "sector",
            "Sector concentration",
        )

    with right:
        exposure_chart(
            valid_companies,
            "country",
            "Geographical concentration",
        )

    st.caption(
        "Country represents the reported company location, "
        "not geographical revenue exposure."
    )

    st.subheader("Historical company valuation analysis")

    company_history = filter_funds(
        get_company_history(reporting_date),
        selected_funds,
    )

    company_history["holding"] = (
        company_history["company_name"]
        + " | "
        + company_history["fund_name"]
    )

    available_holdings = sorted(
        company_history["holding"].unique().tolist()
    )

    default_holdings = (
        valid_companies
        .sort_values(
            "look_through_nav",
            ascending=False,
        )["holding"]
        .head(5)
        .tolist()
    )

    selected_holdings = st.multiselect(
        "Select company holdings",
        options=available_holdings,
        default=default_holdings,
    )

    if selected_holdings:

        selected_history = company_history[
            company_history["holding"].isin(
                selected_holdings
            )
        ].copy()

        selected_history.loc[
            selected_history["calculation_status"]
            != "calculated",
            "look_through_nav",
        ] = float("nan")

        fig = px.line(
            selected_history,
            x="valuation_date",
            y="look_through_nav",
            color="holding",
            markers=True,
            title="Historical look-through NAV",
            color_discrete_sequence=PALETTE,
            labels={
                "valuation_date": "Valuation date",
                "look_through_nav": "Look-through NAV",
                "holding": "Fund-company position",
            },
        )

        fig.update_traces(connectgaps=False)

        display_chart(fig)

    st.subheader("Underlying holdings register")

    display_table(
        company_snapshot,
        "company_holdings.csv",
    )


# ---------------------------------------------------------
# Capital activity
# ---------------------------------------------------------

with capital:

    st.header("Capital deployment and distributions")

    activity_long = capital_activity.melt(
        id_vars=["fund_name"],
        value_vars=[
            "committed_capital",
            "called_capital",
            "distributions_received",
        ],
        var_name="activity",
        value_name="amount",
    )

    activity_long["activity"] = (
        activity_long["activity"]
        .str.replace("_", " ")
        .str.title()
    )

    fig = px.bar(
        activity_long,
        x="fund_name",
        y="amount",
        color="activity",
        barmode="group",
        title="Cumulative capital activity by fund",
        color_discrete_sequence=PALETTE,
        labels={
            "fund_name": "Fund",
            "amount": "Amount",
            "activity": "Capital activity",
        },
    )

    display_chart(fig)

    st.caption(
        "Distributions are shown as positive cash received. "
        "Commitments are not cash flows."
    )

    st.subheader("Capital activity summary")

    display_table(
        capital_activity,
        "capital_activity.csv",
    )


# ---------------------------------------------------------
# Reporting assurance
# ---------------------------------------------------------

with assurance:

    st.header("Reporting assurance")

    restatements = filter_funds(
        get_restatements(reporting_date),
        selected_funds,
    )

    exceptions = filter_funds(
        get_quality_exceptions(reporting_date),
        selected_funds,
    )

    col1, col2 = st.columns(2)

    col1.metric(
        "Historical transaction corrections",
        len(restatements),
    )

    col2.metric(
        "Historical company NAV exceptions",
        len(exceptions),
    )

    st.subheader("Historical restatements")

    st.caption(
        "Corrections identified across all available extracts "
        "for transactions through the reporting cutoff."
    )

    if restatements.empty:
        st.success("No historical corrections identified.")

    else:
        display_table(
            restatements,
            "historical_restatements.csv",
        )

    st.subheader("Unresolved company valuations")

    if exceptions.empty:
        st.success("No unresolved historical valuations.")

    else:
        st.warning(
            "These records require investigation. "
            "Missing ownership is not replaced with zero."
        )

        display_table(
            exceptions,
            "data_quality_exceptions.csv",
        )


st.divider()

st.caption(
    "SecCapital | Secondaries Portfolio Data Layer "
    "| Source: validated dbt financial marts and audit models"
)
