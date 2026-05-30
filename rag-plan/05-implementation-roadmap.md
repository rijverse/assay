# 05 - Implementation Roadmap

Phased so that **every milestone ends in something runnable and demoable**, and the riskiest
core idea (span-anchored eval + compare loop) is proven early rather than last.

Estimates assume **1–2 engineers**, in **person-weeks (pw)**, and are planning figures, not
commitments. The MVP (M0–M5) is the line at which the tool is genuinely useful
**M3.5 is the earliest end-to-end "magic moment."**

## Sequencing at a glance

```
M0 Foundations ─► M1 Chunk Lab ─► M2 Embed+Store ─► M3 Retrieval ─► M3.5 first eval slice
                                                                         │
                                            M4 Eval engine ◄────────────┘
                                                   │
                                            M5 Compare + Leaderboard   ── MVP COMPLETE ──
                                                   │
            ┌──────────────────────┬──────────────┴───────────┐
        M6 Advanced retrieval   M7 Advanced parse+chunk    M8 Platform (export/CLI/polish)
        (hybrid,rerank,ANN,         (Docling deep, semantic,    (export-to-code, CI, docs,
         contextual,late)            parent-doc, late)           report, launch)
```

Critical path: M0→M1→M2→M3→M4→M5. M6/M7/M8 can parallelize after M5.

---

## M0 - Foundations & skeleton  (~1.5 pw)
**Goal:** one command launches an empty dashboard talking to the backend, the plugin
architecture exists.
- Repo, `uv`/`pyproject`, lint/format/type (ruff, mypy), pytest, CI.
- `assay` core package skeleton + **registries** for Loader/Chunker/Embedder/Retriever.
- Pydantic `ExperimentConfig` + sub-configs (discriminated unions).
- SQLite layer (SQLModel) with the [§1 schema](03-data-model-and-api.md), migrations.
- FastAPI app + Vite/React/Tailwind/shadcn scaffold, static-serving of built FE, `assay serve`.
- Loaders: **TXT, MD** (trivial) to exercise the pipeline end-to-end.
- **Exit:** `assay serve` opens a page, create a project, import a `.txt`, see its text with
  offsets. CI green.

## M1 - Chunking Lab  (~2 pw)
**Goal:** reach and exceed ChunkViz, with accurate tokenization.
- Chunkers: **fixed**, **recursive** (LangChain splitter), **sentence**, **markdown-aware**.
- Per-model tokenization (tiktoken + HF `tokenizers`), correct `num_tokens` + spans.
- Chunk cache (doc-hash + chunker-config).
- FE **Chunk Lab**: colored span overlay on the document, overlap rendering, per-chunk token
  counts, distribution stats (count, min/median/max, histogram). Live re-chunk on config change.
- PDF loader: **PyMuPDF** fast path (Docling deferred to M7).
- **Exit:** import a PDF, switch chunkers/sizes, see chunks update live with correct token
  stats. Demo-able as "ChunkViz++".

## M2 - Embeddings & vector store  (~2 pw)
**Goal:** turn chunks into vectors, cheaply and pluggably, visualize the space.
- Embedders: **fastembed** (local default) + **OpenAI** (first cloud) behind the interface
  report dims/maxlen/cost/latency. **Ollama** if time permits.
- **Embedding cache** (content-addressed) - the keystone of the fast loop.
- Vector store: in-memory **NumPy**, persistence in **LanceDB**.
- 2D **projection** (PCA fast / UMAP nicer) endpoint + WebGL scatter on the FE.
- WebSocket progress for embed jobs + token/cost meter.
- **Exit:** embed a chunked doc with a local and a cloud model, watch progress + cost, see the
  scatterplot, re-running is instant from cache.

## M3 - Retrieval playground  (~1.5 pw)
**Goal:** query → ranked chunks with scores, traced to the source.
- **Exact cosine** retriever, configurable top-k, query embedding (cached).
- FE retrieval view: query box, ranked hits with similarity scores, **click a hit → highlight
  its span in the document**, query point shown on the scatter.
- **Exit:** type a query, get ranked relevant chunks, see them in context. This is the first
  time the tool feels like "Postman for retrieval."

## M3.5 - First eval slice  (~1 pw)  ← *prove the core idea early*
**Goal:** smallest possible span-anchored Recall, end to end, to de-risk M4.
- `GoldSpan` model + manual labeling (select text → gold span).
- Span-overlap relevance + **Recall@k / Hit@k** only.
- Show the metric for a single experiment.
- **Exit:** label answers in a doc, run, see a real Recall@10. Validates the schema's central
  bet before building the full engine on top of it.

