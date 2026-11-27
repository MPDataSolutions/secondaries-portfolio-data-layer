"""Generate a dated investment report from the existing reporting layer."""
import argparse
from datetime import date
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from xml.sax.saxutils import escape

import duckdb
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
import data_access as data
import generate_visualisations as charts

NAVY = colors.HexColor('#142D4E')
TEAL = colors.HexColor('#168578')
PALE = colors.HexColor('#F1F5F9')
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='ReportTitle', fontName='Helvetica-Bold', fontSize=24, leading=28, textColor=NAVY, spaceAfter=12))
styles.add(ParagraphStyle(name='ReportBody', fontName='Helvetica', fontSize=10, leading=14, textColor=NAVY, spaceAfter=8))
styles.add(ParagraphStyle(name='Cell', fontName='Helvetica', fontSize=8, leading=10, textColor=NAVY))
styles.add(ParagraphStyle(name='HeaderCell', parent=styles['Cell'], fontName='Helvetica-Bold', textColor=colors.white))


def amount(value):
    return 'Unavailable' if value is None or value != value else f'{value / 1_000_000:,.2f}m'


def paragraph(text, style='ReportBody'):
    return Paragraph(escape(str(text)), styles[style])


def table(headers, rows, widths):
    values = [[paragraph(x, 'HeaderCell') for x in headers]]
    values.extend([paragraph(x, 'Cell') for x in row] for row in rows)
    result = Table(values, colWidths=widths, repeatRows=1)
    result.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), NAVY),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, PALE]),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    return result


def image(path, max_height=245):
    w, h = ImageReader(str(path)).getSize()
    scale = min(490 / w, max_height / h)
    return Image(str(path), width=w * scale, height=h * scale)


