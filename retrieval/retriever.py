"""
qdrant_store.py — Qdrant vector store client with RBAC-enforced retrieval.
Uses in-memory Qdrant by default; can switch to Docker via QDRANT_USE_MEMORY=false.
"""
import logging
from typing import Optional
from dataclasses import asdict

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, FilterSelector

from app.config import (
    QDRANT_COLLECTION, EMBEDDING_DIM, TOP_K_RESULTS, SCORE_THRESHOLD,
)
from retrieval.qdrant_client import get_client
from retrieval.rbac_filter import get_rbac_filter

logger = logging.getLogger(__name__)

# Client is now in qdrant_client.py


def ensure_collection(client: Optional[QdrantClient] = None) -> None:
    """Create the Qdrant collection if it doesn't exist."""
    client = client or get_client()
    existing = [c.name for c in client.get_collections().collections]
    if QDRANT_COLLECTION not in existing:
        client.create_collection(
            collection_name=QDRANT_COLLECTION,
            vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
        )
        logger.info(f"Created Qdrant collection '{QDRANT_COLLECTION}'")
    else:
        logger.info(f"Qdrant collection '{QDRANT_COLLECTION}' already exists")


def upsert_chunks(chunks_with_vectors: list[tuple]) -> None:
    """
    Upsert chunks into Qdrant.
    Each element of chunks_with_vectors is (Chunk, vector: list[float]).
    """
    client = get_client()
    points = []
    for chunk, vector in chunks_with_vectors:
        payload = {
            "chunk_id": chunk.chunk_id,
            "parent_chunk_id": chunk.parent_chunk_id,
            "content": chunk.content,
            "chunk_type": chunk.chunk_type,
            "is_parent": chunk.is_parent,
            "source_document": chunk.source_document,
            "collection": chunk.collection,
            "access_roles": chunk.access_roles,
            "section_title": chunk.section_title,
            "page_number": chunk.page_number,
            "level": chunk.level,
        }
        points.append(PointStruct(id=chunk.chunk_id, vector=vector, payload=payload))

    if points:
        client.upsert(collection_name=QDRANT_COLLECTION, points=points)
        logger.info(f"Upserted {len(points)} points into Qdrant")


def similarity_search(
    query_vector: list[float],
    role: str,
    allowed_collections: list[str],
    top_k: int = TOP_K_RESULTS,
    score_threshold: float = SCORE_THRESHOLD,
) -> list[dict]:
    """
    RBAC-enforced similarity search.
    Applies a Qdrant metadata filter so restricted chunks are NEVER returned.
    """
    client = get_client()
    
    # Build RBAC filter
    rbac_filter = get_rbac_filter(allowed_collections)
    try:
        results = client.query(
            collection_name=QDRANT_COLLECTION,
            query_filter=rbac_filter,
            query_vector=query_vector,
            limit=top_k,
            score_threshold=score_threshold,
            with_payload=True,
        )
    except Exception as e:
        logger.error(f"Retrieval failed with 'query': {e}. Falling back to 'search' if possible.")
        # Final fallback attempt
        results = client.search(
            collection_name=QDRANT_COLLECTION,
            query_vector=query_vector,
            query_filter=rbac_filter,
            limit=top_k,
            score_threshold=score_threshold,
            with_payload=True,
        )

    return [
        {
            "score": getattr(r, "score", 0),
            "content": getattr(r, "payload", {}).get("content", ""),
            "source_document": getattr(r, "payload", {}).get("source_document", ""),
            "collection": getattr(r, "payload", {}).get("collection", ""),
            "section_title": getattr(r, "payload", {}).get("section_title", ""),
            "page_number": getattr(r, "payload", {}).get("page_number", 1),
            "chunk_type": getattr(r, "payload", {}).get("chunk_type", "text"),
            "chunk_id": getattr(r, "payload", {}).get("chunk_id", ""),
            "parent_chunk_id": getattr(r, "payload", {}).get("parent_chunk_id"),
        }
        for r in results
    ]


def delete_by_source(source_document: str) -> int:
    """Delete all chunks from a specific source document."""
    client = get_client()
    rbac_filter = get_rbac_filter([source_document]) # Reusing filter logic for source
    
    result = client.delete(
        collection_name=QDRANT_COLLECTION,
        points_selector=rbac_filter, # Qdrant delete takes a Filter as selector
    )
    logger.info(f"Deleted chunks for source_document='{source_document}'")
    return getattr(result, "deleted", 0)


def get_collection_stats() -> dict:
    """Return basic stats about the vector collection."""
    client = get_client()
    info = client.get_collection(QDRANT_COLLECTION)
    return {
        "vectors_count": info.vectors_count,
        "points_count": info.points_count,
        "status": str(info.status),
    }
