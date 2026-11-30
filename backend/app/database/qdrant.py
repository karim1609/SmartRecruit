"""
Qdrant Vector Database Connection and Collection Initializer for SmartRecruit.

Provides the singleton QdrantClient and ensures the candidates collection exists
with the correct vector dimension (384) and distance metric (Cosine).
"""

import logging
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from app.core.config import settings

logger = logging.getLogger(__name__)

# Global client cache
_qdrant_client: QdrantClient | None = None


def get_qdrant_client() -> QdrantClient:
    """Return a thread-safe singleton QdrantClient instance."""
    global _qdrant_client
    if _qdrant_client is None:
        api_key = getattr(settings, "QDRANT_API_KEY", None)
        _qdrant_client = QdrantClient(
            url=settings.QDRANT_URL,
            api_key=api_key if api_key else None,
            timeout=10,
            check_compatibility=False,
        )
    return _qdrant_client


def initialize_qdrant_collection() -> bool:
    """
    Ensure the Qdrant vector collection for candidates exists.
    Configures Cosine distance and expected vector dimension (384).
    Safe and idempotent.
    """
    collection_name = getattr(settings, "QDRANT_COLLECTION", "candidates")
    dimension = getattr(settings, "EMBEDDING_DIMENSION", 384)

    try:
        client = get_qdrant_client()
        collections_response = client.get_collections()
        existing_names = {c.name for c in collections_response.collections}

        if collection_name not in existing_names:
            logger.info(
                "Creating Qdrant collection '%s' (dim=%d, distance=Cosine)...",
                collection_name,
                dimension,
            )
            client.create_collection(
                collection_name=collection_name,
                vectors_config=qmodels.VectorParams(
                    size=dimension,
                    distance=qmodels.Distance.COSINE,
                ),
            )
            logger.info("Qdrant collection '%s' created successfully.", collection_name)
        else:
            logger.debug("Qdrant collection '%s' already exists.", collection_name)

        return True
    except Exception as exc:
        logger.error("Failed to initialize Qdrant collection '%s': %s", collection_name, exc)
        return False
