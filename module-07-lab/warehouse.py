"""The lab's part of the course warehouse, provided. build() creates the views of schema m07 over the warehouse's tables,
and the database roles through which the database itself enforces who may read what:

  m07_dom_finance, m07_dom_procurement, m07_dom_customer   one group role for each metric domain, holding SELECT on that
                                                            domain's views
  m07_asha, m07_farid, m07_priya, m07_meera, m07_kiran      one role for each user; sync_grants() gives a user the group roles
                                                            that policy/data.json entitles the user's role to, and takes away the rest

The views run with the rights of their owner, so a user's role reads the warehouse only through the views it holds a
grant for. The metrics layer runs every query as the asking user's role (SET LOCAL ROLE), never as the owner. A query on a
view the role has no grant for fails inside PostgreSQL, whatever the application above it did or forgot to do.

The roles live in the PostgreSQL server, outside any schema. reset.py removes them with schema m07."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PREFIX = "m07_"                     # every role the lab creates starts with this, so that reset.py can find and remove them
DOMAIN_TABLES = {"finance": ["m07.sales_lines", "m07.finance_control_totals"],
                 "procurement": ["m07.purchase_orders", "m07.dim_supplier"],
                 "customer": ["m07.customer_accounts", "m07.paid_orders"]}     # m07.customer_status is granted to m07_dom_customer by the dbt model's own config
SHARED = ["m07.dim_quarter", "m07.user_regions"]

# The quarter of a day and the region of a store on that day are taken from the warehouse's reference tables.
_QUARTER = "d.fiscal_year || ' ' || d.fiscal_quarter"
_REGION_ON_DAY = """JOIN ref.store_region_history h ON h.store_id = x.store_id AND x.day >= h.valid_from AND (h.valid_to IS NULL OR x.day <= h.valid_to)
    JOIN ref.region g ON g.region_id = h.region_id"""

DDL = f"""
CREATE SCHEMA IF NOT EXISTS m07;
DROP VIEW IF EXISTS m07.sales_lines, m07.purchase_orders, m07.dim_supplier, m07.customer_accounts, m07.paid_orders;
DROP TABLE IF EXISTS m07.dim_quarter, m07.finance_control_totals;
-- Finance: one row for every completed order and one for every returned line, with the region of the store on that day
CREATE VIEW m07.sales_lines AS
SELECT x.day, {_QUARTER} AS quarter, g.region_name AS region, c.channel_name AS channel, x.kind, x.gross_amount, x.discount_amount, x.refund_amount
FROM (SELECT o.order_date AS day, o.store_id, o.channel_id, 'sale' AS kind, o.gross_amount, o.discount_amount, 0::numeric AS refund_amount
      FROM sales.order_header o WHERE o.status = 'COMPLETED'
      UNION ALL
      SELECT t.return_date, o.store_id, o.channel_id, 'return', 0, 0, t.refund_amount
      FROM sales.return_line t JOIN sales.order_header o USING (order_id)) x
JOIN ref.dim_date d ON d.date_day = x.day
{_REGION_ON_DAY}
JOIN ref.channel c ON c.channel_id = x.channel_id;
-- Procurement: purchase orders by golden supplier, through the master-data crosswalk
CREATE VIEW m07.purchase_orders AS
SELECT p.order_date AS day, {_QUARTER} AS quarter, s.golden_key AS supplier_key, s.supplier_name, p.amount
FROM supply.purchase_order p JOIN mdm.supplier_crosswalk x ON x.source_system = 'ERP' AND x.source_id = p.vendor_id
JOIN mdm.golden_supplier s USING (golden_key) JOIN ref.dim_date d ON d.date_day = p.order_date;
CREATE VIEW m07.dim_supplier AS SELECT golden_key AS supplier_key, supplier_name FROM mdm.golden_supplier;
-- Customers: every ERP billing account, with the region most of its state's stores belong to now, and its paid orders
CREATE VIEW m07.customer_accounts AS
WITH state_region AS (
    SELECT DISTINCT ON (s.state) s.state, r.region_name AS region
    FROM ref.store s JOIN ref.region r USING (region_id)
    GROUP BY s.state, r.region_name ORDER BY s.state, count(*) DESC, r.region_name)
