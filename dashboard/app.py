"""Interactive secondaries portfolio monitoring dashboard."""
import pandas as pd
import plotly.express as px
import streamlit as st
import duckdb

from data_access import (
    get_reporting_dates, get_fund_history, get_fund_snapshot,
    get_company_snapshot, get_company_history, get_capital_activity,
    get_restatements, get_quality_exceptions,
)

PALETTE = ['#142D4E', '#168578', '#527DA5', '#C49A53', '#8064A2', '#64748B', '#B45353']

st.set_page_config(page_title='SecCapital | Portfolio Intelligence', page_icon='📊', layout='wide')


def format_amount(value):
    """Format monetary values without assuming a currency."""
    return 'Unavailable' if pd.isna(value) else f'{value / 1_000_000:,.2f}m'


def filter_funds(frame, selected_funds):
    return frame[frame['fund_name'].isin(selected_funds)].copy()


def display_chart(fig):
    """Apply consistent investment reporting chart styling."""
    fig.update_layout(font_family='Arial', font_size=13,
                      margin=dict(l=20, r=70, t=55, b=25),
                      legend_title_text='', hoverlabel=dict(namelength=-1),
                      paper_bgcolor='white', plot_bgcolor='white',
                      font_color=PALETTE[0])
    fig.update_xaxes(gridcolor='#E2E8F0', showline=False)
    fig.update_yaxes(gridcolor='#E2E8F0', showline=False)
    fig.update_traces(texttemplate='%{x:.3s}', textposition='outside',
                      cliponaxis=False, selector=dict(type='bar', orientation='h'))
    st.plotly_chart(fig, use_container_width=True)


def display_table(frame, filename):
    """Format displayed values while preserving original CSV values."""
    display_frame = frame.copy()
    config = {}
    for column in frame.columns:
        label = column.replace('_', ' ').title().replace('Nav', 'NAV')
        if column.endswith('_date'):
            display_frame[column] = pd.to_datetime(frame[column], errors='coerce')
            config[column] = st.column_config.DateColumn(label, format='DD MMM YYYY')
        elif column in ('ownership_percentage', 'allocation_share'):
            display_frame[column] = frame[column] * 100
            config[column] = st.column_config.NumberColumn(
                'Ownership (%)' if column == 'ownership_percentage' else 'Allocation (%)', format='%.2f%%')
        elif pd.api.types.is_numeric_dtype(frame[column]):
            config[column] = st.column_config.NumberColumn(label, format='localized')
        else:
            config[column] = st.column_config.TextColumn(label)
    st.dataframe(display_frame, use_container_width=True, hide_index=True, column_config=config)
    st.download_button('Download CSV', data=frame.to_csv(index=False).encode('utf-8'),
                       file_name=filename, mime='text/csv', key=filename)


def exposure_chart(frame, dimension, title):
    if frame.empty:
        st.info('No calculated exposures available.')
        return
    exposure = (frame.groupby(dimension, as_index=False, dropna=False)['look_through_nav']
                .sum().sort_values('look_through_nav'))
    fig = px.bar(exposure, x='look_through_nav', y=dimension, orientation='h', title=title,
                 color_discrete_sequence=[PALETTE[1]],
                 labels={'look_through_nav': 'Look-through NAV', dimension: dimension.title()})
    display_chart(fig)


# Reporting controls
st.title('SecCapital')
st.subheader('Secondaries portfolio intelligence')
st.caption('Investment monitoring using validated fund and look-through company valuations.')

try:
    available_dates = get_reporting_dates()
except (FileNotFoundError, RuntimeError, duckdb.Error) as error:
    st.error(str(error))
    st.stop()

if available_dates.empty:
    st.warning('No financial observations available.')
    st.stop()

minimum_date = pd.Timestamp(available_dates['observation_date'].min()).date()
maximum_date = pd.Timestamp(available_dates['observation_date'].max()).date()

with st.sidebar:
    st.header('Reporting controls')
    reporting_date = st.date_input('Reporting cutoff', value=maximum_date,
                                   min_value=minimum_date, max_value=maximum_date)

fund_snapshot = get_fund_snapshot(reporting_date)
company_snapshot = get_company_snapshot(reporting_date)
# Include funds with company observations even before their first fund NAV.
available_funds = sorted(set(fund_snapshot['fund_name']) | set(company_snapshot['fund_name']))

with st.sidebar:
    selected_funds = st.multiselect('Select funds', options=available_funds, default=available_funds)
    st.divider()
    st.caption('Historical figures reflect the latest restated data, not information known at the original reporting date.')
    st.caption('Currency is unspecified. Aggregations assume comparable monetary amounts.')

