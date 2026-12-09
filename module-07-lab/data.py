"""The lab's source data, provided. Everything is read from the course warehouse: Veltra Retail's sales, purchase orders,
supply network and supplier quality records. Veltra and all its data are fictional. The lab's "today" is 1 November 2026, so
"last quarter" is the fiscal quarter FY26-27 Q2 (July to September 2026); Veltra's fiscal year starts on 1 April.

graph_turtle() returns the supply graph as Turtle in three named parts: network, quality and contracts. The names of
suppliers, plants, ingredients and products are read once and kept for the process. The customers graph is not here:
export_customers.py copies it from the warehouse model m07.customer_status."""
from datetime import date
from functools import lru_cache
import wh

TODAY = date(2026, 11, 1)
QUARTERS = ["FY25-26 Q1", "FY25-26 Q2", "FY25-26 Q3", "FY25-26 Q4", "FY26-27 Q1", "FY26-27 Q2"]   # the complete quarters in the warehouse
LAST_FOUR = QUARTERS[-4:]
LAST_QUARTER = QUARTERS[-1]

@lru_cache(maxsize=None)
def suppliers():
    """{golden key: name}, from master data."""
    return {r["golden_key"]: r["supplier_name"] for r in wh.rows("SELECT golden_key, supplier_name FROM mdm.golden_supplier ORDER BY 1")}

@lru_cache(maxsize=None)
def plants():
    """{plant id: (name, city, operator)} for the contract food plants."""
    return {r["plant_id"]: (r["plant_name"], r["city"], r["operator"]) for r in wh.rows("SELECT * FROM supply.contract_plant ORDER BY 1")}

@lru_cache(maxsize=None)
def ingredients():
    return {r["ingredient_id"]: r["ingredient_name"] for r in wh.rows("SELECT ingredient_id, ingredient_name FROM supply.ingredient ORDER BY 1")}

@lru_cache(maxsize=None)
def products():
    """{article id: (name, plant id, [ingredient ids], high risk)} for Veltra's private-label products."""
    out = {}
    for r in wh.rows("""SELECT p.article_id, a.description, p.plant_id, p.food_safety_class, array_remove(array_agg(r.ingredient_id ORDER BY r.ingredient_id), NULL) AS ings
                        FROM supply.private_label_product p JOIN erp.article a USING (article_id) LEFT JOIN supply.recipe r USING (article_id)
                        GROUP BY 1, 2, 3, 4 ORDER BY 1"""):
        out[r["article_id"]] = (r["description"], r["plant_id"], list(r["ings"]), r["food_safety_class"] == "HIGH")
    return out

@lru_cache(maxsize=None)
def agreements():
    """[(agreement id, golden supplier key, ingredient id, plant id, valid from, valid to or None)]. The ERP vendor number is
    resolved to the golden supplier through the master-data crosswalk, so the Guntur unit's vendor number counts as Deccan Spice Mills."""
    return [(r["agreement_id"], r["golden_key"], r["ingredient_id"], r["plant_id"], r["valid_from"].isoformat(), r["valid_to"] and r["valid_to"].isoformat())
            for r in wh.rows("""SELECT a.*, c.golden_key FROM supply.supply_agreement a
                                JOIN mdm.supplier_crosswalk c ON c.source_system = 'ERP' AND c.source_id = a.vendor_id ORDER BY 1""")]

# The commercial terms of three supplier contracts: golden supplier key -> (contract id, notice in days, exit fee in rupees,
# runs to). They are the terms of the contract summaries CON-0001, CON-0002 and CON-0006 in docs/, written once more as data
# for the restricted graph area 'contracts'. The warehouse holds no contract terms.
CONTRACTS = {"G-SUP-0006": ("CON-0006", 120, 2500000, "2029-03-31"), "G-SUP-0002": ("CON-0002", 90, 0, "2027-03-31"),
             "G-SUP-0001": ("CON-0001", 60, 0, "2028-03-31")}

def supplier_name(key): return suppliers()[key]
def plant_name(pid): return plants()[pid][0]

def is_active(agreement):
    return agreement[4] <= TODAY.isoformat() and (agreement[5] is None or agreement[5] >= TODAY.isoformat())

