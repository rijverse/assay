# 01 - Product Specification

## Vision

> **Assay is the bench where you tune RAG retrieval before it reaches production.**
> Drop in real documents, define competing experiments, run shared queries, and *see and
> measure* which chunking + embedding + retrieval recipe actually finds the right passage.

The mental model is **Postman for RAG retrieval**: a Postman *request* becomes an
**experiment** (a full chunk→embed→retrieve recipe), a Postman *collection* becomes a
**project** (a corpus + a query set + a family of experiments), and Postman's
*response pane* becomes a **retrieval result + relevance + metrics** view that can be diffed
across experiments.

## Problem statement

Today the loop to answer "is my retrieval good?" looks like:

1. Write a script to parse the PDF.
2. Write another to chunk it (guess the size/overlap).
3. Wire up an embedding model and a vector store.
4. Hand-run a few queries, eyeball the results.
5. Realize recall is bad, change one variable, redo 1–4, lose track of what you tried.

It is slow, unreproducible, eyeball-driven, and throws away the comparison data that would
actually tell you what to ship. Assay replaces this with a structured, visual, measured loop.

## Target users (personas)

1. **The app developer adding RAG** (primary). Comfortable but not an IR/ML specialist. Wants
   a sane, *justified* default config and a way to sanity-check recall on their own docs
   before shipping. Success = "I can defend my chunking/embedding choice with numbers in an
   afternoon."
2. **The ML/platform engineer optimizing an existing pipeline.** Already in production, recall
   complaints coming in. Wants to A/B many configs (incl. hybrid + rerank + contextual) on a
   labeled set and quantify each stage's contribution. Success = "+X% Recall@10 with a known
   cost/latency tradeoff, and a regression test for CI."
3. **The technical evaluator / consultant / educator.** Needs to *demonstrate* why chunking
   matters, or quickly assess a client corpus. Success = a shareable, screenshot-able result.

## Positioning & differentiation

See competitive table in [`00-research.md` §8](00-research.md). Assay's defensible wedge:

- **Retrieval-first and measured**, not just chunk visualization (vs ChunkViz).
- **Interactive and visual**, not a code-first CI library (vs RAGAS/DeepEval).
- **Comparison-driven** - the unit of work is *N experiments side by side on one query set*.
- **Span-anchored ground truth** that survives re-chunking → re-test is instant (unique).
- **Separates true recall from ANN recall** (unique clarity).
- **Local-first / private** - sensitive PDFs never leave the machine, works fully offline
  with local models.
- **Quality *and* cost/latency** in one view - the real production tradeoff.
- **Exports the winning config to code** (LangChain/LlamaIndex snippet + YAML) - closes the
  loop back to the user's app.

### Explicit non-goals (scope discipline)

- Not a production retrieval *server* or a vector DB.
- Not a general LLM observability/tracing platform (LangSmith/Phoenix territory).
- Not an agent framework or a full RAG application builder.
- Not (initially) a hosted multi-tenant SaaS - local-first first.

## Core concepts / vocabulary

| Concept | Definition |
|---|---|
| **Project** | A workspace: a set of source documents + a query set + experiments + labels. |
| **Document** | An imported source file, parsed into structured text with stable character offsets. |
| **Experiment** | A named, reproducible recipe: `loader → chunker(+config) → embedder → retriever(+config) → [reranker]`. |
| **Run** | One execution of an experiment over the corpus + query set, producing chunks, vectors, retrieved hits, and metrics. |
| **Query** | A test question/search string, optionally with ground truth. |
| **Gold span** | A character range in a *source document* marked as containing the answer/relevant info. The unit of truth. |
| **Label** | A relevance judgment. Derived automatically for a chunk when it overlaps a gold span, or set manually per (query, chunk). |
| **Leaderboard** | Ranked comparison of experiments on the shared query set by a chosen metric. |

## Feature list (by tier)

### MVP (must-have to be useful - maps to milestones M0–M5)

- Import documents: PDF, TXT, MD, DOCX, HTML (PyMuPDF fast path + Docling).
- Show parsed/structured text with preserved offsets (so users can spot bad extraction).
- **Chunking lab:** fixed, recursive, sentence, markdown-aware, live chunk visualization
  (colored spans over text), per-chunk token counts, distribution stats (count, min/median/
  max tokens, overlap viz). Accurate per-model tokenization.
