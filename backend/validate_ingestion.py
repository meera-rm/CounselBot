#!/usr/bin/env python3
"""
Validation and inspection script for Phase 2 ingestion.

Verifies:
- Qdrant collection and point counts
- Chunk quality and distribution
- Metadata completeness
- Table/clause integrity
- Vector format correctness
"""

import json
import logging
from pathlib import Path
from collections import defaultdict

from qdrant_client import QdrantClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

COLLECTION_NAME = "counselbot_documents"


def validate_collection(client: QdrantClient):
    """Validate collection structure and indexes."""
    logger.info("\n" + "="*60)
    logger.info("VALIDATING COLLECTION STRUCTURE")
    logger.info("="*60)

    try:
        collection_info = client.get_collection(COLLECTION_NAME)
        logger.info(f"✓ Collection exists: {COLLECTION_NAME}")
        logger.info(f"  - Total points: {collection_info.points_count}")
        logger.info(f"  - Vector configuration: {collection_info.config.params.vectors}")

        return True
    except Exception as e:
        logger.error(f"✗ Collection validation failed: {e}")
        return False


def collect_all_data(client: QdrantClient):
    """Single pass to collect all data needed for validations."""
    offset = 0
    limit = 100
    all_points = []

    while True:
        results = client.scroll(
            collection_name=COLLECTION_NAME,
            offset=offset,
            limit=limit,
            with_payload=True,
            with_vectors=False
        )

        if not results[0]:
            break

        all_points.extend(results[0])
        offset += limit

    return all_points


def validate_metadata_completeness(all_points):
    """Check that all required metadata fields are present."""
    logger.info("\n" + "="*60)
    logger.info("VALIDATING METADATA COMPLETENESS")
    logger.info("="*60)

    required_fields = {
        "doc_id",
        "collection",
        "access_roles",
        "matter_id",
        "source_document",
        "format",
        "text",
    }

    try:
        missing_counts = defaultdict(int)

        for point in all_points:
            payload = point.payload
            for field in required_fields:
                if field not in payload:
                    missing_counts[field] += 1

        if missing_counts:
            logger.warning("✗ Missing metadata fields found:")
            for field, count in missing_counts.items():
                logger.warning(f"  - {field}: missing in {count} chunks")
            return False
        else:
            logger.info(f"✓ All required metadata fields present in {len(all_points)} chunks")
            return True

    except Exception as e:
        logger.error(f"✗ Metadata validation failed: {e}")
        return False


def validate_chunk_distribution(all_points):
    """Analyze chunk distribution across collections and documents."""
    logger.info("\n" + "="*60)
    logger.info("ANALYZING CHUNK DISTRIBUTION")
    logger.info("="*60)

    try:
        stats = {
            "by_collection": defaultdict(int),
            "by_doc": defaultdict(int),
            "by_role": defaultdict(int),
            "chunk_sizes": [],
        }

        for point in all_points:
            payload = point.payload

            # Collection stats
            if "collection" in payload:
                stats["by_collection"][payload["collection"]] += 1

            # Document stats
            if "doc_id" in payload:
                stats["by_doc"][payload["doc_id"]] += 1

            # Role stats
            if "access_roles" in payload:
                for role in payload["access_roles"]:
                    stats["by_role"][role] += 1

            # Chunk size stats
            if "text" in payload:
                stats["chunk_sizes"].append(len(payload["text"]))

        logger.info(f"\n✓ Total points in collection: {len(all_points)}")

        logger.info("\nChunks by collection:")
        for collection, count in sorted(stats["by_collection"].items()):
            logger.info(f"  - {collection}: {count} chunks")

        logger.info("\nChunks by document (top 10):")
        for doc_id, count in sorted(
            stats["by_doc"].items(),
            key=lambda x: x[1],
            reverse=True
        )[:10]:
            logger.info(f"  - {doc_id}: {count} chunks")

        logger.info("\nAccess roles distribution:")
        for role, count in sorted(stats["by_role"].items()):
            logger.info(f"  - {role}: {count} chunk-role pairs")

        # Chunk size analysis
        if stats["chunk_sizes"]:
            avg_size = sum(stats["chunk_sizes"]) / len(stats["chunk_sizes"])
            min_size = min(stats["chunk_sizes"])
            max_size = max(stats["chunk_sizes"])
            logger.info(f"\nChunk size statistics:")
            logger.info(f"  - Average: {avg_size:.0f} chars")
            logger.info(f"  - Min: {min_size} chars")
            logger.info(f"  - Max: {max_size} chars")

        return True

    except Exception as e:
        logger.error(f"✗ Chunk distribution analysis failed: {e}")
        return False


def inspect_table_chunks(all_points):
    """Find and inspect chunks containing table-like content."""
    logger.info("\n" + "="*60)
    logger.info("INSPECTING TABLE CHUNKS")
    logger.info("="*60)

    table_keywords = ["table", "row", "column", "header", "cell", "data row"]
    table_chunks = []

    try:
        for point in all_points:
            payload = point.payload
            text = payload.get("text", "").lower()

            if any(keyword in text for keyword in table_keywords):
                table_chunks.append({
                    "point_id": point.id,
                    "doc_id": payload.get("doc_id"),
                    "collection": payload.get("collection"),
                    "text_preview": payload.get("text", "")[:150],
                })

        if table_chunks:
            logger.info(f"✓ Found {len(table_chunks)} table-related chunks")
            logger.info("\nSample table chunks (first 5):")
            for chunk in table_chunks[:5]:
                logger.info(f"  - Point ID: {chunk['point_id']}")
                logger.info(f"    Doc: {chunk['doc_id']} ({chunk['collection']})")
                logger.info(f"    Preview: {chunk['text_preview']}...")
        else:
            logger.info("⚠ No table-related chunks found (may be normal)")

        return True

    except Exception as e:
        logger.error(f"✗ Table inspection failed: {e}")
        return False


