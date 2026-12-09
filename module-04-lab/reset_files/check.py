"""Check an exercise, and publish its file to GraphDB's import folder when it passes.

Run:  python check.py 2     the vocabulary        02_vocabulary/vocabulary.ttl
      python check.py 3     the ontology          03_ontology/ontology.ttl   (your download from WebProtege)
      python check.py 5     the shapes            05_shapes/shapes.ttl
      python check.py 6     the repository 'veltra' and what was imported into it
      python check.py 7     the data in the repository
Add --answers to check the worked file from the solutions folder.

Checks 2, 3 and 5 load your file into a scratch repository in GraphDB, ask it questions in SPARQL, and
delete the scratch repository. This is what a CI job for an ontology repository does. GraphDB must be running.
"""
import shutil
import sys

import gdb
from warehouse import connect, map_notices, map_reference, map_shipments, map_suppliers, to_turtle

HERE = gdb.HERE
ANSWERS = "--answers" in sys.argv
results = []


def check(label, ok, detail=""):
    results.append(ok)
    print(f"  {'ok  ' if ok else 'TODO'}  {label}" + (f": {detail}" if detail else ""))


def source(folder, name):
    path = HERE / "solutions" / name if ANSWERS else HERE / folder / name
    if not path.exists():
        raise SystemExit(f"{path.relative_to(HERE).as_posix()} does not exist yet.")
    return path


def scratch(*files, shapes=None):
    """A fresh scratch repository holding the given Turtle files. Returns None and prints the reason if one does not load."""
    gdb.delete_repository(gdb.SCRATCH)
    gdb.create_repository(HERE / "graphdb" / "config" / "scratch-repo.ttl")
    try:
        if shapes:
            gdb.load_turtle(gdb.SCRATCH, shapes, gdb.SHAPES_GRAPH)
        for f in files:
            gdb.load_turtle(gdb.SCRATCH, f)
    except gdb.GraphDBError as err:
        first = next((l for l in err.body.splitlines() if l.strip()), str(err))
        print(f"  GraphDB could not load the file:\n    {first[:300]}")
        gdb.delete_repository(gdb.SCRATCH)
        return None
    return gdb.SCRATCH


def publish(path, name):
    if all(results):
        target = HERE / "graphdb" / "import" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        print(f"\n{len(results)} of {len(results)} checks pass. Published to graphdb/import/{name}. In the Workbench, import it with Import, Upload RDF files.")
    else:
        print(f"\n{sum(results)} of {len(results)} checks pass. The file is not published until all pass.")


def check_vocabulary():
    path = source("02_vocabulary", "vocabulary.ttl")
    print(f"Vocabulary: {path.relative_to(HERE).as_posix()}")
    r = scratch(path)
    if not r:
        return check("the file is valid Turtle", False)
    check("the file is valid Turtle", True)
    n = gdb.count(r, "?c a skos:Concept", infer=False)
    check("seven concepts", n == 7, f"{n} found")
    bad = gdb.count(r, "?c a skos:Concept . FILTER NOT EXISTS { ?c skos:prefLabel ?l ; skos:definition ?d ; skos:exactMatch ?g ; skos:inScheme voc:supply-risk }", infer=False)
    check("every concept has a preferred label, a definition, a glossary match and a scheme", bad == 0, f"{bad} incomplete")
    check("TODO 1: voc:packaging-material is narrower than voc:component, with two alternative labels",
          gdb.ask(r, 'voc:packaging-material skos:broader voc:component ; skos:altLabel "Food-contact packaging"@en , "Pouch stock"@en', infer=False))
    check("TODO 2: voc:franchise-partner is narrower than voc:outlet, with two alternative labels",
          gdb.ask(r, 'voc:franchise-partner skos:broader voc:outlet ; skos:altLabel "Franchisee"@en , "Partner store"@en', infer=False))
    check("TODO 3: vr:PackagingMaterial and vr:FranchisePartner point to their concepts",
          gdb.ask(r, "vr:PackagingMaterial rdfs:seeAlso voc:packaging-material . vr:FranchisePartner rdfs:seeAlso voc:franchise-partner", infer=False))
    gdb.delete_repository(gdb.SCRATCH)
    publish(path, "vocabulary.ttl")


