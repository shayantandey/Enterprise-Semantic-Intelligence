"""Set up the Module 4 lab: write the warehouse extract from the course warehouse, and check Docker and the lab files.

Run once:  python setup_lab.py         (run it again at any time; it writes the extract again)
The data comes from the shared course warehouse (Veltra Retail, fictional), started in the repository's warehouse
folder with docker compose up -d --build. This script creates a schema named m04 in the warehouse, with one view per
extract table, and writes each view to a CSV file in the warehouse folder of this lab. The physical graph is loaded
from those files. The virtual graph of exercise 10 reads the same views directly. Nothing outside m04 is changed.
The lab's "today" is 1 November 2026. Needs only the Python standard library.
"""
import csv
import shutil
import subprocess
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
WAREHOUSE = HERE / "warehouse"
TODAY = date(2026, 11, 1)
OPEN = "9999-12-31"          # a validity period with no end date carries this value
CONTAINER = "esi-warehouse"
SEP = "\x1f"

# One view per extract table. Column names are the ones the mapping in warehouse.py and in virtual/mapping.obda use.
VIEWS = {
    "erp_vendors": "SELECT vendor_id, vendor_name, country FROM erp.vendor",
    "golden_suppliers": "SELECT golden_key, supplier_name, country FROM mdm.golden_supplier",
    "qa_suppliers": "SELECT qa_supplier_id AS qa_id, supplier_name FROM quality.supplier_qa_record",
    "supplier_crosswalk": "SELECT golden_key, CASE source_system WHEN 'QA' THEN 'QA' ELSE source_system END AS source_system, "
                          "source_id FROM mdm.supplier_crosswalk",
    "components": "SELECT ingredient_id AS component_id, ingredient_name AS component_name, "
                  "CASE category WHEN 'Spice' THEN 'Spice' WHEN 'Packaging' THEN 'PackagingMaterial' "
                  "ELSE 'FoodIngredient' END AS component_type FROM supply.ingredient",
    "plants": "SELECT plant_id, plant_name, operator FROM supply.contract_plant",
    "products": "SELECT p.article_id AS product_id, '0' || a.gtin AS gtin, a.description AS product_name, p.plant_id, "
                "CASE p.food_safety_class WHEN 'HIGH' THEN 1 ELSE 0 END AS is_high_risk "
                "FROM supply.private_label_product p JOIN erp.article a ON a.article_id = p.article_id",
    "product_components": "SELECT article_id AS product_id, ingredient_id AS component_id FROM supply.recipe",
    # Agreements: the warehouse keeps the last day of an agreement; the graph keeps the first day it no longer holds.
    # Exercise 12 writes changed agreements to m04.agreement_changes and exercise 10 adds a row to
    # m04.agreement_additions, so that the source tables of the shared warehouse are never changed.
    "supply_agreements": "SELECT agreement_id, vendor_id, ingredient_id AS component_id, plant_id, valid_from, "
                         f"COALESCE(valid_to + 1, DATE '{OPEN}') AS valid_to FROM supply.supply_agreement s "
                         "WHERE NOT EXISTS (SELECT 1 FROM m04.agreement_changes c WHERE c.agreement_id = s.agreement_id) "
                         "UNION ALL SELECT agreement_id, vendor_id, component_id, plant_id, valid_from, valid_to FROM m04.agreement_changes "
                         "UNION ALL SELECT agreement_id, vendor_id, component_id, plant_id, valid_from, valid_to FROM m04.agreement_additions",
    "outlets": "SELECT site_id AS golden_key, site_name AS outlet_name, "
               "CASE site_type WHEN 'STORE' THEN 'Store' ELSE 'FranchisePartner' END AS outlet_type, city "
               "FROM erp.site WHERE site_type IN ('STORE', 'FRANCHISE')",
    "distribution_centres": "SELECT site_id, site_name, city FROM erp.site WHERE site_type = 'DC'",
    "shipments": "SELECT shipment_id, article_id AS product_id, from_site_id AS site_id, to_site_id AS outlet_key, "
                 "ship_date, quantity FROM supply.dc_shipment",
    # The extraction step resolved the notice's subject to a record of the supplier quality system.
    "notices": "SELECT n.notice_id, n.issued_on AS notice_date, q.qa_supplier_id AS qa_id, 'FoodSafetyAlert' AS event_type, "
               "'DOC-' || n.notice_id || '.pdf' AS source_document, n.extraction_confidence, n.summary "
               "FROM quality.regulatory_notice n JOIN quality.supplier_qa_record q "
               "ON q.supplier_name LIKE split_part(n.subject_name, ',', 1) || '%' "
               "AND q.supplier_name LIKE '%' || trim(split_part(n.subject_name, ',', 2)) || '%'",
}


class WarehouseError(Exception):
    pass


