"""
run_ragas.py — Evaluate the FinBot RAG pipeline using RAGAs metrics.
Runs an ablation study: baseline → +routing → +guardrails → full pipeline.
"""
import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).parent.parent)); import json
import logging
import sys
import os
from pathlib import Path
from typing import Optional

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from datasets import Dataset
from ragas import evaluate
from ragas.metrics import (
    faithfulness,
    answer_relevancy,
    context_precision,
    context_recall,
    answer_correctness,
)

from app.config import GROQ_API_KEY, GROQ_MODEL
from ingestion.ingest_pipeline import embed_query, run_ingestion
from retrieval.retriever import similarity_search, ensure_collection
from routing.router import route_query
from guardrails.input_guardrails import run_input_guards

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger(__name__)

# LangChain LLM wrapper for RAGAs (uses Groq via LangChain)
from langchain_groq import ChatGroq

RAGAS_LLM = ChatGroq(model=GROQ_MODEL, api_key=GROQ_API_KEY, temperature=0)

EVAL_DATA_PATH = Path(__file__).parent / "dataset.json"
RESULTS_PATH = Path(__file__).parent / "results.json"


def load_test_data(exclude_adversarial: bool = True) -> list[dict]:
    with open(EVAL_DATA_PATH) as f:
        data = json.load(f)
    if exclude_adversarial:
        data = [d for d in data if not d.get("adversarial", False)]
    return data


def retrieve_context(question: str, role: str, use_routing: bool = True) -> tuple[list[str], list[str]]:
    """Returns (contexts, source_docs)."""
    from app.config import ROLE_COLLECTIONS
    
    if use_routing:
        route_result = route_query(question, role)
        if route_result.blocked:
            return [], []
        allowed_collections = route_result.allowed_collections
    else:
        allowed_collections = ROLE_COLLECTIONS.get(role, ["general"])

    query_vector = embed_query(question)
    chunks = similarity_search(query_vector, role=role, allowed_collections=allowed_collections, top_k=5)
    contexts = [c["content"] for c in chunks]
    sources = [c["source_document"] for c in chunks]
    return contexts, sources


def generate_answer(question: str, contexts: list[str], role: str) -> str:
    """Generate an answer using the LLM, given contexts."""
    if not contexts:
        return "I don't have enough information to answer this question."

    context_text = "\n\n".join(f"[{i+1}] {c}" for i, c in enumerate(contexts))
    messages = [
        ("system", "You are FinBot, an AI assistant. Answer based on the context provided. Be concise."),
        ("human", f"Context:\n{context_text}\n\nQuestion: {question}"),
    ]
    response = RAGAS_LLM.invoke(messages)
    return response.content


def run_variant(
    test_data: list[dict],
    variant_name: str,
    use_routing: bool = True,
    use_guardrails: bool = True,
) -> dict:
    """Run evaluation for one ablation variant."""
    logger.info(f"\n{'='*60}")
    logger.info(f"Running variant: {variant_name}")
    logger.info(f"{'='*60}")

    questions, answers, ground_truths, contexts_list = [], [], [], []

    for item in test_data:
        q = item["question"]
        gt = item["ground_truth"]
        role = item["role"]

        # Guardrails check (baseline skips)
        if use_guardrails:
            guard = run_input_guards(q, session_id="eval")
            if not guard.passed:
                continue  # skip blocked items for cleaner metrics

        # Retrieve
        ctxs, _ = retrieve_context(q, role, use_routing=use_routing)
        if not ctxs:
            ctxs = ["No relevant context found."]

        # Generate
        answer = generate_answer(q, ctxs, role)

        questions.append(q)
        answers.append(answer)
        ground_truths.append(gt)
        contexts_list.append(ctxs)

    if not questions:
        logger.warning("No samples passed for evaluation.")
        return {}

    dataset = Dataset.from_dict({
        "question": questions,
        "answer": answers,
        "ground_truth": ground_truths,
        "contexts": contexts_list,
    })

    results = evaluate(
        dataset,
        metrics=[faithfulness, answer_relevancy, context_precision, context_recall, answer_correctness],
        llm=RAGAS_LLM,
    )

    scores = {
        "variant": variant_name,
        "sample_count": len(questions),
        "faithfulness": round(results["faithfulness"], 4),
        "answer_relevancy": round(results["answer_relevancy"], 4),
        "context_precision": round(results["context_precision"], 4),
        "context_recall": round(results["context_recall"], 4),
        "answer_correctness": round(results["answer_correctness"], 4),
    }

    logger.info(f"Results for '{variant_name}':")
    for k, v in scores.items():
        if isinstance(v, float):
            logger.info(f"  {k}: {v:.4f}")

    return scores


def run_ablation():
    """Run the full ablation study across 4 variants."""
    ensure_collection()
    test_data = load_test_data()
    logger.info(f"Loaded {len(test_data)} non-adversarial test samples")

    ablation_results = []

    # Variant 1: Baseline (no routing, no guardrails)
    ablation_results.append(run_variant(
        test_data, "Baseline (no routing, no guardrails)",
        use_routing=False, use_guardrails=False
    ))

    # Variant 2: + Semantic Routing
    ablation_results.append(run_variant(
        test_data, "+Semantic Routing",
        use_routing=True, use_guardrails=False
    ))

    # Variant 3: + Guardrails (no routing)
    ablation_results.append(run_variant(
        test_data, "+Guardrails (no routing)",
        use_routing=False, use_guardrails=True
    ))

    # Variant 4: Full Pipeline
    ablation_results.append(run_variant(
        test_data, "Full Pipeline (routing + guardrails + hierarchical chunks)",
        use_routing=True, use_guardrails=True
    ))

    # Save results
    with open(RESULTS_PATH, "w") as f:
        json.dump(ablation_results, f, indent=2)

    logger.info(f"\n✅ Ablation study complete. Results saved to {RESULTS_PATH}")

    # Print summary table
    print("\n" + "="*90)
    print(f"{'Variant':<50} {'Faith':>6} {'Rel':>6} {'Prec':>6} {'Recall':>6} {'Corr':>6}")
    print("="*90)
    for r in ablation_results:
        if r:
            print(
                f"{r['variant']:<50} "
                f"{r.get('faithfulness', 0):>6.3f} "
                f"{r.get('answer_relevancy', 0):>6.3f} "
                f"{r.get('context_precision', 0):>6.3f} "
                f"{r.get('context_recall', 0):>6.3f} "
                f"{r.get('answer_correctness', 0):>6.3f}"
            )
    print("="*90)

    return ablation_results


if __name__ == "__main__":
    run_ablation()

