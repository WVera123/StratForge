# Code version of the backend (RISK-27). The API runs on the laptop and the
# worker on the server from an rsync copy without git, so the version is a
# fingerprint of the backend's Python files: two processes with the same
# code get the same version, whatever machine or line endings they use.
# Lesson from Knight Capital (6.5.10): a deployment that reached only part of
# the system kept running old code next to new code.
import hashlib
from functools import lru_cache
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
EXCLUDED_DIRS = {"tests", "scripts", "__pycache__", ".venv", "venv"}


def _source_files(root: Path) -> list[Path]:
    files = []
    for path in root.rglob("*.py"):
        relative = path.relative_to(root)
        if not EXCLUDED_DIRS.intersection(relative.parts[:-1]):
            files.append(path)
    return sorted(files, key=lambda p: p.relative_to(root).as_posix())


def fingerprint(root: Path) -> str:
    digest = hashlib.sha256()
    for path in _source_files(root):
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
        digest.update(b"\0")
    return digest.hexdigest()[:12]


@lru_cache(maxsize=1)
def code_version() -> str:
    # Computed once per process: the version of the code that was loaded at
    # start-up, not of files that changed afterwards.
    return fingerprint(BACKEND_DIR)
