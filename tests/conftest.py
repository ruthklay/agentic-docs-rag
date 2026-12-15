import os

# Tests never call real APIs; make sure nothing accidentally needs keys.
os.environ.setdefault("RAG_TODAY", "2026-12-15")
