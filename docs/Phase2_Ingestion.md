# Phase 2: Document Ingestion

## Goal

Convert the 19 legal documents in the manifest into searchable chunks in Qdrant. Each chunk carries its access metadata (role, matter), so retrieval in Phase 3 can filter on it.

Phase 2 covers parsing, chunking, cleaning, embedding, and storage. It does not cover retrieval, reranking, or chat. The access rule itself is documented in Phase 1; this phase checks that the stored data matches it.

## Status

- Ingestion ran: 19 documents, 132 points, 0 failures.
- Verification passed (see Verification below).
- Phase 2 is closed.
- Ingestion state (skip unchanged documents) is planned, not built.

## Pipeline

```
PDF/MD (manifest)
  → Docling DocumentConverter
  → HybridChunker (structure first, then 512-token limit)
  → chunker.contextualize() (heading path + body)
  → clean_text() (fix extraction artifacts)
  → dense embedding  (BAAI/bge-small-en-v1.5, 384-dim, COSINE)
  → sparse embedding (Qdrant/bm25, IDF modifier)
  → Qdrant collection: counselbot_documents
```

## Design decisions

- **HybridChunker, not HierarchicalChunker.** The brief asks for two passes: structure first, then a token limit. HierarchicalChunker splits by structure only and has no token limit. HybridChunker does both. Tables stay whole as long as they fit in 512 tokens.
- **bge-small-en-v1.5 (512-token input), not MiniLM (256 tokens).** With MiniLM, the Service Levels table split into fragments such as `| - |` rows. bge-small keeps the whole table in one chunk (259 tokens).
- **Dense and sparse vectors in one collection.** Named vectors `dense` and `sparse`. Each chunk has both.
- **Deterministic point IDs.** `uuid5(NAMESPACE_URL, "{doc_id}:{chunk_index}")`. Re-running gives the same IDs, not duplicates.
- **Full rebuild on every run.** The collection is deleted and recreated. This is simple and correct, but slow for large datasets. Incremental ingestion is planned (see Ingestion state).

## Code walkthrough

**Create the collection.** The schema must exist before any data is uploaded. The collection has two named vectors, `dense` (384 floats, COSINE) and `sparse` (IDF modifier). It also gets payload indexes on `collection`, `access_roles`, and `matter_id`, each typed `PayloadSchemaType.KEYWORD`. KEYWORD means exact match, which is what IDs like `MTR-017` and role names need. Other index types include INTEGER, FLOAT, and TEXT.

**Convert the document.** `converter.convert(path)` returns the whole conversion result, including its status. `.document` pulls out the parsed document. Keeping them as two steps makes it easier to check the status when debugging.

**Chunk the document.** `chunker.chunk(dl_doc=doc)` passes the parsed document into the `dl_doc` parameter. "dl" stands for Docling. It's the name of the argument that `chunk()` expects, not a variable we defined.

**Label each chunk.** `chunk_type_for` builds a set of element labels from `chunk.meta.doc_items`. Each item's `label.value` gives a string such as `table` or `text`. The set removes duplicates. `getattr(..., [])` returns an empty list when the field is missing, so a chunk without it doesn't crash the run. The result becomes `chunk_type`: `table`, `code`, `heading`, or `text`.

**Build each point.** `PointStruct` takes three things:
- `id`: a UUIDv5 built from the document ID and chunk number.
- `vector`: a dictionary with one entry per named vector. The keys must match the names used when the collection was created (`dense` and `sparse`), or the upload fails.
- `payload`: the metadata stored with the vectors. Similarity search ignores it, but the access filter and citations read from it. It holds the text, source name, role and matter fields.

**Count the points.** `client.count(collection_name=COLLECTION, exact=True).count` returns the number of points. `exact=True` makes Qdrant count every point. Without it, Qdrant may return an estimate, which is faster but not reliable for checks.

## Cleaning

`clean_text()` runs on every chunk before it is embedded and stored, so citations use the cleaned text too. It fixes:

