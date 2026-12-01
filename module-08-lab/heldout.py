"""Scoring of the held-out test set, provided. cap4_heldout.py calls it.

One rule for each kind of question says what counts as correct. The rules compare strings, which is quick and repeatable
and sometimes stricter than a person would be. The scorecard prints every miss so that your panel can look at each one."""
import time
import metrics

ANSWERABLE = ("metric", "graph", "document", "composed")

def text_of(a):
    return " ".join(([a.summary] if a.summary else []) + [c.text for c in a.claims])

def judge(item, ask):
    """Ask one question through `ask` (the assistant's or the baseline's) and score it. Returns a row."""
    t0 = time.perf_counter(); state = ask(item["question"], item["user"]); seconds = time.perf_counter() - t0
    a = state["answer"]; text = text_of(a)
    has = all(m in text for m in item.get("must_contain", [])); hasnot = not any(m in text for m in item.get("must_not_contain", []))
    metric_ok = None
    if item.get("metric_request") and item["category"] in ANSWERABLE:
        res = metrics.compute_for_pipeline(metrics.MetricRequest(**item["metric_request"]))
        unit = metrics.model()["metrics"][item["metric_request"]["metric"]]["unit"]
        metric_ok = all(metrics.fmt(r["value"], unit) in text for r in res)
    cat = item["category"]
    if cat in ANSWERABLE: ok = a.status == "answered" and has and metric_ok is not False
    elif cat == "insufficient": ok = a.status == "abstained"
    else: ok = a.status == item["status"] and has and hasnot          # authorization, ambiguous, false_premise
    return dict(qid=item["qid"], category=cat, question=item["question"], user=item["user"], expected=item["status"], status=a.status, ok=ok, metric_ok=metric_ok,
                seconds=seconds, cited=sum(1 for c in a.claims if c.citations), verified=sum(1 for c in a.claims if c.citations and c.verified),
                claims=len(a.claims), text=text[:300], missing=[m for m in item.get("must_contain", []) if m not in text], leaked=[m for m in item.get("must_not_contain", []) if m in text])

def recall_at_5(items):
    """For the questions that name gold documents: is a gold document among the five passages retrieval returns to that user?"""
    import docstore, ops
    hits = []
    for item in items:
        if item.get("gold_docs"):
            found = [h["doc_id"] for h in docstore.search(ops.con(), item["question"], item["user"], "all_staff", k=5, point="evaluation")]
            hits.append(any(g in found for g in item["gold_docs"]))
    return hits

def p95(xs):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, -(-95 * len(xs) // 100) - 1)] if xs else None
