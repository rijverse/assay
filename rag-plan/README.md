# Assay - "Postman for RAG Retrieval"

> **Assay.** A local-first tool for testing how **chunking + embedding + retrieval** choices affect **search recall**, before you commit a strategy to production.

This directory is the full development and implementation plan for the idea described in
[`../rag-idea.md`](../rag-idea.md). It is organized as a set of documents you can read in
order or jump into directly.

---

## The one-paragraph pitch

Developers waste hours writing throwaway Python scripts to answer one question: *"Did I
chunk and embed this corpus well enough that search actually finds the right passage?"*
Assay turns that throwaway loop into a fast, visual, reproducible bench. Drop in a
document (even a messy PDF), define one or more **experiments** (a chunking strategy × an
embedding model × a retrieval config), run a shared set of queries, and see - side by
side - exactly which chunks come back, how relevant they are, and **quantitative recall
metrics** (Recall@k, MRR, nDCG, hit rate) alongside **cost and latency**. The choice of
vector DB matters far less than chunking and embeddings, Assay makes that tradeoff
measurable instead of vibes-based.

## Why now / why this is differentiated

- **ChunkViz** (the closest existing tool) only *visualizes how text splits*. It does not
  embed, retrieve, or measure recall. Assay starts where ChunkViz stops.
- **RAGAS / TruLens / DeepEval** are excellent *evaluation libraries* for CI and
  scorecards, but they are code-first and answer-quality-focused, not an interactive
  *retrieval experimentation bench*.
- Assay lives in the gap: **interactive, visual, retrieval-first, local, comparison-driven.**

The single most important design idea (see [`04-evaluation-methodology.md`](04-evaluation-methodology.md)):
**relevance judgments are anchored to character spans in the source document, not to
chunks.** That means you can re-chunk and re-embed all day and instantly re-score against
the same ground truth without re-labeling. This is what makes "experiment, compare, repeat"
actually fast.

---

## Document map

| # | Document | What's in it |
|---|----------|--------------|
| - | [`README.md`](README.md) | This index + executive summary |
| 00 | [`00-research.md`](00-research.md) | Domain research: chunking, embeddings, vector DBs, retrieval, evaluation, PDF parsing - with sources |
| 01 | [`01-product-spec.md`](01-product-spec.md) | Vision, positioning, personas, competitive analysis, MVP scope, feature list, core UX flows |
| 02 | [`02-architecture.md`](02-architecture.md) | System architecture, tech-stack decisions + rationale, module breakdown, data flow |
| 03 | [`03-data-model-and-api.md`](03-data-model-and-api.md) | Persistence model, core plugin interfaces, REST/WebSocket API |
| 04 | [`04-evaluation-methodology.md`](04-evaluation-methodology.md) | The core IP: span-anchored relevance, metrics, ground-truth generation |
| 05 | [`05-implementation-roadmap.md`](05-implementation-roadmap.md) | Phased milestones M0–M8, task breakdown, sequencing, estimates, exit criteria |
| 06 | [`06-risks-and-open-questions.md`](06-risks-and-open-questions.md) | Risks + mitigations, open decisions, future/monetization |

## TLDR decisions (the opinionated core)

- **Form factor:** local web dashboard launched by a single command (`assay serve`), plus a
  headless CLI for CI. (A TUI was considered and rejected - embedding scatterplots and
  side-by-side diffing need a GUI.)
- **Backend:** Python + FastAPI. The entire RAG ecosystem (splitters, sentence-transformers,
  Docling, tiktoken, RAGAS) is Python, reuse beats reimplementation.
- **Frontend:** React + TypeScript + Vite + Tailwind/shadcn, WebGL scatterplot for embedding
  projections, visx/Recharts for metric charts.
- **Embeddings:** pluggable. Local default via `fastembed` (ONNX, no torch) + Ollama, cloud
  via OpenAI / Cohere / Voyage / Jina / Gemini.
- **Retrieval:** **exact** (brute-force cosine) by default so recall numbers aren't confounded
  by ANN approximation, ANN (HNSW) is an explicit, separately-measured toggle. Hybrid
  (BM25 + dense + RRF) and cross-encoder reranking are first-class.
- **Vector/store:** LanceDB (embedded, on-disk) for persistence, in-memory NumPy for small
  corpora. App metadata in SQLite. Embeddings content-addressed and cached.
- **Parsing:** Docling default (layout/tables/OCR), PyMuPDF fast path, optional cloud parsers.
- **Ground truth:** span-anchored manual labeling **and** LLM-generated synthetic Q&A, both
  reusable across every experiment.

## Suggested reading order

New to the idea → `01` then `00`. Building it → `02` → `03` → `04` → `05`.
Deciding whether to build it → `01` (competitive analysis) + `06` (risks).
