"""Text extraction from PDFs: raw text, normalized words, and dates.

All extraction happens in memory. Uploaded documents are never saved
to disk or logged.
"""

import io
import re
from datetime import datetime

from pypdf import PdfReader
from pypdf.errors import PdfReadError


# Matches phrases like "Valid until: 31/12/2027" or "Valid till 05/03/2027".
VALID_UNTIL_PATTERN = re.compile(
    r"valid\s+(?:until|till|up\s*to)\s*[:\-]?\s*(\d{1,2}/\d{1,2}/\d{4})",
    re.IGNORECASE,
)


def extract_text(file_bytes):
    """Extract selectable text from all pages of a PDF in memory."""
    if not file_bytes:
        return ""

    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
    except (PdfReadError, ValueError, EOFError, KeyError, OSError):
        return ""

    return "\n".join(pages).strip()


def normalize_words(text):
    """Lowercase text, strip punctuation, and split into word tokens."""
    cleaned = re.sub(r"[^a-zA-Z0-9\s]", " ", text.lower())
    return cleaned.split()


def extract_valid_until_dates(text):
    """Return every date string found after a 'Valid until' phrase."""
    return VALID_UNTIL_PATTERN.findall(text or "")


def parse_dd_mm_yyyy(date_text):
    """Parse a DD/MM/YYYY date string, returning None if invalid."""
    try:
        return datetime.strptime(date_text, "%d/%m/%Y").date()
    except ValueError:
        return None
