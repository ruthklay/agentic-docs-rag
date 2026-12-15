"""Loading (SimpleDirectoryReader) and chunking (Node Parsers).

Chunking happens in two passes:
1. MarkdownNodeParser cuts every file by its headings, so a chunk never mixes
   two unrelated sections, and records the heading path ("Frontend rules/RTL").
2. SentenceSplitter cuts sections that are still longer than chunk_size tokens.

Every node keeps metadata that tells where it came from: tool, file, heading,
line range, file hash and modification time.
"""

from __future__ import annotations

from llama_index.core import Document, SimpleDirectoryReader
from llama_index.core.node_parser import MarkdownNodeParser, SentenceSplitter
from llama_index.core.schema import NodeRelationship, TextNode

from docs_rag.config import settings
from docs_rag.sources import SourceFile

# Metadata that helps the embedding (and the LLM) understand the chunk.
# The rest is kept for filtering and for showing sources, but is not embedded.
EMBED_METADATA = {"tool", "file", "section"}


def load_documents(files: list[SourceFile]) -> list[Document]:
    """Load the files with SimpleDirectoryReader and attach our own metadata."""
    if not files:
        return []
    by_path = {str(f.path): f for f in files}

    def file_metadata(path: str) -> dict:
        src = by_path[str(path)]
        return {
            "tool": src.tool,
            "file": src.rel_path,
            "doc_key": src.doc_key,
            "file_hash": src.sha256,
            "last_modified": src.last_modified,
        }

    reader = SimpleDirectoryReader(
        input_files=[f.path for f in files],
        file_metadata=file_metadata,
        exclude_hidden=False,  # tool folders (.kiro, .cursor, .claude) are hidden folders
        encoding="utf-8",
        filename_as_id=True,
    )
    documents = reader.load_data()
    for doc in documents:
        doc.id_ = doc.metadata["file"]
    return documents


def _line_of(text: str, char_idx: int | None) -> int:
    if char_idx is None or char_idx < 0:
        return 1
    return text.count("\n", 0, char_idx) + 1


def chunk_documents(documents: list[Document]) -> list[TextNode]:
    """Split documents into nodes with stable ids and location metadata."""
    md_parser = MarkdownNodeParser()
    splitter = SentenceSplitter(chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap)

    all_nodes: list[TextNode] = []
    for doc in documents:
        sections = md_parser.get_nodes_from_documents([doc])
        nodes = splitter.get_nodes_from_documents(sections)

        search_from = 0
        for i, node in enumerate(nodes):
            content = node.get_content()
            start = doc.text.find(content[:200], search_from)
            if start == -1:
                start = doc.text.find(content[:200])
            else:
                search_from = start
            end = start + len(content) if start != -1 else -1

            header_path = (node.metadata.pop("header_path", "") or "").strip("/")
            heading = _first_heading(content) or (header_path.split("/")[-1] if header_path else "")
            section = " > ".join([p for p in header_path.split("/") if p] + ([heading] if heading else []))

            node.metadata.update(
                {
                    "heading": heading,
                    "section": section,
                    "header_path": header_path,
                    "line_start": _line_of(doc.text, start),
                    "line_end": _line_of(doc.text, end),
                    "chunk_index": i,
                }
            )
            # Pinecone ids must be ASCII: "<sha1(file)>#<chunk number>".
            # The shared prefix lets us delete all chunks of a file when it changes.
            node.id_ = f"{doc.metadata['doc_key']}#{i:04d}"
            # Point every chunk at its file (not at the intermediate section node),
            # so all chunks of a file can be deleted together when it changes.
            node.relationships = {NodeRelationship.SOURCE: doc.as_related_node_info()}
            node.excluded_embed_metadata_keys = [k for k in node.metadata if k not in EMBED_METADATA]
            node.excluded_llm_metadata_keys = [
                k for k in node.metadata if k not in EMBED_METADATA | {"line_start", "line_end"}
            ]
            all_nodes.append(node)
    return all_nodes


def _first_heading(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip()
    return ""
