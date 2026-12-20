"""Streamlit Community Cloud entry point for Georgia BalanceCast v0.1 (read-only)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from balancecast.dashboard.app import main  # noqa: E402

main()
