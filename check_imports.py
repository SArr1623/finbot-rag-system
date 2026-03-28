import sys
import os
from pathlib import Path

root = str(Path(__file__).parent.absolute())
sys.path.insert(0, root)

print(f"Checking root: {root}")
print(f"sys.path: {sys.path[:3]}")

try:
    print("Importing app...")
    import app
    print(f"app file: {app.__file__}")
    
    print("Importing app.config...")
    import app.config
    print("✅ app.config imported")
    
    print("Importing app.auth...")
    import app.auth
    print("✅ app.auth imported")
    
except Exception as e:
    import traceback
    traceback.print_exc()
