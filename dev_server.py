"""Development launcher for the FastAPI driver-drowsiness backend.

Run this script from VS Code or directly with the backend virtual environment.
It starts Uvicorn with reload enabled; the reload process itself imports main:app.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
BACKEND_DIR = PROJECT_ROOT / "driverbackend"


def main() -> int:
    if not BACKEND_DIR.is_dir():
        print(f"[ERROR] Backend folder was not found: {BACKEND_DIR}")
        return 1

    print("[INFO] Starting Driver Drowsiness FastAPI backend...")
    print("[INFO] Backend: http://127.0.0.1:8000")
    print("[INFO] API docs: http://localhost:8000/docs")
    print("[INFO] Auto-reload is enabled. Press Ctrl+C to stop the server.\n")

    command = [
        sys.executable,
        "-m",
        "uvicorn",
        "main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
        "--reload",
        "--reload-dir",
        str(BACKEND_DIR),
    ]

    try:
        return subprocess.call(command, cwd=BACKEND_DIR)
    except KeyboardInterrupt:
        print("\n[INFO] Backend server stopped.")
        return 0
    except FileNotFoundError:
        print("[ERROR] Python executable or Uvicorn was not found.")
        print("[ERROR] Use the backend virtual environment and install requirements.txt.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
