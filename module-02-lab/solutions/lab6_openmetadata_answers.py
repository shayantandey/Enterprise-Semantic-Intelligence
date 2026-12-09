"""Worked answer for exercise 6: every step done through the OpenMetadata REST API instead of the screens.

Run from the lab folder:  python solutions/lab6_openmetadata_answers.py
The facilitator can use it to prepare a demonstration machine, or to catch up a machine that fell behind.
It is safe to run more than once. It adds the warehouse as a service named veltra_warehouse, or uses the service for
esi-warehouse:5432 that already exists under another name, runs the metadata agent and the lineage agent through OpenMetadata's own
scheduler, creates the glossary terms, assigns them, and writes the column description. Then run lab6_openmetadata.py.
"""
import sys
import time
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from om_client import Client, OMError  # noqa: E402
from lab6_openmetadata import find_service  # noqa: E402

CONNECTION = {"type": "Postgres", "username": "lab", "authType": {"password": "lab"},   # the course warehouse's lab account
              "hostPort": "esi-warehouse:5432", "database": "retail"}
GLOSSARY = "Veltra Retail"
TERMS = [
    ("Paying customer", "An ERP billing account with at least one paid, non-refunded order in the 12 months before the reporting date. "
                        "Owner: finance controller. Used in investor reporting. Module 1, GT-0107. The view m02.paying_customer "
                        "leaves out the refund condition, which changes no account in this warehouse: every account with a fully "
                        "refunded order also has another paid order."),
    ("Engaged customer", "A CRM profile with a login, an app open or an email click in the 90 days before the reporting date. "
                         "Owner: head of marketing analytics."),
    ("Open account", "A CRM profile whose status flag is ACTIVE, with no time window. Owner: head of customer service."),
]
ASSIGN = [("Paying customer", "m02.paying_customer", None), ("Engaged customer", "m02.engaged_customer", None),
          ("Open account", "crm.customer_profile", "status")]
MOBILE_NOTE = ("Mobile number from the CRM profile. This view joins loyalty members on the mobile number alone, and "
               "telecom operators reassign numbers: from 1 July 2026 three numbers belong to new people, so their rows "
               "mix two people's loyalty history. Join through mdm.customer_crosswalk with its validity dates instead.")


def run_agent(om, service, service_id, name, pipeline_type, config):
    fqn = f"{service}.{name}"
    p = om.get("/services/ingestionPipelines/name/" + urllib.parse.quote(fqn, safe=""))
    if not p:
        p = om.post("/services/ingestionPipelines", {"name": name, "pipelineType": pipeline_type, "airflowConfig": {},
                                                     "service": {"id": service_id, "type": "databaseService"},
                                                     "sourceConfig": {"config": config}})
    om.post(f"/services/ingestionPipelines/deploy/{p['id']}", {})
    om.post(f"/services/ingestionPipelines/trigger/{p['id']}", {})
    print(f"  {name}: triggered, waiting for it to finish", end="", flush=True)
    start = int(time.time() * 1000) - 5000
    for _ in range(90):
        time.sleep(5)
        print(".", end="", flush=True)
        runs = (om.get(f"/services/ingestionPipelines/{urllib.parse.quote(fqn, safe='')}/pipelineStatus",
                       startTs=start, endTs=int(time.time() * 1000) + 60000) or {}).get("data", [])
        states = [r.get("pipelineState") for r in runs]
        if "success" in states or "partialSuccess" in states:
            print(" done")
            return
        if "failed" in states:
            raise OMError(f"The agent {name} failed. Open the service in OpenMetadata and read the agent's log.")
    raise OMError(f"The agent {name} did not finish in 7 minutes. Check it in the OpenMetadata screens.")


def add_tag(om, entity_path, tags, index_path, term_fqn):
    if any(t["tagFQN"] == term_fqn for t in tags or []):
        return
    om.patch(entity_path, [{"op": "add", "path": f"{index_path}/tags/{len(tags or [])}",
                            "value": {"tagFQN": term_fqn, "source": "Glossary", "labelType": "Manual", "state": "Confirmed"}}])


def main():
    try:
        om = Client()
        name, database = find_service(om)
        if name and name != "veltra_warehouse":
            print(f"A service for the warehouse already exists as '{name}'. This script uses it.")
        name, database = name or "veltra_warehouse", database or "retail"
        svc = om.put("/services/databaseServices", {"name": name, "serviceType": "Postgres",
                                                    "connection": {"config": dict(CONNECTION, database=database)}})
        print(f"Service {name} is defined.")
        run_agent(om, name, svc["id"], f"{name}_metadata", "metadata",
                  {"type": "DatabaseMetadata", "includeViews": True,
                   "schemaFilterPattern": {"excludes": ["pg_catalog", "information_schema", "public"]}})
        run_agent(om, name, svc["id"], f"{name}_lineage", "lineage",
                  {"type": "DatabaseLineage", "processViewLineage": True, "processQueryLineage": False})
        if not om.get("/glossaries/name/" + urllib.parse.quote(GLOSSARY, safe="")):
            om.post("/glossaries", {"name": GLOSSARY, "displayName": GLOSSARY,
                                    "description": "Business terms of Veltra Retail, the course's fictional retailer."})
        for term, text in TERMS:
            if not om.get("/glossaryTerms/name/" + urllib.parse.quote(f"{GLOSSARY}.{term}", safe="")):
                om.post("/glossaryTerms", {"glossary": GLOSSARY, "name": term, "description": text})
        print(f"Glossary {GLOSSARY} holds the three terms.")
        prefix = f"{name}.{database}."
        for term, fqn, column in ASSIGN:
            t = om.table(prefix + fqn)
            if not t:
                raise OMError(f"{fqn} is not in OpenMetadata. Run python setup_warehouse.py, then this script again.")
            if column:
                i = next(k for k, c in enumerate(t["columns"]) if c["name"] == column)
                add_tag(om, f"/tables/{t['id']}", t["columns"][i].get("tags"), f"/columns/{i}", f"{GLOSSARY}.{term}")
            else:
                add_tag(om, f"/tables/{t['id']}", t.get("tags"), "", f"{GLOSSARY}.{term}")
        print("The terms are assigned.")
        t = om.table(prefix + "m02.customer_360")
        i = next(k for k, c in enumerate(t["columns"]) if c["name"] == "mobile")
        op = "replace" if t["columns"][i].get("description") else "add"
        om.patch(f"/tables/{t['id']}", [{"op": op, "path": f"/columns/{i}/description", "value": MOBILE_NOTE}])
        print("The column m02.customer_360.mobile has its description. Now run: python lab6_openmetadata.py")
    except OMError as e:
        raise SystemExit(str(e))


if __name__ == "__main__":
    main()
