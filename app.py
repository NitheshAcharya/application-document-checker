import json
from pathlib import Path

import streamlit as st

from checker.extract import extract_text
from checker.files import check_document_file
from checker.match import check_name_match, check_validity_date


RULES_PATH = Path(__file__).resolve().parent / "rules.json"


def load_rules(path=RULES_PATH):
    """Load scholarship document requirements from rules.json."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def get_file_bytes(uploaded_file):
    """Read an uploaded file in memory without saving it to disk."""
    if uploaded_file is None:
        return None
    return uploaded_file.getvalue()


def run_document_checks(file_bytes, doc_rule, applicant_name):
    """Run file checks and, for readable PDFs, text/name/validity checks."""
    results = check_document_file(file_bytes, doc_rule)
    by_check = {item["check"]: item["status"] for item in results}

    # Only extract text if the file is present and a readable PDF.
    if by_check.get("Presence") != "pass" or by_check.get("PDF format") != "pass":
        return results

    text = extract_text(file_bytes)

    if doc_rule.get("check_name"):
        name_result = check_name_match(text, applicant_name)
        results.append({"check": "Name match", **name_result})

    if doc_rule.get("check_validity"):
        validity_result = check_validity_date(text)
        results.append({"check": "Validity date", **validity_result})

    return results


def show_doc_results(label, results):
    """Display pass, check, or fail results and fixes for one document."""
    st.subheader(label)
    for item in results:
        status = item["status"]
        line = f"{status.upper()} — {item['check']}: {item['message']}"
        if item["fix"]:
            line += f" Fix: {item['fix']}"

        if status == "pass":
            st.success(line)
        elif status == "check":
            st.warning(line)
        else:
            st.error(line)


def main():
    """Render the Streamlit interface for Phases 2 and 3 checks."""
    st.set_page_config(page_title="Application Document Checker")
    rules = load_rules()

    st.title("Application Document Checker")
    st.caption(f"Scholarship: {rules['scholarship']}")
    st.write("Files are checked in memory only and are never saved or logged.")

    applicant_name = st.text_input(
        "Applicant's full name",
        placeholder="Example: Asha Ravi Kumar",
    )

    uploads = {}
    for doc in rules["documents"]:
        uploads[doc["id"]] = st.file_uploader(
            f"{doc['label']} (PDF, max {doc['max_kb']} KB)",
            key=doc["id"],
        )

    if st.button("Check documents"):
        if not applicant_name.strip():
            st.warning("Enter the applicant's full name for name matching.")

        for doc in rules["documents"]:
            file_bytes = get_file_bytes(uploads[doc["id"]])
            results = run_document_checks(file_bytes, doc, applicant_name)
            show_doc_results(doc["label"], results)


if __name__ == "__main__":
    main()
