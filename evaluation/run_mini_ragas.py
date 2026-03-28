import json
import logging
import sys
import os
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from datasets import Dataset
from ragas import evaluate
from ragas.metrics import (
    faithfulness,
    answer_relevancy,
    context_precision,
    context_recall,
)

from config import GROQ_API_KEY, GROQ_MODEL
from ingestion.ingest import embed_query
from retrieval.qdrant_store import similarity_search
from retrieval.router import route_query
from langchain_groq import ChatGroq

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

RAGAS_LLM = ChatGroq(model=GROQ_MODEL, api_key=GROQ_API_KEY, temperature=0)

def run_mini_eval():
    # Load just 3 samples (General, Finance, Engineering)
    with open("eval/test_dataset.json") as f:
        full_data = json.load(f)
    
    test_data = [
        full_data[0], # HR/General
        full_data[12], # Finance
        full_data[22], # Engineering
    ]

    variants = [
        {"name": "Baseline (No Routing)", "use_routing": False},
        {"name": "Full Pipeline (+Routing)", "use_routing": True}
    ]

    ablation_results = []

    for var in variants:
        print(f"\n--- Evaluating {var['name']} ---")
        questions, answers, ground_truths, contexts_list = [], [], [], []
        
        for item in test_data:
            q, gt, role = item["question"], item["ground_truth"], item["role"]
            
            # Retrieve
            if var["use_routing"]:
                route = route_query(q, role)
                allowed = route.allowed_collections
            else:
                allowed = ["general", "finance", "engineering", "marketing"]
            
            chunks = similarity_search(embed_query(q), role=role, allowed_collections=allowed, top_k=3)
            ctxs = [c["content"] for c in chunks] or ["No context"]
            
            # Generate
            messages = [
                ("system", "You are FinBot. Answer concisely from context."),
                ("human", f"Context: {ctxs}\nQuestion: {q}")
            ]
            ans = RAGAS_LLM.invoke(messages).content
            
            questions.append(q)
            answers.append(ans)
            ground_truths.append(gt)
            contexts_list.append(ctxs)

        ds = Dataset.from_dict({"question": questions, "answer": answers, "ground_truth": ground_truths, "contexts": contexts_list})
        res = evaluate(ds, metrics=[faithfulness, answer_relevancy, context_precision, context_recall], llm=RAGAS_LLM)
        
        ablation_results.append({
            "variant": var["name"],
            "faithfulness": round(res["faithfulness"], 3),
            "answer_relevancy": round(res["answer_relevancy"], 3),
            "context_precision": round(res["context_precision"], 3),
            "context_recall": round(res["context_recall"], 3)
        })

    with open("eval/mini_results.json", "w") as f:
        json.dump(ablation_results, f, indent=2)
    print("\n✅ Mini-ablation complete!")

if __name__ == "__main__":
    run_mini_eval()
