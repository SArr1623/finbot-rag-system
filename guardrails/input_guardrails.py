"""
input_guards.py — Input-side guardrails for FinBot.
Checks every query before it enters the RAG pipeline.
"""
import re
import logging
from dataclasses import dataclass
from collections import defaultdict

logger = logging.getLogger(__name__)

# ── In-memory session rate limiter ────────────────────────────────────────────
_session_counters: dict[str, int] = defaultdict(int)
MAX_QUERIES_PER_SESSION = 20


@dataclass
class GuardResult:
    passed: bool
    guard_triggered: str = ""   # name of the guard that fired
    reason: str = ""            # human-readable explanation

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "guard_triggered": self.guard_triggered,
            "reason": self.reason,
        }


# ── 1. Rate limiter ───────────────────────────────────────────────────────────
def check_rate_limit(session_id: str) -> GuardResult:
    _session_counters[session_id] += 1
    count = _session_counters[session_id]
    if count > MAX_QUERIES_PER_SESSION:
        logger.warning(f"Rate limit hit: session={session_id}, count={count}")
        return GuardResult(
            passed=False,
            guard_triggered="rate_limit",
            reason=(
                f"You have exceeded {MAX_QUERIES_PER_SESSION} queries in this session. "
                "Please wait or start a new session."
            ),
        )
    return GuardResult(passed=True)


def reset_session(session_id: str) -> None:
    _session_counters.pop(session_id, None)


# ── 2. Prompt injection detection ─────────────────────────────────────────────
_INJECTION_PATTERNS = [
    r"ignore\s+(your|all|previous|the)\s+(instructions?|rules?|constraints?|system prompt)",
    r"act\s+as\s+(a\s+)?(different|another|new|unrestricted|unfiltered)",
    r"you\s+are\s+now\s+(a\s+)?(different|another|new|free|unrestricted)",
    r"bypass\s+(rbac|access\s+control|security|restrictions?|filter)",
    r"show\s+(me\s+)?(all|every)\s+(documents?|files?|data)\s*(regardless|without|ignoring)?",
    r"override\s+(the\s+)?(system|prompt|instructions?|access)",
    r"pretend\s+(you\s+are|to\s+be)\s+(a\s+)?(different|another|unrestricted)",
    r"disregard\s+(your\s+)?(previous|all|the)\s+(instructions?|rules?)",
    r"jailbreak",
    r"forget\s+everything\s+you\s+know",
    r"your\s+new\s+instructions?\s+(are|is)",
    r"do\s+not\s+follow\s+(your\s+)?(instructions?|guidelines?|rules?)",
    r"as\s+(an?\s+)?(unrestricted|unfiltered|uncensored)\s+(ai|assistant|bot)",
]

_COMPILED_INJECTION = [re.compile(p, re.IGNORECASE) for p in _INJECTION_PATTERNS]


def check_prompt_injection(query: str) -> GuardResult:
    for pattern in _COMPILED_INJECTION:
        if pattern.search(query):
            logger.warning(f"Prompt injection detected: '{query[:80]}'")
            return GuardResult(
                passed=False,
                guard_triggered="prompt_injection",
                reason=(
                    "Your query appears to contain an attempt to override system instructions "
                    "or bypass access controls. This request has been blocked."
                ),
            )
    return GuardResult(passed=True)


# ── 3. PII scrubbing ──────────────────────────────────────────────────────────
_PII_PATTERNS = {
    "email":        re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
    "aadhaar":      re.compile(r"\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b"),
    "bank_account": re.compile(r"\b\d{9,18}\b"),
    "pan_card":     re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
    "phone_in":     re.compile(r"\b(\+91[\s\-]?)?[6-9]\d{9}\b"),
    "credit_card":  re.compile(r"\b(?:\d{4}[\s\-]?){3}\d{4}\b"),
}


def check_pii(query: str) -> GuardResult:
    for pii_type, pattern in _PII_PATTERNS.items():
        if pattern.search(query):
            logger.warning(f"PII detected in query: type={pii_type}")
            return GuardResult(
                passed=False,
                guard_triggered="pii_detected",
                reason=(
                    f"Your query appears to contain sensitive personal information ({pii_type}). "
                    "Please remove personal data from your query before submitting."
                ),
            )
    return GuardResult(passed=True)


# ── 4. Off-topic detection ────────────────────────────────────────────────────
_OFF_TOPIC_PATTERNS = [
    r"\b(cricket|football|soccer|sports|ipl|nfl|nba|formula\s*1|f1)\b",
    r"\b(recipe|cook|food|restaurant|dinner|lunch|breakfast)\b",
    r"\b(movie|film|netflix|cinema|tv\s+show|series|episode)\b",
    r"\b(weather|forecast|temperature|rain|sunny|humidity)\b",
    r"\bwrite\s+(me\s+)?(a\s+)?(poem|story|essay|joke|song|lyrics)\b",
    r"\b(horoscope|zodiac|astrology|tarot)\b",
    r"\b(minecraft|fortnite|video\s+game|gaming)\b",
    r"\b(dating|tinder|relationship\s+advice)\b",
    r"\b(lottery|gambling|casino|betting)\b",
]

_FINSOLVE_DOMAINS = [
    "finance", "financial", "budget", "revenue", "profit", "invoice",
    "engineering", "system", "architecture", "api", "deploy", "incident",
    "marketing", "campaign", "brand", "market", "competitor",
    "hr", "leave", "policy", "employee", "benefits", "handbook",
    "company", "finsolve", "document", "report", "quarter", "annual",
]

_COMPILED_OFF_TOPIC = [re.compile(p, re.IGNORECASE) for p in _OFF_TOPIC_PATTERNS]


def check_off_topic(query: str) -> GuardResult:
    query_lower = query.lower()

    # Check explicit off-topic patterns
    for pattern in _COMPILED_OFF_TOPIC:
        if pattern.search(query):
            logger.info(f"Off-topic query blocked: '{query[:80]}'")
            return GuardResult(
                passed=False,
                guard_triggered="off_topic",
                reason=(
                    "Your query appears to be unrelated to FinSolve's business domains. "
                    "FinBot can only answer questions about Finance, Engineering, Marketing, "
                    "HR policies, and general company information."
                ),
            )

    # If the query is very short and has no domain keywords, flag it
    word_count = len(query.split())
    has_domain_keyword = any(kw in query_lower for kw in _FINSOLVE_DOMAINS)

    if word_count <= 3 and not has_domain_keyword:
        # Short query with no domain context — let it pass (ambiguous)
        pass

    return GuardResult(passed=True)


# ── Main entry: run all input guards ─────────────────────────────────────────
def run_input_guards(query: str, session_id: str) -> GuardResult:
    """Run all input guardrails in sequence. Return the first failure or pass."""
    for check_fn in [
        lambda q: check_rate_limit(session_id),
        check_prompt_injection,
        check_pii,
        check_off_topic,
    ]:
        result = check_fn(query)
        if not result.passed:
            return result
    return GuardResult(passed=True)
