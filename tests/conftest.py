import sys
from pathlib import Path

# Let pytest find the checker/ package when run directly as `pytest`.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