SELECT a.account_id AS customer_key, a.billing_name AS customer_name, a.state, sr.region
FROM erp.customer_account a JOIN state_region sr USING (state);
CREATE VIEW m07.paid_orders AS
SELECT o.erp_account_id AS customer_key, o.order_date
FROM sales.order_header o JOIN sales.payment p USING (order_id)
WHERE p.payment_status = 'PAID' AND o.erp_account_id IS NOT NULL;
-- Shared
CREATE TABLE m07.dim_quarter AS
SELECT {_QUARTER} AS quarter, min(d.date_day) AS first_day, max(d.date_day) AS last_day
FROM ref.dim_date d GROUP BY 1 HAVING count(*) >= 90 ORDER BY 2;              -- the complete fiscal quarters; October 2026 alone is not one
CREATE TABLE IF NOT EXISTS m07.user_regions (username text NOT NULL, region text NOT NULL, PRIMARY KEY (username, region));
"""

# The finance ledger's own totals, which the reconciliation check compares the metrics layer against. In production they
# come from the general ledger. Here they are computed once, at load, from the warehouse's tables with the approved
# definition of net revenue, without going through the views or the semantic model.
CONTROL = """CREATE TABLE m07.finance_control_totals AS
SELECT q, region, round(sum(amount)) AS net_revenue FROM (
    SELECT d.fiscal_year || ' ' || d.fiscal_quarter AS q, g.region_name AS region, o.gross_amount - o.discount_amount AS amount
    FROM sales.order_header o JOIN ref.dim_date d ON d.date_day = o.order_date
    JOIN ref.store_region_history h ON h.store_id = o.store_id AND o.order_date >= h.valid_from AND (h.valid_to IS NULL OR o.order_date <= h.valid_to)
    JOIN ref.region g ON g.region_id = h.region_id WHERE o.status = 'COMPLETED'
    UNION ALL
    SELECT d.fiscal_year || ' ' || d.fiscal_quarter, g.region_name, -t.refund_amount
    FROM sales.return_line t JOIN sales.order_header o USING (order_id) JOIN ref.dim_date d ON d.date_day = t.return_date
    JOIN ref.store_region_history h ON h.store_id = o.store_id AND t.return_date >= h.valid_from AND (h.valid_to IS NULL OR t.return_date <= h.valid_to)
    JOIN ref.region g ON g.region_id = h.region_id) x
WHERE q IN (SELECT quarter FROM m07.dim_quarter) GROUP BY 1, 2"""

def policy_data():
    return json.loads((HERE / "policy" / "data.json").read_text(encoding="utf-8"))

def build(con):
    """Create the views of schema m07, the control totals and the roles, replacing any earlier ones. The lab's other tables
    in m07 (audit, document index, customer status) are left as they are. Returns the number of sales lines."""
    con.execute(DDL)
    con.execute(CONTROL)
    con.execute("ALTER TABLE m07.finance_control_totals RENAME COLUMN q TO quarter")
    sync_grants(con)
    return con.execute("SELECT count(*) FROM m07.sales_lines").fetchone()[0]

def role(user):
    """The database role of a lab user."""
    return PREFIX + user

def sync_grants(con, policy=None):
    """Make the database's grants agree with the policy source. Returns the list of (user, group role) memberships now in force.

    The policy decision point decides; this function copies its entitlements for metrics into PostgreSQL, where they are
    enforced on every query. It has to be run again whenever policy/data.json changes: until then the two disagree."""
    policy = policy or policy_data(); held = []
    regions = ["North", "South", "East", "West"]
    for domain, tables in DOMAIN_TABLES.items():
        if not con.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (f"{PREFIX}dom_{domain}",)).fetchone():
            con.execute(f"CREATE ROLE {PREFIX}dom_{domain} NOLOGIN")
        for t in tables: con.execute(f"GRANT SELECT ON {t} TO {PREFIX}dom_{domain}")
    con.execute("GRANT USAGE ON SCHEMA m07 TO PUBLIC")
    for t in SHARED: con.execute(f"GRANT SELECT ON {t} TO PUBLIC")
    con.execute("DELETE FROM m07.user_regions")
    for user, u in policy["users"].items():
        if not con.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role(user),)).fetchone():
            con.execute(f'CREATE ROLE "{role(user)}" NOLOGIN')
        entitled = policy["roles"].get(u["role"], {}).get("metrics", [])
        for domain in DOMAIN_TABLES:
            if domain in entitled:
                con.execute(f'GRANT {PREFIX}dom_{domain} TO "{role(user)}"'); held.append((user, f"dom_{domain}"))
            else:
                con.execute(f'REVOKE {PREFIX}dom_{domain} FROM "{role(user)}"')
        for region in u.get("regions", regions):                       # row-level scope: the regions whose customer rows the user may see
            con.execute("INSERT INTO m07.user_regions VALUES (%s, %s)", (user, region))
    return held

def memberships(con):
    """(user, group role) pairs as PostgreSQL holds them now, without the m07_ prefix: ('farid', 'dom_finance')."""
    return [(m[len(PREFIX):], g[len(PREFIX):]) for m, g in con.execute(
        """SELECT m.rolname, g.rolname FROM pg_auth_members a JOIN pg_roles g ON g.oid = a.roleid
           JOIN pg_roles m ON m.oid = a.member WHERE g.rolname LIKE 'm07\\_dom\\_%' ORDER BY 1, 2""")]
