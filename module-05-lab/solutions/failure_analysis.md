# Failure analysis: the ten worst questions

Run `python lab05_failures.py` and fill in one row for each question it prints. The gold set, the index and the
configuration must be the baseline: every option in `retrieval_config.json` set to false, and lab 2 applied.

Stage is where the evidence was lost. Use one of these words:

- `candidates`: no answering chunk reached the fused candidate list, or it sat below the cut for reranking
- `fusion`: one search found it near the top and fusion pushed it below the cut for reranking
- `reranking`: it was among the reranked candidates and the reranker put it outside the top 5, or below a wrong chunk
- `chunking`: the right section was returned, through a chunk that does not hold the evidence
- `none`: evidence was sufficient; the question is in the list only because ten were asked for

Change is the option in `retrieval_config.json` that you expect to fix it (`contextual_headers`, `parent_child`,
`glossary_expansion`, `metadata_filter`, `decompose`), or `none` with a reason.

| Question | Category | Stage | Cause, in one sentence | Change |
|---|---|---|---|---|
| Q12 | lookup | reranking | Vector search, full-text search and fusion all rank the advice paragraph 1st, and the reranker drops it below the paragraphs on reactions and labels, which share more allergy words with the question. | none: no option changes how the reranker scores two paragraphs of the same document |
| Q32 | table | reranking | The Standard Delivery table is 5th after fusion and out of the top 5 after reranking. The question says "shipping" and "normal home delivery", and the table says only "delivery charges for the service", so the reranker prefers the cash on delivery paragraph that names Standard orders. | contextual_headers |
| Q34 | table | fusion | Vector search has the return window table 6th; full-text search does not find it, because "mixer grinder" shares no word with "Electronics and small appliances", so it is 26th after fusion, below the cut of 20. | none: the question needs to know that a mixer grinder is a small appliance, which no option supplies |
| Q38 | table | reranking | Both searches rank the refund table 1st and fusion 4th; the reranker prefers paragraphs on returns without a receipt, bank card returns and delivery claim settlement, which read like answers to "how do they get the money". | parent_child (the section's opening sentence, "The refund goes back to the method used to pay", would travel with the table; contextual_headers also, through the heading "How the refund is paid") |
| Q42 | entitlement | reranking | The audit findings table is 3rd after fusion and out of the top 5 after reranking; the reranker prefers the details and history paragraphs, which name the unit and the audit in prose. | contextual_headers (parent_child also) |
| Q60 | context | candidates | "It is valid for 14 days from the day it is sent" never says "coupon", so it is 37th in vector search, 26th in full-text search and 24th after fusion, below the cut for reranking; the eGift card's validity sentence is almost the same. | contextual_headers |
| Q14 | lookup | none | Evidence is sufficient: the bulk order notice is 4th, below three delivery-time paragraphs, because the question never says "bulk order". | none; glossary_expansion would help only if "80 boxes" were a synonym, which it is not |
| Q13 | lookup | none | Evidence is sufficient: the limit of one exchange is 3rd, below the exchange rules and the Standard Delivery substitutions paragraph, which carries "swap" from the glossary. | none |
| Q05 | lookup | none | Evidence is sufficient: the Gift Card paragraph is 2nd, below the eGift card's paragraph on the same subject. | none; metadata_filter would put it 1st |
| Q26 | vocabulary | none | Evidence is sufficient: the first response for food complaints is 2nd, below the allergen advice paragraph. | none |

## The two changes I will make

contextual_headers and parent_child.

contextual_headers puts the document title and section heading in front of every chunk before it is embedded and indexed, and the reranker reads the same text. It should fix the questions whose answering chunk does not name its subject: Q60, Q32 and Q42. parent_child returns the whole section for each matched chunk, so a table travels with the sentence that introduces it; it should fix Q38 and help Q42.

Neither addresses Q12, where the reranker prefers a neighbouring paragraph, or Q34, where nothing in the corpus says that a mixer grinder is a small appliance. Risk: parent_child returns one result per section, so a two-part question such as Q52 must still fit both services into five sections, and every question returns more text. contextual_headers re-embeds all 139 chunks.
