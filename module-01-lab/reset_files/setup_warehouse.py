"""Check that the course warehouse is running and holds the data this module uses.

Run once before the exercises:  python setup_warehouse.py
The warehouse is not built here. It is the shared PostgreSQL container in the repository's warehouse folder,
started there with  docker compose up -d --build  (see section 1.8 of the module page).
"""
from warehouse import WarehouseError, check_version, scalar, TODAY

TABLES = ["crm.customer_profile", "crm.engagement_event", "erp.customer_account", "mdm.customer_crosswalk",
          "sales.order_header", "sales.payment", "sales.order_line", "sales.return_line", "erp.article", "ref.store"]


def main():
    try:
        version = check_version()
        for t in TABLES:
            print(f"{t:26} {scalar(f'SELECT count(*) FROM {t}'):>8,} rows")
    except WarehouseError as e:
        raise SystemExit(str(e))
    print(f"Warehouse data version {version}. Today in every lab is {TODAY}; the data runs to 2026-10-31.")


if __name__ == "__main__":
    main()
