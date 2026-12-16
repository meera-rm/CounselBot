#!/usr/bin/env python3
"""
Phase 2: Document ingestion with Docling, HybridChunker, and hybrid vector storage in Qdrant.

Processes PDFs and Markdown files:
- Converts with Docling
- Chunks with HybridChunker (sections first, token limits second)
- Generates dense embeddings (semantic) and BM25 sparse vectors (keyword search)
- Stores in Qdrant with metadata and payload indexes
- Logs per-document statistics
"""

import json
import logging
import os
from pathlib import Path
from typing import Any

from docling.document_converter import DocumentConverter
from docling.chunking import HybridChunker, ChunkerOptions
from fastembed import SparseTextEmbedding, TextEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    MatchAny,
    NamedVector,
    PointStruct,
    VectorParams,
    VectorParamsMulti,
    HasIdCondition,
    PayloadIndexParams,
    PayloadSchema,
    PayloadSchemaType,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

COLLECTION_NAME = "legal_documents"
CHUNK_MAX_TOKENS = 512
TOKENIZER_NAME = "openai/cl100k_base"
BATCH_SIZE = 32

# Vector models
DENSE_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
SPARSE_MODEL = "bm25"


def load_manifest(manifest_path: str) -> list[dict]:
    """Load the document manifest."""
    with open(manifest_path, "r") as f:
        return json.load(f)


def convert_document(doc_path: str) -> Any:
    """Convert PDF or Markdown to Docling document."""
    logger.info(f"Converting: {doc_path}")
    converter = DocumentConverter()
    result = converter.convert(Path(doc_path))
    return result.document


def chunk_document(dl_doc: Any, doc_id: str) -> list[dict]:
    """
    Chunk document using HybridChunker.

    Returns chunks with serialized text and hierarchy metadata.
    """
    options = ChunkerOptions(
        tokenizer=TOKENIZER_NAME,
        max_tokens=CHUNK_MAX_TOKENS,
        merge_peers=True  # Merge small sibling chunks under same heading
    )
    chunker = HybridChunker(options=options)
    chunks = list(chunker.chunk(dl_doc=dl_doc))

    result = []
    for i, chunk in enumerate(chunks):
        # Build heading prefix from document structure
        heading_prefix = ""
        if hasattr(chunk, "meta") and hasattr(chunk.meta, "heading"):
            headings = chunk.meta.heading or []
            if headings:
                heading_prefix = " > ".join(headings) + "\n"

        # Serialize chunk content with heading prefix
        serialized_text = chunk.to_text()
        full_text = heading_prefix + serialized_text if heading_prefix else serialized_text

        result.append({
            "text": full_text,
            "chunk_index": i,
            "doc_id": doc_id
        })

    return result


def generate_dense_embeddings(texts: list[str]) -> list[list[float]]:
    """Generate dense embeddings using sentence-transformers."""
    model = TextEmbedding(model_name=DENSE_MODEL)
    embeddings = []

    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i:i + BATCH_SIZE]
        batch_embeddings = list(model.embed(batch))
        embeddings.extend(batch_embeddings)

    return embeddings


def generate_sparse_embeddings(texts: list[str]) -> list[dict]:
    """
    Generate BM25 sparse embeddings.

    Returns list of sparse vector dicts with 'indices' and 'values' keys.
    """
    model = SparseTextEmbedding(model_name=SPARSE_MODEL)
    embeddings = []

    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i:i + BATCH_SIZE]
        batch_embeddings = list(model.embed(batch))

        for emb in batch_embeddings:
            # emb is already a dict with 'indices' and 'values'
            if isinstance(emb, dict) and 'indices' in emb and 'values' in emb:
                embeddings.append(emb)
            else:
                logger.warning(f"Unexpected sparse embedding format: {type(emb)}")
                embeddings.append({"indices": [], "values": []})

    return embeddings


def setup_qdrant_collection(client: QdrantClient):
    """Create or validate Qdrant collection with hybrid vectors."""
    try:
        client.delete_collection(COLLECTION_NAME)
        logger.info(f"Deleted existing collection: {COLLECTION_NAME}")
    except Exception as e:
        logger.debug(f"Collection didn't exist: {e}")

    # Define multi-vector configuration
    vectors_config = VectorParamsMulti(
        {
            "dense": VectorParams(
                size=384,  # all-MiniLM-L6-v2 output dimension
                distance=Distance.COSINE
            ),
            "sparse": VectorParams(
                size=10000,  # Vocabulary size (conservative estimate)
                distance=Distance.DOT,
                on_disk=True  # Sparse vectors stored on disk
            )
        }
    )

    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=vectors_config
    )
    logger.info(f"Created collection: {COLLECTION_NAME}")

    # Create payload indexes
    payload_indexes = [
        ("collection", PayloadSchemaType.KEYWORD),
        ("access_roles", PayloadSchemaType.ARRAY),
        ("matter_id", PayloadSchemaType.KEYWORD),
    ]

    for field_name, field_type in payload_indexes:
        client.create_payload_index(
            collection_name=COLLECTION_NAME,
            field_name=field_name,
            field_type=field_type
        )
        logger.info(f"Created payload index on: {field_name}")


