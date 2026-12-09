"""The lab's part of the course warehouse, provided. build() creates the views of schema m08 over the warehouse's tables,
and the database roles through which the database itself enforces who may read what:

  m08_dom_finance, m08_dom_procurement, m08_dom_customer   one group role for each metric domain, holding SELECT on that
                                                            domain's views
  m08_asha, m08_farid, m08_priya, m08_meera, m08_kiran      one role for each user; sync_grants() gives a user the group roles
                                                            that policy/data.json entitles the user's role to, and takes away the rest

The views run with the rights of their owner, so a user's role reads the warehouse only through the views it holds a
grant for. The metrics layer runs every query as the asking user's role (SET LOCAL ROLE), never as the owner. A query on a
view the role has no grant for fails inside PostgreSQL, whatever the application above it did or forgot to do.

The roles live in the PostgreSQL server, outside any schema. reset.py removes them with schema m08."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PREFIX = "m08_"                     # every role the lab creates starts with this, so that reset.py can find and remove them
DOMAIN_TABLES = {"finance": ["m08.sales_lines", "m08.finance_control_totals"],
                 "procurement": ["m08.purchase_orders", "m08.dim_supplier"],
                 "customer": ["m08.customer_accounts", "m08.paid_orders"]}     # m08.customer_status is granted to m08_dom_customer by the dbt model's own config
SHARED = ["m08.dim_quarter", "m08.user_regions"]

# The quarter of a day and the region of a store on that day are taken from the warehouse's reference tables.
_QUARTER = "d.fiscal_year || ' ' || d.fiscal_quarter"
_REGION_ON_DAY = """JOIN ref.store_region_history h ON h.store_id = x.store_id AND x.day >= h.valid_from AND (h.valid_to IS NULL OR x.day <= h.valid_to)
    JOIN ref.region g ON g.region_id = h.region_id"""

DDL = f"""
CREATE SCHEMA IF NOT EXISTS m08;
DROP VIEW IF EXISTS m08.sales_lines, m08.purchase_orders, m08.dim_supplier, m08.customer_accounts, m08.paid_orders, m08.vendor_funding, m08.loyalty_tiers;
DROP TABLE IF EXISTS m08.dim_quarter, m08.finance_control_totals;
-- Finance: one row for every completed order and one for every returned line, with the region of the store on that day
CREATE VIEW m08.sales_lines AS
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
CREATE VIEW m08.purchase_orders AS
SELECT p.order_date AS day, {_QUARTER} AS quarter, s.golden_key AS supplier_key, s.supplier_name, p.amount
FROM supply.purchase_order p JOIN mdm.supplier_crosswalk x ON x.source_system = 'ERP' AND x.source_id = p.vendor_id
JOIN mdm.golden_supplier s USING (golden_key) JOIN ref.dim_date d ON d.date_day = p.order_date;
CREATE VIEW m08.dim_supplier AS SELECT golden_key AS supplier_key, supplier_name FROM mdm.golden_supplier;
-- Customers: every ERP billing account, with the region most of its state's stores belong to now, and its paid orders
CREATE VIEW m08.customer_accounts AS
WITH state_region AS (
    SELECT DISTINCT ON (s.state) s.state, r.region_name AS region
    FROM ref.store s JOIN ref.region r USING (region_id)
    GROUP BY s.state, r.region_name ORDER BY s.state, count(*) DESC, r.region_name)
