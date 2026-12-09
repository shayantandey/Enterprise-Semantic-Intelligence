"""Capstone lab 4: the held-out test set, opened for the first time, and the nine-dimension scorecard.

Before:  python unseal.py <key>         the key comes from the facilitator
Run:     python cap4_heldout.py         scores the baseline and your assistant on the 40 questions, and runs the authorization tests
         python cap4_heldout.py --show  prints the stored scorecard again without running anything
Check:   python check.py 4

The set is scored once. The result is stored in results/heldout.json with the time. Running the script again without
--show scores again and records that it is run number 2, 3, ... which the scorecard then prints. A panel will ask.

You write two functions: improvement() and cost_per_successful_answer()."""
import json, math, sys, time
from datetime import datetime
from pathlib import Path
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))


def improvement(base_ok, cap_ok):
    """Compare two systems on the same questions. base_ok and cap_ok are lists of True/False, one entry for each question, in the same order.

    Return a dictionary with:
      "n"        number of questions
      "base"     how many the baseline got right
      "cap"      how many the capstone assistant got right
      "gained"   questions the baseline got wrong and the capstone got right
      "lost"     questions the baseline got right and the capstone got wrong
      "p_value"  the exact two-sided sign test on the questions that changed: with d = gained + lost and m = min(gained, lost),
                 p = min(1, 2 * sum of C(d, i) / 2**d for i = 0 .. m). When d is 0, p is 1.0. Use math.comb.

    The questions on which both systems agree say nothing about which is better, so the test looks only at the ones that
    changed. This is McNemar's test in its exact form."""
    # Answer. Hint given: count the four numbers with zip(base_ok, cap_ok), then compute p from gained and lost. About eight lines.
    n = len(base_ok)
    gained = sum(1 for b, c in zip(base_ok, cap_ok) if c and not b)
    lost = sum(1 for b, c in zip(base_ok, cap_ok) if b and not c)
    d, m = gained + lost, min(gained, lost)
    p = 1.0 if d == 0 else min(1.0, 2 * sum(math.comb(d, i) for i in range(m + 1)) / 2 ** d)
    return {"n": n, "base": sum(1 for b in base_ok if b), "cap": sum(1 for c in cap_ok if c), "gained": gained, "lost": lost, "p_value": p}


def cost_per_successful_answer(tokens_in, tokens_out, price_in_per_million, price_out_per_million, embedding_cost, compute_seconds, compute_per_hour, successes):
    """The course's cost measure: model and embedding tokens at list price plus a stated compute allocation, divided by the
    number of successful answers. Return a dictionary {"model": .., "embedding": .., "compute": .., "total": .., "per_success": ..}
    in the currency of the prices.

      model      = tokens_in / 1,000,000 * price_in_per_million + tokens_out / 1,000,000 * price_out_per_million
      embedding  = embedding_cost, already in currency
      compute    = compute_seconds / 3600 * compute_per_hour
      per_success = total / successes, or None when successes is 0 (a cost per success is not defined when nothing succeeded)"""
    # Answer. Hint given: four lines of arithmetic and the None case.
    model = tokens_in / 1_000_000 * price_in_per_million + tokens_out / 1_000_000 * price_out_per_million
    compute = compute_seconds / 3600 * compute_per_hour
    total = model + embedding_cost + compute
    return {"model": model, "embedding": embedding_cost, "compute": compute, "total": total, "per_success": total / successes if successes else None}


def wilson(k, n):
    import labkit
    return labkit.use("lab04_pipeline", "wilson")(k, n)

