import io

from pypdf import PdfWriter

from checker.files import (
    check_document_file,
    check_pdf_format,
    check_presence,
    check_size,
)


def make_valid_pdf(num_pages=1, extra_metadata=""):
    """Create a real PDF in memory for testing."""
    writer = PdfWriter()
    for _ in range(num_pages):
        writer.add_blank_page(width=200, height=200)
    if extra_metadata:
        writer.add_metadata({"/Note": extra_metadata})

    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def make_encrypted_pdf(password="secret"):
    """Create a password-protected PDF in memory for testing."""
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt(password)

    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_missing_file_fails_with_fix():
    result = check_presence(None, "Marks card")
    assert result["status"] == "fail"
    assert "missing" in result["message"].lower()
    assert result["fix"]


def test_empty_file_fails_with_fix():
    result = check_presence(b"", "Marks card")
    assert result["status"] == "fail"
    assert "empty" in result["message"].lower()
    assert result["fix"]


def test_present_file_passes():
    result = check_presence(b"some bytes", "Marks card")
    assert result["status"] == "pass"


def test_valid_pdf_passes():
    pdf_bytes = make_valid_pdf(num_pages=1)
    result = check_pdf_format(pdf_bytes, "Marks card")
    assert result["status"] == "pass"
    assert "1 page" in result["message"]


def test_non_pdf_bytes_fail_with_fix():
    result = check_pdf_format(b"Just a plain text file", "Marks card")
    assert result["status"] == "fail"
    assert result["fix"]


def test_corrupted_fake_pdf_fails_with_fix():
    fake_pdf = b"%PDF-1.4\nnot actually a valid pdf structure"
    result = check_pdf_format(fake_pdf, "Marks card")
    assert result["status"] == "fail"
    assert result["fix"]


def test_encrypted_pdf_fails_with_fix():
    pdf_bytes = make_encrypted_pdf()
    result = check_pdf_format(pdf_bytes, "Income certificate")
    assert result["status"] == "fail"
    assert "password" in result["message"].lower()
    assert result["fix"]


def test_pdf_without_pages_fails_with_fix():
    pdf_bytes = make_valid_pdf(num_pages=0)
    result = check_pdf_format(pdf_bytes, "Marks card")
    assert result["status"] == "fail"
    assert "no pages" in result["message"].lower()
    assert result["fix"]


def test_size_within_limit_passes():
    result = check_size(b"a" * 512, max_kb=1, label="Marks card")
    assert result["status"] == "pass"


def test_size_exact_limit_passes():
    result = check_size(b"a" * 1024, max_kb=1, label="Marks card")
    assert result["status"] == "pass"


def test_size_over_limit_fails_with_fix():
    result = check_size(b"a" * 2048, max_kb=1, label="Marks card")
    assert result["status"] == "fail"
    assert "1 KB" in result["message"]
    assert result["fix"]


def test_check_document_file_stops_when_missing():
    doc = {"id": "marks_card", "label": "Marks card", "max_kb": 500}
    results = check_document_file(None, doc)
    assert len(results) == 1
    assert results[0]["check"] == "Presence"
    assert results[0]["status"] == "fail"
    assert results[0]["fix"]


def test_check_document_file_all_pass():
    doc = {"id": "marks_card", "label": "Marks card", "max_kb": 500}
    pdf_bytes = make_valid_pdf(num_pages=2)
    results = check_document_file(pdf_bytes, doc)
    assert len(results) == 3
    assert all(r["status"] == "pass" for r in results)


def test_check_document_file_catches_fake_and_oversized():
    doc = {"id": "income_cert", "label": "Income certificate", "max_kb": 1}
    big_fake_pdf = b"not a pdf" * 300
    results = check_document_file(big_fake_pdf, doc)
    statuses = {r["check"]: r["status"] for r in results}
    assert statuses["Presence"] == "pass"
    assert statuses["PDF format"] == "fail"
    assert statuses["File size"] == "fail"
    assert all(r["fix"] for r in results if r["status"] == "fail")


def test_check_document_file_catches_oversized_real_pdf():
    doc = {"id": "marks_card", "label": "Marks card", "max_kb": 1}
    big_pdf = make_valid_pdf(extra_metadata="A" * 2500)
    results = check_document_file(big_pdf, doc)
    statuses = {r["check"]: r["status"] for r in results}
    assert statuses["Presence"] == "pass"
    assert statuses["PDF format"] == "pass"
    assert statuses["File size"] == "fail"
