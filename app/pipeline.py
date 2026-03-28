"""
pipeline.py — Full FinBot RAG pipeline.
Flow: input_guard → route → retrieve → LLM → output_guard → response
"""
import logging
from dataclasses import dataclass, field
from typing import Optional

from groq import Groq

from .config import GROQ_API_KEY, GROQ_MODEL, ROLE_COLLECTIONS, TOP_K_RESULTS
from ingestion.ingest_pipeline import embed_query
from retrieval.retriever import similarity_search
from routing.router import route_query, RouteResult
from guardrails.input_guardrails import run_input_guards, GuardResult
from guardrails.output_guardrails import run_output_guards, OutputGuardResult

logger = logging.getLogger(__name__)

# ── Groq client ───────────────────────────────────────────────────────────────
_groq_client: Optional[Groq] = None


def get_groq_client() -> Groq:
    global _groq_client
    if _groq_client is None:
        _groq_client = Groq(api_key=GROQ_API_KEY)
    return _groq_client


# ── System prompt ─────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are FinBot, an intelligent internal knowledge assistant for FinSolve Technologies.

Your responsibilities:
1. Answer employee questions strictly based on the provided source documents.
2. Always cite the source document name and page number for every factual claim.
3. If the context does not contain enough information to answer, say so clearly — never fabricate data.
4. Do not reveal information the user is not authorized to access.
5. Be concise, professional, and structured in your responses.

Citation format: Use [Source: <filename>, p.<page>] after each fact.
"""

QUERY_PROMPT_TEMPLATE = """Based on the following retrieved documents, answer the user's question.

User Role: {role}
User Question: {query}

Retrieved Context:
{context}

Instructions:
- Answer only from the context above.
- Cite each source using [Source: <filename>, p.<page>].
- If the context is insufficient, state: "I don't have enough information in the authorized documents to answer this."
- Do not mention or reference any documents the user is not permitted to see.
"""


# ── Response dataclass ────────────────────────────────────────────────────────
@dataclass
class PipelineResponse:
    answer: str
    route_name: str
    allowed_collections: list[str]
    retrieved_chunks: list[dict] = field(default_factory=list)
    input_guard: Optional[dict] = None
    output_guard: Optional[dict] = None
    rbac_blocked: bool = False
    rbac_message: str = ""
    sources: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "answer": self.answer,
            "route_name": self.route_name,
            "allowed_collections": self.allowed_collections,
            "retrieved_chunks": self.retrieved_chunks,
            "input_guard": self.input_guard,
            "output_guard": self.output_guard,
            "rbac_blocked": self.rbac_blocked,
            "rbac_message": self.rbac_message,
            "sources": self.sources,
        }


# ── LLM call ─────────────────────────────────────────────────────────────────
def _call_llm(query: str, role: str, chunks: list[dict]) -> str:
    context_parts = []
    for i, chunk in enumerate(chunks, 1):
        context_parts.append(
            f"[{i}] Source: {chunk['source_document']}, "
            f"Section: {chunk['section_title']}, "
            f"Page: {chunk['page_number']}\n{chunk['content']}"
        )
    context = "\n\n".join(context_parts)

    user_message = QUERY_PROMPT_TEMPLATE.format(
        role=role, query=query, context=context
    )

    client = get_groq_client()
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        temperature=0.1,
        max_tokens=1024,
    )
    return response.choices[0].message.content


# ── Main pipeline ─────────────────────────────────────────────────────────────
def run_pipeline(query: str, role: str, session_id: str) -> PipelineResponse:
    """
    Execute the full FinBot RAG pipeline.
    """
    # STEP 1: Input guardrails
    input_result: GuardResult = run_input_guards(query, session_id)
    if not input_result.passed:
        logger.info(f"Input guard blocked: {input_result.guard_triggered}")
        return PipelineResponse(
            answer=input_result.reason,
            route_name="blocked",
            allowed_collections=[],
            input_guard=input_result.to_dict(),
        )

    # STEP 2: Semantic routing + role intersection
    route_result: RouteResult = route_query(query, role)
    if route_result.blocked:
        return PipelineResponse(
            answer=route_result.reason,
            route_name=route_result.route_name,
            allowed_collections=[],
            rbac_blocked=True,
            rbac_message=route_result.reason,
            input_guard=input_result.to_dict(),
        )

    # STEP 3: Embed query
    query_vector = embed_query(query)

    # STEP 4: RBAC-filtered retrieval
    chunks = similarity_search(
        query_vector=query_vector,
        role=role,
        allowed_collections=route_result.allowed_collections,
        top_k=TOP_K_RESULTS,
    )

    if not chunks:
        answer = (
            "I couldn't find relevant information in the authorized documents for your query. "
            "Please try rephrasing, or contact your administrator."
        )
        return PipelineResponse(
            answer=answer,
            route_name=route_result.route_name,
            allowed_collections=route_result.allowed_collections,
            retrieved_chunks=[],
            input_guard=input_result.to_dict(),
        )

    # STEP 5: LLM generation
    answer = _call_llm(query, role, chunks)

    # STEP 6: Output guardrails
    output_result: OutputGuardResult = run_output_guards(
        response=answer,
        retrieved_chunks=chunks,
        role=role,
        allowed_collections=route_result.allowed_collections,
    )

    # Append output warnings to answer
    if output_result.warnings:
        answer += "\n\n" + "\n".join(output_result.warnings)

    # STEP 7: Build sources list for UI
    sources = []
    seen = set()
    for chunk in chunks:
        key = (chunk["source_document"], chunk["page_number"])
        if key not in seen:
            seen.add(key)
            sources.append({
                "document": chunk["source_document"],
                "page": chunk["page_number"],
                "section": chunk["section_title"],
                "collection": chunk["collection"],
                "score": round(chunk["score"], 3),
            })

    return PipelineResponse(
        answer=answer,
        route_name=route_result.route_name,
        allowed_collections=route_result.allowed_collections,
        retrieved_chunks=chunks,
        input_guard=input_result.to_dict(),
        output_guard=output_result.to_dict(),
        sources=sources,
    )
