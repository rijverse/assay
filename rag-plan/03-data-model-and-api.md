# 03 - Data Model, Core Interfaces & API

This document makes the architecture concrete: the persistence schema, the plugin interfaces
the whole engine is built around, and the HTTP/WebSocket surface. Code is illustrative
(Python type sketches), not final.

---

## 1. Persistence model (SQLite - app metadata)

Vectors and chunk text live in the vector store / caches, SQLite holds the relational
metadata that ties everything together. IDs are ULIDs/UUIDs.

```
Project(id, name, created_at, settings_json)

Document(id, project_id, filename, content_hash, mime, parser, parser_version,
         num_chars, structure_json, created_at)
  -- structure_json: headings, page map, table regions, etc.
  -- the parsed text itself is stored as a file blob keyed by content_hash

Query(id, project_id, text, source('manual'|'synthetic'), created_at)

GoldSpan(id, query_id, document_id, start_char, end_char, note, source)
  -- THE unit of ground truth: an answer-bearing range in a SOURCE document.
  -- A query can have multiple gold spans (answer appears in several places).

Experiment(id, project_id, name, config_json, created_at)
  -- config_json is the full ExperimentConfig (see §2), the experiment is reproducible from it.

Run(id, experiment_id, status, started_at, finished_at,
    num_chunks, embed_ms, index_ms, total_cost_usd, content_fingerprint, error)
  -- content_fingerprint = hash(doc set + config) → dedupe identical runs.

ChunkRecord(id, run_id, document_id, ordinal, start_char, end_char, num_tokens, text_ref)
  -- span back to source is (document_id, start_char, end_char). text stored in vector store.

QueryResult(id, run_id, query_id, query_ms, rerank_ms)
Hit(id, query_result_id, chunk_id, rank, dense_score, bm25_score, fused_score,
    rerank_score, is_relevant)
  -- is_relevant computed at scoring time from span-overlap or manual Label.

Label(id, query_id, run_id, chunk_id, relevance INTEGER, labeler('human'|'auto'))
  -- optional graded relevance (0..3) for nDCG, auto-labels derive from GoldSpan overlap.

RunMetric(id, run_id, k, recall, precision, mrr, ndcg, hit_rate, f1)
  -- one row per k in {1,3,5,10,20}.
```

**Why span-anchored:** `GoldSpan` is attached to a `Document`, never to a `ChunkRecord`. When
you create a new experiment with different chunking, its chunks get fresh `(start,end)` spans
relevance is recomputed by overlap against the *same* gold spans. No re-labeling. This is the
schema-level expression of the core IP in [`04`](04-evaluation-methodology.md).

---

## 2. Core plugin interfaces

Everything pluggable lives behind a small protocol and is discovered via a name→class
registry, so the API/UI can enumerate available options and their config schemas.

```python
# types.py
@dataclass
class Document:
    id: str
    text: str                     # canonical extracted text
    structure: DocStructure       # headings, pages, tables (offsets into text)

@dataclass
class Chunk:
    text: str
    doc_id: str
    start_char: int               # span back into Document.text
    end_char: int
    num_tokens: int
    metadata: dict                # heading breadcrumb, page, context-prefix, etc.

@dataclass
class Hit:
    chunk: Chunk
    rank: int
    scores: dict                  # {'dense':.., 'bm25':.., 'fused':.., 'rerank':..}

@dataclass
class GoldSpan:
    doc_id: str
    start_char: int
    end_char: int

# Protocols (each has a Pydantic *Config and a `name`)
class Loader(Protocol):
    def load(self, path: str) -> Document: ...

class Chunker(Protocol):
    config: ChunkerConfig
    def chunk(self, doc: Document) -> list[Chunk]: ...   # MUST set correct spans

class Embedder(Protocol):
    name: str
    dims: int
    max_tokens: int
    normalized: bool
    def embed(self, texts: list[str]) -> np.ndarray: ...
    def cost_estimate(self, num_tokens: int) -> float: ...

class Retriever(Protocol):
    def build(self, chunks: list[Chunk], vectors: np.ndarray) -> None: ...
    def search(self, query: str, query_vec: np.ndarray, k: int) -> list[Hit]: ...

class Reranker(Protocol):
    def rerank(self, query: str, hits: list[Hit]) -> list[Hit]: ...
```

### The config object (defines an Experiment, serialized to `config_json`)

