import logging
from evaluation.evaluate import run_ablation

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("🚀 Starting FinBot RAG Ablation Study...")
    run_ablation()
