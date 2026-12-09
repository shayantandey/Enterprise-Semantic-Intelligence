"""Exercise 6: catalog the course warehouse in OpenMetadata, then check your work.

Run:  python lab6_openmetadata.py
Do the steps of exercise 6 in the OpenMetadata screens (section 2.9 of the page). This script reads OpenMetadata
through its REST API and reports which steps are done. It changes nothing. There is no code to write here.
OpenMetadata must be running (openmetadata/README.md), and so must the course warehouse.
"""
import urllib.parse

from om_client import Client, OMError, version

TERMS = {"paying customer": "Paying customer", "engaged customer": "Engaged customer", "open account": "Open account"}
TARGETS = [  # (term, table, column or None)
    ("paying customer", "m02.paying_customer", None),
    ("engaged customer", "m02.engaged_customer", None),
    ("open account", "crm.customer_profile", "status"),
]


def term_names(tags):
    """Glossary term names, in lower case, among the tags of a table or column."""
    return {t["tagFQN"].split(".")[-1].strip('"').lower() for t in (tags or []) if t.get("source") == "Glossary"}


SOURCE_SCHEMAS = ["ref", "sales", "crm", "erp", "ecom", "loyalty", "mdm", "supply", "quality", "access"]   # as in setup_warehouse.py


def find_service(om):
    services = (om.get("/services/databaseServices", limit=100) or {}).get("data", [])
    for s in services:
        cfg = ((s.get("connection") or {}).get("config") or {})
        if cfg.get("type") == "Postgres" and cfg.get("hostPort", "").replace(" ", "") == "esi-warehouse:5432":
            return s["name"], cfg.get("database")
    return None, None


def main():
    v = version()
    if not v:
        raise SystemExit("Step 1  TODO  OpenMetadata is not answering at http://localhost:8585. Start it in the folder openmetadata "
                         "with docker compose up -d and wait until docker compose ps shows openmetadata_server as healthy.")
    print(f"Step 1  done  OpenMetadata {v} answers at http://localhost:8585")
    done = 1
    try:
        om = Client()
        name, database = find_service(om)
        if not name:
            print("Step 2  TODO  No PostgreSQL service with host and port esi-warehouse:5432. Add it under Settings, Services, Databases.")
            print(f"\n{done} of 6 steps done.")
            return
        prefix = f"{name}.{database or 'retail'}."
        views = {v: om.table(prefix + v, fields="tags,columns") for v in ("m02.paying_customer", "m02.engaged_customer", "m02.customer_360")}
        tables = sum((om.get("/tables", databaseSchema=prefix + schema, limit=1, include="non-deleted") or {}).get("paging", {}).get("total", 0)
                     for schema in SOURCE_SCHEMAS)
        if all(views.values()):
            print(f"Step 2  done  service '{name}' holds the {tables} tables of the ten source schemas and the three views in m02")
            done += 1
        else:
            print(f"Step 2  TODO  service '{name}' exists, but the m02 views are not in it yet. Run python setup_warehouse.py, "
                  "then run the service's metadata agent again.")
        lineage = om.get("/lineage/table/name/" + urllib.parse.quote(prefix + "m02.customer_360", safe=""),
                         upstreamDepth=1, downstreamDepth=0) if views.get("m02.customer_360") else None
        upstream = set()
        if lineage:
            ids = {n["id"]: n["fullyQualifiedName"] for n in lineage.get("nodes", [])}
            upstream = {ids.get(e["fromEntity"], "").removeprefix(prefix) for e in lineage.get("upstreamEdges", [])}
        if {"crm.customer_profile", "loyalty.member"} <= upstream:
            print(f"Step 3  done  lineage of m02.customer_360 reaches {', '.join(sorted(upstream))}")
            done += 1
        else:
            print("Step 3  TODO  m02.customer_360 has no upstream lineage yet. Add a lineage agent to the service with "
                  "view lineage switched on, and run it.")
        terms = (om.get("/glossaryTerms", limit=500) or {}).get("data", [])
        have = {t["name"].strip().lower() for t in terms}
        missing = [TERMS[k] for k in TERMS if k not in have]
        if not missing:
            print("Step 4  done  the glossary holds Paying customer, Engaged customer and Open account")
            done += 1
        else:
            print(f"Step 4  TODO  glossary terms not found: {', '.join(missing)}")
        wrong = []
        for term, fqn, column in TARGETS:
            t = views.get(fqn) or om.table(prefix + fqn, fields="tags,columns")
            if not t:
                wrong.append(f"{TERMS[term]} on {fqn}")
                continue
            if column:
                col = next((c for c in t.get("columns", []) if c["name"] == column), {})
                ok = term in term_names(col.get("tags"))
            else:
                ok = term in term_names(t.get("tags")) or any(term in term_names(c.get("tags")) for c in t.get("columns", []))
            if not ok:
                wrong.append(f"{TERMS[term]} on {fqn}" + (f".{column}" if column else ""))
        if not wrong:
            print("Step 5  done  each term is assigned where the key expects it")
            done += 1
        else:
            print(f"Step 5  TODO  not assigned yet: {'; '.join(wrong)}")
        c360 = views.get("m02.customer_360") or {}
        mobile = next((c for c in c360.get("columns", []) if c["name"] == "mobile"), {})
        if len((mobile.get("description") or "").strip()) >= 20:
            print("Step 6  done  m02.customer_360.mobile has a description")
            done += 1
        else:
            print("Step 6  TODO  write a description on the column mobile of m02.customer_360 that warns its next reader")
    except OMError as e:
        raise SystemExit(str(e))
    print(f"\n{done} of 6 steps done.")
    if done == 6:
        print("Now answer the two questions at the end of exercise 6 in section 2.9 of the page.")


if __name__ == "__main__":
    main()