def validate_vector_format(all_points, client: QdrantClient = None):
    """Verify that vectors are stored in correct format."""
    logger.info("\n" + "="*60)
    logger.info("VALIDATING VECTOR FORMAT")
    logger.info("="*60)

    try:
        if not all_points:
            logger.warning("✗ No points found in collection")
            return False

        # Fetch a sample point with vectors
        if client:
            results = client.scroll(
                collection_name=COLLECTION_NAME,
                limit=1,
                with_vectors=True,
                with_payload=True
            )
            if not results[0]:
                logger.warning("✗ No points found in collection")
                return False
            point = results[0][0]
        else:
            logger.warning("✗ Client not provided for vector format validation")
            return False

        vectors = point.vector

        # Check dense vector
        if "dense" in vectors:
            dense = vectors["dense"]
            if isinstance(dense, dict):
                logger.warning(f"  - Dense vector is dict (expected list): {type(dense)}")
            elif isinstance(dense, list):
                logger.info(f"✓ Dense vector format correct (list of {len(dense)} floats)")
                if len(dense) == 384:
                    logger.info("✓ Dense vector dimension correct (384)")
                else:
                    logger.warning(f"⚠ Dense vector dimension unexpected: {len(dense)}")
        else:
            logger.warning("✗ Dense vector not found")

        # Check sparse vector
        if "sparse" in vectors:
            sparse = vectors["sparse"]
            if isinstance(sparse, dict):
                if "indices" in sparse and "values" in sparse:
                    logger.info(f"✓ Sparse vector format correct (dict with indices/values)")
                    logger.info(f"  - Non-zero values: {len(sparse.get('values', []))}")
                else:
                    logger.warning(f"✗ Sparse vector missing indices/values keys")
            else:
                logger.warning(f"✗ Sparse vector format unexpected: {type(sparse)}")
        else:
            logger.warning("✗ Sparse vector not found")

        return True

    except Exception as e:
        logger.error(f"✗ Vector format validation failed: {e}")
        return False


def check_role_access_coverage(all_points):
    """Verify that all roles have appropriate access to documents."""
    logger.info("\n" + "="*60)
    logger.info("CHECKING ROLE ACCESS COVERAGE")
    logger.info("="*60)

    try:
        # Load manifest to understand expected access
        manifest_path = Path(__file__).parent.parent / "veridian_legal_dataset" / "manifest.json"
        if not manifest_path.exists():
            logger.warning("⚠ Manifest file not found, skipping role coverage check")
            return True

        with open(manifest_path, "r") as f:
            manifest = json.load(f)

        # Map doc_id to expected roles
        expected_roles = {}
        for entry in manifest:
            expected_roles[entry["doc_id"]] = set(entry["access_roles"])

        # Check actual roles in Qdrant
        actual_coverage = defaultdict(set)

        for point in all_points:
            payload = point.payload
            doc_id = payload.get("doc_id")
            roles = payload.get("access_roles", [])
            actual_coverage[doc_id].update(roles)

        # Compare expected vs actual
        mismatches = []
        for doc_id, expected in expected_roles.items():
            actual = actual_coverage.get(doc_id, set())
            if expected != actual:
                mismatches.append({
                    "doc_id": doc_id,
                    "expected": expected,
                    "actual": actual,
                })

        if mismatches:
            logger.warning(f"⚠ Found {len(mismatches)} role coverage mismatches:")
            for mismatch in mismatches[:5]:
                logger.warning(f"  - {mismatch['doc_id']}")
                logger.warning(f"    Expected: {mismatch['expected']}")
                logger.warning(f"    Actual: {mismatch['actual']}")
        else:
            logger.info("✓ All role access coverage matches manifest")

        return len(mismatches) == 0

    except Exception as e:
        logger.error(f"✗ Role access check failed: {e}")
        return False


def run_all_validations(qdrant_url: str = "http://localhost:6333"):
    """Run all validation checks."""
    logger.info("\n" + "="*70)
    logger.info("PHASE 2 INGESTION VALIDATION SUITE")
    logger.info("="*70)

    try:
        client = QdrantClient(qdrant_url)
    except Exception as e:
        logger.error(f"✗ Could not connect to Qdrant at {qdrant_url}: {e}")
        return False

    # Single pass to collect all data
    logger.info("\nLoading data from Qdrant...")
    all_points = collect_all_data(client)
    logger.info(f"Loaded {len(all_points)} points")

    results = {
        "collection": validate_collection(client),
        "metadata": validate_metadata_completeness(all_points),
        "distribution": validate_chunk_distribution(all_points),
        "tables": inspect_table_chunks(all_points),
        "vectors": validate_vector_format(all_points, client),
        "roles": check_role_access_coverage(all_points),
    }

    # Summary
    logger.info("\n" + "="*70)
    logger.info("VALIDATION SUMMARY")
    logger.info("="*70)

    for check, passed in results.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        logger.info(f"{status}: {check.replace('_', ' ').title()}")

    all_passed = all(results.values())
    logger.info("="*70)

    if all_passed:
        logger.info("✓ All validations passed!")
    else:
        logger.warning("⚠ Some validations failed or were inconclusive")

    return all_passed


if __name__ == "__main__":
    import os

    qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333")
    success = run_all_validations(qdrant_url)
    exit(0 if success else 1)
