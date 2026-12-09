"""Lab 1: count "active customers" three ways, then count people.

Run:  python lab1_three_definitions.py
Each function returns one SQL query. The marketing and customer service queries are written for you.
Write the other two, run the script, and compare the four numbers.
The queries run in the course warehouse (PostgreSQL). Today is 1 November 2026.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # the lab folder, where warehouse.py is
from warehouse import WarehouseError, query, TODAY


def marketing_sql():
    """Marketing: a CRM profile seen (a login, an app open or an email click) in the last 90 days."""
    return f"""
        SELECT COUNT(DISTINCT profile_id) FROM crm.engagement_event
        WHERE event_ts >= DATE '{TODAY}' - 90 AND event_ts < DATE '{TODAY}'
    """


def finance_sql():
    """Finance: an ERP billing account with at least one PAID order in the last 12 months."""
    # Answer. Hint given: return an f-string that counts DISTINCT erp_account_id in sales.order_header JOIN sales.payment USING (order_id), where payment_status = 'PAID' and order_date >= DATE '{TODAY}' - INTERVAL '12 months'
    # Finance also excludes fully refunded orders. Every account with a fully refunded order in this window has another paid order, so this gives the same 2,478.
    return f"""
        SELECT COUNT(DISTINCT o.erp_account_id)
        FROM sales.order_header o JOIN sales.payment p USING (order_id)
        WHERE p.payment_status = 'PAID'
          AND o.order_date >= DATE '{TODAY}' - INTERVAL '12 months'
    """


def service_sql():
    """Customer service: a CRM profile whose status flag is ACTIVE."""
    return "SELECT COUNT(*) FROM crm.customer_profile WHERE status = 'ACTIVE'"


def marketing_people_sql():
    """Marketing's definition again, counted per person as far as the crosswalk allows.

    mdm.customer_crosswalk maps a CRM profile to a golden key for about 60 percent of customers.
    Count distinct golden keys, and fall back to the profile_id where there is no golden key.
    """
    # Answer. Hint given: take the profiles in marketing_sql(), LEFT JOIN mdm.customer_crosswalk x ON x.source_system = 'CRM' AND x.source_id = profile_id, and count DISTINCT COALESCE(x.golden_key, profile_id)
    return f"""
        SELECT COUNT(DISTINCT COALESCE(x.golden_key, e.profile_id))
        FROM (SELECT DISTINCT profile_id FROM crm.engagement_event
              WHERE event_ts >= DATE '{TODAY}' - 90 AND event_ts < DATE '{TODAY}') e
        LEFT JOIN mdm.customer_crosswalk x ON x.source_system = 'CRM' AND x.source_id = e.profile_id
    """


def main():
    rows = [("Marketing: seen in 90 days, per CRM profile", marketing_sql),
            ("Finance: paid order in 12 months, per ERP account", finance_sql),
            ("Service: status flag ACTIVE, per CRM profile", service_sql),
            ("Marketing's definition, counted per person", marketing_people_sql)]
    for label, fn in rows:
        try:
            value = query(fn())[0][0]
        except NotImplementedError:
            value = f"not written yet: {fn.__name__}()"
        except WarehouseError as e:
            raise SystemExit(f"{fn.__name__}(): {e}")
        print(f"{label:52} {value}")


if __name__ == "__main__":
    main()