```python
class ExperimentConfig(BaseModel):
    loader:   LoaderConfig   = LoaderConfig(name="pymupdf")
    chunker:  ChunkerConfig  # discriminated union: fixed|recursive|sentence|markdown|semantic|late|contextual|parent
    embedder: EmbedderConfig # name + provider params
    retriever: RetrieverConfig = RetrieverConfig(mode="exact", top_k=10)   # exact|hnsw|bm25|hybrid
    reranker: RerankerConfig | None = None
    # the validated research default (shown pre-filled in the UI):
    #   recursive(chunk_tokens=512, overlap=64) + fastembed(bge-small) + exact(top_k=10)
```

A run's reproducibility = `ExperimentConfig` + document content hashes + library versions.
Caching keys derive from sub-slices of this (chunk cache ignores retriever, embed cache keys
on embedder + text only).

---

## 3. HTTP / WebSocket API

REST for CRUD + actions, WebSocket for long-running run progress and streamed LLM output.
An OpenAPI schema is generated by FastAPI and consumed by a typed TS client.

### Projects & documents
```
POST   /api/projects                      create
GET    /api/projects                       list
GET    /api/projects/{id}                  detail
POST   /api/projects/{id}/documents        upload (multipart) -> parse job
GET    /api/documents/{id}                 metadata + structure
GET    /api/documents/{id}/text            extracted text (for span highlighting)
GET    /api/parsers                         available loaders + capabilities
```

### Chunking (interactive, often cache-only, no embedding needed)
```
GET    /api/chunkers                        available chunkers + config schemas
POST   /api/documents/{id}/chunk            body: ChunkerConfig -> chunks + stats (cached)
        # returns chunk spans + token counts + distribution -> drives the Chunk Lab viz
```

### Embeddings & projection
```
GET    /api/embedders                       available models + dims/cost/latency metadata
POST   /api/runs/{id}/projection            body: {method: umap|pca} -> 2D coords for scatter
```

### Queries & ground truth
```
POST   /api/projects/{id}/queries           add manual query (+ optional gold spans)
POST   /api/projects/{id}/queries/generate  LLM synthetic QA gen -> {n, per_chunk, evolve?}
GET    /api/projects/{id}/queries           list with gold spans / labels
POST   /api/queries/{id}/gold               add/update a gold span (start,end,doc)
POST   /api/labels                          manual relevance label for (query,run,chunk)
```

### Experiments & runs
```
POST   /api/projects/{id}/experiments       create from ExperimentConfig (or duplicate)
POST   /api/projects/{id}/experiments/{e}/run     enqueue run -> run_id
POST   /api/projects/{id}/runs/matrix       run several experiments over the query set
GET    /api/runs/{id}                        status + metrics
GET    /api/runs/{id}/queries/{q}            per-query hits (ranks, scores, spans, relevance)
GET    /api/projects/{id}/leaderboard        experiments ranked by metric@k (+ cost/latency)
GET    /api/projects/{id}/compare?runs=a,b   side-by-side diff payload
```

### Export & CI
```
POST   /api/runs/{id}/export?target=langchain|llamaindex|haystack|yaml   -> code/config
POST   /api/projects/{id}/export-suite       -> experiments.yaml + fixtures (for `assay run`)
```

### WebSocket
```
WS /ws/runs/{id}   server -> client events:
   {type:"stage", stage:"chunk|embed|index|retrieve|rerank|score", pct, msg}
   {type:"partial", query_id, hits:[...]}        # stream results as queries finish
   {type:"llm_token", text}                      # stream QA-gen / contextual output
   {type:"done", metrics:{...}} | {type:"error", message}
```

## 4. CLI surface (thin wrapper over the engine)
```
assay serve [--port 7777] [--open]              # launch dashboard
assay run experiments.yaml \                    # headless / CI
      --docs ./fixtures --queries queries.jsonl \
      --baseline baseline.json --min-recall@10 0.85   # exit nonzero on regression
assay export <run_id> --target langchain > pipeline.py
```

## 5. Validation / edge cases the schema must handle
- **Re-import of a changed file** → new `content_hash` → new Document, old runs stay
  reproducible against the old hash.
- **Gold span on text that a parser version no longer produces** → spans are validated against
  the current Document text, mismatches flagged, not silently dropped.
- **Overlap threshold** for "chunk is relevant" is configurable (default: any overlap, option:
  ≥ X% of the gold span covered) - exposed because it materially changes Recall numbers.
- **Empty/duplicate chunks**, zero-length spans, and unparseable files are surfaced as
  warnings in the run, not crashes.
