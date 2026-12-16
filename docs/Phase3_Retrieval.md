# Phase 3: Hybrid Retrieval and Reranking

## Goal

Answer a question using only the chunks the user may see. Retrieval must apply the access rule inside the search itself, not only to the results afterwards.

## Pipeline

```
question
  → access_filter(user)            (role, collection, matter; built from the token)
  → dense prefetch  (bge-small-en-v1.5, filtered, limit 10)
  → sparse prefetch (Qdrant/bm25, filtered, limit 10)
  → RRF fusion (one query_points call, query_filter also applied, limit 10)
  → cross-encoder rerank (Xenova/ms-marco-MiniLM-L-6-v2 via fastembed, top 10 → top 3)
  → relevance floor (drop chunks scoring below RELEVANCE_MIN_SCORE = -10.0)
  → top 3 returned to the caller, or no_accessible_results if none remain
```

## Design decisions

- **Filter in every branch.** The filter is applied to both prefetch branches and to the fused query. A chunk the user can't see never reaches the fusion step.
- **Filter built from the user, not the request.** `access_filter(user)` mirrors `is_visible()` in `app/access_control.py`:
  - `collection` must be one the role may read (`COLLECTION_ROLES`).
  - `access_roles` must contain the role.
  - `matter_id` must be `NONE` or one of the user's matters. Users with `*` skip this clause.
- **RRF in Qdrant, not in Python.** One `query_points` call fuses the branches, so the fused list is the one that gets filtered.
- **Reranker from fastembed.** It keeps one embedding library (no PyTorch). The model is an ONNX conversion of the MiniLM-L-6 cross-encoder from Session 5. Scores can differ slightly from the original, which doesn't affect ranking for this use.
- **Top 3 only.** Only the three highest-scoring chunks go to the LLM. This keeps the prompt small and the citations precise.
- **Relevance floor, set loosely.** Chunks scoring below `RELEVANCE_MIN_SCORE = -10.0` are dropped before they reach the LLM. The score depends only on the question and the chunk's text, not on the user. Measured values:
  - Relevant answers: the top chunk scored from 0.1 to 4.8.
  - Matter-walled or unrelated questions: the top chunk scored from -8.4 to -11.0.
  - A relevant chunk can score as low as -8.3, so a tighter floor (we tried -5.0) dropped the chunk that answers the Falcon terms question for `adv.rao`. The floor is therefore kept loose, and the LLM makes the final relevance call. A reply of the neutral sentence is returned as `no_accessible_results` by `/chat`.
- **Neutral no-results status.** When no chunk passes the filter, the caller gets `{"status": "no_accessible_results", "results": []}`. A blocked matter and a missing matter look the same, so the response doesn't reveal that a matter exists.

## Code

- `backend/app/retrieval.py`: `access_filter`, `hybrid_candidates`, `rerank`, `search`.
- `backend/tests/test_retrieval.py`: tests for every returned chunk's visibility, for the Falcon cases, and for the neutral status.

Reused from the notebooks:
- Filter syntax (Session 3, `qdrant_filterops.ipynb`, cells 17 and 19).
- Scoring loop (Session 5, `advanced_rag.ipynb`, cell 40).

## Logging

- Each RRF result logs its rank, document ID, chunk index, and fused score.
- Each reranked result logs its rank, score, document ID, and chunk index.
- Logs never include the question text.

## Verification

| Check | Result |
|---|---|
| Every returned chunk passes `is_visible()` for 7 users × 4 questions | Pass |
| `para.sneha` gets no MTR-017 chunks | Pass |
| `adv.rao` gets MTR-017 chunks for a Falcon question | Pass |
| `adv.nair` gets no MTR-017 chunks | Pass |
| No-results branch returns the neutral status (forced empty candidate list) | Pass |
| Chunks below the floor are dropped; the rest are kept in order | Pass |
| All chunks below the floor return the neutral status | Pass |
| Full `test_retrieval.py` run after the floor was added (34 tests) | Pass |

## Sample run

`adv.rao` (corporate_counsel, MTR-017), question: "What is the notice period for termination?"

| Score | Document | Section |
|---|---|---|
| 3.612 | VLH-CON-002 | 6. Termination |
| 0.275 | VLH-CON-001 | 5. Prohibited Clauses |
| -2.353 | VLH-CON-002 | 5. Term and Renewal |

The status is `answered`, and all three chunks are from the contracts collection, which this user can read. The top result is the right section. Negative scores are normal for this cross-encoder; only the ordering matters.

## Open items

- **Floor calibration:** the floor is based on a small set of questions. Recheck it when the dataset or the reranker changes.

## Commands

Run the retrieval tests (from the project root):

```bash
uv run pytest backend/tests/test_retrieval.py -v
```

Print reranker scores for a user and a set of questions. This is how the relevance floor was measured. Save it as a script in `/tmp` so the shell doesn't mangle the quotes:

```bash
cat > /tmp/scores.py <<'EOF'
import os, sys
sys.path.insert(0, os.getcwd())
from app.retrieval import search
from app.access_control import User

user = User("adv.nair", "corporate_counsel", frozenset({"MTR-031"}))
questions = [
    "Which teams are in the legal department and what are their responsibilities?",
    "What are the Project Falcon transaction terms?",
    "What does Clause 12.1 say?",
    "How quickly must a vendor tell us about a data leak?",
    "What is the status of the Meridian arbitration?",
    "What is the recipe for chocolate cake?",
]
for q in questions:
    print("\nQ:", q)
    for r in search(user, q)["results"]:
        print(round(r["score"], 3), r["source_document"], "|", r["section_title"])
EOF
uv run python /tmp/scores.py
```

Run it from `backend/`. To see the unfiltered top three (the cut-off removed), call `rerank` directly with `hybrid_candidates` instead of `search`.

Qdrant must be running with the ingested collection. The first run downloads the reranker model.