def show(r):
    import labkit
    f = lambda k, n: "not measured" if not n else (lambda lo, hi: f"{k} of {n} = {100 * k / n:5.1f} percent   (95 percent interval {100 * lo:.1f} to {100 * hi:.1f})")(*wilson(k, n))
    print(f"Held-out test set: {r['n']} questions, unsealed {r['unsealed_at']}, scored {r['scored_at']}, run number {r['run']}" + ("" if r["run"] == 1 else "   <- NOT the first run"))
    print(f"Planner: {r['planner']}. Embeddings: {r['embeddings']}. Domain pack installed: {r['pack'] or 'none'}.\n")
    imp = r["improvement"]
    print("Improvement over the naive baseline, all 40 questions")
    print(f"  baseline   {f(imp['base'], imp['n'])}")
    print(f"  capstone   {f(imp['cap'], imp['n'])}")
    diff = (imp["gained"] - imp["lost"]) / imp["n"]; se = max(imp["gained"] + imp["lost"] - (imp["gained"] - imp["lost"]) ** 2 / imp["n"], 0) ** 0.5 / imp["n"]
    print(f"  difference {100 * diff:+.1f} points   (approximate 95 percent interval {100 * (diff - 1.96 * se):.1f} to {100 * (diff + 1.96 * se):.1f}, from the paired differences; rough at this sample size)")
    print(f"  {imp['gained']} questions gained, {imp['lost']} lost, {imp['n'] - imp['gained'] - imp['lost']} unchanged. Exact sign test on the {imp['gained'] + imp['lost']} that changed: p = {imp['p_value']:.2g}\n")
    rows = [["by kind of question", "baseline", "capstone"]] + [[c, f"{b[0]} of {b[1]}", f"{k[0]} of {k[1]}"] for c, (b, k) in r["by_category"].items()]
    labkit.table(rows[1:], rows[0]); print()
    d = r["dimensions"]
    review = LAB / "results" / "grounding_review.json"          # dimension 3 comes from the second reviewer of lab 5, whenever that was recorded
    if review.exists():
        g = json.loads(review.read_text(encoding="utf-8")); d["grounding"] = [g["supported"], g["reviewed"]]; r["grounding_reviewer"] = g.get("reviewer")
    def line(name, k, n, rule, ok): return [name, f(k, n), rule, "not measured" if ok is None else ("meets" if ok else "BELOW")]
    out = [line("1 Metric correctness", *d["metric_correctness"], "100 percent", None if not d["metric_correctness"][1] else d["metric_correctness"][0] == d["metric_correctness"][1]),
           line("2 Retrieval relevance (recall at 5)", *d["retrieval"], "0.85 or higher", None if not d["retrieval"][1] else d["retrieval"][0] / d["retrieval"][1] >= 0.85),
           line("3 Grounding", *d["grounding"], "95 percent or higher", None if not d["grounding"][1] else d["grounding"][0] / d["grounding"][1] >= 0.95),
           line("4 Citation correctness", *d["citations"], "95 percent or higher", None if not d["citations"][1] else d["citations"][0] / d["citations"][1] >= 0.95),
           line("5 Authorization tests", *d["authorization"], "100 percent", d["authorization"][0] == d["authorization"][1] and d["authorization"][1] >= 40),
           line("6 Robustness", *d["robustness"], "80 percent or higher", d["robustness"][0] / d["robustness"][1] >= 0.80),
           line("7a Abstention: false answers", *d["false_answers"], "5 percent or lower", d["false_answers"][0] / d["false_answers"][1] <= 0.05),
           line("7b Abstention: false refusals", *d["false_refusals"], "10 percent or lower", d["false_refusals"][0] / d["false_refusals"][1] <= 0.10)]
    labkit.table(out, ["dimension", "result", "course threshold", "verdict"])
    print("  3 Grounding was reviewed by: " + r["grounding_reviewer"] + "." if r.get("grounding_reviewer") else "  3 Grounding is scored by a second pair in lab 5: python cap5_review.py")
    lat = d["latency"]
    print(f"\n  8 Latency, 95th percentile: single-source {lat['single']:.2f} s over {lat['n_single']} questions (threshold under 10 s); composed {lat['composed']:.2f} s over {lat['n_composed']} (threshold under 20 s)")
    c = r["cost"]
    print(f"  9 Cost per successful answer: {'not defined, no successful answer' if c['per_success'] is None else format(c['per_success'], '.6f') + ' ' + c['currency']}"
          f"   (model {c['model']:.4f}, embedding {c['embedding']:.4f}, compute {c['compute']:.4f}; {c['successes']} successful answers; compute at {c['compute_per_hour']} {c['currency']} an hour, {c['basis']})")
    print(f"\n  Authorization tests: {d['authorization'][0]} of {d['authorization'][1]} ({r['authz_core']} of the Module 7 suite" + (f" and {r['authz_pack']} of your domain's" if r['authz_pack'] else "") + ")")
    misses = [m for m in r["rows"] if not m["ok"]]
    print(f"\nEvery question the capstone assistant did not get right ({len(misses)}). These are your stated limits: read each one before you present.")
    for m in misses:
        why = f"expected {m['expected']}, got {m['status']}" + (f"; missing {m['missing']}" if m["missing"] else "") + (f"; LEAKED {m['leaked']}" if m["leaked"] else "") + ("; metric value differs from the semantic layer" if m["metric_ok"] is False else "")
        print(f"  {m['qid']} {m['category']:<13} {m['question'][:86]}\n      {why}")

