"""
docling_parser.py — Document parsing using Docling + fallback handlers.
Parses PDF, DOCX, Markdown, and CSV files into a unified structured format.
"""
import csv
import logging
from pathlib import Path
from typing import Generator

logger = logging.getLogger(__name__)

# ── Docling imports (with graceful degradation) ───────────────────────────────
try:
    from docling.document_converter import DocumentConverter
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import PdfFormatOption
    DOCLING_AVAILABLE = True
except ImportError:
    DOCLING_AVAILABLE = False
    logger.warning("Docling not installed — falling back to basic text extraction")

# ── Fallback imports ──────────────────────────────────────────────────────────
try:
    import docx  # python-docx
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False


# ── Data models ───────────────────────────────────────────────────────────────
from dataclasses import dataclass, field


@dataclass
class ParsedElement:
    """A single structural element extracted from a document."""
    content: str
    element_type: str          # 'heading', 'text', 'table', 'code', 'list_item'
    section_title: str = ""
    page_number: int = 1
    level: int = 0             # heading level (1=H1, 2=H2, …), 0 for non-headings
    extra: dict = field(default_factory=dict)


@dataclass
class ParsedDocument:
    """Output of parsing a single file."""
    source_path: Path
    filename: str
    elements: list[ParsedElement] = field(default_factory=list)
    title: str = ""


# ── Docling-based parser ───────────────────────────────────────────────────────
def _parse_with_docling(path: Path) -> ParsedDocument:
    """Parse PDF or DOCX using Docling's structural pipeline."""
    pipeline_options = PdfPipelineOptions()
    pipeline_options.do_ocr = False
    pipeline_options.do_table_structure = True

    converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options),
        }
    )
    result = converter.convert(str(path))
    doc = result.document

    parsed = ParsedDocument(source_path=path, filename=path.name)
    current_section = "Introduction"
    current_page = 1

    for item, _ in doc.iterate_items():
        label = getattr(item, "label", "")
        text = getattr(item, "text", "") or ""
        text = text.strip()
        if not text:
            continue

        # Page number
        prov = getattr(item, "prov", None)
        if prov:
            pages = [p.page_no for p in prov if hasattr(p, "page_no")]
            if pages:
                current_page = pages[0]

        # Map Docling labels to our element types
        if "heading" in label.lower() or "title" in label.lower():
            level = int(label[-1]) if label and label[-1].isdigit() else 1
            current_section = text
            elem_type = "heading"
            parsed.elements.append(ParsedElement(
                content=text,
                element_type=elem_type,
                section_title=current_section,
                page_number=current_page,
                level=level,
            ))
        elif "table" in label.lower():
            parsed.elements.append(ParsedElement(
                content=text,
                element_type="table",
                section_title=current_section,
                page_number=current_page,
            ))
        elif "code" in label.lower():
            parsed.elements.append(ParsedElement(
                content=text,
                element_type="code",
                section_title=current_section,
                page_number=current_page,
            ))
        else:
            parsed.elements.append(ParsedElement(
                content=text,
                element_type="text",
                section_title=current_section,
                page_number=current_page,
            ))

    parsed.title = parsed.elements[0].content if parsed.elements else path.stem
    return parsed


# ── PyMuPDF fallback for PDF ──────────────────────────────────────────────────
def _parse_pdf_fallback(path: Path) -> ParsedDocument:
    parsed = ParsedDocument(source_path=path, filename=path.name)
    doc = fitz.open(str(path))
    current_section = "Introduction"

    for page_num, page in enumerate(doc, start=1):
        blocks = page.get_text("dict")["blocks"]
        for block in blocks:
            if block.get("type") == 0:  # text block
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text = span.get("text", "").strip()
                        if not text:
                            continue
                        font_size = span.get("size", 12)
                        flags = span.get("flags", 0)
                        is_bold = bool(flags & 2**4)

                        if font_size > 14 or (is_bold and font_size > 11):
                            current_section = text
                            parsed.elements.append(ParsedElement(
                                content=text, element_type="heading",
                                section_title=current_section,
                                page_number=page_num, level=1,
                            ))
                        else:
                            parsed.elements.append(ParsedElement(
                                content=text, element_type="text",
                                section_title=current_section,
                                page_number=page_num,
                            ))
    doc.close()
    parsed.title = path.stem
    return parsed


