"""
main.py — FastAPI backend for FinBot.
Endpoints: /login, /chat, /admin/users, /admin/documents, /ingest
"""
import sys
import os
from pathlib import Path
# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

import logging
from typing import Optional

from fastapi import FastAPI, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import DEMO_USERS, DATA_DIR, ROLE_COLLECTIONS, COLLECTION_ACCESS_ROLES
from .auth import (
    authenticate_user, create_access_token, create_user, delete_user,
    list_users, decode_token
)
from .dependencies import get_current_user, require_admin
from .pipeline import run_pipeline
from retrieval.retriever import ensure_collection, get_collection_stats, delete_by_source

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger(__name__)

# ── Lifespan: ensure Qdrant collection exists on startup ─────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("FinBot API starting up...")
    try:
        ensure_collection()
        logger.info("Qdrant collection ready")
    except Exception as e:
        logger.warning(f"Qdrant not ready on startup: {e}")
    yield
    logger.info("FinBot API shutting down.")


app = FastAPI(
    title="FinBot API",
    description="Advanced RAG with RBAC for FinSolve Technologies",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Schemas ───────────────────────────────────────────────────────────────────
class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    username: str
    role: str
    name: str
    department: str
    allowed_collections: list[str]


class ChatRequest(BaseModel):
    query: str
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    answer: str
    route_name: str
    allowed_collections: list[str]
    sources: list[dict]
    rbac_blocked: bool
    rbac_message: str
    input_guard: Optional[dict] = None
    output_guard: Optional[dict] = None


class CreateUserRequest(BaseModel):
    username: str
    password: str
    role: str
    name: str
    department: str


# ── Auth endpoints ────────────────────────────────────────────────────────────
@app.post("/login", response_model=LoginResponse)
def login(req: LoginRequest):
    user = authenticate_user(req.username, req.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token = create_access_token(req.username, user)
    return LoginResponse(
        access_token=token,
        user_id=user["id"],
        username=req.username,
        role=user["role"],
        name=user["name"],
        department=user["department"],
        allowed_collections=ROLE_COLLECTIONS.get(user["role"], []),
    )


@app.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):
    return {
        **current_user,
        "allowed_collections": ROLE_COLLECTIONS.get(current_user["role"], []),
    }


# ── Chat endpoint ─────────────────────────────────────────────────────────────
@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, current_user: dict = Depends(get_current_user)):
    role = current_user["role"]
    session_id = req.session_id or current_user.get("user_id", "default")

    logger.info(f"CHAT | user={current_user.get('sub')} | role={role} | query={req.query[:60]}")

    result = run_pipeline(query=req.query, role=role, session_id=session_id)

    return ChatResponse(
        answer=result.answer,
        route_name=result.route_name,
        allowed_collections=result.allowed_collections,
        sources=result.sources,
        rbac_blocked=result.rbac_blocked,
        rbac_message=result.rbac_message,
        input_guard=result.input_guard,
        output_guard=result.output_guard,
    )


# ── Ingestion endpoint ────────────────────────────────────────────────────────
@app.post("/ingest")
def trigger_ingestion(current_user: dict = Depends(require_admin)):
    """Trigger full re-ingestion from the data directory. Admin only."""
    from ingestion.ingest_pipeline import run_ingestion
    stats = run_ingestion()
    return {"status": "completed", "stats": stats}


# ── Admin: Users ─────────────────────────────────────────────────────────────
@app.get("/admin/users")
def admin_list_users(current_user: dict = Depends(require_admin)):
    return {"users": list_users()}


@app.post("/admin/users", status_code=201)
def admin_create_user(req: CreateUserRequest, current_user: dict = Depends(require_admin)):
    if req.role not in ROLE_COLLECTIONS:
        raise HTTPException(status_code=400, detail=f"Invalid role: {req.role}. Must be one of {list(ROLE_COLLECTIONS.keys())}")
    try:
        user = create_user(
            username=req.username,
            password=req.password,
            role=req.role,
            name=req.name,
            department=req.department,
        )
        return {"status": "created", "user_id": user["id"]}
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.delete("/admin/users/{username}")
def admin_delete_user(username: str, current_user: dict = Depends(require_admin)):
    if username == current_user.get("sub"):
        raise HTTPException(status_code=400, detail="Cannot delete yourself")
    success = delete_user(username)
    if not success:
        raise HTTPException(status_code=404, detail=f"User '{username}' not found")
    return {"status": "deleted"}


# ── Admin: Documents ──────────────────────────────────────────────────────────
@app.get("/admin/documents")
def admin_list_documents(current_user: dict = Depends(require_admin)):
    """List all documents in the data directory."""
    docs = []
    for collection, subfolder in [
        ("general", "general"), ("finance", "finance"),
        ("engineering", "engineering"), ("marketing", "marketing"),
        ("general (hr)", "hr"),
    ]:
        folder = DATA_DIR / subfolder
        if folder.exists():
            for f in folder.iterdir():
                docs.append({
                    "filename": f.name,
                    "collection": collection,
                    "size_kb": round(f.stat().st_size / 1024, 1),
                    "path": str(f),
                })
    return {"documents": docs}


@app.post("/admin/documents", status_code=201)
async def admin_upload_document(
    file: UploadFile = File(...),
    collection: str = Form(...),
    current_user: dict = Depends(require_admin),
):
    """Upload a new document and re-ingest it into Qdrant."""
    if collection not in COLLECTION_ACCESS_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid collection: {collection}")

    # Map collection to folder
    collection_to_folder = {
        "general": DATA_DIR / "general",
        "finance": DATA_DIR / "finance",
        "engineering": DATA_DIR / "engineering",
        "marketing": DATA_DIR / "marketing",
    }
    target_folder = collection_to_folder[collection]
    target_folder.mkdir(parents=True, exist_ok=True)
    target_path = target_folder / file.filename

    with open(target_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    # Ingest the single new document
    from ingestion.docling_parser import parse_document
    from ingestion.chunking import build_chunks
    from ingestion.ingest_pipeline import embed_texts, load_embedder
    from retrieval.retriever import upsert_chunks

    model = load_embedder()
    parsed = parse_document(target_path)
    access_roles = COLLECTION_ACCESS_ROLES[collection]
    chunks = build_chunks(parsed, collection=collection, access_roles=access_roles)
    texts = [c.content for c in chunks]
    vectors = embed_texts(model, texts)
    upsert_chunks(list(zip(chunks, vectors)))

    return {"status": "uploaded", "filename": file.filename, "chunks_indexed": len(chunks)}


@app.delete("/admin/documents/{filename}")
def admin_delete_document(filename: str, current_user: dict = Depends(require_admin)):
    """Remove a document from disk and from Qdrant."""
    deleted_files = 0
    for subfolder in ["general", "finance", "engineering", "marketing", "hr"]:
        target = DATA_DIR / subfolder / filename
        if target.exists():
            target.unlink()
            deleted_files += 1

    deleted_chunks = delete_by_source(filename)
    if deleted_files == 0:
        raise HTTPException(status_code=404, detail=f"Document '{filename}' not found")
    return {"status": "deleted", "chunks_removed": deleted_chunks}


# ── Health check ──────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    try:
        stats = get_collection_stats()
        return {"status": "ok", "qdrant": stats}
    except Exception as e:
        return {"status": "degraded", "error": str(e)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
