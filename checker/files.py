"""File checks: presence, PDF format, and file size.

All checks work on raw bytes in memory. Uploaded files are never
saved to disk or logged.
"""

import io

from pypdf import PdfReader
from pypdf.errors import PdfReadError


def make_result(status, message, fix=""):
    """Build a standard check result dictionary."""
    return {"status": status, "message": message, "fix": fix}


def check_presence(file_bytes, label):
    """Check that a file was uploaded and is not empty."""
    if file_bytes is None:
        return make_result(
            "fail",
            f"{label} is missing.",
            f"Upload your {label} as a PDF file.",
        )

    if len(file_bytes) == 0:
        return make_result(
            "fail",
            f"{label} is empty (0 bytes).",
            f"Export or download your {label} again and upload a non-empty PDF.",
        )

    return make_result("pass", f"{label} is uploaded.")


def check_pdf_format(file_bytes, label):
    """Check that the uploaded bytes are a readable, unlocked PDF."""
    if not file_bytes.startswith(b"%PDF-"):
        return make_result(
            "fail",
            f"{label} is not a valid PDF file.",
            f"Save or convert your {label} to PDF format (do not just rename the file).",
        )

    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        if reader.is_encrypted:
            return make_result(
                "fail",
                f"{label} is password-protected and cannot be read.",
                f"Remove the password from your {label} and upload the unlocked PDF.",
            )
        if len(reader.pages) == 0:
            return make_result(
                "fail",
                f"{label} has no pages.",
                f"Create a new PDF for your {label} that includes at least one page.",
            )
    except (PdfReadError, ValueError, EOFError, KeyError, OSError):
        return make_result(
            "fail",
            f"{label} could not be read as a PDF (it may be corrupted).",
            f"Re-download or re-export your {label} as a fresh PDF and try again.",
        )

    page_count = len(reader.pages)
    page_word = "page" if page_count == 1 else "pages"
    return make_result("pass", f"{label} is a readable PDF ({page_count} {page_word}).")


def check_size(file_bytes, max_kb, label):
    """Check that the file size is within the max_kb limit."""
    size_kb = len(file_bytes) / 1024
    if len(file_bytes) > max_kb * 1024:
        return make_result(
            "fail",
            f"{label} is {size_kb:.1f} KB, over the {max_kb} KB limit.",
            f"Compress or re-export your {label} so it is {max_kb} KB or smaller.",
        )

    return make_result(
        "pass",
        f"{label} is {size_kb:.1f} KB (limit: {max_kb} KB).",
    )


def check_document_file(file_bytes, doc_rule):
    """Run presence, PDF format, and size checks for one document."""
    label = doc_rule["label"]
    max_kb = doc_rule["max_kb"]

    presence = check_presence(file_bytes, label)
    results = [{"check": "Presence", **presence}]
    if presence["status"] == "fail":
        return results

    pdf_format = check_pdf_format(file_bytes, label)
    size = check_size(file_bytes, max_kb, label)

    results.append({"check": "PDF format", **pdf_format})
    results.append({"check": "File size", **size})
    return results
