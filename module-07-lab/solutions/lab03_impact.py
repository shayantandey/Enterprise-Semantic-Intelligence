"""Lab 3. Impact analysis: what depends on the definition of an active customer?

Run:  python lab03_impact.py             the assets that depend on the glossary term GT-ACTIVECUST
      python lab03_impact.py --status    which of them agree with the glossary now
You write downstream(). Then you make the change of change/CR-2026-014.md in every asset the analysis lists."""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parent; LAB = LAB.parent if LAB.name == "solutions" else LAB
sys.path.insert(0, str(LAB))

def downstream(edges, start):
    """Return every asset that depends on `start`, directly or through other assets, with its distance.

    edges   a list of (upstream, downstream, how) tuples: the downstream asset depends on the upstream one
    start   the id of the asset that is about to change, for example "GT-ACTIVECUST"
    Return a dict {asset id: hops}, where hops is the length of the shortest chain of edges from start to the asset
    (1 for a direct dependent). Do not include start itself. An asset reachable by two routes is listed once, with the
    shorter distance. The lineage has no cycles, but your function must not loop forever if one is ever recorded."""
    # Answer. Hint given: breadth-first search. Keep a dict of found assets and a list of the assets found in the last round; in each round follow every edge whose upstream is in that list and whose downstream is new
    found, frontier, hops = {}, [start], 0
    while frontier:
        hops += 1; nxt = []
        for up, down, _ in edges:
            if up in frontier and down not in found and down != start:
                found[down] = hops; nxt.append(down)
        frontier = nxt
    return found

def main():
    import labkit, lineage
    if "--status" in sys.argv:
        rows = lineage.consistency()
        labkit.table([[a, "agrees" if ok else "DIFFERS", said[:110]] for a, said, ok in rows], ["asset", "with the glossary", "what the asset says now"])
        print(f"\n{sum(1 for r in rows if r[2])} of {len(rows)} assets agree with the glossary term.")
        return
    assets, edges = lineage.assets_and_edges()
    hit = labkit.use("lab03_impact", "downstream")(edges, "GT-ACTIVECUST")
    how = {}
    for up, down, why in edges:
        if down in hit and (up == "GT-ACTIVECUST" or up in hit): how.setdefault(down, why.split(":")[0])
    print(f"Lineage: {len(assets)} assets, {len(edges)} edges ({sum(1 for e in edges if e[2].startswith('discovered'))} discovered from the tools, {sum(1 for e in edges if e[2].startswith('recorded'))} recorded by hand)\n")
    tests = sorted(a for a in hit if assets[a]["kind"] == "dbt test")
    shown = {a: h for a, h in hit.items() if a not in tests}
    rows = [[h, assets[a]["kind"], a, assets[a]["owner"], how.get(a, "")] for a, h in sorted(shown.items(), key=lambda kv: (kv[1], kv[0]))]
    if tests: rows.append([hit[tests[0]], "dbt tests", f"{len(tests)} tests on analytics.customer_status", "Data Engineering", "discovered"])
    print(f"Assets that depend on GT-ACTIVECUST, 'Active customer': {len(shown)}, and {len(tests)} dbt tests\n")
    labkit.table(sorted(rows, key=lambda r: (r[0], r[2])), ["hops", "kind", "asset", "owner", "edge"])
    by_hand = sorted(a for a in shown if how.get(a, "").startswith("recorded"))
    print(f"\n{len(by_hand)} of the {len(shown)} assets are reached only because someone recorded the dependency by hand.")
    print("Two are reports outside the lab. The pipeline cannot test them: their owners have to be told.")
    print("\nNext: make the change (section 7.8 of the page lists the six edits), then python lab03_impact.py --status")

if __name__ == "__main__":
    main()
