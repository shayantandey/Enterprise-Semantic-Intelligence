# Decision record: retrieval architecture for policy search (Module 5)

Status: proposed
Date: 8 December 2026
Deciders: worked answer for the Module 5 lab

## Context

Customer care, store and support staff at Veltra Retail (a fictional retailer) search 29 current policy documents after
the refresh of lab 2. The baseline is hybrid retrieval in PostgreSQL (pgvector and full-text search, fused by reciprocal
rank fusion) with a cross-encoder reranker, measured on a 60-question gold set of which 55 have an answer the asker may read.

## Decision

Switch on contextual_headers, which puts the document title and section heading in front of each chunk before it is
embedded, indexed for full-text search and read by the reranker. Do not adopt parent_child, which returns the whole section
for each matched chunk: it was measured together with contextual_headers, as the exercise asks, and added text without
adding evidence. retrieval_config.json keeps both switched on for the exercise's check; the configuration to deploy has
contextual_headers only.

## Evidence

Run with the local embedding model BAAI/bge-small-en-v1.5, hybrid_rerank, 55 answerable questions.

| Metric | Baseline | Changed | Difference and 95 percent interval |
|---|---|---|---|
| recall@5 | 0.891 | 0.945 | +0.055 [+0.000, +0.109] |
| nDCG@5 | 0.838 | 0.895 | +0.057 [+0.017, +0.108] |
| evidence sufficiency | 0.891 | 0.945 | +0.055 [+0.000, +0.109] |

Only the nDCG interval excludes zero: the change puts answers higher in the list. Three questions gained sufficient
evidence (Q38, Q42 and Q60) and none lost it, but with 55 questions a gain of three cannot be told apart from no change.
The run of each option alone, in the table of section 5.8 of the module page, shows that contextual_headers alone gives
the same three gains and the same scores, and that parent_child alone changes no result. The failure analysis expected
parent_child to fix Q38; the heading in front of the table fixed it instead. Q12, Q32 and Q34 still fail. Leaks stayed at 0.

## Cost and trade-offs

contextual_headers is an index-time change: all 139 chunks were embedded again, which took 17 seconds here and would be a
planned migration on a large corpus. With contextual_headers alone, words returned per question stay at about 200; with
parent_child as well they rise to 222, about a tenth more input for any answering model on every question, for no gain.
Median latency rose from about 710 to about 790 ms on a CPU, since the reranker reads longer texts. metadata_filter was not
chosen: none of the failures names a product that a filter could restrict to. glossary_expansion was not chosen: Q32 says
"shipping" on its own, which matches none of the glossary's synonym phrases ("shipping fee", "shipping charge"), and
adding the bare word to fix one gold question would fit the test to the answer.

## What the gold set cannot tell us

The lower end of the interval for recall and for evidence sufficiency is zero, so the true gain may be nothing. Categories
have 3 to 14 questions, so no rate per category can be quoted. The questions were written by the course team with the
documents in view and may not match what callers ask. The same 55 questions were used to choose the change and to
measure it, so the result on new questions will be lower. Zero leaks on the entitlement questions does not show that
entitlement works for every restricted document and role.

## Revisit when

A new document family with a different template is added; the embedding model changes; 200 logged customer care
questions have been judged; an answering model is placed on top (Module 6), when the extra words become a cost per call.