def check_ontology():
    path = source("03_ontology", "ontology.ttl")
    print(f"Ontology: {path.relative_to(HERE).as_posix()}")
    con = connect()
    data = to_turtle(map_suppliers(con) | map_reference(con) | map_shipments(con) | map_notices(con))
    r = scratch(path)
    if not r:
        return check("the file loads into GraphDB", False)
    try:
        gdb.load_turtle(r, data)
    except gdb.GraphDBError as err:
        print("  The lab's data contradicts the ontology:\n    " + "\n    ".join(err.body.splitlines()[:4]))
        return check("the lab data is consistent with the ontology", False)
    check("the file loads into GraphDB, and the lab data is consistent with it", True)
    stray = gdb.count(r, '?e a ?kind . FILTER(?kind IN (owl:Class, owl:ObjectProperty, owl:DatatypeProperty) && STRSTARTS(STR(?e), "http://webprotege.stanford.edu/"))', infer=False)
    check("step 1: no entity has a webprotege.stanford.edu IRI", stray == 0,
          f"{stray} found. New Entity Settings were not saved before the entity was created. Delete it and create it again." if stray else "")
    unlabelled = gdb.count(r, '?c a owl:Class . FILTER(STRSTARTS(STR(?c), "https://example.org/veltra#")) FILTER NOT EXISTS { ?c rdfs:label ?l }', infer=False)
    check("every class of the ontology has a label", unlabelled == 0, f"{unlabelled} without")
    check("step 2: vr:Store is a subclass of vr:Outlet, with a comment",
          gdb.ask(r, "vr:Store rdfs:subClassOf vr:Outlet ; rdfs:comment ?c", infer=False))
    check("step 3: vr:shipDate is a data property with domain vr:Shipment and range xsd:date",
          gdb.ask(r, "vr:shipDate a owl:DatatypeProperty ; rdfs:domain vr:Shipment ; rdfs:range xsd:date", infer=False))
    check("step 3: vr:aboutSupplier is an object property with domain vr:DisruptionNotice and range vr:Supplier",
          gdb.ask(r, "vr:aboutSupplier a owl:ObjectProperty ; rdfs:domain vr:DisruptionNotice ; rdfs:range vr:Supplier", infer=False))
    n = gdb.count(r, "?p a vr:Product , schema:Product", what="DISTINCT ?p")
    check("step 4: reuse of GS1 and schema.org: all 40 products are inferred to be schema:Product", n == 40, f"{n} of 40")
    n = gdb.count(r, "?p a vr:HighRiskProduct", what="DISTINCT ?p")
    check("step 5: the restriction: 6 products are inferred to be vr:HighRiskProduct", n == 6, f"{n} of 6")
    disjoint = gdb.ask(r, "vr:Plant owl:disjointWith vr:Organization") or gdb.ask(r, "vr:Organization owl:disjointWith vr:Plant") or gdb.ask(r, "?x a owl:AllDisjointClasses ; owl:members ?l . ?l rdf:rest*/rdf:first vr:Plant . ?l rdf:rest*/rdf:first vr:Organization", infer=False)
    check("step 6: vr:Plant and vr:Organization are disjoint", disjoint)
    gdb.delete_repository(gdb.SCRATCH)
    publish(path, "ontology.ttl")


VALID = """@prefix vr: <https://example.org/veltra#> . @prefix id: <https://example.org/id/> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
id:T-1 a vr:SupplyAgreement ; vr:supplier id:G-SUP-0001 ; vr:component id:I-CHIL ; vr:toPlant id:PL-NSK ;
    vr:validFrom "2026-01-01"^^xsd:date ; vr:validTo %s ."""


