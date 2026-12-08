"""Start the read-only dashboard on 127.0.0.1:8765 (local only). Usage: python scripts/serve.py"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import uvicorn

if __name__ == "__main__":
    uvicorn.run("dashboard.app:app", host="127.0.0.1", port=8765, log_level="warning")
