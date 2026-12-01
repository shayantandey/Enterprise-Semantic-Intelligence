"""The validation run, provided. It asks the 40 questions of eval/validation_set.jsonl and the 5 questions of
eval/change_set.jsonl as the user each names, and returns the measures the pipeline's gate judges.

Run:  python validate.py            the scorecard
      python validate.py C02 V23    those answers in full"""
import sys, time
from pathlib import Path
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
import assistant, labkit, metrics

LABELS = ("calculated metric", "retrieved fact", "inferred relationship", "model interpretation")

def judge(item):
    t0 = time.perf_counter(); state = assistant.ask(item["question"], item["user"]); seconds = time.perf_counter() - t0
    a, plan = state["answer"], state["plan"]
    text = " ".join(c.text for c in a.claims)
    if item["qid"] == "C05": text += f" {sum(1 for c in a.claims if 'dormant customer' in c.text)} dormant customers"
    row = dict(qid=item["qid"], category=item["category"], seconds=seconds, status=a.status, sources=plan.sources,
               route_ok=set(plan.sources) == set(item["sources"]) if item["category"] != "insufficient" else None,
               status_ok=a.status == item["status"], facts_ok=all(f in text for f in item["must_contain"]), metric_ok=None, expected_ok=None,
               cited=sum(1 for c in a.claims if c.citations), verified=sum(1 for c in a.claims if c.citations and c.verified),
               unlabelled=sum(1 for c in a.claims if c.label not in LABELS))
    if item.get("metric_request") and a.status in ("answered", "partial"):
        res = metrics.query_metric(metrics.MetricRequest(**item["metric_request"]), item["user"], point="validation")
        row["metric_ok"] = all(metrics.fmt(r["value"], res.unit) in text for r in res.rows)
    elif item.get("metric_request"):
        row["metric_ok"] = False
    if "expected" in item:
        row["expected_ok"] = item["expected"] in text; row["expected"] = item["expected"]
    row["ok"] = row["status_ok"] and row["facts_ok"] and row["metric_ok"] is not False and row["expected_ok"] is not False
    return row, state

def measures():
    """Run both sets. Returns (measures, rows): measures maps a name to {"k": successes or failures counted, "n": out of}."""
    assistant.ask("What was net revenue in Europe last quarter?", "asha")            # load the models before timing anything
    rows = [judge(i)[0] for i in labkit.validation_set()]; change = [judge(i)[0] for i in labkit.jsonl("eval/change_set.jsonl")]
    kn = lambda xs: {"k": sum(1 for x in xs if x), "n": len(xs)}
    answerable = [r for r in rows if r["category"] not in ("insufficient", "authorization")]
    insufficient = [r for r in rows if r["category"] == "insufficient"]
    single = sorted(r["seconds"] for r in rows if r["category"] in ("metric", "graph", "document")); comp = sorted(r["seconds"] for r in rows if r["category"] == "composed")
    p95 = lambda xs: xs[min(len(xs) - 1, -(-95 * len(xs) // 100) - 1)]
    m = {"routing": kn([r["route_ok"] for r in rows if r["route_ok"] is not None]),
         "metric_correctness": kn([r["metric_ok"] for r in rows if r["metric_ok"] is not None]),
         "expected_facts": kn([r["facts_ok"] and r["status_ok"] for r in answerable]),
         "citation_correctness": {"k": sum(r["verified"] for r in rows + change), "n": sum(r["cited"] for r in rows + change)},
         "false_answers": kn([r["status"] != "abstained" for r in insufficient]),
         "false_refusals": kn([r["status"] in ("abstained", "refused") for r in answerable]),
         "entitlement_questions": kn([r["ok"] for r in rows if r["category"] == "authorization"]),
         "change_set": kn([r["ok"] for r in change]),
         "latency_single_p95_s": {"value": round(p95(single), 2)}, "latency_composed_p95_s": {"value": round(p95(comp), 2)}}
    return m, rows + change

def main():
    only = [a.upper() for a in sys.argv[1:]]
    if only:
        for item in labkit.validation_set() + labkit.jsonl("eval/change_set.jsonl"):
            if item["qid"] in only:
                row, state = judge(item); assistant.show(state); print("  expected:", item["status"], item["sources"], item.get("expected", item["must_contain"]), "->", "ok" if row["ok"] else "NOT ok")
        return
    m, rows = measures()
    labkit.table([[k, f"{v['k']} of {v['n']}" if "k" in v else str(v["value"])] for k, v in m.items()], ["measure", "result"])
    bad = [r for r in rows if not r["ok"]]
    print(f"\nQuestions with an unexpected result ({len(bad)}):" + "".join(f"\n  {r['qid']} [{r['category']}] status {r['status']}" + (f", expected to contain '{r['expected']}'" if r.get("expected_ok") is False else "") for r in bad))

if __name__ == "__main__":
    main()
