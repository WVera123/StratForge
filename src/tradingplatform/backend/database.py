import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine

ENV_FILE = Path(__file__).resolve().parent / ".env"

load_dotenv(ENV_FILE, override=True)

DATABASE_URL = os.environ.get("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError(f"DATABASE_URL not found in {ENV_FILE}")

engine = create_engine(DATABASE_URL)