if not selected_funds:
    st.info('Select at least one fund to continue.')
    st.stop()

fund_snapshot = filter_funds(fund_snapshot, selected_funds)
fund_history = filter_funds(get_fund_history(reporting_date), selected_funds)
company_snapshot = filter_funds(company_snapshot, selected_funds)
capital_activity = filter_funds(get_capital_activity(reporting_date), selected_funds)
valid_companies = company_snapshot[(company_snapshot['calculation_status'] == 'calculated') &
                                   company_snapshot['look_through_nav'].notna()].copy()
valid_companies['holding'] = valid_companies['company_name'] + ' | ' + valid_companies['fund_name']

st.caption(f'Reporting cutoff: {reporting_date:%d %B %Y} | Selected funds: {len(selected_funds)}')
overview, funds, companies, capital, assurance = st.tabs([
    'Portfolio overview', 'Fund analysis', 'Company exposure', 'Capital activity', 'Reporting assurance'])

# Portfolio overview
with overview:
    st.header('Portfolio overview')
    total_nav = fund_snapshot['fund_nav'].sum(min_count=1)
    cols = st.columns(4)
    cols[0].metric('Latest available fund NAV', format_amount(total_nav))
    for col, label, field in zip(cols[1:], ['Committed capital', 'Capital called', 'Distributions received'],
                                 ['committed_capital', 'called_capital', 'distributions_received']):
        col.metric(label, format_amount(capital_activity[field].sum(min_count=1)))
    st.caption('NAV uses the latest available observation per fund; dates may differ. Capital activity is cumulative within the supplied history.')
    if len(fund_snapshot) < len(selected_funds):
        st.warning('Some selected funds have no fund NAV observation at this cutoff.')
    allocation = fund_snapshot.copy()
    # Shares are meaningful only for a positive total and non-negative positions.
    valid_allocation = pd.notna(total_nav) and total_nav > 0 and allocation['fund_nav'].ge(0).all()
    allocation['allocation_share'] = allocation['fund_nav'] / total_nav if valid_allocation else float('nan')
    left, right = st.columns(2)
    with left:
        if allocation.empty:
            st.info('No fund NAV observations available.')
        else:
            fig = px.bar(allocation.sort_values('fund_nav'), x='fund_nav', y='fund_name', orientation='h',
                         title='Portfolio allocation by fund', color_discrete_sequence=[PALETTE[0]],
                         hover_data={'nav_date': True, 'allocation_share': ':.1%'},
                         labels={'fund_nav': 'Fund NAV', 'fund_name': 'Fund', 'allocation_share': 'Allocation'})
            display_chart(fig)
    with right:
        exposure_chart(valid_companies, 'sector', 'Look-through sector exposure')
    st.subheader('Fund valuation summary')
    display_table(allocation, 'fund_valuation_summary.csv')

# Fund analysis
with funds:
    st.header('Fund valuation analysis')
    if fund_history.empty:
        st.info('No fund NAV history available for this selection.')
    else:
        fig = px.line(fund_history, x='nav_date', y='fund_nav', color='fund_name', markers=True,
                      title='Historical fund NAV', color_discrete_sequence=PALETTE,
                      hover_data=['capital_call_amount', 'distribution_amount', 'valuation_amount', 'nav_calculation_method'],
                      labels={'nav_date': 'Observation date', 'fund_nav': 'Fund NAV', 'fund_name': 'Fund'})
        display_chart(fig)
        st.caption('NAV movements reflect valuation changes and capital activity; they are not investment returns.')
        selected_fund = st.selectbox('Inspect individual fund', sorted(fund_history['fund_name'].unique()))
        st.subheader('Transaction-date NAV history')
        display_table(fund_history[fund_history['fund_name'] == selected_fund], 'fund_nav_history.csv')

