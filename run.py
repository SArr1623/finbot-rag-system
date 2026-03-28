import os
import sys
from pathlib import Path

# Add project root to sys.path and environment
root = str(Path(__file__).parent.absolute())
sys.path.insert(0, root)
os.environ["PYTHONPATH"] = root

if __name__ == "__main__":
    try:
        import uvicorn
        print(f"🚀 Starting FinBot FastAPI Backend from {root}...")
        # Running without reload for more stable path inheritance in this environment
        uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=False)
    except Exception as e:
        print(f"❌ Failed to start server: {e}")
