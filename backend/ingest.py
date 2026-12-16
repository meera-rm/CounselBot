#!/usr/bin/env python3
"""Phase 2: ingest the Veridian dataset into Qdrant.

Each chunk becomes one Qdrant point with two vectors:
  - "dense":  BAAI/bge-small-en-v1.5 (384 dims, 512-token input)
  - "sparse": Qdrant/bm25 (keyword search, IDF-weighted)
Metadata comes from manifest.json. Re-running is safe: the collection is
rebuilt and point IDs are derived from doc_id and chunk index.
"""

import json
import logging
import os
import re
import uuid
from pathlib import Path

from docling.document_converter import DocumentConverter
from docling_core.transforms.chunker.hybrid_chunker import HybridChunker
from docling_core.transforms.chunker.tokenizer.huggingface import HuggingFaceTokenizer
from fastembed import SparseTextEmbedding, TextEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    Modifier,
    PayloadSchemaType,
    PointStruct,
    SparseVector,
    SparseVectorParams,
    VectorParams,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("ingest")

BACKEND_DIR = Path(__file__).resolve().parent
DATASET_DIR = BACKEND_DIR.parent / "veridian_legal_dataset"
MANIFEST_PATH = DATASET_DIR / "manifest.json"

COLLECTION = "counselbot_documents"
DENSE_MODEL = "BAAI/bge-small-en-v1.5"
SPARSE_MODEL = "Qdrant/bm25"
DENSE_SIZE = 384
MAX_TOKENS = 512
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")


def create_collection(client: QdrantClient) -> None:
    if client.collection_exists(COLLECTION):
        client.delete_collection(COLLECTION)
    client.create_collection(
        collection_name=COLLECTION,
        vectors_config={"dense": VectorParams(size=DENSE_SIZE, distance=Distance.COSINE)},
        sparse_vectors_config={"sparse": SparseVectorParams(modifier=Modifier.IDF)},
    )
    for field in ("collection", "access_roles", "matter_id"):
        client.create_payload_index(
            collection_name=COLLECTION,
            field_name=field,
            field_schema=PayloadSchemaType.KEYWORD,
        )
    log.info("Created collection %s with payload indexes", COLLECTION)


# Known split words from PDF line breaks. Add an entry only after seeing the break in chunk output.
SPLIT_WORD_FIXES = {
    "Re-certificatio n": "Re-certification",
}


def clean_text(text: str, doc_id: str) -> str:
    """Fix punctuation runs and known PDF split words. Logs every change."""
    cleaned = re.sub(r"\.{2,}", ".", text)
    for broken, fixed in SPLIT_WORD_FIXES.items():
        if broken in cleaned:
            log.info("%s: fixed split word %r -> %r", doc_id, broken, fixed)
            cleaned = cleaned.replace(broken, fixed)
    return cleaned


def chunk_type_for(labels: set[str]) -> str:
    if "table" in labels:
        return "table"
    if "code" in labels:
        return "code"
    if labels and labels <= {"section_header", "title"}:
        return "heading"
    return "text"


def chunk_document(doc, chunker: HybridChunker, doc_id: str) -> list[dict]:
    chunks = []
    for chunk in chunker.chunk(dl_doc=doc):
        headings = list(chunk.meta.headings or [])
        labels = {item.label.value for item in getattr(chunk.meta, "doc_items", [])}
        chunks.append({
            "text": clean_text(chunker.contextualize(chunk=chunk), doc_id),  # heading path + body, cleaned
            "section_title": headings[-1] if headings else "",
            "chunk_type": chunk_type_for(labels),
        })
    return chunks


def build_points(entry: dict, chunks: list[dict], dense_model, sparse_model) -> list[PointStruct]:
    texts = [c["text"] for c in chunks]
    dense_vectors = list(dense_model.embed(texts))
    sparse_vectors = list(sparse_model.embed(texts))

    points = []
    for i, (chunk, dense, sparse) in enumerate(zip(chunks, dense_vectors, sparse_vectors)):
        points.append(PointStruct(
            id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{entry['doc_id']}:{i}")),
            vector={
                "dense": dense.tolist(),
                "sparse": SparseVector(
                    indices=sparse.indices.tolist(),
                    values=sparse.values.tolist(),
                ),
            },
            payload={
                "text": chunk["text"],
                "source_document": entry["source_document"],
                "collection": entry["collection"],
                "access_roles": entry["access_roles"],
                "matter_id": entry["matter_id"],
                "section_title": chunk["section_title"],
                "chunk_type": chunk["chunk_type"],
                "doc_id": entry["doc_id"],
                "chunk_index": i,
                "format": entry["format"],
            },
        ))
    return points


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text())
    log.info("Loaded %d documents from manifest", len(manifest))

    converter = DocumentConverter()
    tokenizer = HuggingFaceTokenizer.from_pretrained(model_name=DENSE_MODEL, max_tokens=MAX_TOKENS)
    chunker = HybridChunker(tokenizer=tokenizer)
    dense_model = TextEmbedding(model_name=DENSE_MODEL)
    sparse_model = SparseTextEmbedding(model_name=SPARSE_MODEL)

    client = QdrantClient(QDRANT_URL)
    create_collection(client)

    total_points = 0
    failed: list[str] = []
    for entry in manifest:
        doc_id = entry["doc_id"]
        try:
            doc = converter.convert(DATASET_DIR / entry["path"]).document
            chunks = chunk_document(doc, chunker, doc_id)
            points = build_points(entry, chunks, dense_model, sparse_model)
            client.upsert(collection_name=COLLECTION, points=points)
            total_points += len(points)
            log.info("%s: %d chunks stored", doc_id, len(points))
        except Exception:
            log.exception("Failed to ingest %s", doc_id)
            failed.append(doc_id)

    log.info("Done: %d points stored, %d documents failed %s", total_points, len(failed), failed)
    count = client.count(collection_name=COLLECTION, exact=True).count
    log.info("Collection %s now holds %d points", COLLECTION, count)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
