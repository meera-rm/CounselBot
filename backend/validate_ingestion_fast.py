#!/usr/bin/env python3
"""Quick validation of Phase 2 ingestion."""

import logging
from qdrant_client import QdrantClient

logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

COLLECTION_NAME = "counselbot_documents"

def run_fast_validation(qdrant_url: str = "http://localhost:6333"):
    """Quick validation - essentials only."""
    logger.info("\n" + "="*60)
    logger.info("QUICK VALIDATION")
    logger.info("="*60)

    try:
        client = QdrantClient(qdrant_url)
    except Exception as e:
        logger.error(f"✗ Could not connect to Qdrant: {e}")
        return False

    # Check collection exists
    try:
        info = client.get_collection(COLLECTION_NAME)
        total_points = info.points_count
        logger.info(f"✓ Collection '{COLLECTION_NAME}' exists")
        logger.info(f"✓ Total chunks: {total_points}")
    except Exception as e:
        logger.error(f"✗ Collection check failed: {e}")
        return False

    # Sample a chunk
    try:
        results = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=1,
            with_payload=True
        )

        if not results[0]:
            logger.error("✗ No chunks found")
            return False

        chunk = results[0][0].payload
        logger.info(f"✓ Sample chunk retrieved")
        logger.info(f"  - doc_id: {chunk.get('doc_id')}")
        logger.info(f"  - collection: {chunk.get('collection')}")
        logger.info(f"  - access_roles: {chunk.get('access_roles')}")
        logger.info(f"  - text length: {len(chunk.get('text', ''))}")

    except Exception as e:
        logger.error(f"✗ Sample chunk check failed: {e}")
        return False

    logger.info("\n" + "="*60)
    logger.info("✓ VALIDATION PASSED")
    logger.info("="*60)
    return True

if __name__ == "__main__":
    import os
    qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333")
    success = run_fast_validation(qdrant_url)
    exit(0 if success else 1)
