import io
from datetime import date

from pypdf import PdfWriter

from checker.extract import extract_text, extract_valid_until_dates, parse_dd_mm_yyyy
from checker.match import check_name_match, check_validity_date


def make_text_pdf(lines):
    """Create a small real PDF with selectable text in memory (no extra libs)."""
    escaped_lines = [
        line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        for line in lines
    ]
    text_ops = ["BT", "/F1 12 Tf", "50 750 Td", "16 TL"]
    for index, line in enumerate(escaped_lines):
        if index > 0:
            text_ops.append("T*")
        text_ops.append(f"({line}) Tj")
    text_ops.append("ET")
    stream = "\n".join(text_ops).encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"\nendstream\nendobj\n"
        ),
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))

    pdf.extend(
        (
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(pdf)


def make_blank_pdf():
    """Create a PDF with a blank page and no selectable text (like a scan)."""
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_extract_text_reads_dummy_pdf():
    pdf_bytes = make_text_pdf(["Student Name: Asha Ravi Kumar", "Valid until: 31/12/2027"])
    text = extract_text(pdf_bytes)
    assert "Asha Ravi Kumar" in text
    assert "31/12/2027" in text


def test_extract_text_returns_empty_for_scanned_blank_pdf():
    pdf_bytes = make_blank_pdf()
    assert extract_text(pdf_bytes) == ""


def test_extract_valid_until_and_parse():
    dates = extract_valid_until_dates("Certificate Valid until: 05/03/2027")
    assert dates == ["05/03/2027"]
    assert parse_dd_mm_yyyy("05/03/2027") == date(2027, 3, 5)
    assert parse_dd_mm_yyyy("32/13/2027") is None


def test_name_exact_match_passes():
    pdf_bytes = make_text_pdf(["Marks Card", "Name: Asha Ravi Kumar"])
    result = check_name_match(extract_text(pdf_bytes), "Asha Ravi Kumar")
    assert result["status"] == "pass"


def test_name_reordered_words_pass():
    pdf_bytes = make_text_pdf(["Marks Card", "Name: Kumar Asha Ravi"])
    result = check_name_match(extract_text(pdf_bytes), "Asha Ravi Kumar")
    assert result["status"] == "pass"


def test_name_initials_only_returns_check():
    pdf_bytes = make_text_pdf(["Marks Card", "Name: Asha R Kumar"])
    result = check_name_match(extract_text(pdf_bytes), "Asha Ravi Kumar")
    assert result["status"] == "check"
    assert result["fix"]


def test_name_dotted_initials_returns_check():
    pdf_bytes = make_text_pdf(["Name: A. R. Kumar"])
    result = check_name_match(extract_text(pdf_bytes), "Asha Ravi Kumar")
    assert result["status"] == "check"
    assert result["fix"]


def test_name_mismatch_fails():
    pdf_bytes = make_text_pdf(["Marks Card", "Name: Rahul Shetty"])
    result = check_name_match(extract_text(pdf_bytes), "Asha Ravi Kumar")
    assert result["status"] == "fail"
    assert result["fix"]


def test_similar_name_does_not_pass():
    for variant in ["Usha Ravi Kumar", "Kumar Usha Ravi"]:
        pdf_bytes = make_text_pdf(["Marks Card", f"Name: {variant}"])
        result = check_name_match(extract_text(pdf_bytes), "Asha Ravi Kumar")
        assert result["status"] == "check"
        assert result["fix"]


def test_name_no_text_returns_check():
    pdf_bytes = make_blank_pdf()
    result = check_name_match(extract_text(pdf_bytes), "Asha Ravi Kumar")
    assert result["status"] == "check"
    assert "text" in result["message"].lower()
    assert result["fix"]


def test_name_empty_input_returns_check():
    result = check_name_match("Name: Asha Ravi Kumar", "   ")
    assert result["status"] == "check"
    assert result["fix"]


def test_validity_future_date_passes():
    pdf_bytes = make_text_pdf(["Income Certificate", "Valid until: 31/12/2027"])
    result = check_validity_date(extract_text(pdf_bytes), today=date(2026, 12, 27))
    assert result["status"] == "pass"


def test_validity_today_passes():
    result = check_validity_date("Valid until: 27/12/2026", today=date(2026, 12, 27))
    assert result["status"] == "pass"


def test_validity_expired_date_fails():
    pdf_bytes = make_text_pdf(["Income Certificate", "Valid until: 01/12/2026"])
    result = check_validity_date(extract_text(pdf_bytes), today=date(2026, 12, 27))
    assert result["status"] == "fail"
    assert "01/12/2026" in result["message"]
    assert result["fix"]


def test_validity_missing_date_returns_check():
    pdf_bytes = make_text_pdf(["Income Certificate", "Name: Asha Ravi Kumar"])
    result = check_validity_date(extract_text(pdf_bytes), today=date(2026, 12, 27))
    assert result["status"] == "check"
    assert result["fix"]


def test_validity_invalid_date_returns_check():
    result = check_validity_date("Valid until: 32/13/2027", today=date(2026, 12, 27))
    assert result["status"] == "check"
    assert result["fix"]


def test_validity_multiple_dates_returns_check():
    text = "Valid until: 01/01/2028\nValid until: 01/06/2028"
    result = check_validity_date(text, today=date(2026, 12, 27))
    assert result["status"] == "check"
    assert result["fix"]


def test_validity_no_text_returns_check():
    pdf_bytes = make_blank_pdf()
    result = check_validity_date(extract_text(pdf_bytes), today=date(2026, 12, 27))
    assert result["status"] == "check"
    assert "text" in result["message"].lower()
    assert result["fix"]
