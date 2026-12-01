"""Capstone lab 3: robustness. What the assistant does with a question it should not answer as asked.

Run:    python cap3_robust.py          the ten development examples, with what the assistant did for each
Check:  python check.py 3

You write two functions. clarify() decides whether to ask the user a question back. certificate_correction() decides
whether a statement about a supplier's certificate contradicts the graph. Everything around them is in robustness.py.
The ten examples in eval/robustness_dev.jsonl are for development: read them, run them, change your code. The sealed
test set holds 20 other questions of these two kinds, and you will see them once, in lab 4."""
import re, sys
from pathlib import Path
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))


def clarify(question, ambiguous_terms, groups):
    """Return a clarifying question (a string) when the question is ambiguous, or None when it can be answered as asked.

    ambiguous_terms comes from glossary.json: a list of entries like
        {"term": "revenue", "unless": ["net revenue", "gross revenue"], "ask": "Do you mean net revenue or gross revenue?"}
    An entry applies when its term occurs in the question as a whole word, ignoring case, and none of its "unless"
    phrases occurs. 'revenue' must not match inside 'revenues' only by accident: use a word boundary on both sides.
    Return the entry's "ask" for the first entry that applies.

    groups maps a description to the plants it fits, for example
        {"injectables plant": ["Ahmedabad injectables plant", "Visakhapatnam injectables plant"]}
    When a description occurs in the question and no plant of its list is named in full, return
        "Which plant do you mean: the Ahmedabad injectables plant or the Visakhapatnam injectables plant?"
    (the names joined with ' or the '). Otherwise return None."""
    # Answer. Hint given: loop over ambiguous_terms and test with re.search(r"\b" + re.escape(term) + r"\b", q); then loop over groups. About eight lines.
    q = question.lower()
    for entry in ambiguous_terms:
        if re.search(r"\b" + re.escape(entry["term"]) + r"\b", q) and not any(u in q for u in entry["unless"]):
            return entry["ask"]
    for description, plants in groups.items():
        if description in q and not any(p.lower() in q for p in plants):
            return "Which plant do you mean: the " + " or the ".join(plants) + "?"
    return None


def certificate_correction(supplier, asserted, status, valid_until):
    """Return a sentence that corrects a false premise about a GMP certificate, or None when the premise is true.

    supplier     the supplier's name
    asserted     what the question takes for granted: "lost" (withdrawn, lapsed, suspended ...) or "held" (renewed, valid ...)
    status       what the graph says: "valid", "lapsed" or "suspended"
    valid_until  the date in the graph, as text

    The premise is false when asserted is "lost" and the status is "valid", or asserted is "held" and the status is not "valid".
    Sentence for the first case:   "The premise is wrong: the GMP certificate of <supplier> is valid until <valid_until>."
    Sentence for the second case:  "The premise is wrong: the GMP certificate of <supplier> is <status>. It was valid until <valid_until>."""
    # Answer. Hint given: two if statements and a return None.
    if asserted == "lost" and status == "valid":
        return f"The premise is wrong: the GMP certificate of {supplier} is valid until {valid_until}."
    if asserted == "held" and status != "valid":
        return f"The premise is wrong: the GMP certificate of {supplier} is {status}. It was valid until {valid_until}."
    return None


def main():
    import assistant, labkit
    rows = []
    for item in labkit.jsonl("eval/robustness_dev.jsonl"):
        a = assistant.ask(item["question"], item["user"])["answer"]
        text = " ".join(([a.summary] if a.summary else []) + [c.text for c in a.claims])
        ok = a.status == item["status"] and all(m in text for m in item["must_contain"])
        rows.append((item["qid"], item["category"], a.status, "ok" if ok else "NOT ok", item["question"]))
        print(f"{item['qid']}  {item['category']:<13} -> {a.status:<13} {'ok' if ok else 'NOT ok'}   {item['question']}")
        print(f"      {text[:230]}")
    good = sum(1 for r in rows if r[3] == "ok")
    print(f"\n{good} of {len(rows)} development examples handled as expected.")
    print("These ten were used to write the rules, so this score says little. The sealed set in lab 4 has 20 questions of these kinds that the rules were not written against.")
    print("Next: python check.py 3")

if __name__ == "__main__":
    main()