## M4 - Evaluation engine  (~2.5 pw)
**Goal:** the full, trustworthy metric suite + automated ground truth.
- All metrics: Recall/Precision/F1/MRR/nDCG/Hit @ {1,3,5,10,20}, graded labels for nDCG.
- Configurable **overlap rule** (`any`/`coverage≥τ`/`containment`).
- **Synthetic Q&A generation** (LLM): stratified sampling → questions+answers → gold spans →
  evolution/diversify → verifier gate. LLM provider plug (Anthropic/OpenAI/Ollama), streamed.
- Mode C known-answer/needle.
- Bootstrap **confidence intervals**, report n.
- **Exit:** generate a verified synthetic set, run, get the full metric panel with CIs and
  per-query drill-down.

## M5 - Experiment compare + leaderboard  (~2 pw)  ── **MVP COMPLETE** ──
**Goal:** the headline loop - many experiments, one query set, side by side.
- Duplicate/edit experiments, **run matrix** over the shared query set (concurrent, cached).
- **Leaderboard**: sort by metric@k, columns for cost + p50/p95 latency, CIs, paired
  significance markers.
- **Compare view**: per-query diff ("A found gold @rank2, B missed"), sort by biggest A→B
  regression.
- Persist/reopen projects, "recommended default experiment" pre-filled with its one-line "why."
- **Exit:** Flow A and Flow B from [`01`](01-product-spec.md) work end to end. Ship a v0.

## M6 - Advanced retrieval  (~3 pw, parallelizable)
- **Hybrid**: BM25 (`bm25s`) + dense + **RRF**, per-stage attribution.
- **Reranking**: local CrossEncoder (`bge-reranker`) + Cohere/Jina, measure precision lift/latency.
- **ANN toggle** (HNSW) reporting ANN-recall vs exact + latency.
- **Contextual retrieval** (LLM context prepend, Anthropic prompt-caching) as a chunker option.
- **Late chunking** for compatible long-context embedders.
- More embedders: Cohere, Voyage, Jina, Gemini.
- **Exit:** reproduce the [`04` §6 worked example](04-evaluation-methodology.md) (hybrid+rerank
  winning, with stage attribution).

## M7 - Advanced parsing & chunking  (~2.5 pw, parallelizable)
- **Docling** loader: layout/tables/OCR, show extracted tables, surface parse-quality warnings.
- Optional cloud parsers (LlamaParse/Reducto) opt-in.
- Chunkers: **semantic**, **parent-document**, **sentence-window**.
- Side-by-side parser comparison so users can tell "bad extraction" from "bad chunking."
- **Exit:** a genuinely messy PDF (tables/scans) parses well, semantic/parent-doc selectable.

## M8 - Platform, export & launch  (~3 pw, parallelizable)
- **Export-to-code**: LangChain/LlamaIndex/Haystack snippet + portable YAML from a run.
- **Headless CLI** `assay run experiments.yaml` with baseline + `--min-recall@k` gates for CI
  regression diff report.
- Shareable **HTML/PDF report** export.
- Packaging: `pipx install assay`/`uvx assay`, extras (`[local]`,`[docling]`,`[all]`), optional PyInstaller binary.
- Docs site, sample corpora, a 2-minute demo, README/launch assets.
- **Exit:** a new user installs, runs the demo, and exports a config into their app, CI gate works.

---

## Cumulative timeline (1–2 engineers, planning estimate)

| Milestone | pw | Cumulative | State |
|---|---|---|---|
| M0 | 1.5 | 1.5 | skeleton runs |
| M1 | 2.0 | 3.5 | ChunkViz++ |
| M2 | 2.0 | 5.5 | embeddings + scatter |
| M3 | 1.5 | 7.0 | retrieval playground |
| M3.5 | 1.0 | 8.0 | first real Recall |
| M4 | 2.5 | 10.5 | full eval + synthetic |
| M5 | 2.0 | 12.5 | **MVP / v0** |
| M6 | 3.0 | 15.5 | advanced retrieval |
| M7 | 2.5 | 18.0 | advanced parse/chunk |
| M8 | 3.0 | 21.0 | **v1 / launch** |

≈ **12–13 pw to a useful MVP**, ≈ **21 pw to a polished v1**. With one engineer that's roughly
a quarter to MVP, with two and parallelized M6–M8, materially faster.

## Definition of done (applies to every milestone)
- Engine logic has unit tests, the new flow has an integration test, CI green.
- New plugins register and self-describe their config schema to the API/UI.
- Caching correct (changing an upstream knob invalidates only downstream stages).
- The milestone's demo flow works from a clean install.
- Anything that costs money/latency is metered and visible.

## Recommended early validation (before/within M5)
Dogfood on the "messy PDFs" from the brief plus 2–3 public corpora (e.g. a financial 10-K, a
software manual, a research-paper set). Manually confirm that synthetic-set rankings of
experiments match a small human-labeled set - i.e. that the tool's *comparisons* are
trustworthy even where absolute synthetic recall is soft. This is the make-or-break
validation, do it as soon as M4 lands.