SELECT a.account_id AS customer_key, a.billing_name AS customer_name, a.state, sr.region
FROM erp.customer_account a JOIN state_region sr USING (state);
CREATE VIEW m08.paid_orders AS
SELECT o.erp_account_id AS customer_key, o.order_date
FROM sales.order_header o JOIN sales.payment p USING (order_id)
WHERE p.payment_status = 'PAID' AND o.erp_account_id IS NOT NULL;
-- Views for the domain packs of lab 2. No role holds a grant on them until a pack is installed and sync_grants runs.
CREATE VIEW m08.vendor_funding AS
SELECT f.fiscal_year || ' ' || f.fiscal_quarter AS quarter, s.golden_key AS supplier_key, s.supplier_name, f.amount
FROM supply.vendor_funding_accrual f JOIN mdm.supplier_crosswalk x ON x.source_system = 'ERP' AND x.source_id = f.vendor_id
JOIN mdm.golden_supplier s USING (golden_key);
CREATE VIEW m08.loyalty_tiers AS
WITH q AS (SELECT {_QUARTER} AS quarter, max(d.date_day) AS last_day FROM ref.dim_date d GROUP BY 1)
SELECT q.quarter, g.region_name AS region, m.member_id, h.tier
FROM q JOIN loyalty.member m ON m.enrolled_on <= q.last_day AND (m.closed_on IS NULL OR m.closed_on > q.last_day)
JOIN loyalty.member_tier_history h ON h.member_id = m.member_id AND h.valid_from <= q.last_day AND (h.valid_to IS NULL OR h.valid_to >= q.last_day)
JOIN ref.store s ON s.store_id = m.home_store_id JOIN ref.region g USING (region_id);
-- Shared
CREATE TABLE m08.dim_quarter AS
SELECT {_QUARTER} AS quarter, min(d.date_day) AS first_day, max(d.date_day) AS last_day
FROM ref.dim_date d GROUP BY 1 HAVING count(*) >= 90 ORDER BY 2;              -- the complete fiscal quarters; October 2026 alone is not one
CREATE TABLE IF NOT EXISTS m08.user_regions (username text NOT NULL, region text NOT NULL, PRIMARY KEY (username, region));
"""

# The finance ledger's own totals, which the reconciliation check compares the metrics layer against. In production they
# come from the general ledger. Here they are computed once, at load, from the warehouse's tables with the approved
# definition of net revenue, without going through the views or the semantic model.
CONTROL = """CREATE TABLE m08.finance_control_totals AS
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
WHERE q IN (SELECT quarter FROM m08.dim_quarter) GROUP BY 1, 2"""

def policy_data():
    return json.loads((HERE / "policy" / "data.json").read_text(encoding="utf-8"))

def build(con):
    """Create the views of schema m08, the control totals and the roles, replacing any earlier ones. The lab's other tables
    in m08 (audit, document index, customer status) are left as they are. Returns the number of sales lines."""
    con.execute(DDL)
    con.execute(CONTROL)
    con.execute("ALTER TABLE m08.finance_control_totals RENAME COLUMN q TO quarter")
    sync_grants(con)
    return con.execute("SELECT count(*) FROM m08.sales_lines").fetchone()[0]

def role(user):
    """The database role of a lab user."""
    return PREFIX + user

def sync_grants(con, policy=None):
    """Make the database's grants agree with the policy source. Returns the list of (user, group role) memberships now in force.

    The policy decision point decides; this function copies its entitlements for metrics into PostgreSQL, where they are
    enforced on every query. It has to be run again whenever policy/data.json changes: until then the two disagree."""
    policy = policy or policy_data(); held = []
    regions = ["North", "South", "East", "West"]
    domains = {**DOMAIN_TABLES, **policy.get("domains", {})}          # a domain pack adds its domain and the views its metric reads to policy/data.json
    for domain, tables in domains.items():
        if not con.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (f"{PREFIX}dom_{domain}",)).fetchone():
            con.execute(f"CREATE ROLE {PREFIX}dom_{domain} NOLOGIN")
        for t in tables: con.execute(f"GRANT SELECT ON {t} TO {PREFIX}dom_{domain}")
    for (old,) in con.execute("SELECT rolname FROM pg_roles WHERE rolname LIKE 'm08\\_dom\\_%'").fetchall():
        if old[len(PREFIX) + 4:] not in domains:                      # a domain role left from a pack that is no longer installed
            con.execute(f"DROP OWNED BY {old}"); con.execute(f"DROP ROLE {old}")
    con.execute("GRANT USAGE ON SCHEMA m08 TO PUBLIC")
    for t in SHARED: con.execute(f"GRANT SELECT ON {t} TO PUBLIC")
    con.execute("DELETE FROM m08.user_regions")
    for user, u in policy["users"].items():
        if not con.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role(user),)).fetchone():
            con.execute(f'CREATE ROLE "{role(user)}" NOLOGIN')
        entitled = policy["roles"].get(u["role"], {}).get("metrics", [])
        for domain in domains:
            if domain in entitled:
                con.execute(f'GRANT {PREFIX}dom_{domain} TO "{role(user)}"'); held.append((user, f"dom_{domain}"))
            else:
                con.execute(f'REVOKE {PREFIX}dom_{domain} FROM "{role(user)}"')
        for region in u.get("regions", regions):                       # row-level scope: the regions whose customer rows the user may see
            con.execute("INSERT INTO m08.user_regions VALUES (%s, %s)", (user, region))
    return held

def memberships(con):
    """(user, group role) pairs as PostgreSQL holds them now, without the m08_ prefix: ('farid', 'dom_finance')."""
    return [(m[len(PREFIX):], g[len(PREFIX):]) for m, g in con.execute(
        """SELECT m.rolname, g.rolname FROM pg_auth_members a JOIN pg_roles g ON g.oid = a.roleid
           JOIN pg_roles m ON m.oid = a.member WHERE g.rolname LIKE 'm08\\_dom\\_%' ORDER BY 1, 2""")]
