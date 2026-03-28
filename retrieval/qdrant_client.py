import logging
from typing import Optional
from qdrant_client import QdrantClient
from app.config import QDRANT_HOST, QDRANT_PORT, QDRANT_USE_MEMORY, QDRANT_PATH

logger = logging.getLogger(__name__)

_client: Optional[QdrantClient] = None

def get_client() -> QdrantClient:
    global _client
    if _client is None:
        if QDRANT_USE_MEMORY:
            logger.info("Using Qdrant in-memory client")
            _client = QdrantClient(":memory:")
        elif QDRANT_PATH:
            logger.info(f"Using Qdrant persistent client at {QDRANT_PATH}")
            _client = QdrantClient(path=QDRANT_PATH)
        else:
            logger.info(f"Connecting to Qdrant at {QDRANT_HOST}:{QDRANT_PORT}")
            _client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
    return _client