# ── DOCX fallback ─────────────────────────────────────────────────────────────
def _parse_docx_fallback(path: Path) -> ParsedDocument:
    parsed = ParsedDocument(source_path=path, filename=path.name)
    document = docx.Document(str(path))
    current_section = "Introduction"
    page_num = 1

    for para in document.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style_name = para.style.name if para.style else ""
        if "Heading" in style_name:
            level = int(style_name[-1]) if style_name[-1].isdigit() else 1
            current_section = text
            parsed.elements.append(ParsedElement(
                content=text, element_type="heading",
                section_title=current_section,
                page_number=page_num, level=level,
            ))
        else:
            parsed.elements.append(ParsedElement(
                content=text, element_type="text",
                section_title=current_section,
                page_number=page_num,
            ))

    # Tables
    for table in document.tables:
        rows = []
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells)
            rows.append(row_text)
        table_text = "\n".join(rows)
        if table_text.strip():
            parsed.elements.append(ParsedElement(
                content=table_text, element_type="table",
                section_title=current_section, page_number=page_num,
            ))

    parsed.title = path.stem
    return parsed


# ── Markdown parser ───────────────────────────────────────────────────────────
def _parse_markdown(path: Path) -> ParsedDocument:
    parsed = ParsedDocument(source_path=path, filename=path.name)
    text = path.read_text(encoding="utf-8", errors="replace")
    current_section = "Introduction"
    page_num = 1
    buffer: list[str] = []
    in_code_block = False

    def flush_buffer():
        if buffer:
            content = "\n".join(buffer).strip()
            if content:
                parsed.elements.append(ParsedElement(
                    content=content, element_type="code" if in_code_block else "text",
                    section_title=current_section, page_number=page_num,
                ))
            buffer.clear()

    for line in text.splitlines():
        if line.startswith("```"):
            flush_buffer()
            in_code_block = not in_code_block
            continue
        if in_code_block:
            buffer.append(line)
            continue
        if line.startswith("#"):
            flush_buffer()
            level = len(line) - len(line.lstrip("#"))
            content = line.lstrip("#").strip()
            current_section = content
            parsed.elements.append(ParsedElement(
                content=content, element_type="heading",
                section_title=current_section,
                page_number=page_num, level=level,
            ))
        elif line.startswith("|"):
            buffer.append(line)
        else:
            if buffer and buffer[-1].startswith("|") and not line.startswith("|"):
                table_content = "\n".join(buffer).strip()
                if table_content:
                    parsed.elements.append(ParsedElement(
                        content=table_content, element_type="table",
                        section_title=current_section, page_number=page_num,
                    ))
                buffer.clear()
            else:
                buffer.append(line)

    flush_buffer()
    parsed.title = path.stem
    return parsed


# ── CSV parser ────────────────────────────────────────────────────────────────
def _parse_csv(path: Path) -> ParsedDocument:
    parsed = ParsedDocument(source_path=path, filename=path.name, title=path.stem)
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        for i, row in enumerate(reader):
            row_text = " | ".join(f"{k}: {v}" for k, v in row.items() if v)
            if row_text.strip():
                parsed.elements.append(ParsedElement(
                    content=row_text,
                    element_type="table",
                    section_title="HR Records",
                    page_number=1,
                    extra={"row_index": i, "headers": headers},
                ))
    return parsed


# ── Main entry point ──────────────────────────────────────────────────────────
def parse_document(path: Path) -> ParsedDocument:
    """Parse a document file into structured elements."""
    suffix = path.suffix.lower()
    logger.info(f"Parsing {path.name} [{suffix}]")

    if suffix in (".pdf",):
        if DOCLING_AVAILABLE:
            try:
                return _parse_with_docling(path)
            except Exception as e:
                logger.warning(f"Docling failed for {path.name}: {e}, falling back to PyMuPDF")
        if PYMUPDF_AVAILABLE:
            return _parse_pdf_fallback(path)
        raise RuntimeError(f"No PDF parser available for {path.name}")

    elif suffix in (".docx", ".doc"):
        if DOCLING_AVAILABLE:
            try:
                return _parse_with_docling(path)
            except Exception as e:
                logger.warning(f"Docling failed for {path.name}: {e}, falling back to python-docx")
        if DOCX_AVAILABLE:
            return _parse_docx_fallback(path)
        raise RuntimeError(f"No DOCX parser available for {path.name}")

    elif suffix in (".md", ".markdown"):
        return _parse_markdown(path)

    elif suffix in (".csv",):
        return _parse_csv(path)

    else:
        raise ValueError(f"Unsupported file type: {suffix}")
