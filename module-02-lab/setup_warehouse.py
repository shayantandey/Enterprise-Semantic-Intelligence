"""Check the course warehouse and create this module's views in it.

Run once before exercise 6:  python setup_warehouse.py   (run it again at any time; it recreates the views)
The data is the shared course warehouse (Veltra Retail, fictional), started in the repository's warehouse folder with
docker compose up -d --build. This script adds a schema named m02 with three views, which play the part of the tables a
data team builds on top of the source systems. OpenMetadata reads their SQL in exercise 6 and draws lineage from it.
It changes nothing outside m02. Exercises 1 to 5 do not need the warehouse; exercise 4 reads two counts from it.
"""
from warehouse import TODAY, WarehouseError, check_version, query, run_script, scalar

SCHEMA = f"""
DROP SCHEMA IF EXISTS m02 CASCADE;
CREATE SCHEMA m02;
COMMENT ON SCHEMA m02 IS 'Module 2 lab: views over the course warehouse for the catalog exercise. reset.py and setup_warehouse.py recreate it.';

-- Finance's "Paying customer": an ERP billing account with a paid order in the 12 months before today.
CREATE VIEW m02.paying_customer AS
SELECT o.erp_account_id AS account_id, MAX(o.order_date) AS last_paid_order_date
FROM sales.order_header o JOIN sales.payment p ON p.order_id = o.order_id
WHERE p.payment_status = 'PAID' AND o.erp_account_id IS NOT NULL
  AND o.order_date >= DATE '{TODAY}' - INTERVAL '12 months'
GROUP BY o.erp_account_id;
COMMENT ON VIEW m02.paying_customer IS 'One row per ERP billing account with a paid order in the last 12 months.';

-- Marketing's "Engaged customer": a CRM profile with a login, app open or email click in the 90 days before today.
CREATE VIEW m02.engaged_customer AS
SELECT e.profile_id, MAX(e.event_ts) AS last_seen
FROM crm.engagement_event e
WHERE e.event_ts >= DATE '{TODAY}' - 90 AND e.event_ts < DATE '{TODAY}'
GROUP BY e.profile_id;
COMMENT ON VIEW m02.engaged_customer IS 'One row per CRM profile seen in the last 90 days.';

-- The marketing team's customer 360, as first built: CRM profiles joined to loyalty members on the mobile number.
CREATE VIEW m02.customer_360 AS
SELECT c.profile_id, c.full_name, c.mobile, m.member_id, m.name_on_card, m.enrolled_on, m.closed_on,
       COALESCE((SELECT SUM(l.points) FROM loyalty.points_ledger l WHERE l.member_id = m.member_id), 0) AS loyalty_points
FROM crm.customer_profile c
LEFT JOIN loyalty.member m ON m.mobile = c.mobile;
COMMENT ON VIEW m02.customer_360 IS 'Customer 360 for marketing: CRM profile with its loyalty membership and points.';
"""

VIEWS = ["paying_customer", "engaged_customer", "customer_360"]


def main():
    try:
        version = check_version()
        run_script(SCHEMA)
        for v in VIEWS:
            print(f"m02.{v:18} {scalar(f'SELECT count(*) FROM m02.{v}'):>6,} rows")
        n = scalar("SELECT count(*) FROM pg_tables WHERE schemaname IN "
                   "('ref','sales','crm','erp','ecom','loyalty','mdm','supply','quality','access')")
    except WarehouseError as e:
        raise SystemExit(str(e))
    print(f"Created schema m02 in the course warehouse (data version {version}). The warehouse has {n} tables in its ten source schemas.")


if __name__ == "__main__":
    main()