def psql(sql, script=False):
    """Run SQL in the course warehouse through docker exec. Returns rows as lists of strings."""
    docker = shutil.which("docker")
    if not docker:
        raise WarehouseError("docker was not found on the PATH. Start Docker Desktop, open a new terminal and run this again.")
    args = [docker, "exec", "-i", CONTAINER, "psql", "-U", "lab", "-d", "retail", "-tAXq", "-v", "ON_ERROR_STOP=1", "-F", SEP]
    try:
        r = subprocess.run(args if script else args + ["-c", sql], input=sql if script else None,
                           capture_output=True, text=True, encoding="utf-8", timeout=120)
    except subprocess.TimeoutExpired:
        raise WarehouseError("The warehouse did not answer within two minutes. Check that Docker Desktop is running.")
    if r.returncode != 0:
        err = r.stderr.strip()
        if "No such container" in err or "is not running" in err:
            raise WarehouseError("The course warehouse is not running. In the repository's warehouse folder run: "
                                 "docker compose up -d --build   and then run this script again.")
        if "Cannot connect to the Docker daemon" in err or "error during connect" in err:
            raise WarehouseError("Docker is not running. Start Docker Desktop, wait until it says it is running, and run this again.")
        raise WarehouseError(f"The warehouse refused the SQL: {err[:300]}")
    return [line.split(SEP) for line in r.stdout.splitlines() if line != ""]


def create_views():
    version = psql("SELECT obj_description('ref'::regnamespace)")[0][0]
    if tuple(int(x) for x in version.split(".")) < (1, 0, 1):
        raise WarehouseError(f"The warehouse holds data version {version}; this lab needs 1.0.1 or later. "
                             "In the warehouse folder run: python reset_warehouse.py")
    sql = ["DROP SCHEMA IF EXISTS m04 CASCADE;", "CREATE SCHEMA m04;",
           "COMMENT ON SCHEMA m04 IS 'Module 4 lab: the warehouse extract as views. reset.py and setup_lab.py recreate it.';",
           # Rows that exercise 10 adds to show the virtual graph's freshness. Empty otherwise.
           "CREATE TABLE m04.agreement_additions (agreement_id text, vendor_id text, component_id text, plant_id text, "
           "valid_from date, valid_to date);",
           "CREATE TABLE m04.agreement_changes (agreement_id text PRIMARY KEY, vendor_id text, component_id text, plant_id text, "
           "valid_from date, valid_to date);"]
    sql += [f"CREATE VIEW m04.{name} AS {select};" for name, select in VIEWS.items()]
    psql("\n".join(sql), script=True)
    return version


def write_extract(names=None):
    """Write each view, or only the named ones, to a CSV file in the warehouse folder."""
    counts = {}
    WAREHOUSE.mkdir(exist_ok=True)
    for name in names or VIEWS:
        columns = [r[0] for r in psql(f"SELECT column_name FROM information_schema.columns WHERE table_schema = 'm04' "
                                      f"AND table_name = '{name}' ORDER BY ordinal_position")]
        rows = psql(f"SELECT * FROM m04.{name} ORDER BY 1, 2")
        try:
            with open(WAREHOUSE / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(columns)
                writer.writerows(rows)
        except PermissionError:
            raise SystemExit(f"warehouse/{name}.csv is open in another program, such as Excel. Close it and run this again.")
        counts[name] = len(rows)
    return counts


def check_environment():
    """Report what the later exercises need. Nothing here stops the script."""
    print("\nChecks")
    jars = sorted((HERE / "graphdb" / "jdbc").glob("postgresql-*.jar"))
    print(f"  {'ok  ' if jars else 'MISSING'}  JDBC driver for the virtual graph in graphdb/jdbc" + (f": {jars[0].name}" if jars else ". Copy the lab folder again from the repository."))
    network = False
    docker = shutil.which("docker")
    if docker:
        r = subprocess.run([docker, "network", "inspect", "esi-net", "--format", "{{.Name}}"], capture_output=True, text=True)
        network = r.returncode == 0
    print(f"  {'ok  ' if network else 'MISSING'}  Docker network esi-net, which GraphDB joins to reach the warehouse" +
          ("" if network else ". Start the warehouse with docker compose up -d --build in its folder."))
    print("\nNext:  docker compose up -d --build      then open http://localhost:7200 in your browser")


if __name__ == "__main__":
    try:
        version = create_views()
        counts = write_extract()
    except WarehouseError as e:
        raise SystemExit(str(e))
    for table, n in counts.items():
        print(f"{table:22} {n:6,} rows")
    print(f"Wrote {len(counts)} CSV files to the warehouse folder from the course warehouse (data version {version}).")
    print(f"The lab's 'today' is {TODAY}. An open-ended validity period ends on {OPEN}.")
    check_environment()
