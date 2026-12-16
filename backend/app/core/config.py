import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[3]
USERS_PATH = PROJECT_ROOT / "veridian_legal_dataset" / "users_seed.json"
MANIFEST_PATH = PROJECT_ROOT / "veridian_legal_dataset" / "manifest.json"

JWT_SECRET = os.environ["JWT_SECRET"]
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")