def check_shapes():
    path = source("05_shapes", "shapes.ttl")
    print(f"Shapes: {path.relative_to(HERE).as_posix()}")
    con = connect()
    reference = to_turtle(map_suppliers(con) | map_reference(con))
    r = scratch(HERE / "solutions" / "ontology.ttl", shapes=path)
    if not r:
        return check("the file is valid Turtle", False)
    check("the file is valid Turtle and GraphDB accepts it as shapes", True)
    gdb.load_turtle(r, reference)

    def accepted(turtle):
        try:
            gdb.load_turtle(r, turtle)
            return True, []
        except gdb.GraphDBError as err:
            return False, gdb.violations(err)
    ok, found = accepted(VALID % '"9999-12-31"^^xsd:date')
    check("a well-formed agreement is accepted", ok, "; ".join(v[3] for v in found)[:200])
    ok, found = accepted((VALID % '"31/12/2027"^^xsd:date').replace("T-1", "T-2"))
    check("TODO 1: an agreement with the valid-to date '31/12/2027' is rejected", not ok and any("validTo" in v[1] for v in found))
    ok, found = accepted((VALID % '"9999-12-31"^^xsd:date').replace("T-1", "T-3").replace("vr:validTo", "vr:validTo \"2030-01-01\"^^xsd:date ,"))
    check("TODO 1: an agreement with two valid-to dates is rejected", not ok and any("validTo" in v[1] for v in found))
    ok, found = accepted((VALID % '"9999-12-31"^^xsd:date').replace("T-1", "T-4").replace("id:I-CHIL", "id:I-NOPE"))
    late = not ok and any("I-NOPE" in v[0] for v in found)
    print(f"  {'ok  ' if late else 'later'}  TODO 2 (exercise 7): an agreement for an unknown component is rejected" + ("" if late else ": not yet, and not needed to publish"))
    gdb.delete_repository(gdb.SCRATCH)
    publish(path, "shapes.ttl")


def check_repository():
    print("Repository 'veltra'")
    repos = gdb.repositories()
    check("the repository exists", gdb.PHYSICAL in repos)
    if gdb.PHYSICAL not in repos:
        return
    r = gdb.PHYSICAL
    check("the vocabulary is imported", gdb.ask(r, "voc:spice a skos:Concept", infer=False))
    check("the ontology is imported", gdb.ask(r, "vr:SupplyAgreement a owl:Class", infer=False))
    check("inference is on with an OWL 2 RL ruleset: vr:Store is inferred to be a subclass of vr:Organization",
          gdb.ask(r, "vr:Store rdfs:subClassOf vr:Organization") and not gdb.ask(r, "vr:Store rdfs:subClassOf vr:Organization", infer=False))
    try:
        gdb.load_turtle(r, (VALID % '"not a date"^^xsd:date').replace("T-1", "CHECK-6"))
        gdb.update(r, "DELETE WHERE { id:CHECK-6 ?p ?o }")
        check("SHACL validation is on and the shapes are in the shapes graph: a faulty agreement is rejected", False,
              "it was accepted. Either the repository was created without SHACL validation, or shapes.ttl was not imported into the named graph " + gdb.SHAPES_GRAPH)
    except gdb.GraphDBError:
        check("SHACL validation is on and the shapes are in the shapes graph: a faulty agreement is rejected", True)
    print(f"\n{sum(results)} of {len(results)} checks pass.")


def check_data():
    print("Data in the repository 'veltra'")
    r = gdb.PHYSICAL
    agreements = 31 if gdb.ask(r, "id:LOAD-2026-11-03 a prov:Activity", infer=False) else 30      # exercise 12 adds one
    for label, pattern, want in (("suppliers", "?s a vr:Supplier", 12), ("plants", "?s a vr:Plant", 4), ("products", "?s a vr:Product", 40),
                                 ("shipments", "?s a vr:Shipment", 14924), ("supply agreements", "?s a vr:SupplyAgreement", agreements),
                                 ("disruption notices", "?s a vr:DisruptionNotice", 1)):
        n = gdb.count(r, pattern, infer=False)
        check(f"{want:,} {label} stated", n == want, f"{n:,}")
    n = gdb.count(r, "?s a vr:Outlet")
    check("29 outlets with inference on", n == 29, f"{n}")
    check("the rejected batch left nothing behind", not gdb.ask(r, "id:SA-3101 ?p ?o", infer=False))
    check("the load is recorded with its time", gdb.ask(r, "id:LOAD-2026-11-01 prov:endedAtTime ?t", infer=False))
    print(f"\n{sum(results)} of {len(results)} checks pass.")


if __name__ == "__main__":
    which = next((a for a in sys.argv[1:] if not a.startswith("--")), "")
    table = {"2": check_vocabulary, "3": check_ontology, "5": check_shapes, "6": check_repository, "7": check_data}
    if which not in table:
        raise SystemExit(__doc__)
    gdb.wait_until_ready()
    try:
        table[which]()
    except gdb.GraphDBError as err:
        print(f"GraphDB refused a request: {err.body[:400]}")
