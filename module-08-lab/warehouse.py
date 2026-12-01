"""The warehouse in PostgreSQL, provided. build() loads the tables of schema wh from data.py and creates the database
roles through which the database itself enforces who may read what:

  dom_finance, dom_procurement, dom_customer   one group role for each metric domain, holding SELECT on that domain's tables
  asha, farid, priya, meera, kiran             one role for each user; sync_grants() gives a user the group roles that
                                               policy/data.json entitles the user's role to, and takes away the rest

The metrics layer runs every query as the asking user's role (SET LOCAL ROLE), never as the owner. A query on a table the
role has no grant for fails inside PostgreSQL, whatever the application above it did or forgot to do."""
import json
from pathlib import Path
import data

HERE = Path(__file__).resolve().parent
DOMAIN_TABLES = {"finance": ["wh.invoices", "wh.credit_notes", "wh.rebate_accruals", "wh.finance_control_totals"],
                 "procurement": ["wh.purchase_orders", "wh.deliveries", "wh.dim_supplier"],
                 "customer": ["wh.dim_customer"]}          # analytics.customer_status is granted to dom_customer by the dbt model's own config
SHARED = ["wh.dim_country", "wh.dim_quarter", "wh.user_regions"]

DDL = """
DROP SCHEMA IF EXISTS wh CASCADE; CREATE SCHEMA wh;
CREATE TABLE wh.dim_country (country text PRIMARY KEY, region text NOT NULL);
CREATE TABLE wh.dim_supplier (supplier_key text PRIMARY KEY, supplier_name text NOT NULL);
CREATE TABLE wh.dim_quarter (quarter text PRIMARY KEY, seq int NOT NULL);
CREATE TABLE wh.dim_customer (customer_key text PRIMARY KEY, customer_name text NOT NULL, country text NOT NULL REFERENCES wh.dim_country, segment text NOT NULL);
CREATE TABLE wh.invoices (invoice_id text PRIMARY KEY, quarter text NOT NULL, country text NOT NULL, sales_region text NOT NULL, product_family text NOT NULL,
                          gross_amount numeric(12,1) NOT NULL, customer_key text NOT NULL REFERENCES wh.dim_customer);
CREATE TABLE wh.credit_notes (credit_id text PRIMARY KEY, invoice_id text NOT NULL, quarter text NOT NULL, amount numeric(12,1) NOT NULL, reason text);
CREATE TABLE wh.rebate_accruals (quarter text, country text, product_family text, amount numeric(12,1) NOT NULL);
CREATE TABLE wh.purchase_orders (po_id text PRIMARY KEY, supplier_key text NOT NULL, quarter text NOT NULL, amount numeric(12,1) NOT NULL);
CREATE TABLE wh.deliveries (delivery_id text PRIMARY KEY, supplier_key text NOT NULL, quarter text NOT NULL, on_time_in_full int NOT NULL);
CREATE TABLE wh.user_regions (username text NOT NULL, region text NOT NULL, PRIMARY KEY (username, region));
"""

def policy_data():
    return json.loads((HERE / "policy" / "data.json").read_text(encoding="utf-8"))

def build(con):
    """Drop and reload schema wh. Returns the number of invoices."""
    con.execute(DDL)
    rows = data.warehouse_rows()
    for table, values in rows.items():
        with con.cursor().copy(f"COPY wh.{table} FROM STDIN") as copy:
            for r in values: copy.write_row(r)
    con.execute("CREATE SCHEMA IF NOT EXISTS analytics")
    # The finance ledger's own totals, which the reconciliation check compares the metrics layer against. In production they
    # come from the general ledger. Here they are computed once, at load, with the approved definition of net revenue.
    con.execute("""CREATE TABLE wh.finance_control_totals AS
        SELECT i.quarter, d.region, round(sum(i.gross_amount) - coalesce((SELECT sum(n.amount) FROM wh.credit_notes n JOIN wh.invoices v USING (invoice_id) JOIN wh.dim_country e ON e.country = v.country
                                                                         WHERE v.quarter = i.quarter AND e.region = d.region), 0)
                                         - (SELECT sum(r.amount) FROM wh.rebate_accruals r JOIN wh.dim_country e USING (country) WHERE r.quarter = i.quarter AND e.region = d.region), 1) AS net_revenue
        FROM wh.invoices i JOIN wh.dim_country d USING (country) GROUP BY i.quarter, d.region""")
    sync_grants(con)
    return len(rows["invoices"])

def sync_grants(con, policy=None):
    """Make the database's grants agree with the policy source. Returns the list of (user, group role) memberships now in force.

    The policy decision point decides; this function copies its entitlements for metrics into PostgreSQL, where they are
    enforced on every query. It has to be run again whenever policy/data.json changes: until then the two disagree."""
    policy = policy or policy_data(); held = []
    regions = sorted(set(data.REGIONS.values()))
    domains = {**DOMAIN_TABLES, **policy.get("domains", {})}          # a domain pack adds its domain and the tables its metric reads to policy/data.json
    for domain, tables in domains.items():
        if not con.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (f"dom_{domain}",)).fetchone():
            con.execute(f"CREATE ROLE dom_{domain} NOLOGIN")
        for t in tables: con.execute(f"GRANT SELECT ON {t} TO dom_{domain}")
    con.execute("GRANT USAGE ON SCHEMA wh, analytics TO PUBLIC")
    for t in SHARED: con.execute(f"GRANT SELECT ON {t} TO PUBLIC")
    con.execute("DELETE FROM wh.user_regions")
    for user, u in policy["users"].items():
        if not con.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (user,)).fetchone():
            con.execute(f'CREATE ROLE "{user}" NOLOGIN')
        entitled = policy["roles"].get(u["role"], {}).get("metrics", [])
        for domain in domains:
            if domain in entitled:
                con.execute(f'GRANT dom_{domain} TO "{user}"'); held.append((user, f"dom_{domain}"))
            else:
                con.execute(f'REVOKE dom_{domain} FROM "{user}"')
        for region in u.get("regions", regions):                       # row-level scope: the regions whose customer rows the user may see
            con.execute("INSERT INTO wh.user_regions VALUES (%s, %s)", (user, region))
    return held

def memberships(con):
    """(user, group role) pairs as PostgreSQL holds them now."""
    return [tuple(r) for r in con.execute("""SELECT m.rolname, g.rolname FROM pg_auth_members a JOIN pg_roles g ON g.oid = a.roleid
                                             JOIN pg_roles m ON m.oid = a.member WHERE g.rolname LIKE 'dom\\_%' ORDER BY 1, 2""")]