def _q(text):
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"') + '"'

def graph_turtle():
    """Return {graph name: Turtle}. 'network' is who supplies which ingredient to which plant and what each product contains;
    'quality' is audit findings, quality approvals and regulators' alerts; 'contracts' is the terms of three contracts.
    They are loaded into separate named graphs so that access can differ."""
    px = ("@prefix vr: <https://example.org/veltra#> . @prefix id: <https://example.org/id/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> ."
          " @prefix skos: <http://www.w3.org/2004/02/skos/core#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n")
    net = [px]
    for k, name in suppliers().items():
        net.append(f"id:{k} a vr:Supplier ; rdfs:label {_q(name)} .")
    for k, (name, city, operator) in plants().items():
        net.append(f"id:{k} a vr:Plant ; rdfs:label {_q(name)} ; skos:altLabel {_q(city + ' plant')} ; vr:operator {_q(operator)} .")
    for k, name in ingredients().items():
        net.append(f"id:{k} a vr:Ingredient ; rdfs:label {_q(name)} .")
    for k, (name, plant, ings, high) in products().items():
        net.append(f"id:{k} a vr:Product ; rdfs:label {_q(name)} ; vr:madeAt id:{plant} ; vr:highRisk {str(high).lower()}"
                   + "".join(f" ; vr:contains id:{i}" for i in ings) + " .")
    for a in agreements():
        to = f' ; vr:validTo "{a[5]}"^^xsd:date' if a[5] else ""
        net.append(f'id:{a[0]} a vr:SupplyAgreement ; vr:supplier id:{a[1]} ; vr:ingredient id:{a[2]} ; vr:toPlant id:{a[3]} ; vr:validFrom "{a[4]}"^^xsd:date{to} .')
        if is_active(a):                                     # the loader states which agreements are in force on the lab's today
            net.append(f"id:{a[1]} vr:hasActiveAgreement id:{a[0]} .")
    qual = [px]
    qa = {r["source_id"]: r["golden_key"] for r in wh.rows("SELECT source_id, golden_key FROM mdm.supplier_crosswalk WHERE source_system = 'QA'")}
    for r in wh.rows("SELECT * FROM quality.audit_finding ORDER BY 1"):
        qual.append(f'id:{r["finding_id"]} a vr:AuditFinding ; vr:aboutSupplier id:{qa[r["qa_supplier_id"]]} ; vr:qualityRecord {_q(r["qa_supplier_id"])} ;'
                    f' vr:grade {_q(r["severity"])} ; vr:findingDate "{r["finding_date"]}"^^xsd:date ; rdfs:comment {_q(r["summary"])} .')
    for r in wh.rows("SELECT * FROM quality.supplier_qa_record ORDER BY 1"):
        qual.append(f'id:{r["qa_supplier_id"]} a vr:QualityApproval ; vr:approvalOf id:{qa[r["qa_supplier_id"]]} ; vr:approvalStatus {_q(r["approval_status"])} .')
    for r in wh.rows("SELECT * FROM quality.regulatory_notice ORDER BY 1"):
        # The notice names the supplier in free text. It is linked to the golden supplier whose name it contains.
        named = [k for k, n in suppliers().items() if n.lower() in r["subject_name"].lower()]
        about = "".join(f" ; vr:aboutSupplier id:{k}" for k in named)
        qual.append(f'id:{r["notice_id"]} a vr:RegulatoryAlert ; vr:issuer {_q(r["issuer"])} ; vr:noticeType {_q(r["notice_type"])} ;'
                    f' vr:issuedOn "{r["issued_on"]}"^^xsd:date ; rdfs:comment {_q(r["summary"])}{about} .')
    con = [px]
    for k, (cid, notice, fee, runs) in CONTRACTS.items():
        con.append(f'id:{cid} a vr:Contract ; vr:withSupplier id:{k} ; vr:noticeDays {notice} ; vr:exitFeeInr {fee} ; vr:runsTo "{runs}"^^xsd:date .')
    return {"network": "\n".join(net), "quality": "\n".join(qual), "contracts": "\n".join(con)}
