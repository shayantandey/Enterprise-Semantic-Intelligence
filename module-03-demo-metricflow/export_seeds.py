"""Export the Module 3 tables from the course warehouse to CSV seeds for this dbt project.

Run from this folder after the warehouse is running and the Module 3 lab has created its views:
    python ../module-03-lab/setup_warehouse.py      (once)
    python export_seeds.py
The data is the course warehouse's (Veltra Retail, fictional), read through the schema m03 that the lab creates.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "module-03-lab"))
from warehouse import WarehouseError, query, scalar   # noqa: E402  (the lab's helper, which sends SQL through Docker)

TABLES = ["dim_date", "dim_store", "dim_store_history", "dim_customer", "fct_orders", "fct_returns", "fct_inventory_snapshot"]


def main():
    try:
        if not scalar("SELECT count(*) FROM pg_namespace WHERE nspname = 'm03'"):
            raise SystemExit("The m03 views are not in the warehouse yet. Run: python ../module-03-lab/setup_warehouse.py")
        out = Path(__file__).parent / "seeds"
        out.mkdir(exist_ok=True)
        for table in TABLES:
            cols = [r[0] for r in query(f"SELECT column_name FROM information_schema.columns WHERE table_schema = 'm03' "
                                        f"AND table_name = '{table}' ORDER BY ordinal_position")]
            if not cols:      # materialized views are not in information_schema.columns
                cols = [r[0] for r in query(f"SELECT a.attname FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid "
                                            f"JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'm03' AND c.relname = '{table}' "
                                            f"AND a.attnum > 0 AND NOT a.attisdropped ORDER BY a.attnum")]
            rows = query(f"SELECT {', '.join(cols)} FROM m03.{table} ORDER BY 1")
            with (out / f"{table}.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(cols)
                w.writerows(["" if v is None else v for v in r] for r in rows)
            print(f"wrote seeds/{table}.csv ({len(rows):,} rows)")
    except WarehouseError as e:
        raise SystemExit(str(e))


if __name__ == "__main__":
    main()