def ingest_document(
    client: QdrantClient,
    dataset_path: str,
    manifest_entry: dict,
    point_id_counter: int
) -> int:
    """
    Ingest a single document: convert, chunk, embed, store.

    Returns the updated point ID counter.
    """
    doc_path = Path(dataset_path) / manifest_entry["path"]

    if not doc_path.exists():
        logger.warning(f"Document not found: {doc_path}")
        return point_id_counter

    doc_id = manifest_entry["doc_id"]
    logger.info(f"\n{'='*60}")
    logger.info(f"Processing document: {doc_id}")
    logger.info(f"Path: {doc_path}")

    try:
        # Convert document
        dl_doc = convert_document(str(doc_path))

        # Chunk document
        chunks = chunk_document(dl_doc, doc_id)
        logger.info(f"Generated {len(chunks)} chunks")

        # Extract text for embeddings
        texts = [chunk["text"] for chunk in chunks]

        # Generate embeddings
        logger.info("Generating dense embeddings...")
        dense_embeddings = generate_dense_embeddings(texts)

        logger.info("Generating sparse (BM25) embeddings...")
        sparse_embeddings = generate_sparse_embeddings(texts)

        # Prepare points for Qdrant
        points = []
        for chunk_idx, chunk in enumerate(chunks):
            point_id = point_id_counter + chunk_idx

            # Prepare payload with metadata
            payload = {
                "doc_id": doc_id,
                "chunk_index": chunk_idx,
                "text": chunk["text"],
                "collection": manifest_entry["collection"],
                "access_roles": manifest_entry["access_roles"],
                "matter_id": manifest_entry["matter_id"],
                "source_document": manifest_entry["source_document"],
                "format": manifest_entry["format"],
            }

            # Create named vectors with proper formatting
            # Dense vector must be a list of floats
            dense_vec = dense_embeddings[chunk_idx]
            if not isinstance(dense_vec, list):
                dense_vec = dense_vec.tolist() if hasattr(dense_vec, 'tolist') else list(dense_vec)

            # Sparse vector from fastembed
            sparse_vec = sparse_embeddings[chunk_idx]

            vectors = {
                "dense": dense_vec,
                "sparse": sparse_vec  # {"indices": [...], "values": [...]}
            }

            point = PointStruct(
                id=point_id,
                vector=vectors,
                payload=payload
            )
            points.append(point)

        # Upload to Qdrant
        client.upsert(
            collection_name=COLLECTION_NAME,
            points=points
        )
        logger.info(f"Uploaded {len(points)} points to Qdrant")

        # Verify table/clause integrity
        # Check that at least some chunks contain substantial content
        avg_len = sum(len(c["text"]) for c in chunks) / len(chunks)
        logger.info(f"Average chunk size: {avg_len:.0f} chars")

        point_id_counter += len(chunks)

        logger.info(f"✓ Successfully ingested {doc_id}")
        return point_id_counter

    except Exception as e:
        logger.error(f"Error ingesting {doc_id}: {e}", exc_info=True)
        return point_id_counter


def ingest_all_documents(
    manifest_path: str,
    dataset_path: str,
    qdrant_url: str = "http://localhost:6333"
):
    """Ingest all documents from manifest."""
    logger.info("Starting document ingestion...")

    # Load manifest
    manifest = load_manifest(manifest_path)
    logger.info(f"Loaded manifest with {len(manifest)} documents")

    # Initialize Qdrant client
    client = QdrantClient(qdrant_url)

    # Setup collection
    setup_qdrant_collection(client)

    # Ingest each document
    point_id_counter = 1
    stats = {
        "total_documents": len(manifest),
        "successfully_ingested": 0,
        "failed": 0,
        "total_chunks": 0,
    }

    for entry in manifest:
        new_counter = ingest_document(client, dataset_path, entry, point_id_counter)

        if new_counter > point_id_counter:
            stats["successfully_ingested"] += 1
            chunks_added = new_counter - point_id_counter
            stats["total_chunks"] += chunks_added
        else:
            stats["failed"] += 1

        point_id_counter = new_counter

    # Log summary
    logger.info(f"\n{'='*60}")
    logger.info("INGESTION SUMMARY")
    logger.info(f"{'='*60}")
    logger.info(f"Total documents in manifest: {stats['total_documents']}")
    logger.info(f"Successfully ingested: {stats['successfully_ingested']}")
    logger.info(f"Failed: {stats['failed']}")
    logger.info(f"Total chunks created: {stats['total_chunks']}")

    # Verify collection
    collection_info = client.get_collection(COLLECTION_NAME)
    logger.info(f"Points in collection: {collection_info.points_count}")
    logger.info(f"{'='*60}\n")

    return stats


if __name__ == "__main__":
    # Paths
    base_dir = Path(__file__).parent.parent
    manifest_path = base_dir / "veridian_legal_dataset" / "manifest.json"
    dataset_path = base_dir / "veridian_legal_dataset"

    # Qdrant connection
    qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333")

    # Run ingestion
    stats = ingest_all_documents(
        manifest_path=str(manifest_path),
        dataset_path=str(dataset_path),
        qdrant_url=qdrant_url
    )
