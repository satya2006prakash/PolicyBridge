"""
PolicyBridge AI — Text chunking service
Splits page text into overlapping chunks for embedding.
"""
import re
from typing import List, Dict, Any


CHUNK_SIZE = 800        # characters
CHUNK_OVERLAP = 150    # overlap between chunks


def _detect_section_heading(text: str) -> str | None:
    """Simple heuristic: short lines in ALL CAPS or ending with a colon."""
    lines = text.strip().split("\n")
    for line in lines[:3]:
        stripped = line.strip()
        if stripped and len(stripped) < 120:
            if stripped.isupper() or stripped.endswith(":"):
                return stripped
    return None


def chunk_pages(pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Split page texts into overlapping chunks.
    Returns list of chunk dicts with document metadata fields to be filled by caller.
    """
    chunks = []
    chunk_index = 0

    for page in pages:
        text = (page.get("text") or "").strip()
        page_num = page["page_number"]

        if not text:
            continue

        section_heading = _detect_section_heading(text)

        # Split into chunks with overlap
        start = 0
        while start < len(text):
            end = start + CHUNK_SIZE
            chunk_text = text[start:end]

            if chunk_text.strip():
                chunks.append({
                    "page_number": page_num,
                    "chunk_index": chunk_index,
                    "section_heading": section_heading,
                    "chunk_text": chunk_text,
                })
                chunk_index += 1

            if end >= len(text):
                break
            start = end - CHUNK_OVERLAP

    return chunks
