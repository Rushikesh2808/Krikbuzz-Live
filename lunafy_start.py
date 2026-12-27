import os
import sys
from pathlib import Path
import uvicorn

backend_dir = Path(__file__).resolve().parent / "backend"

os.chdir(backend_dir)
sys.path.insert(0, str(backend_dir))

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=3000,
        workers=1
    )