# Company exposure
with companies:
    st.header('Underlying company exposure')
    calculated_count, snapshot_count = len(valid_companies), len(company_snapshot)
    calculated_exposure = valid_companies['look_through_nav'].sum(min_count=1)
    cols = st.columns(3)
    cols[0].metric('Calculated company exposure', format_amount(calculated_exposure))
    cols[1].metric('Reported fund-company positions', snapshot_count)
    cols[2].metric('Calculated reported positions', f'{calculated_count}/{snapshot_count}')
    st.caption('Latest reported company snapshot per fund. Calculation completeness does not establish full portfolio coverage. Company exposure need not equal fund NAV.')
    if calculated_count < snapshot_count:
        st.warning('Unresolved or invalid positions are excluded from exposure aggregations.')
    if not company_snapshot.empty:
        dates = company_snapshot.groupby('fund_name', as_index=False)['valuation_date'].max()
        with st.expander('Company snapshot dates'):
            st.dataframe(dates, hide_index=True, column_config={'valuation_date': st.column_config.DateColumn('Snapshot date', format='DD MMM YYYY')})
    if not valid_companies.empty:
        top = valid_companies.sort_values(['look_through_nav', 'fund_name', 'company_name'], ascending=[False, True, True]).head(10).sort_values('look_through_nav')
        fig = px.bar(top, x='look_through_nav', y='holding', orientation='h', title='Largest underlying reported positions',
                     color_discrete_sequence=[PALETTE[1]], hover_data=['valuation_date', 'sector', 'country', 'ownership_percentage'],
                     labels={'look_through_nav': 'Look-through NAV', 'holding': 'Fund-company position'})
        display_chart(fig)
    st.caption('Other Assets is a reported asset category, not an identified company. Positions are not consolidated across funds by company name.')
    left, right = st.columns(2)
    with left:
        exposure_chart(valid_companies, 'sector', 'Sector concentration')
    with right:
        exposure_chart(valid_companies, 'country', 'Geographical concentration')
    st.caption('Country represents reported company location, not geographical revenue exposure. Unclassified positions are retained.')
    st.subheader('Historical company valuation analysis')
    company_history = filter_funds(get_company_history(reporting_date), selected_funds)
    company_history['holding'] = company_history['company_name'] + ' | ' + company_history['fund_name']
    available_holdings = sorted(company_history['holding'].unique().tolist())
    default_holdings = valid_companies.sort_values('look_through_nav', ascending=False)['holding'].head(5).tolist()
    selected_holdings = st.multiselect('Select company holdings', options=available_holdings, default=default_holdings)
    if selected_holdings:
        history = company_history[company_history['holding'].isin(selected_holdings)].copy()
        history.loc[history['calculation_status'] != 'calculated', 'look_through_nav'] = float('nan')
        fig = px.line(history, x='valuation_date', y='look_through_nav', color='holding', markers=True,
                      title='Historical look-through NAV', color_discrete_sequence=PALETTE,
                      labels={'valuation_date': 'Valuation date', 'look_through_nav': 'Look-through NAV', 'holding': 'Fund-company position'})
        fig.update_traces(connectgaps=False)
        display_chart(fig)
    st.subheader('Underlying holdings register')
    display_table(company_snapshot, 'company_holdings.csv')

# Capital activity
with capital:
    st.header('Capital deployment and distributions')
    if capital_activity.empty:
        st.info('No capital activity available.')
    else:
        activity = capital_activity.melt(id_vars=['fund_name'], value_vars=['committed_capital', 'called_capital', 'distributions_received'], var_name='activity', value_name='amount')
        activity['activity'] = activity['activity'].str.replace('_', ' ').str.title()
        fig = px.bar(activity, x='fund_name', y='amount', color='activity', barmode='group',
                     title='Cumulative capital activity by fund', color_discrete_sequence=PALETTE,
                     labels={'fund_name': 'Fund', 'amount': 'Amount', 'activity': 'Capital activity'})
        display_chart(fig)
    st.caption('Cumulative within the supplied transaction history. Distributions are positive cash received; commitments are not cash flows.')
    st.subheader('Capital activity summary')
    display_table(capital_activity, 'capital_activity.csv')

# Reporting assurance
with assurance:
    st.header('Reporting assurance')
    restatements = filter_funds(get_restatements(reporting_date), selected_funds)
    exceptions = filter_funds(get_quality_exceptions(reporting_date), selected_funds)
    left, right = st.columns(2)
    left.metric('Historical transaction corrections', len(restatements))
    right.metric('Historical company NAV exceptions', len(exceptions))
    st.subheader('Historical restatements')
    st.caption('Corrections identified across all available extracts for transactions through the reporting cutoff.')
    if restatements.empty:
        st.success('No historical corrections identified.')
    else:
        display_table(restatements, 'historical_restatements.csv')
    st.subheader('Unresolved company valuations')
    if exceptions.empty:
        st.success('No unresolved historical valuations.')
    else:
        st.warning('These records require investigation. Missing ownership is not replaced with zero.')
        display_table(exceptions, 'data_quality_exceptions.csv')
    st.subheader('Fund NAV and reported company exposure')
    st.caption('These measures have different coverage and may use different observation dates. Their difference is an investigation point, not a proven reconciliation error.')
    left, right = st.columns(2)
    left.metric('Latest available fund NAV', format_amount(total_nav))
    right.metric('Calculated reported company exposure', format_amount(calculated_exposure))

st.divider()
st.caption('SecCapital | Secondaries Portfolio Data Layer | Source: validated dbt financial marts and audit models')
