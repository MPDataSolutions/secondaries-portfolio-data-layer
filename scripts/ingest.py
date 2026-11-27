
from pathlib import Path

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATABASE_PATH = PROJECT_ROOT / "portfolio.duckdb"

EXTRACTS = {
    "extract_2021Q4": "2021-12-31",
    "extract_2022Q1": "2022-03-31",
}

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
    # Validate all expected source files before loading.
    for extract in EXTRACTS:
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

                for extract, extract_date in EXTRACTS.items():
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
