"""Runs on Vercel after dependencies are installed (see [tool.vercel.scripts] in pyproject.toml).

Downloads the local embedding model into .models/ so it ships inside the function and
cold starts never fetch it. The model is free and runs on CPU; no API key involved.
"""
import os
from pathlib import Path

from fastembed import TextEmbedding

root = Path(__file__).resolve().parent.parent
model = os.environ.get("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
if os.environ.get("EMBEDDING_PROVIDER", "fastembed") == "fastembed":
    TextEmbedding(model_name=model, cache_dir=str(root / ".models"))
    print(f"embedding model {model} ready in .models/")
