
import re
from datetime import date
from pathlib import Path

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATABASE_PATH = PROJECT_ROOT / "portfolio.duckdb"

EXTRACT_PATTERN = re.compile(
    r"^extract_(\d{4})Q([1-4])$",
    re.IGNORECASE,
)


def quarter_end_date(year: int, quarter: int) -> date:
    month_and_day = {
        1: (3, 31),
        2: (6, 30),
        3: (9, 30),
        4: (12, 31),
    }
    month, day = month_and_day[quarter]
    return date(year, month, day)


def discover_extracts() -> dict[str, str]:
    extracts = {}

    for extract_dir in sorted(RAW_DIR.iterdir()):
        if not extract_dir.is_dir():
            continue

        match = EXTRACT_PATTERN.fullmatch(extract_dir.name)
        if not match:
            continue

        year = int(match.group(1))
        quarter = int(match.group(2))
        extracts[extract_dir.name] = quarter_end_date(year, quarter).isoformat()

    if not extracts:
        raise FileNotFoundError(
            f"No extract folders matching extract_YYYYQN found in {RAW_DIR}"
        )

    return extracts

DATASETS = {
    "fund_data": (
        "fund_name",
        "fund_size",
        "transaction_type",
        "transaction_index",
        "transaction_date",
        "transaction_amount",
        "sector",
        "country",
        "region",
    ),
    "company_data": (
        "fund_name",
        "company_name",
        "transaction_type",
        "transaction_index",
        "transaction_date",
        "transaction_amount",
        "sector",
        "country",
        "region",
    ),
}


def ingest():
    extracts = discover_extracts()

    # Validate all expected source files before loading.
    for extract in extracts:
        for table_name in DATASETS:
            path = RAW_DIR / extract / f"{table_name}.csv"

            if not path.is_file():
                raise FileNotFoundError(path)

    with duckdb.connect(str(DATABASE_PATH)) as conn:
        conn.execute("BEGIN TRANSACTION")

        try:
            conn.execute("CREATE SCHEMA IF NOT EXISTS raw")

            for table_name, columns in DATASETS.items():
                filename = f"{table_name}.csv"
                column_list = ", ".join(columns)

                queries = []
                parameters = []

                for extract, extract_date in extracts.items():
                    path = RAW_DIR / extract / filename

                    queries.append(f"""
                        SELECT
                            {column_list},
                            CAST(? AS VARCHAR) AS source_extract,
                            CAST(? AS DATE) AS source_extract_date,
                            CAST(? AS VARCHAR) AS source_file
                        FROM read_csv(
                            ?,
                            header = true,
                            all_varchar = true
                        )
                    """)

                    parameters.extend([
                        extract,
                        extract_date,
                        f"{extract}/{filename}",
                        str(path),
                    ])

                union_query = " UNION ALL BY NAME ".join(queries)

                conn.execute(
                    f"""
                    CREATE OR REPLACE TABLE raw.{table_name} AS
                    {union_query}
                    """,
                    parameters,
                )

                counts = conn.execute(f"""
                    SELECT
                        source_extract,
                        COUNT(*) AS row_count
                    FROM raw.{table_name}
                    GROUP BY source_extract
                    ORDER BY source_extract
                """).fetchall()

                for extract, row_count in counts:
                    print(
                        f"{table_name} | "
                        f"{extract} | "
                        f"{row_count} rows"
                    )

            conn.execute("COMMIT")

        except Exception:
            conn.execute("ROLLBACK")
            raise

    print("Raw ingestion completed successfully.")


if __name__ == "__main__":
    ingest()