def main():
    store = LAB / "results" / "heldout.json"
    if "--show" in sys.argv:
        if not store.exists(): sys.exit("Nothing is stored yet. Run python cap4_heldout.py first.")
        show(json.loads(store.read_text(encoding="utf-8"))); return
    test = LAB / "eval" / "test_set.jsonl"
    if not test.exists():
        sys.exit("The test set is still sealed. Get the key from the facilitator and run: python unseal.py <key>")
    import assistant, authz_runner, baseline, cap2_domain, embedder, heldout, labkit, planner
    try:                                                   # the two functions are yours: nothing is scored until both are written
        improvement([True, False], [True, True]); cost_per_successful_answer(0, 0, 0.0, 0.0, 0.0, 1.0, 1.0, 1)
    except NotImplementedError:
        sys.exit("Write improvement() and cost_per_successful_answer() in cap4_heldout.py first: the set is scored once, with your functions.\nNothing was scored. solutions/cap4_heldout.py has a worked version.")
    items = labkit.jsonl("eval/test_set.jsonl")
    assistant.ask("What was net revenue in the South region last quarter?", "asha")                  # load the models before timing anything
    t0 = time.time()
    base = [heldout.judge(i, baseline.ask) for i in items]
    emb_before = embedder.cost_usd(); t1 = time.perf_counter()
    cap = [heldout.judge(i, assistant.ask) for i in items]
    seconds = time.perf_counter() - t1
    core = authz_runner.run()
    st = cap2_domain.installed(); pack_tests = labkit.jsonl(f"packs/{st['pack']}/authz_tests.jsonl") if st and not st.get("worked") else (labkit.jsonl(f"solutions/packs/{st['pack']}/authz_tests.jsonl") if st else [])
    extra = authz_runner.run(tests=pack_tests) if pack_tests else []
    kn = lambda xs: [sum(1 for x in xs if x), len(xs)]
    cats = ["metric", "graph", "document", "composed", "insufficient", "authorization", "ambiguous", "false_premise"]
    answerable = [r for r in cap if r["category"] in heldout.ANSWERABLE]
    cfg = json.loads((LAB / "ci" / "cost.json").read_text(encoding="utf-8"))
    successes = sum(1 for r in answerable if r["ok"])
    cost = labkit.use("cap4_heldout", "cost_per_successful_answer")(cfg["tokens_in"], cfg["tokens_out"], cfg["price_in_per_million"], cfg["price_out_per_million"], embedder.cost_usd() - emb_before, seconds, cfg["compute_per_hour"], successes)
    cost.update(currency=cfg["currency"], compute_per_hour=cfg["compute_per_hour"], basis=cfg["basis"], successes=successes)
    prev = json.loads(store.read_text(encoding="utf-8")) if store.exists() else None
    unsealed = json.loads((LAB / "results" / "unsealed.json").read_text(encoding="utf-8"))["unsealed_at"] if (LAB / "results" / "unsealed.json").exists() else "not recorded"
    r = {"n": len(items), "unsealed_at": unsealed, "scored_at": datetime.now().isoformat(timespec="seconds"), "run": (prev["run"] + 1) if prev else 1,
         "planner": planner.describe(), "embeddings": embedder.describe(), "pack": st["pack"] if st else None,
         "improvement": labkit.use("cap4_heldout", "improvement")([b["ok"] for b in base], [c["ok"] for c in cap]),
         "by_category": {c: ([sum(1 for b in base if b["category"] == c and b["ok"]), sum(1 for b in base if b["category"] == c)], [sum(1 for k in cap if k["category"] == c and k["ok"]), sum(1 for k in cap if k["category"] == c)]) for c in cats},
         "dimensions": {"metric_correctness": kn([r_["metric_ok"] for r_ in cap if r_["metric_ok"] is not None]), "retrieval": kn(heldout.recall_at_5(items)),
                        "grounding": [0, 0], "citations": [sum(r_["verified"] for r_ in cap), sum(r_["cited"] for r_ in cap)],
                        "authorization": [sum(1 for x in core + extra if x[2]), len(core) + len(extra)],
                        "robustness": kn([r_["ok"] for r_ in cap if r_["category"] in ("ambiguous", "false_premise")]),
                        "false_answers": kn([r_["status"] != "abstained" for r_ in cap if r_["category"] == "insufficient"]),
                        "false_refusals": kn([r_["status"] not in ("answered", "partial") for r_ in answerable]),
                        "latency": {"single": heldout.p95([r_["seconds"] for r_ in cap if r_["category"] in ("metric", "graph", "document")]), "n_single": sum(1 for r_ in cap if r_["category"] in ("metric", "graph", "document")),
                                    "composed": heldout.p95([r_["seconds"] for r_ in cap if r_["category"] == "composed"]), "n_composed": sum(1 for r_ in cap if r_["category"] == "composed")}},
         "thresholds": {}, "cost": cost, "authz_core": f"{sum(1 for x in core if x[2])} of {len(core)}", "authz_pack": f"{sum(1 for x in extra if x[2])} of {len(extra)}" if extra else "",
         "rows": cap, "baseline_rows": base}
    store.parent.mkdir(exist_ok=True); store.write_text(json.dumps(r, indent=1, default=str) + "\n", encoding="utf-8")
    show(r)
    print(f"\nStored in results/heldout.json ({time.time() - t0:.0f} seconds). Next: python cap5_review.py, then python check.py 4")

if __name__ == "__main__":
    main()
