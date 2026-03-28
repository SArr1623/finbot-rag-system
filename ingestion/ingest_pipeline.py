"""
ingest.py — Orchestrates full ingestion pipeline:
  data/  →  Docling parser  →  Chunker  →  Embedder  →  Qdrant

Run standalone:  python -m ingestion.ingest
"""
import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).parent.parent)); import logging
import sys
from pathlib import Path

import torch
from sentence_transformers import SentenceTransformer

from app.config import DATA_DIR, EMBEDDING_MODEL, COLLECTION_ACCESS_ROLES, ROLE_COLLECTIONS
from ingestion.docling_parser import parse_document
from ingestion.chunking import build_chunks
from retrieval.retriever import get_client, ensure_collection, upsert_chunks

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger(__name__)

# ── Collection → data subfolder mapping ───────────────────────────────────────
COLLECTION_DIRS: dict[str, str] = {
    "general":     "general",
    "finance":     "finance",
    "engineering": "engineering",
    "marketing":   "marketing",
    # HR data goes into 'general' collection (accessible by all roles)
    # handled separately below
}

# Supported file extensions
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc", ".md", ".markdown", ".csv"}


def load_embedder() -> SentenceTransformer:
    logger.info(f"Loading embedding model: {EMBEDDING_MODEL}")
    model = SentenceTransformer(EMBEDDING_MODEL)
    return model


def embed_texts(model: SentenceTransformer, texts: list[str]) -> list[list[float]]:
    vectors = model.encode(texts, show_progress_bar=False, convert_to_numpy=True)
    return vectors.tolist()


def ingest_collection(
    collection: str,
    folder: Path,
    access_roles: list[str],
    model: SentenceTransformer,
    batch_size: int = 64,
) -> int:
    """Parse, chunk, embed, and upsert all documents in a folder."""
    total_chunks = 0
    files = [f for f in folder.iterdir() if f.suffix.lower() in SUPPORTED_EXTENSIONS]

    if not files:
        logger.warning(f"No supported files found in {folder}")
        return 0

    for file_path in files:
        try:
            parsed = parse_document(file_path)
            chunks = build_chunks(parsed, collection=collection, access_roles=access_roles)
        except Exception as e:
            logger.error(f"Failed to parse {file_path.name}: {e}")
            continue

        # Embed in batches
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            texts = [c.content for c in batch]
            vectors = embed_texts(model, texts)
            upsert_chunks(list(zip(batch, vectors)))

        total_chunks += len(chunks)
        logger.info(f"  ✓ {file_path.name}: {len(chunks)} chunks")

    return total_chunks


def run_ingestion(data_dir: Path = DATA_DIR) -> dict[str, int]:
    """Full ingestion pipeline. Returns {collection: chunk_count}."""
    client = get_client()
    ensure_collection(client)
    model = load_embedder()

    stats: dict[str, int] = {}

    # Ingest main collections
    for collection, subfolder in COLLECTION_DIRS.items():
        folder = data_dir / subfolder
        if not folder.exists():
            logger.warning(f"Data folder not found: {folder}")
            continue

        logger.info(f"\n── Ingesting collection: '{collection}' from {folder} ──")
        access_roles = COLLECTION_ACCESS_ROLES[collection]
        count = ingest_collection(collection, folder, access_roles, model)
        stats[collection] = count

    # Ingest HR data into 'general' collection
    hr_folder = data_dir / "hr"
    if hr_folder.exists():
        logger.info(f"\n── Ingesting HR data into 'general' collection ──")
        access_roles = COLLECTION_ACCESS_ROLES["general"]
        files = [f for f in hr_folder.iterdir() if f.suffix.lower() in SUPPORTED_EXTENSIONS]
        total = 0
        for file_path in files:
            try:
                parsed = parse_document(file_path)
                chunks = build_chunks(parsed, collection="general", access_roles=access_roles)
                texts = [c.content for c in chunks]
                vectors = embed_texts(model, texts)
                upsert_chunks(list(zip(chunks, vectors)))
                total += len(chunks)
                logger.info(f"  ✓ {file_path.name}: {len(chunks)} chunks")
            except Exception as e:
                logger.error(f"Failed to parse {file_path.name}: {e}")
        stats["general_hr"] = total

    total_all = sum(stats.values())
    logger.info(f"\n✅ Ingestion complete: {total_all} total chunks across {len(stats)} collections")
    logger.info(f"   Stats: {stats}")
    return stats


# ── Singleton embedder for runtime use ───────────────────────────────────────
_embedder: SentenceTransformer | None = None


def get_embedder() -> SentenceTransformer:
    global _embedder
    if _embedder is None:
        _embedder = load_embedder()
    return _embedder


def embed_query(query: str) -> list[float]:
    model = get_embedder()
    return model.encode([query], show_progress_bar=False, convert_to_numpy=True)[0].tolist()


if __name__ == "__main__":
    run_ingestion()

