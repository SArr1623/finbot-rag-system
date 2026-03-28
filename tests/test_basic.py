import sys
import os
from pathlib import Path

# Add root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from routing.router import _keyword_route
from ingestion.ingest_pipeline import embed_query

def test_router_keywords():
    print("Testing router keywords...")
    assert _keyword_route("What is the revenue?") == "finance_route"
    assert _keyword_route("leave policy") == "hr_general_route"
    print("✅ Router keywords passed!")

def test_embedder_availability():
    print("Testing embedder...")
    vector = embed_query("test query")
    assert len(vector) == 384
    print("✅ Embedder passed!")

if __name__ == "__main__":
    try:
        test_router_keywords()
        test_embedder_availability()
        print("\n✨ All basic tests passed!")
    except Exception as e:
        print(f"❌ Tests failed: {e}")
