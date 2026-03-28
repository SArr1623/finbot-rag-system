"""
router.py — Semantic query router using semantic-router library.
Routes queries to one of 5 intent categories, then intersects with user role.
"""
import logging
from typing import Optional

from app.config import ROLE_COLLECTIONS

logger = logging.getLogger(__name__)

from routing.routes_config import ROUTE_COLLECTION_MAP, ROUTES

# ── Semantic Router setup ─────────────────────────────────────────────────────
try:
    from semantic_router import Route, RouteLayer
    from semantic_router.encoders import FastEmbedEncoder

    _routes = ROUTES

    _encoder = FastEmbedEncoder()
    _route_layer = RouteLayer(encoder=_encoder, routes=_routes)
    SEMANTIC_ROUTER_AVAILABLE = True
    logger.info("Semantic router initialized with FastEmbedEncoder")

except Exception as e:
    SEMANTIC_ROUTER_AVAILABLE = False
    _route_layer = None
    logger.warning(f"semantic-router unavailable ({e}), using keyword fallback")


# ── Keyword fallback router ───────────────────────────────────────────────────
_KEYWORD_MAP = {
    "finance_route": [
        "revenue", "budget", "profit", "earnings", "financial", "invoice",
        "vendor payment", "balance sheet", "cash flow", "investor", "fiscal",
        "quarterly report", "annual report", "expenditure", "expense",
    ],
    "engineering_route": [
        "architecture", "api", "system", "deployment", "incident", "runbook",
        "sla", "service", "microservice", "database", "code", "sprint",
        "onboard engineer", "repository", "infrastructure", "devops",
    ],
    "marketing_route": [
        "campaign", "brand", "market share", "competitor", "customer acquisition",
        "conversion rate", "lead generation", "marketing channel", "advertising",
        "content strategy", "social media", "kpi marketing",
    ],
    "hr_general_route": [
        "leave policy", "vacation", "benefits", "code of conduct", "grievance",
        "performance review", "remote work", "parental leave", "health insurance",
        "employee handbook", "reimbursement", "hr policy",
    ],
}


def _keyword_route(query: str) -> str:
    query_lower = query.lower()
    scores: dict[str, int] = {route: 0 for route in _KEYWORD_MAP}
    for route, keywords in _KEYWORD_MAP.items():
        for kw in keywords:
            if kw in query_lower:
                scores[route] += 1
    best = max(scores, key=lambda r: scores[r])
    if scores[best] == 0:
        return "cross_department_route"
    return best


# ── Public API ────────────────────────────────────────────────────────────────
class RouteResult:
    def __init__(self, route_name: str, allowed_collections: list[str],
                 blocked: bool = False, reason: str = ""):
        self.route_name = route_name
        self.allowed_collections = allowed_collections
        self.blocked = blocked
        self.reason = reason

    def to_dict(self) -> dict:
        return {
            "route_name": self.route_name,
            "allowed_collections": self.allowed_collections,
            "blocked": self.blocked,
            "reason": self.reason,
        }


def route_query(query: str, role: str) -> RouteResult:
    """
    Route a query to a collection set, intersected with the user's role.
    Returns a RouteResult indicating allowed collections or a blocked state.
    """
    # 1. Determine route
    if SEMANTIC_ROUTER_AVAILABLE and _route_layer:
        try:
            result = _route_layer(query)
            route_name = result.name if result.name else "cross_department_route"
        except Exception:
            route_name = _keyword_route(query)
    else:
        route_name = _keyword_route(query)

    # 2. Get target collections for this route
    target_collections = ROUTE_COLLECTION_MAP.get(route_name, ["general"])

    # 3. Intersect with user's allowed collections
    user_allowed = set(ROLE_COLLECTIONS.get(role, ["general"]))
    accessible = [c for c in target_collections if c in user_allowed]

    # 4. Log for auditability
    logger.info(f"ROUTE | role={role} | route={route_name} | target={target_collections} | accessible={accessible}")

    # 5. Return
    if not accessible:
        # User's role doesn't have access to the routed collection
        route_collection_names = ", ".join(target_collections)
        return RouteResult(
            route_name=route_name,
            allowed_collections=[],
            blocked=True,
            reason=(
                f"Your role ('{role}') does not have access to {route_collection_names} documents. "
                f"Please contact your administrator if you believe this is incorrect."
            ),
        )

    return RouteResult(route_name=route_name, allowed_collections=accessible)
