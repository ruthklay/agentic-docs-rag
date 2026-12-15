"""Embedding + VectorStoreIndex + vector storage, with incremental sync.

Two storage backends, chosen automatically:
- Pinecone (when PINECONE_API_KEY is set) - the target backend of the project.
- Local (otherwise) - LlamaIndex's built-in vector store, persisted to data/vector_store/.
  Useful when Pinecone is not reachable; the rest of the app does not change.

The md files keep changing while the coding tools work, so instead of
re-indexing everything on every run we keep a manifest (file -> hash).
On sync, only new/changed files are embedded again, and the vectors of
changed/deleted files are removed first.
"""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from llama_index.core import StorageContext, VectorStoreIndex, load_index_from_storage

from docs_rag.config import get_embed_model, require_env, settings
from docs_rag.loading import chunk_documents, load_documents
from docs_rag.sources import SourceFile, discover_files

LOCAL_STORE_DIR: Path = settings.data_dir / "vector_store"


def backend() -> str:
    return "pinecone" if os.getenv("PINECONE_API_KEY") else "local"


# ------------------------------------------------------------ pinecone ---


@lru_cache
def get_pinecone_index():
    from pinecone import Pinecone, ServerlessSpec

    pc = Pinecone(api_key=require_env("PINECONE_API_KEY"))
    if not pc.has_index(settings.pinecone_index):
        print(f"Creating Pinecone index '{settings.pinecone_index}' ...")
        pc.create_index(
            name=settings.pinecone_index,
            dimension=settings.embed_dimension,
            metric="cosine",
            spec=ServerlessSpec(cloud=settings.pinecone_cloud, region=settings.pinecone_region),
        )
    return pc.Index(settings.pinecone_index)


def get_pinecone_vector_store():
    from llama_index.vector_stores.pinecone import PineconeVectorStore

    return PineconeVectorStore(pinecone_index=get_pinecone_index(), namespace=settings.pinecone_namespace)


def _delete_pinecone_file(doc_key: str) -> None:
    index = get_pinecone_index()
    for page in index.list(prefix=f"{doc_key}#", namespace=settings.pinecone_namespace):
        ids = [v.id for v in page.vectors]
        if ids:
            index.delete(ids=ids, namespace=settings.pinecone_namespace)


# --------------------------------------------------------------- local ---


def _load_local_index() -> VectorStoreIndex:
    if (LOCAL_STORE_DIR / "docstore.json").exists():
        storage = StorageContext.from_defaults(persist_dir=str(LOCAL_STORE_DIR))
        return load_index_from_storage(storage, embed_model=get_embed_model())
    return VectorStoreIndex([], embed_model=get_embed_model())


# ---------------------------------------------------------------- open ---


def load_index() -> VectorStoreIndex:
    """Open the existing index for querying."""
    if backend() == "pinecone":
        return VectorStoreIndex.from_vector_store(get_pinecone_vector_store(), embed_model=get_embed_model())
    if not (LOCAL_STORE_DIR / "docstore.json").exists():
        raise RuntimeError("The local index is empty - run `python -m scripts.prepare` first.")
    return _load_local_index()


# ---------------------------------------------------------------- sync ---


@dataclass
class SyncPlan:
    added: list[SourceFile] = field(default_factory=list)
    changed: list[SourceFile] = field(default_factory=list)
    removed: dict[str, dict] = field(default_factory=dict)  # rel_path -> old manifest entry
    unchanged: list[SourceFile] = field(default_factory=list)

    @property
    def to_index(self) -> list[SourceFile]:
        return self.added + self.changed

    def summary(self) -> str:
        return (
            f"added={len(self.added)} changed={len(self.changed)} "
            f"removed={len(self.removed)} unchanged={len(self.unchanged)}"
        )


def manifest_path() -> Path:
    """One manifest per backend, so switching backends re-indexes everything."""
    return settings.data_dir / f"index_manifest.{backend()}.json"


def read_manifest() -> dict[str, dict]:
    path = manifest_path()
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def write_manifest(manifest: dict[str, dict]) -> None:
    path = manifest_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")


def plan_sync(files: list[SourceFile], manifest: dict[str, dict]) -> SyncPlan:
    """Compare files on disk with the manifest. Pure function - easy to test."""
    plan = SyncPlan()
    current = {f.rel_path: f for f in files}
    for rel_path, f in current.items():
        old = manifest.get(rel_path)
        if old is None:
            plan.added.append(f)
        elif old["hash"] != f.sha256:
            plan.changed.append(f)
        else:
            plan.unchanged.append(f)
    for rel_path, entry in manifest.items():
        if rel_path not in current:
            plan.removed[rel_path] = entry
    return plan


def sync_index(full: bool = False) -> SyncPlan:
    """Bring the vector store in line with the md files on disk."""
    files = discover_files(settings.source_dir)
    if not files:
        raise RuntimeError(f"No agent documentation files found under {settings.source_dir}")

    use_pinecone = backend() == "pinecone"
    print(f"[index] backend: {backend()}")
    manifest = {} if full else read_manifest()
    if full:
        if use_pinecone:
            try:
                get_pinecone_vector_store().clear()
            except Exception:  # the namespace does not exist yet - nothing to clear
                pass
        else:
            shutil.rmtree(LOCAL_STORE_DIR, ignore_errors=True)

    plan = plan_sync(files, manifest)
    print(f"[index] {plan.summary()}")

    local_index = None if use_pinecone else _load_local_index()

    # 1. remove the old vectors of changed / deleted files
    stale = [(f.rel_path, f.doc_key) for f in plan.changed]
    stale += [(rel_path, entry["doc_key"]) for rel_path, entry in plan.removed.items()]
    for rel_path, doc_key in stale:
        if use_pinecone:
            _delete_pinecone_file(doc_key)
        else:
            local_index.delete_ref_doc(rel_path, delete_from_docstore=True)
    for rel_path in plan.removed:
        manifest.pop(rel_path, None)

    # 2. embed and store new / changed files
    if plan.to_index:
        nodes = chunk_documents(load_documents(plan.to_index))
        if use_pinecone:
            storage_context = StorageContext.from_defaults(vector_store=get_pinecone_vector_store())
            VectorStoreIndex(nodes, storage_context=storage_context, embed_model=get_embed_model(), show_progress=True)
        else:
            local_index.insert_nodes(nodes, show_progress=True)
        print(f"[index] embedded and stored {len(nodes)} chunks")

    if local_index is not None and (plan.to_index or stale):
        local_index.storage_context.persist(persist_dir=str(LOCAL_STORE_DIR))

    for f in plan.to_index:
        manifest[f.rel_path] = {"hash": f.sha256, "doc_key": f.doc_key, "tool": f.tool}
    write_manifest(manifest)
    return plan
