"""
chunker.py — Hierarchical chunking of parsed documents.
Builds parent→child chunk hierarchy preserving section context.
Each leaf chunk carries full metadata for RBAC-enforced retrieval.
"""
import uuid
import logging
from dataclasses import dataclass, field
from typing import Optional

from ingestion.docling_parser import ParsedDocument, ParsedElement

logger = logging.getLogger(__name__)

MAX_CHUNK_CHARS = 1000   # target max characters per leaf chunk
MIN_CHUNK_CHARS = 80     # discard chunks shorter than this


@dataclass
class Chunk:
    """A single chunk ready for embedding and storage in Qdrant."""
    chunk_id: str
    parent_chunk_id: Optional[str]
    content: str
    chunk_type: str          # 'heading', 'text', 'table', 'code'
    is_parent: bool          # True = section summary / parent node
    # -- RBAC + retrieval metadata --
    source_document: str
    collection: str
    access_roles: list[str]
    section_title: str
    page_number: int
    level: int = 0


def _generate_id() -> str:
    return str(uuid.uuid4())


def _split_long_text(text: str, max_len: int = MAX_CHUNK_CHARS) -> list[str]:
    """Split text into chunks at sentence boundaries, respecting max_len."""
    if len(text) <= max_len:
        return [text]

    sentences = text.replace("\n", " ").split(". ")
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        if current_len + len(sentence) + 2 > max_len and current:
            chunks.append(". ".join(current) + ".")
            current = [sentence]
            current_len = len(sentence)
        else:
            current.append(sentence)
            current_len += len(sentence) + 2

    if current:
        chunks.append(". ".join(current))

    return chunks if chunks else [text[:max_len]]


def build_chunks(
    doc: ParsedDocument,
    collection: str,
    access_roles: list[str],
) -> list[Chunk]:
    """
    Convert a ParsedDocument into a hierarchy of Chunks.

    Strategy:
    1. Each 'heading' element becomes a parent chunk (section summary).
    2. All non-heading elements under that heading become leaf chunks.
    3. Long text/table elements are further split to stay under MAX_CHUNK_CHARS.
    4. Each leaf chunk stores the parent_chunk_id of its section heading.
    """
    chunks: list[Chunk] = []
    current_parent_id: Optional[str] = None
    current_section = doc.title or doc.filename

    for elem in doc.elements:
        if elem.element_type == "heading":
            # Create a parent/section chunk
            parent_id = _generate_id()
            current_parent_id = parent_id
            current_section = elem.content

            chunks.append(Chunk(
                chunk_id=parent_id,
                parent_chunk_id=None,
                content=elem.content,
                chunk_type="heading",
                is_parent=True,
                source_document=doc.filename,
                collection=collection,
                access_roles=access_roles,
                section_title=elem.content,
                page_number=elem.page_number,
                level=elem.level,
            ))

        else:
            # Leaf chunk(s)
            if not elem.content.strip() or len(elem.content.strip()) < MIN_CHUNK_CHARS:
                continue

            # Split long content
            parts = _split_long_text(elem.content)
            for part in parts:
                part = part.strip()
                if len(part) < MIN_CHUNK_CHARS:
                    continue
                chunks.append(Chunk(
                    chunk_id=_generate_id(),
                    parent_chunk_id=current_parent_id,
                    content=part,
                    chunk_type=elem.element_type,
                    is_parent=False,
                    source_document=doc.filename,
                    collection=collection,
                    access_roles=access_roles,
                    section_title=current_section,
                    page_number=elem.page_number,
                    level=0,
                ))

    logger.info(
        f"Built {len(chunks)} chunks from {doc.filename} "
        f"(collection={collection}, roles={access_roles})"
    )
    return chunks
