import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def load_dotenv():
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip() and not line.lstrip().startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

load_dotenv()

DATABASE = os.getenv("DATABASE_PATH", str(ROOT / "data" / "assistant.sqlite3"))
MODE = os.getenv("DATA_MODE", "demo")
