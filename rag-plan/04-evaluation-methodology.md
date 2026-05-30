# 04 - Evaluation Methodology (the core IP)

Anyone can show "here are your chunks." The product is only valuable if it can answer
**"is retrieval actually good, and which config is better?"** with numbers you can trust.
This document defines how Assay measures that.

---

## 1. The central problem: relevance must survive re-chunking

To compute Recall@k you need, per query, the set of **relevant** items. The naive approach
labels *chunks* as relevant. That breaks the instant you change chunking - every new chunk
boundary invalidates every label, so each experiment would need fresh ground truth. That is
the friction that kills the experiment-compare loop.

**Solution - anchor ground truth to the source, not to chunks.**

> A **gold span** is a character range `(document, start, end)` in the *source document* that
> contains the answer / relevant information for a query.

Then relevance for any chunk in any experiment is *derived*:

> A chunk is **relevant to a query** iff its source span `[c_start, c_end)` overlaps any of
> that query's gold spans (subject to an overlap rule, below).

Because gold spans never move, one labeling/synthesis pass is reusable across **every**
chunking strategy, chunk size, embedder, and retriever you will ever test in that project.
This single decision is what makes "change a knob, re-score instantly" possible, and it is the
product's defensible difference from chunk-label tools.

### Overlap rule (configurable, because it changes the numbers)
- **`any`** (default): chunk overlaps gold span by ≥ 1 char → relevant. Most forgiving
  matches "did the answer text make it into a retrieved chunk?"
- **`coverage ≥ τ`**: the chunk must cover at least τ% of the gold span (e.g. 50%) → relevant.
  Stricter, penalizes chunking that fragments the answer across boundaries.
- **`containment`**: the gold span must be fully inside one chunk → relevant. Strictest
  rewards chunking that keeps answers intact.

The chosen rule is part of the project settings and shown next to every metric, because
silently changing it would make cross-tool or cross-run comparisons meaningless.

---

## 2. Metrics

For a query set `Q`, per cutoff `k ∈ {1,3,5,10,20}`. Let `rel(q)` = relevant chunks for `q`
(derived via §1), `ret_k(q)` = top-k retrieved chunks.

- **Hit@k** = fraction of queries with ≥ 1 relevant chunk in top-k.
  `mean_q [ |ret_k(q) ∩ rel(q)| > 0 ]`. The "did retrieval not totally fail?" floor.
- **Recall@k** = `mean_q |ret_k(q) ∩ rel(q)| / |rel(q)|`. **The headline metric.**
- **Precision@k** = `mean_q |ret_k(q) ∩ rel(q)| / k`. Noise in the context window.
- **F1@k** = harmonic mean of the two.
- **MRR@k** = `mean_q 1/rank_of_first_relevant(q)` (0 if none in k). Order-aware: is the first
  good hit near the top?
- **nDCG@k** = `mean_q DCG_k(q) / IDCG_k(q)`, `DCG_k = Σ_i (2^{rel_i} − 1)/log2(i+1)`. Uses
  **graded** relevance (0–3) when labels provide it, binary otherwise. Best single quality
  number when answers have degrees of relevance.

### Operational metrics (always shown alongside quality)
`embed_ms`, `index_ms`, `query p50/p95 ms`, `total_cost_usd`, `num_chunks`,
`avg/median/max chunk tokens`, `index size`. The product's thesis is that quality is a
*tradeoff* against cost/latency, hiding the cost would misrepresent the decision.

### Per-stage attribution (advanced retrieval)
When hybrid/rerank are on, compute metrics at each stage - **dense-only → +BM25(RRF) →
+rerank** - so the user sees, e.g., "BM25 added +0.08 Recall@10 on code-identifier queries
reranking added +0.11 Precision@5 for +40 ms." This decomposition is something practitioners
almost never get to see and is a headline feature.

---

## 3. Where ground truth comes from

Three modes, in increasing automation. All three produce **gold spans**, so they feed the same
scoring path.

### Mode A - Manual labeling (highest trust)
UX: the user types a query, then either (a) selects the answer text directly in the document
viewer to create a gold span, or (b) runs a retrieval, sees ranked chunks, and thumbs-up the
ones that are actually relevant - a thumbs-up writes a gold span from that chunk's source span.
Graded relevance (0–3) optional for nDCG. Labels accumulate into a reusable judged set.

