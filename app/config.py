"""
config.py — Central configuration for FinBot RAG system.
Loads environment variables, defines RBAC access matrix, Qdrant settings.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# ── LLM ──────────────────────────────────────────────────────────────────────
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# ── Embeddings ────────────────────────────────────────────────────────────────
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
EMBEDDING_DIM = 384  # dimension for all-MiniLM-L6-v2

# ── Qdrant ────────────────────────────────────────────────────────────────────
QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
QDRANT_USE_MEMORY = False  # Switched to False for persistence
QDRANT_PATH = str(BASE_DIR / "qdrant_db")
QDRANT_COLLECTION = "finsolve_docs"

# ── Auth ─────────────────────────────────────────────────────────────────────
JWT_SECRET = os.getenv("JWT_SECRET", "finbot-super-secret-key-change-in-prod")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 60 * 8  # 8 hours

# ── RBAC: role → list of collections accessible ──────────────────────────────
ROLE_COLLECTIONS: dict[str, list[str]] = {
    "employee":    ["general"],
    "finance":     ["general", "finance"],
    "engineering": ["general", "engineering"],
    "marketing":   ["general", "marketing"],
    "c_level":     ["general", "finance", "engineering", "marketing"],
}

ALL_ROLES = list(ROLE_COLLECTIONS.keys())

# Collection → roles that can access it
COLLECTION_ACCESS_ROLES: dict[str, list[str]] = {
    "general":     ["employee", "finance", "engineering", "marketing", "c_level"],
    "finance":     ["finance", "c_level"],
    "engineering": ["engineering", "c_level"],
    "marketing":   ["marketing", "c_level"],
}

# ── Demo Users ────────────────────────────────────────────────────────────────
# In production, use a real database; here we use a static dict for demo
DEMO_USERS: dict[str, dict] = {
    "alice": {
        "id": "u001",
        "password": "alice123",
        "role": "employee",
        "name": "Alice Johnson",
        "department": "General",
    },
    "bob": {
        "id": "u002",
        "password": "bob123",
        "role": "finance",
        "name": "Bob Smith",
        "department": "Finance",
    },
    "carol": {
        "id": "u003",
        "password": "carol123",
        "role": "engineering",
        "name": "Carol Davis",
        "department": "Engineering",
    },
    "dave": {
        "id": "u004",
        "password": "dave123",
        "role": "marketing",
        "name": "Dave Wilson",
        "department": "Marketing",
    },
    "eve": {
        "id": "u005",
        "password": "eve123",
        "role": "c_level",
        "name": "Eve Martinez",
        "department": "Executive",
    },
}

# ── Guardrails ────────────────────────────────────────────────────────────────
MAX_QUERIES_PER_SESSION = 20

# ── Retrieval ─────────────────────────────────────────────────────────────────
TOP_K_RESULTS = 5
SCORE_THRESHOLD = 0.3
