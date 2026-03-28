"""
output_guards.py — Output-side guardrails for FinBot.
Checks LLM responses before they are returned to the user.
"""
import re
import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class OutputGuardResult:
    passed: bool
    warnings: list[str] = field(default_factory=list)  # non-blocking warnings
    blocked: bool = False                                # True = response suppressed
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "warnings": self.warnings,
            "blocked": self.blocked,
            "reason": self.reason,
        }


# ── 1. Citation enforcement ────────────────────────────────────────────────────
def check_citation(response: str, retrieved_chunks: list[dict]) -> list[str]:
    """Warn if the response doesn't cite any source document."""
    warnings = []
    if not retrieved_chunks:
        return warnings

    source_docs = {c.get("source_document", "") for c in retrieved_chunks if c.get("source_document")}
    has_citation = any(
        doc.lower().replace("_", " ") in response.lower() or doc in response
        for doc in source_docs
    )
    if not has_citation:
        warnings.append(
            "⚠️ Source citation missing: This response could not be traced to a specific "
            "source document. Please verify the information independently."
        )
    return warnings


# ── 2. Grounding check (optional) ────────────────────────────────────────────
_FINANCIAL_FIGURE_PATTERN = re.compile(
    r"(?:₹|\$|USD|INR|EUR)\s*[\d,]+(?:\.\d+)?(?:\s*(?:million|billion|crore|lakh|thousand))?|"
    r"\b\d{1,3}(?:,\d{3})+(?:\.\d+)?\b"
)


def check_grounding(response: str, retrieved_chunks: list[dict]) -> list[str]:
    """
    Flag responses containing financial figures not traceable to retrieved chunks.
    Optional guard — appends a disclaimer rather than blocking.
    """
    warnings = []
    if not retrieved_chunks:
        return warnings

    response_figures = set(_FINANCIAL_FIGURE_PATTERN.findall(response))
    if not response_figures:
        return warnings

    # Combine all context text
    context_text = " ".join(c.get("content", "") for c in retrieved_chunks)
    ungrounded = [fig for fig in response_figures if fig not in context_text]

    if ungrounded:
        warnings.append(
            "⚠️ Grounding alert: This response contains figures or claims that may not be "
            "directly traceable to the retrieved documentation. Please verify with source documents."
        )
    return warnings


# ── 3. Cross-role leakage check (optional) ────────────────────────────────────
_COLLECTION_SIGNAL_TERMS: dict[str, list[str]] = {
    "finance": [
        "balance sheet", "net profit", "operating cash flow", "earnings per share",
        "budget allocation", "vendor payment", "quarterly revenue", "fiscal year",
        "investor", "ebitda", "p&l",
    ],
    "engineering": [
        "sla breach", "incident report", "microservice", "deployment pipeline",
        "api endpoint", "runbook", "system architecture", "on-call",
    ],
    "marketing": [
        "conversion rate", "campaign performance", "lead generation", "brand guidelines",
        "market share", "competitor analysis", "customer acquisition cost",
    ],
}


def check_cross_role_leakage(
    response: str,
    role: str,
    allowed_collections: list[str],
) -> list[str]:
    """Warn if response contains vocabulary from collections the user shouldn't access."""
    warnings = []
    response_lower = response.lower()

    for collection, signals in _COLLECTION_SIGNAL_TERMS.items():
        if collection in allowed_collections:
            continue  # User has access — no leak concern
        leaked = [term for term in signals if term in response_lower]
        if leaked:
            warnings.append(
                f"⚠️ Potential data scope issue: Response may reference {collection} information "
                f"which is outside your authorized scope. Please review."
            )
            logger.warning(f"Cross-role leakage: role={role}, collection={collection}, terms={leaked}")
            break

    return warnings


# ── Main entry ────────────────────────────────────────────────────────────────
def run_output_guards(
    response: str,
    retrieved_chunks: list[dict],
    role: str,
    allowed_collections: list[str],
) -> OutputGuardResult:
    """Run all output guardrails. Accumulates warnings; does not block unless critical."""
    all_warnings: list[str] = []

    all_warnings.extend(check_citation(response, retrieved_chunks))
    all_warnings.extend(check_grounding(response, retrieved_chunks))
    all_warnings.extend(check_cross_role_leakage(response, role, allowed_collections))

    return OutputGuardResult(passed=True, warnings=all_warnings)