def build_report(cutoff, destination, image_dir):
    funds = data.get_fund_snapshot(cutoff)
    companies = data.get_company_snapshot(cutoff)
    capital = data.get_capital_activity(cutoff)
    revisions = data.get_restatements(cutoff)
    exceptions = data.get_quality_exceptions(cutoff)
    valid = companies[(companies.calculation_status == 'calculated') & companies.look_through_nav.notna()]
    total = funds.fund_nav.sum(min_count=1)
    exposure = valid.look_through_nav.sum(min_count=1)
    story = []

    def heading(title, new=False):
        if new:
            story.append(PageBreak())
        story.append(paragraph(title, 'ReportTitle'))

    def body(text):
        story.append(paragraph(text))

    def chart(filename, height=245):
        story.append(image(image_dir / filename, height))
        story.append(Spacer(1, 8))

    heading('Quarterly portfolio review')
    body(f'Reporting cutoff: {cutoff:%d %B %Y} | Latest restated view')
    story.append(table(['Portfolio measure', 'Value'], [
        ('Latest available fund NAV', amount(total)),
        ('Committed capital', amount(capital.committed_capital.sum(min_count=1))),
        ('Capital called', amount(capital.called_capital.sum(min_count=1))),
        ('Distributions received', amount(capital.distributions_received.sum(min_count=1))),
        ('Calculated company exposure', amount(exposure)),
        ('Fund positions', len(funds)),
        ('Calculated snapshot holdings', f'{len(valid)} / {len(companies)}'),
    ], [320, 170]))
    story.append(Spacer(1, 18))
    body('Investment observations')
    if not funds.empty and total > 0 and (funds.fund_nav >= 0).all():
        largest = funds.sort_values('fund_nav', ascending=False).iloc[0]
        body(f'{largest.fund_name} represents {largest.fund_nav / total:.1%} of latest available fund NAV.')
    if not valid.empty:
        sectors = valid.groupby('sector').look_through_nav.sum().sort_values(ascending=False)
        body(f'Largest reported sector exposure: {sectors.index[0]} ({amount(sectors.iloc[0])}).')
    body(f'{len(companies)-len(valid)} snapshot holdings are excluded from calculated exposure. {len(exceptions)} historical company valuation exceptions and {len(revisions)} historical transaction corrections are recorded through the cutoff.')
    body('Fund NAV and company exposure are different measures and are not assumed to reconcile. Currency is unspecified; aggregate figures assume comparable monetary units.')

    heading('Fund valuations', True)
    story.append(table(['Fund', 'NAV date', 'NAV'], [(r.fund_name, r.nav_date.strftime('%d %b %Y'), amount(r.fund_nav)) for r in funds.itertuples()], [290, 100, 100]))
    chart('fund_nav_history.png', 235)
    chart('fund_allocation.png', 205)
    body('NAV movements include capital activity and are not investment returns.')

    heading('Underlying company holdings', True)
    chart('company_exposure.png', 300)
    chart('company_nav_history.png', 260)
    body('Positions are kept at fund-company grain. Latest reported snapshots may have different dates; unresolved holdings are excluded.')

    heading('Concentration analysis', True)
    chart('sector_exposure.png', 270)
    chart('country_exposure.png', 270)
    body('Unclassified exposures are retained. Country is reported company location, not revenue exposure.')

    heading('Capital activity', True)
    chart('capital_activity.png', 300)
    story.append(table(['Fund', 'Committed', 'Called', 'Distributed'], [(r.fund_name, amount(r.committed_capital), amount(r.called_capital), amount(r.distributions_received)) for r in capital.itertuples()], [220, 90, 90, 90]))
    story.append(Spacer(1, 12))
    body('Cumulative activity within supplied history. Distributions are positive cash received; commitments are not cash flows.')

    heading('Reporting assurance and methodology', True)
    chart('historical_restatements.png', 200)
    body(f'Historical transaction corrections: {len(revisions)}. Historical company NAV exceptions: {len(exceptions)}.')
    if not exceptions.empty:
        story.append(table(['Fund / company', 'Valuation date', 'Status'], [(f'{r.fund_name} / {r.company_name}', r.valuation_date.strftime('%d %b %Y'), r.calculation_status) for r in exceptions.head(5).itertuples()], [240, 90, 160]))
        if len(exceptions) > 5:
            body('First five exceptions shown; see the full CSV export or dashboard for all records.')
    story.append(Spacer(1, 10))
    body('Fund NAV: latest authoritative valuation plus subsequent signed cash flows. Company NAV: reported company valuation multiplied by cumulative commitment-based ownership using the latest available fund size.')
    body('The cutoff filters financial observation dates, not when information became known. Historical corrections may therefore be included retrospectively. Company snapshot completeness is assumed, not confirmed. Missing ownership is not replaced with zero.')

    def footer(canvas, doc):
        canvas.setStrokeColor(TEAL)
        canvas.line(50, 800, 545, 800)
        canvas.setFont('Helvetica-Bold', 10)
        canvas.setFillColor(NAVY)
        canvas.drawString(50, 810, 'SecCapital | Portfolio intelligence')
        canvas.setFont('Helvetica', 8)
        canvas.drawString(50, 30, f'Internal reporting | {cutoff:%d %b %Y} | Latest restated data')
        canvas.drawRightString(545, 30, str(doc.page))

    doc = SimpleDocTemplate(str(destination), pagesize=A4, leftMargin=50, rightMargin=50, topMargin=58, bottomMargin=48, title='SecCapital Quarterly Portfolio Review')
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--as-of', type=date.fromisoformat)
    args = parser.parse_args()
    if not charts.DATABASE_PATH.is_file():
        raise FileNotFoundError('Run ingestion and dbt build first.')
    with TemporaryDirectory() as temporary:
        image_dir = Path(temporary)
        charts.IMAGE_DIR = image_dir
        charts.configure_style()
        with duckdb.connect(str(charts.DATABASE_PATH), read_only=True) as conn:
            cutoff = charts.get_reporting_date(conn, args.as_of)
            snapshot = conn.execute(charts.COMPANY_SNAPSHOT_SQL, [cutoff]).fetchall()
            charts.plot_fund_nav(conn, cutoff)
            charts.plot_fund_allocation(conn, cutoff)
            charts.plot_company_exposure(snapshot, cutoff)
            charts.plot_company_nav_history(conn, snapshot, cutoff)
            charts.plot_exposure_breakdown(snapshot, cutoff, 'sector', 4, 'sector_exposure.png')
            charts.plot_exposure_breakdown(snapshot, cutoff, 'country', 5, 'country_exposure.png')
            charts.plot_capital_activity(conn, cutoff)
            charts.plot_restatement_impact(conn, cutoff)
        output = ROOT / 'outputs' / 'reports' / f'SecCapital_Portfolio_Review_{cutoff}.pdf'
        output.parent.mkdir(parents=True, exist_ok=True)
        build_report(cutoff, output, image_dir)
        print(f'Report generated: {output}')


if __name__ == '__main__':
    main()
