import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def test_rules_file_is_valid_json():
    """Confirm rules.json exists and has the expected top-level keys."""
    rules_path = ROOT / "rules.json"
    assert rules_path.exists()

    rules = json.loads(rules_path.read_text(encoding="utf-8"))
    assert "scholarship" in rules
    assert "documents" in rules
    assert isinstance(rules["documents"], list)
    assert len(rules["documents"]) > 0