- **Embedding:** local default (fastembed) + at least one cloud provider, embedding cache
  model metadata (dims, max seq len, cost, latency).
- **2D projection** of chunk embeddings (UMAP/PCA) with query point overlay.
- **Retrieval playground:** type a query, see ranked chunks with similarity scores, each
  hit highlighted back in the source document. Exact cosine, configurable top-k.
- **Ground truth:** span-anchored manual labeling + LLM synthetic Q&A generation.
- **Metrics:** Recall@k, Precision@k, MRR, nDCG, Hit@k + operational (embed/index/query time,
  cost, chunk stats).
- **Experiment compare:** define multiple experiments, run the matrix, side-by-side diff +
  leaderboard. Per-query drill-down ("experiment A found the gold chunk at rank 2, B missed").
- Persistence: projects/experiments saved locally, reopen and continue.

### Advanced tier (differentiators - M6–M7)

- Hybrid retrieval: BM25 + dense + RRF fusion, per-stage contribution breakdown.
- Cross-encoder reranking (local + Cohere/Jina rerank), measure precision lift.
- Contextual retrieval (Anthropic-style LLM context prepend) with prompt caching.
- Late chunking, semantic chunking, parent-document / sentence-window retrieval.
- ANN toggle (HNSW) reporting ANN-recall vs exact baseline.
- Docling deep mode: tables/OCR, show extracted tables, flag parse-quality issues.
- Cost/latency budgeting and projection ("at 1M docs this config costs ≈ $X, takes ≈ Y").

### Platform tier (stickiness - M8+ / future)

- **Export winning config to code** (LangChain/LlamaIndex/Haystack snippet + portable YAML).
- **Headless CLI** for CI: `assay run experiments.yaml` → metrics + pass/fail gates +
  regression diff vs a baseline.
- End-to-end answer eval (RAGAS-style faithfulness/answer-relevance) as an optional layer.
- Adapters to run the same experiment against a real pgvector/Qdrant for ANN validation.
- Shareable report export (HTML/PDF), optional team sync (see [`06`](06-risks-and-open-questions.md)).

## Core UX flows

### Flow A - "Sanity-check my corpus" (primary, < 10 min)
1. `assay serve` → browser opens to localhost.
2. New project → drag in 1–10 PDFs. Watch parse progress, preview structured text.
3. Accept the **recommended default experiment** (recursive 512/overlap 64, local embedder,
   exact top-10) - pre-filled because research says it's the validated default.
4. Click **Generate test questions** → LLM creates 20 synthetic Q&A with gold spans.
5. Run → see Recall@10, MRR, nDCG and a per-query table. Click any query to see retrieved
   chunks highlighted in the source.
6. Tweak chunk size, re-run (ground truth is reused - instant). Keep the winner.

### Flow B - "Optimize / A-B many configs" (power user)
1. Open existing project with a labeled query set.
2. Duplicate the baseline experiment → change one axis (e.g. embedder, or add BM25+rerank).
   Repeat to build a small matrix.
3. **Run all** → leaderboard sorts by Recall@10, columns show cost & p95 latency.
4. Per-stage breakdown reveals reranking added +12% precision for +40ms - decide the tradeoff.
5. Promote the winner → **Export to code**.

### Flow C - "Lock it in / CI" (platform)
1. Export the project's experiments + labeled set to `experiments.yaml` + a fixtures dir.
2. In CI: `recall run experiments.yaml --baseline baseline.json --min-recall@10 0.85`.
3. Build fails if recall regresses, diff report attached to the PR.

## UX principles

- **Opinionated defaults, visible reasoning.** Pre-fill the research-backed default and show a
  one-line "why" so novices aren't paralyzed and experts can override.
- **Everything traces to the source.** Any chunk/hit is one click from being highlighted in
  the original document. Trust comes from seeing.
- **Comparison is the default surface,** not an afterthought. Single-experiment view is just
  a matrix of one.
- **Never hide the cost.** Quality, latency, and dollars are always shown together.
- **Local and private by default.** Cloud providers are opt-in and clearly flagged when data
  would leave the machine.

## Success metrics for the product itself
- Time-to-first-metric after install (< 10 min target).
- # of experiments compared per session (proxy for the core loop working).
- Retention: project reopened ≥ 2 days later.
- "Export to code" used (proxy for delivering real value into the user's app).
