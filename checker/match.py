"""Matching checks: applicant name match and certificate validity date.

Every check returns pass, fail, or check, plus a message and a fix.
When unsure (initials only, similar spelling, missing text, or unclear
date), the check returns "check" so a human verifies it.
"""

from datetime import date

from rapidfuzz import fuzz

from checker.extract import (
    extract_valid_until_dates,
    normalize_words,
    parse_dd_mm_yyyy,
)
from checker.files import make_result


SIMILAR_NAME_THRESHOLD = 85


def _can_pair_as_initials(doc_words, target_words):
    """Return True if every remaining word pairs as a single-letter initial."""
    if not doc_words and not target_words:
        return True

    first_doc = doc_words[0]
    rest_doc = doc_words[1:]

    for idx, target in enumerate(target_words):
        if _is_initial_pair(first_doc, target):
            rest_target = target_words[:idx] + target_words[idx + 1 :]
            if _can_pair_as_initials(rest_doc, rest_target):
                return True
    return False


def _is_initial_pair(word_a, word_b):
    """Check if one word is a single-letter initial of the other."""
    if len(word_a) == 1 and word_b.startswith(word_a):
        return True
    if len(word_b) == 1 and word_a.startswith(word_b):
        return True
    return False


def _match_word_group(doc_words, target_words):
    """Classify a same-length group of words as 'exact', 'initials', or None."""
    if sorted(doc_words) == sorted(target_words):
        return "exact"

    # Remove exact word matches first, then check remaining words as initials.
    remaining_doc = list(doc_words)
    remaining_target = []
    for word in target_words:
        if word in remaining_doc:
            remaining_doc.remove(word)
        else:
            remaining_target.append(word)

    if remaining_doc and _can_pair_as_initials(remaining_doc, remaining_target):
        return "initials"

    return None


def _similarity_score(doc_phrase, target_phrase):
    """Score similarity using several RapidFuzz measures for 'check' warnings."""
    return max(
        fuzz.ratio(target_phrase, doc_phrase),
        fuzz.token_sort_ratio(target_phrase, doc_phrase),
        fuzz.token_set_ratio(target_phrase, doc_phrase),
    )


def check_name_match(text, expected_name):
    """Check whether the applicant's name appears in the extracted PDF text."""
    expected_name = (expected_name or "").strip()
    if not expected_name:
        return make_result(
            "check",
            "Applicant name was not entered.",
            "Enter the applicant's full name above and run the check again.",
        )

    if not (text or "").strip():
        return make_result(
            "check",
            "No selectable text found in this PDF (it may be a scanned image).",
            "Upload a typed PDF with selectable text, or verify the name manually.",
        )

    target_words = normalize_words(expected_name)
    doc_words = normalize_words(text)
    if not target_words:
        return make_result(
            "check",
            "Applicant name has no readable letters or numbers.",
            "Enter the applicant's full name using standard letters.",
        )

    window_size = len(target_words)
    if len(doc_words) < window_size:
        windows = [doc_words]
    else:
        windows = [
            doc_words[i : i + window_size]
            for i in range(len(doc_words) - window_size + 1)
        ]

    target_phrase = " ".join(target_words)
    initials_match = None
    best_similar = None
    best_score = 0.0

    for window in windows:
        if len(window) == window_size:
            kind = _match_word_group(window, target_words)
            if kind == "exact":
                found = " ".join(window)
                return make_result(
                    "pass",
                    f"Name matches ('{found}').",
                )
            if kind == "initials" and initials_match is None:
                initials_match = " ".join(window)

        phrase = " ".join(window)
        score = _similarity_score(phrase, target_phrase)
        if score > best_score:
            best_score = score
            best_similar = phrase

    if initials_match is not None:
        return make_result(
            "check",
            f"Only an initials match was found ('{initials_match}' for '{expected_name}').",
            "Confirm this document belongs to you, or upload one showing your full name.",
        )

    if best_similar is not None and best_score >= SIMILAR_NAME_THRESHOLD:
        return make_result(
            "check",
            f"Found a similar name ('{best_similar}'), not an exact match for '{expected_name}'.",
            f"Check the spelling carefully and confirm this document belongs to {expected_name}.",
        )

    return make_result(
        "fail",
        f"Name '{expected_name}' was not found in this document.",
        f"Upload the correct document issued in the name of {expected_name}.",
    )


def check_validity_date(text, today=None):
    """Check the 'Valid until' (DD/MM/YYYY) date in the extracted PDF text."""
    if not (text or "").strip():
        return make_result(
            "check",
            "No selectable text found in this PDF (it may be a scanned image).",
            "Upload a typed PDF with selectable text, or verify the validity date manually.",
        )

    raw_dates = extract_valid_until_dates(text)
    if not raw_dates:
        return make_result(
            "check",
            "Could not find a 'Valid until' date (DD/MM/YYYY) in this document.",
            "Check the certificate manually to confirm it is still valid.",
        )

    parsed_dates = []
    for raw in raw_dates:
        parsed = parse_dd_mm_yyyy(raw)
        if parsed is None:
            return make_result(
                "check",
                f"Found an unreadable 'Valid until' date ('{raw}').",
                "Check the certificate manually and make sure the date uses DD/MM/YYYY.",
            )
        parsed_dates.append(parsed)

    unique_dates = sorted(set(parsed_dates))
    if len(unique_dates) > 1:
        formatted = ", ".join(d.strftime("%d/%m/%Y") for d in unique_dates)
        return make_result(
            "check",
            f"Found multiple 'Valid until' dates ({formatted}).",
            "Check the certificate manually to confirm which expiry date applies.",
        )

    valid_until = unique_dates[0]
    today = today or date.today()
    date_label = valid_until.strftime("%d/%m/%Y")

    if valid_until < today:
        return make_result(
            "fail",
            f"Certificate expired on {date_label}.",
            "Upload a renewed certificate with a future 'Valid until' date.",
        )

    return make_result(
        "pass",
        f"Certificate is valid until {date_label}.",
    )
