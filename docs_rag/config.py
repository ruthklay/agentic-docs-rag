"""Central configuration: environment variables, paths and model factories.

Every module reads settings from here, so changing a model or a threshold
happens in one place (or in the .env file).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# Some networks inspect HTTPS traffic with their own certificate.
# truststore makes Python trust the operating system certificate store,
# so calls to Cohere / Pinecone work behind such filters too.
try:
    import truststore

    truststore.inject_into_ssl()
except Exception:  # pragma: no cover - truststore is optional
    pass

from docs_rag.net import install_http_retries

install_http_retries()

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _env(name: str, default: str) -> str:
    value = os.getenv(name)
    return value if value not in (None, "") else default


@dataclass(frozen=True)
class Settings:
    # --- data locations ---
    source_dir: Path = field(
        default_factory=lambda: (PROJECT_ROOT / _env("SOURCE_PROJECT_DIR", "data/source_project")).resolve()
    )
    data_dir: Path = PROJECT_ROOT / "data"

    # --- models ---
    llm_model: str = field(default_factory=lambda: _env("COHERE_LLM_MODEL", "command-a-03-2025"))
    embed_model: str = field(default_factory=lambda: _env("COHERE_EMBED_MODEL", "embed-multilingual-v3.0"))
    rerank_model: str = field(default_factory=lambda: _env("COHERE_RERANK_MODEL", "rerank-v3.5"))
    use_rerank: bool = field(default_factory=lambda: _env("USE_RERANK", "true").lower() == "true")

    # --- pinecone ---
    pinecone_index: str = field(default_factory=lambda: _env("PINECONE_INDEX", "agentic-docs"))
    pinecone_namespace: str = field(default_factory=lambda: _env("PINECONE_NAMESPACE", "tasknest"))
    pinecone_cloud: str = field(default_factory=lambda: _env("PINECONE_CLOUD", "aws"))
    pinecone_region: str = field(default_factory=lambda: _env("PINECONE_REGION", "us-east-1"))
    embed_dimension: int = 1024  # embed-*-v3.0 models return 1024-dim vectors

    # --- chunking ---
    chunk_size: int = 512
    chunk_overlap: int = 50

    # --- retrieval & validation thresholds ---
    similarity_top_k: int = 8   # how many nodes to fetch from Pinecone
    rerank_top_n: int = 4       # how many nodes survive the reranker
    min_vector_score: float = field(default_factory=lambda: float(_env("MIN_VECTOR_SCORE", "0.25")))
    min_rerank_score: float = field(default_factory=lambda: float(_env("MIN_RERANK_SCORE", "0.15")))
    max_search_attempts: int = 2  # original query + one rewritten query

    @property
    def knowledge_path(self) -> Path:
        return self.data_dir / "knowledge.json"


settings = Settings()


def today() -> date:
    """'Today' for time-based questions. RAG_TODAY=YYYY-MM-DD overrides it (useful for demos)."""
    override = os.getenv("RAG_TODAY")
    return date.fromisoformat(override) if override else date.today()


def require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"Missing environment variable {name}. Copy .env.example to .env and fill it in."
        )
    return value


@lru_cache
def get_llm():
    from llama_index.llms.cohere import Cohere

    from llama_index.core.types import PydanticProgramMode

    # Cohere tool calling flattens nested schemas (a list of objects becomes a list of
    # strings), so structured output is produced as JSON text and validated by Pydantic.
    return Cohere(
        model=settings.llm_model,
        api_key=require_env("COHERE_API_KEY"),
        temperature=0.1,
        pydantic_program_mode=PydanticProgramMode.LLM,
    )


@lru_cache
def get_embed_model():
    from llama_index.embeddings.cohere import CohereEmbedding

    # input_type is left empty on purpose: LlamaIndex then sends
    # "search_document" when indexing and "search_query" when querying,
    # which is what Cohere v3 models expect.
    return CohereEmbedding(api_key=require_env("COHERE_API_KEY"), model_name=settings.embed_model)