### Mode B - Synthetic Q&A generation (fast bootstrap, the common path)
Pipeline (mirrors LlamaIndex `generate_question_context_pairs` + RAGAS-style evolution):
1. Sample passages from the document (stratified across sections so coverage is even).
2. For each passage, an LLM generates `N` questions answerable *from that passage*, plus the
   answer. The **passage's character span becomes the gold span** for that question.
3. **Diversify** to fight the known bias that naive generated questions lexically echo the
   source (which inflates recall): apply evolution operators - paraphrase, make it multi-hop,
   make it conversational, add a distractor constraint - and optionally strip exact n-gram
   overlap with the source.
4. **Quality gate:** a verifier LLM checks each Q is answerable from its span and not answerable
   from a random other span, drop the rest. Flag low-confidence items for human review.

### Mode C - Known-answer / "needle" (lightweight)
User provides `query → expected answer string`. A chunk is relevant if it contains the answer
(exact/normalized substring, or semantic match above a threshold). Good for fact-lookup and
for quick smoke tests without span labeling.

### Honesty about synthetic data
Synthetic recall is an **estimate** and is labeled as such in the UI. The literature is clear
it can be optimistic and low-diversity. Mitigations shipped: evolution operators, lexical-overlap
stripping, the verifier gate, a "synthetic - review recommended" badge, and a one-click path to
promote synthetic items into human-reviewed gold. Cross-experiment *comparisons* remain valid
even when the absolute number is soft, because all experiments are scored against the identical
set - which is exactly the decision the user is trying to make.

---

## 4. Two different "recalls" - kept separate on purpose

A persistent source of confusion in RAG tuning, surfaced explicitly here:

1. **Retrieval-quality recall** - under *exact* similarity, does the right chunk rank in top-k?
   This is a function of chunking + embedding + fusion + rerank. **Measured by default.**
2. **ANN recall** - does the approximate index (HNSW/IVF) return the same neighbors exact
   search would? A function of index params (M, efSearch, nlist…), independent of chunk quality.

Assay computes (1) with brute-force cosine so the headline numbers are never polluted by index
error. Turning on ANN adds a second, separately reported number: **ANN-recall vs exact** at the
current params, plus the latency it buys. So a user can answer both "is my retrieval good?" and
"is my index fast enough without losing the good results?" - without conflating them.

---

## 5. Statistical rigor (so comparisons mean something)
- **Report n** (query-set size) next to every metric, warn when n is too small to conclude.
- **Confidence intervals** on Recall@k via bootstrap over queries, show them on the leaderboard.
- **Paired significance** when comparing two experiments on the same query set (paired
  bootstrap / sign test) → mark a leaderboard win as significant or "within noise."
- **Per-query drill-down** is first-class: aggregate metrics hide *why*. The compare view lets
  you sort queries by "biggest regression A→B" to find the cases a change broke.

## 6. Worked example (what the user actually sees)
> Project: 8 product-spec PDFs. 60 synthetic Q (verified). Overlap rule = `any`.
>
> | Experiment | Recall@10 | nDCG@10 | p95 ms | $/1M tok | note |
> |---|---|---|---|---|---|
> | recursive-512/64 · bge-small · exact | 0.78 ±.05 | 0.61 | 8 | $0 (local) | baseline |
> | recursive-256/32 · bge-small · exact | 0.71 ±.06 | 0.55 | 7 | $0 | smaller hurt recall |
> | recursive-512/64 · text-emb-3-large · exact | 0.86 ±.04 | 0.70 | 22 | $0.13 | +0.08, costs $ |
> | …512 · 3-large · **hybrid+rerank** | **0.93** ±.03 | **0.81** | 95 | $0.13+rerank | best, latency↑ |
>
> Drill-down: the 7 queries the baseline missed were exact error-code lookups - BM25 fixed all
> 7. Decision: ship hybrid, reranking optional behind a latency budget.

This is the entire value proposition rendered as one screen: a defensible, measured,
cost-aware retrieval decision made in minutes instead of a day of throwaway scripts.
