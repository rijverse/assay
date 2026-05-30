# 02 - Architecture & Tech Stack

## Guiding constraints

1. **Local-first & private** - runs fully on the user's machine, works offline with local
   models, sensitive PDFs never leave unless the user opts into a cloud provider.
2. **One-command start** - `assay serve` launches the backend and opens the dashboard.
3. **Reuse the ecosystem** - the RAG toolchain is Python, do not reimplement splitters,
   embedders, or parsers.
4. **Pluggable everywhere** - chunkers, embedders, retrievers, rerankers, loaders, LLMs are
   all swappable plugins behind stable interfaces (see [`03`](03-data-model-and-api.md)).
5. **Reproducible** - a run is fully determined by its config + content hashes, cache
   aggressively so re-runs are instant.

## High-level shape

```
┌──────────────────────────────────────────────────────────────────────┐
│  Browser (localhost)                                                   │
│  React + TS + Vite + Tailwind/shadcn                                   │
│  ┌───────────┐ ┌────────────┐ ┌───────────┐ ┌────────────┐            │
│  │ Chunk Lab │ │ Embed/Proj │ │ Retrieval │ │ Compare/   │            │
│  │ (spans)   │ │ scatter    │ │ playground│ │ Leaderboard│            │
│  └───────────┘ └────────────┘ └───────────┘ └────────────┘            │
└───────────────▲──────────────────────────────┬────────────────────────┘
                │ REST (JSON)                   │ WebSocket (progress/stream)
┌───────────────┴──────────────────────────────┴────────────────────────┐
│  Backend - Python + FastAPI + Uvicorn  (single local process)          │
│                                                                        │
│  API layer  ──►  Services  ──►  Core engine (the reusable library)     │
│                                                                        │
│  Core engine (importable as `assay` with no web dependency):          │
│   Loader ─► Chunker ─► Embedder ─► Index/Retriever ─► Reranker ─► Eval  │
│        (registries + stable interfaces, everything pluggable)          │
│                                                                        │
│  Job runner: in-process async tasks + WebSocket progress               │
└───────────────┬───────────────────────────┬───────────────┬───────────┘
                │                           │               │
        ┌───────▼──────┐           ┌────────▼─────┐   ┌──────▼────────────┐
        │ SQLite       │           │ LanceDB +    │   │ Caches (on disk): │
        │ app metadata │           │ NumPy store  │   │ embeddings (CAS), │
        │ (projects,   │           │ vectors/     │   │ parses, chunkings │
        │ experiments, │           │ chunks       │   │ keyed by hash     │
        │ queries,     │           └──────────────┘   └───────────────────┘
        │ labels, runs)│
        └──────────────┘
        External (opt-in): OpenAI / Cohere / Voyage / Jina / Gemini / Ollama / Anthropic
```

## Tech-stack decisions (with rationale)

### Backend language: **Python**
- **Why:** every important library - `RecursiveCharacterTextSplitter` (LangChain), LlamaIndex
  node parsers + `generate_question_context_pairs`, `sentence-transformers`, `fastembed`,
  `tiktoken`/HF `tokenizers`, **Docling**, `unstructured`, `rank-bm25`/`bm25s`, RAGAS - is
  Python. Rebuilding these in another language is the dominant cost and adds zero user value.
- **Tradeoff:** Python packaging/perf. Mitigated by (a) shipping via `pipx`/`uv` and an
  optional PyInstaller binary, (b) keeping hot loops in NumPy/Arrow/native libs, (c) running
  exact search in vectorized NumPy.

### Web framework: **FastAPI + Uvicorn**
- Async (parallel provider calls), first-class **WebSocket** for run progress + streamed
  LLM output, Pydantic models that double as the API schema and the config schema, auto OpenAPI
  for the typed frontend client.

### Frontend: **React + TypeScript + Vite + Tailwind + shadcn/ui**
- Rich, interactive visualizations are core (chunk-span overlays, embedding scatter, metric
  charts, side-by-side diff) - these are awkward in a TUI, which is why the TUI option from
  the brief is rejected as the primary surface.
- **Embedding scatter:** a WebGL plotter (`regl-scatterplot` / deck.gl) to stay smooth at
  10k+ points. **Metric charts:** `visx` or Recharts. **Text/span highlighting:** custom
  layer over the document using stored character offsets.
- Built assets are served by FastAPI as static files so it's still "one process, one command."

### Core engine as a standalone library (`assay` package)
- The engine has **no web dependency** and is independently importable/testable. The CLI and
  the FastAPI app are both thin layers over it. This is what makes the headless/CI story
  (Flow C) and unit testing clean.

### Embeddings: pluggable providers, **fastembed** local default
- `fastembed` (ONNX + quantized) is fast and avoids a heavy torch install for the common path
  `sentence-transformers` available for the long tail of models, **Ollama** for fully-local,
  zero-key, offline use. Cloud adapters: OpenAI, Cohere, Voyage, Jina, Gemini.
- Uniform interface returns vectors + reports dims, max-seq-len, normalization, and a
  cost/latency estimate (all comparison inputs).

### Retrieval: exact-by-default, ANN as explicit toggle
- Default = **vectorized brute-force cosine in NumPy** → exact, zero index build, recall
  numbers uncontaminated by ANN error. Right for the small/medium corpora typical of testing.
