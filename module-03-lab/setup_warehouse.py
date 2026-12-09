"""Create this module's views in the course warehouse, then show their row counts.

Run once before the exercises:  python setup_warehouse.py   (run it again at any time; it recreates the views)
The data is the shared course warehouse (Veltra Retail, fictional), started in the repository's warehouse folder with
docker compose up -d --build. This script adds a schema named m03 with the tables of a small star schema, built as
views over the warehouse, and three views that play the part of dbt models. It changes nothing outside m03.
"""
from warehouse import WarehouseError, check_version, run_script, scalar

SCHEMA = """
DROP SCHEMA IF EXISTS m03 CASCADE;
CREATE SCHEMA m03;
COMMENT ON SCHEMA m03 IS 'Module 3 lab: star schema and semantic views over the course warehouse. reset.py and setup_warehouse.py recreate it.';

-- Dates and stores. Dates are text (YYYY-MM-DD), so that the lab's comparisons read the same as in any SQL tool.
CREATE MATERIALIZED VIEW m03.dim_date AS
SELECT date_day::text AS date_day, month, fiscal_year || ' ' || fiscal_quarter AS fiscal_quarter, fiscal_year FROM ref.dim_date;
CREATE MATERIALIZED VIEW m03.dim_store AS
SELECT s.store_id, s.store_name, r.region_name AS region FROM ref.store s JOIN ref.region r USING (region_id);
CREATE MATERIALIZED VIEW m03.dim_store_history AS          -- valid_to is exclusive here, as dbt snapshots record it
SELECT h.store_id, r.region_name AS region, h.valid_from::text AS valid_from,
       COALESCE((h.valid_to + 1)::text, '9999-12-31') AS valid_to
FROM ref.store_region_history h JOIN ref.region r USING (region_id);

-- Customers are finance's billing accounts. Orders without an account are guest orders.
CREATE MATERIALIZED VIEW m03.dim_customer AS
SELECT a.account_id AS customer_id,
       CASE WHEN EXISTS (SELECT 1 FROM sales.order_header o WHERE o.erp_account_id = a.account_id AND o.loyalty_member_id IS NOT NULL)
            THEN 'Loyalty' ELSE 'Retail' END AS segment
FROM erp.customer_account a
UNION ALL SELECT 'GUEST', 'Guest';
CREATE MATERIALIZED VIEW m03.dim_promotion AS SELECT promo_id, promo_name FROM sales.promotion;

CREATE MATERIALIZED VIEW m03.fct_orders AS
SELECT order_id, COALESCE(erp_account_id, 'GUEST') AS customer_id, store_id,
       to_char(order_ts, 'YYYY-MM-DD HH24:MI:SS') AS order_ts, order_date::text AS order_date,
       gross_amount, discount_amount, tax_amount, status
FROM sales.order_header;

-- A planted source fault: the refund file for 17 to 21 August 2026 was loaded into this staging table twice.
CREATE MATERIALIZED VIEW m03.fct_returns AS
SELECT return_id, order_id, return_date::text AS return_date, refund_amount FROM sales.return_line
UNION ALL
SELECT return_id, order_id, return_date::text, refund_amount FROM sales.return_line
WHERE return_date BETWEEN '2026-08-17' AND '2026-08-21';

CREATE MATERIALIZED VIEW m03.bridge_order_promotion AS SELECT order_id, promo_id FROM sales.order_promotion;
CREATE MATERIALIZED VIEW m03.fct_inventory_snapshot AS      -- month-end stock of the private-label products
SELECT snapshot_date::text AS snapshot_date, store_id, article_id AS product_id, units_on_hand FROM supply.stock_snapshot;

-- The BI tool's store permissions for the three lab users.
CREATE TABLE m03.user_store_access (user_name text NOT NULL, store_id text NOT NULL);
INSERT INTO m03.user_store_access SELECT 'finance', store_id FROM ref.store;
INSERT INTO m03.user_store_access VALUES ('asha', 'S04'), ('vikram', 'S03'), ('vikram', 'S06');

-- The three views below play the part of dbt models. Each keeps the grain of its fact table
-- and adds dimensions through many-to-one joins only, so no row is repeated.
CREATE VIEW m03.sem_orders AS
SELECT o.order_id, o.customer_id, o.store_id, o.order_date AS date_day, d.month, d.fiscal_quarter, d.fiscal_year,
       h.region AS region, s.region AS region_current, c.segment,
       o.gross_amount, o.discount_amount, o.tax_amount
FROM m03.fct_orders o
JOIN m03.dim_date d ON d.date_day = o.order_date
JOIN m03.dim_store s ON s.store_id = o.store_id
JOIN m03.dim_store_history h ON h.store_id = o.store_id AND o.order_date >= h.valid_from AND o.order_date < h.valid_to
JOIN m03.dim_customer c ON c.customer_id = o.customer_id
WHERE o.status = 'COMPLETED';

CREATE VIEW m03.sem_returns AS
SELECT r.return_id, r.order_id, o.customer_id, o.store_id, r.return_date AS date_day, d.month, d.fiscal_quarter, d.fiscal_year,
       h.region AS region, s.region AS region_current, c.segment, r.refund_amount
FROM m03.fct_returns r
JOIN m03.fct_orders o ON o.order_id = r.order_id
JOIN m03.dim_date d ON d.date_day = r.return_date
JOIN m03.dim_store s ON s.store_id = o.store_id
JOIN m03.dim_store_history h ON h.store_id = o.store_id AND r.return_date >= h.valid_from AND r.return_date < h.valid_to
JOIN m03.dim_customer c ON c.customer_id = o.customer_id
WHERE o.status = 'COMPLETED';

CREATE VIEW m03.sem_inventory AS
SELECT i.snapshot_date AS date_day, d.month, d.fiscal_quarter, d.fiscal_year, i.store_id, i.product_id,
       h.region AS region, s.region AS region_current, i.units_on_hand
FROM m03.fct_inventory_snapshot i
JOIN m03.dim_date d ON d.date_day = i.snapshot_date
JOIN m03.dim_store s ON s.store_id = i.store_id
JOIN m03.dim_store_history h ON h.store_id = i.store_id AND i.snapshot_date >= h.valid_from AND i.snapshot_date < h.valid_to;
"""

TABLES = ["dim_date", "dim_store", "dim_store_history", "dim_customer", "dim_promotion", "fct_orders", "fct_returns",
          "bridge_order_promotion", "fct_inventory_snapshot", "user_store_access"]


def main():
    try:
        version = check_version()
        run_script(SCHEMA)
        for t in TABLES:
            print(f"m03.{t:24} {scalar(f'SELECT count(*) FROM m03.{t}'):>7,} rows")
    except WarehouseError as e:
        raise SystemExit(str(e))
    print(f"Created schema m03 in the course warehouse (data version {version}). Data runs from 2025-04-01 to 2026-10-31.")


if __name__ == "__main__":
    main()
