
"""Export validated financial marts and audit outputs to CSV."""

from pathlib import Path
import csv

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_ROOT / "portfolio.duckdb"
OUTPUT_DIR = PROJECT_ROOT / "outputs"


EXPORT_QUERIES = {
    "fund_nav.csv": """
        select
            fund_name,
            nav_date,
            commitment_amount,
            capital_call_amount,
            distribution_amount,
            valuation_amount,
            cumulative_commitment_amount,
            latest_valuation_date,
            latest_valuation_amount,
            net_cash_flow_since_valuation,
            fund_nav,
            nav_calculation_method,
            transaction_count,
            latest_source_extract_date
        from main_marts.fct_fund_nav
        order by fund_name, nav_date
    """,

    "company_nav.csv": """
        select
            fund_name,
            company_name,
            valuation_date,
            company_valuation,
            fund_size,
            ownership_effective_date,
            cumulative_commitment_amount,
            ownership_percentage,
            look_through_nav,
            calculation_status,
            ownership_method,
            sector,
            country,
            region,
            transaction_index,
            source_extract,
            source_extract_date,
            source_file,
            fund_size_source_extract_date
        from main_marts.fct_company_nav
        order by fund_name, company_name, valuation_date
    """,

    "extract_summary.csv": """
        select
            dataset,
            change_status,
            record_count
        from main_audit.audit_extract_summary
        order by dataset, change_status
    """,

    "historical_restatements.csv": """
        select
            fund_name,
            transaction_type,
            transaction_index,
            transaction_date,
            previous_transaction_amount,
            revised_transaction_amount,
            transaction_amount_change,
            previous_fund_size,
            revised_fund_size,
            previous_sector,
            revised_sector,
            previous_country,
            revised_country,
            previous_region,
            revised_region,
            previous_source_extract,
            revised_source_extract,
            source_extract_date,
            source_file
        from main_audit.audit_fund_transaction_changes
        order by fund_name, transaction_date, transaction_index
    """,

    "data_quality_exceptions.csv": """
        select
            fund_name,
            company_name,
            valuation_date,
            company_valuation,
            fund_size,
            ownership_effective_date,
            ownership_percentage,
            look_through_nav,
            calculation_status,
            source_extract,
            source_file
        from main_marts.fct_company_nav
        where calculation_status <> 'calculated'
        order by fund_name, company_name, valuation_date
    """,
}


def export_query(connection, filename, query):
    """Execute a reporting query and export its results."""

    output_path = OUTPUT_DIR / filename
    temporary_path = output_path.with_suffix(".csv.tmp")

    result = connection.execute(query)
    column_names = [column[0] for column in result.description]

    row_count = 0

    try:
        with temporary_path.open(
            "w", newline="", encoding="utf-8"
        ) as output_file:

            writer = csv.writer(output_file)
            writer.writerow(column_names)

            while True:
                rows = result.fetchmany(10_000)

                if not rows:
                    break

                writer.writerows(rows)
                row_count += len(rows)

        temporary_path.replace(output_path)

    finally:
        if temporary_path.exists():
            temporary_path.unlink()

    return row_count


def main():
    """Export all configured reporting datasets."""

    if not DATABASE_PATH.is_file():
        raise FileNotFoundError(
            f"Database not found: {DATABASE_PATH}. "
            "Run ingestion and dbt build before exporting."
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Exporting financial reporting datasets...\n")

    with duckdb.connect(
        str(DATABASE_PATH), read_only=True
    ) as connection:

        for filename, query in EXPORT_QUERIES.items():
            row_count = export_query(
                connection, filename, query
            )

            print(f"{filename}: {row_count:,} rows")

    print(f"\nExports completed: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
