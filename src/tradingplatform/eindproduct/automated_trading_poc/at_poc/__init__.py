# Proof of Concept for Automated Trading (research document, chapter 10,
# phases 3 to 5). It reuses the StratForge backend (database, login, 2FA,
# strategies) instead of copying it, so the backend folder is put on the
# import path here. Proven parts move into the backend in phase 6.

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[3] / "backend"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