| Artifact | Fix | Risk |
|---|---|---|
| Doubled periods (`..`) from PDF extraction | Collapsed to `.` | Changes punctuation only, so it can't alter a clause number or term |
| `Re-certificatio n` (split word) | Replaced with `Re-certification` | Explicit list only |

The split-word fix uses an explicit list, not a general rule. A general rule that joins any two fragments that look like one word would also join real word pairs, and a wrong join could hide a term. The list has one entry today. If more breaks turn up, it grows. Each fix is logged with its document ID. The known split word is in `VLH-COM-001`.

## Payload (per chunk)

| Field | Example |
|---|---|
| `text` | Heading path plus body, cleaned |
| `doc_id` | `VLH-MTR-017` |
| `collection` | `contracts` |
| `access_roles` | `["corporate_counsel", "general_counsel"]` |
| `matter_id` | `MTR-017` or `NONE` |
| `source_document` | original filename |
| `format` | `pdf` or `md` |
| `section_title` | last heading in the chunk |
| `chunk_type` | `table`, `code`, `heading`, or `text` |
| `chunk_index` | position within the document |

Keyword payload indexes exist on `collection`, `access_roles`, and `matter_id`. Phase 3 filters on these.

## Results

| Doc | Chunks | Doc | Chunks |
|---|---|---|---|
| VLH-GEN-001 | 9 | VLH-LIT-003 | 4 |
| VLH-GEN-002 | 7 | VLH-MTR-031 | 7 |
| VLH-GEN-003 | 5 | VLH-COM-001 | 6 |
| VLH-GEN-004 | 12 | VLH-COM-002 | 6 |
| VLH-CON-001 | 9 | VLH-COM-003 | 6 |
| VLH-CON-002 | 15 | VLH-MTR-023 | 5 |
| VLH-CON-003 | 8 | VLH-IP-001 | 5 |
| VLH-MTR-017 | 5 | VLH-IP-002 | 7 |
| VLH-LIT-001 | 6 | VLH-MTR-044 | 5 |
| VLH-LIT-002 | 5 | **Total** | **132** |

By matter: MTR-017 = 5, MTR-023 = 5, MTR-031 = 7, MTR-044 = 5, NONE = 110. The four matters total 22, and NONE makes up the remaining 110.

## Verification

| Check | Result |
|---|---|
| Payload indexes on `collection`, `access_roles`, `matter_id` | Present, keyword type, 132 points each |
| MTR-017 count matches manifest | 5 |
| MTR-017 with `corporate_counsel` (data-level AND check) | 5 |
| MTR-017 with `paralegal` (role not in `access_roles`) | 0 |
| Matter counts MTR-023, MTR-031, MTR-044, NONE | 5, 7, 5, 110 (all match) |
| Read-back of VLH-MTR-017 point | Roles `corporate_counsel`, `general_counsel`; matter MTR-017; source matches manifest |
| Table chunks are whole and start with their heading path | Yes |
| Stray table fragments (`| - |` or table text outside a table chunk) | 0 |
| Doubled periods (`..`) remaining | 0 |
| `Re-certificatio n` remaining | 0 |
| `Re-certification` found in | `VLH-COM-001` |

### Read-only checks (Qdrant HTTP API)

These checks change no data. Use them to re-check after a re-ingest.