- **HNSW** (via LanceDB or `hnswlib`) is an opt-in that *also reports* its recall vs the exact
  baseline - surfacing the true-recall-vs-ANN-recall distinction (see [`00` §4](00-research.md)).
- **Hybrid:** BM25 (`bm25s` for speed, or `rank-bm25`) fused with dense via **RRF**, per-stage
  contribution is measured.
- **Reranking:** `sentence-transformers` CrossEncoder (`bge-reranker`) locally, Cohere/Jina
  rerank as cloud options.

### Stores
- **SQLite** - app metadata (projects, documents, experiments, queries, gold spans, labels,
  runs, results). Zero-config, single file, easy to back up/share.
- **LanceDB** - persisted vectors + chunk payloads for larger corpora (on-disk, Arrow, fast
  scans). **NumPy `.npy`/Arrow** for small corpora held in memory during a session.
- **Content-addressed caches** on disk: parse cache (keyed by file hash + parser + version),
  chunking cache (keyed by doc hash + chunker config), **embedding cache** (keyed by
  `hash(model_id + normalized_text)`). This is what makes "tweak one knob, re-run" feel instant
  - only the changed stage recomputes.

### Document parsing
- **Docling** default (layout/tables/OCR, MIT), **PyMuPDF** fast text path, pluggable cloud
  parsers (LlamaParse/Reducto) opt-in. Loaders emit structured text with **stable character
  offsets**, which the entire span-anchoring/eval system depends on.

### LLM (synthetic Q&A, contextual retrieval, optional answer-eval)
- Pluggable, auto-detect available key (Anthropic Claude / OpenAI) or local **Ollama**.
- Anthropic path uses **prompt caching** to make contextual retrieval affordable (cache the
  full document once, vary the per-chunk prompt).

### Packaging / distribution
- Primary: `pipx install assay` / `uvx assay serve`. Optional standalone binary via
  PyInstaller for non-Python users. Frontend pre-built and bundled in the wheel.
- Heavy/native extras (torch, Docling models, tantivy) behind extras: `assay[local]`,
  `assay[docling]`, `assay[all]` - keep the base install light.

## Module breakdown (backend `assay` package)

```
assay/
  core/
    loaders/      # pdf (pymupdf, docling), docx, html, md, txt  -> Document(text, offsets, structure)
    chunkers/     # fixed, recursive, sentence, markdown, semantic, late, contextual, parent-doc
    embedders/    # fastembed, sentence_transformers, ollama, openai, cohere, voyage, jina, gemini
    retrievers/   # exact_cosine, hnsw, bm25, hybrid_rrf
    rerankers/    # cross_encoder, cohere, jina
    eval/         # span matching, metrics (recall/precision/mrr/ndcg/hit), synthetic QA gen
    llm/          # anthropic, openai, ollama  (for QA-gen, contextual, answer-eval)
    registry.py   # name -> class plugin registries for each interface
    config.py     # Pydantic models: ExperimentConfig and all sub-configs
    pipeline.py   # orchestrates loader->chunk->embed->index->retrieve->rerank->score
    cache.py      # content-addressed parse/chunk/embedding caches
    types.py      # Document, Chunk(+span), Vector, Hit, GoldSpan, Label, Metrics
  store/
    db.py         # SQLite (SQLModel/SQLAlchemy) - metadata
    vectors.py    # LanceDB / NumPy vector store abstraction
  api/            # FastAPI routers, websocket, static serving
  jobs.py         # async run orchestration + progress events
  cli.py          # `assay serve`, `assay run`, `assay export`
```

## Data flow for one experiment run

1. **Load** each document (cache hit by file hash → skip). → `Document` with offsets.
2. **Chunk** per config (cache by doc-hash+chunk-config). → `Chunk[]`, each carrying its
   source `(doc_id, start, end)` span.
3. **Embed** chunk texts (cache per text+model, only embed cache-misses). → vectors.
4. **Index** (NumPy in-memory, or LanceDB/HNSW). 
5. For each **query**: embed query → retrieve top-k (+ optional BM25 fuse + rerank) → `Hit[]`
   each linking back to a chunk and its source span.
6. **Score:** for each query with ground truth, a hit is *relevant* iff its chunk span
   overlaps a gold span (or matches a manual label). Compute Recall@k / Precision@k / MRR /
   nDCG / Hit@k + operational metrics. Persist the run + per-query results.
7. **Stream** progress and partial results over WebSocket, render incrementally.

Because steps 1–3 are cached by content hash, changing only the retriever (step 4–5)
recomputes nothing upstream - the core reason the compare loop is fast.

## Performance & scale notes
- Exact cosine on ~50k chunks × 1024-dim is a single batched matmul - well within interactive
  latency in NumPy, switch to HNSW only past that.
- Embedding is the real cost - hence the persistent cache and batched, concurrent provider
  calls with backoff and a token/cost meter.
- Long docs: stream parsing and chunk in bounded memory, project only a sampled subset of
  points to the scatterplot when N is huge.

## Security & privacy
- No telemetry by default. Cloud providers require an explicit key and are visually flagged
  ("data leaves your machine") at the point of use. API keys stored in OS keychain or a local
  `.env`, never written to the project DB that users might share.
