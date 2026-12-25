"""Observed classification-only closeout; no inferred performance signals."""
import json
from pathlib import Path

ARCHIVE = Path(__file__).resolve().parents[1] / "store" / "2026_closeout_results.json"


def load_closeout():
    if not ARCHIVE.is_file():
        return {}
    return json.loads(ARCHIVE.read_text(encoding="utf-8"))


def closeout_rounds():
    return {int(n): value for n, value in load_closeout().get("rounds", {}).items()}