```bash
# 1. Indexes: expect collection, access_roles, matter_id as keyword
curl -s localhost:6333/collections/counselbot_documents | python3 -m json.tool | grep -A3 payload_schema

# 2. Matter counts: expect MTR-017 = 5, MTR-023 = 5, MTR-031 = 7, MTR-044 = 5, NONE = 110
curl -s -X POST localhost:6333/collections/counselbot_documents/points/count \
  -H "Content-Type: application/json" \
  -d '{"filter":{"must":[{"key":"matter_id","match":{"value":"MTR-017"}}]},"exact":true}'

# 3. Role AND matter: expect 5 for corporate_counsel, 0 for paralegal
curl -s -X POST localhost:6333/collections/counselbot_documents/points/count \
  -H "Content-Type: application/json" \
  -d '{"filter":{"must":[{"key":"matter_id","match":{"value":"MTR-017"}},{"key":"access_roles","match":{"value":"corporate_counsel"}}]},"exact":true}'

# 4. Read back one point and compare with the manifest
curl -s -X POST localhost:6333/collections/counselbot_documents/points/scroll \
  -H "Content-Type: application/json" \
  -d '{"filter":{"must":[{"key":"doc_id","match":{"value":"VLH-MTR-017"}}]},"limit":1,"with_payload":true,"with_vector":false}'

# 5. Tables are whole: read the table chunks for a broken "| - |" header or a mid-row fragment
curl -s -X POST localhost:6333/collections/counselbot_documents/points/scroll \
  -H "Content-Type: application/json" \
  -d '{"filter":{"must":[{"key":"chunk_type","match":{"value":"table"}}]},"limit":100,"with_payload":true,"with_vector":false}' \
  | python3 -m json.tool | grep '"text"'

# 6. Fragment search across all points: expect 0 for stray table rows
curl -s -X POST localhost:6333/collections/counselbot_documents/points/scroll \
  -H "Content-Type: application/json" \
  -d '{"limit":200,"with_payload":true,"with_vector":false}' \
  | python3 -c "
import sys, json
points = json.load(sys.stdin)['result']['points']
print('points scanned:', len(points))
for needle in ['..', 'Re-certificatio n']:
    hits = [p['payload']['doc_id'] for p in points if needle in p['payload']['text']]
    print(repr(needle), 'found in', len(hits), 'chunks', hits)
"
```

Check 6 only scans the first 200 points. The collection has 132, so one call covers everything.

## Commands

```bash
# Start Qdrant
docker start qdrant
# or, first time:
docker run -d --name qdrant -p 6333:6333 qdrant/qdrant

# Run ingestion (from backend/)
cd backend
uv run python ingest.py

# Optional: custom Qdrant URL
QDRANT_URL=http://localhost:6333 uv run python ingest.py
```

The run prints each document's chunk count, then a summary. It exits with status 1 if any document failed.

## Ingestion state (planned, not built)

The current run rebuilds everything. The planned change skips documents that haven't changed.

- **File:** `backend/data/ingest_state.json`, git-ignored. A JSON file is simpler than storing state in Qdrant.
- **Per document:** `doc_id`, SHA-256 of the PDF bytes, a hash of the chunking settings (tokenizer, max tokens, embedder name), chunk count, timestamp.

**Each run:**
1. Compute the current hashes for each document.
2. If the file and settings hashes match the stored entry, and the document's points exist in Qdrant, skip it.
3. Otherwise, delete that document's points by `doc_id`, re-ingest it, and update its entry.
4. Create the collection only if it's missing. `--full` clears the state and rebuilds everything.

**Checks once built:**
- After the first run, each document's point count matches its chunk count in the state file, and the total matches the logged sum.
- A second run with no changes skips all 19 documents.
- Changing one PDF, or one setting such as max tokens, reprocesses only the affected documents.

Status: not started. Waiting for go-ahead.

## Known limitations

- **Full rebuild each run.** Every run re-chunks and re-embeds all documents. See Ingestion state above.
- **Table checks use payload labels.** A table stored as plain text would not be caught by the `chunk_type` check, so the fragment search (check 6) is also needed.
- **No page numbers in the payload.** Citations use `doc_id` and `section_title`.

## Next: Phase 3

Hybrid retrieval: filtered dense and sparse prefetch, fused with RRF in one Qdrant query, then cross-encoder reranking from the top 10 to the top 3.

Phase 2 left one item for Phase 3: the query-time access filter. The data-level role AND matter checks above pass, but Phase 3 must show the same results through the real query. Planned tests: Falcon as `para.sneha` (no MTR-017 chunks) and as `adv.rao` (MTR-017 chunks returned).
