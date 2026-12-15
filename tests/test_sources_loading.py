from docs_rag.config import settings
from docs_rag.indexing import plan_sync
from docs_rag.loading import chunk_documents, load_documents
from docs_rag.sources import discover_files


def test_discovers_files_of_several_tools():
    files = discover_files(settings.source_dir)
    tools = {f.tool for f in files}
    assert {"kiro", "claude_code", "cursor"} <= tools
    assert all(f.sha256.startswith("sha256:") for f in files)
    assert not any(f.rel_path == "README.md" for f in files)  # not a tool file


def test_chunks_have_metadata_and_ascii_ids():
    files = discover_files(settings.source_dir)
    nodes = chunk_documents(load_documents(files))
    assert len(nodes) > len(files)
    ids = [n.id_ for n in nodes]
    assert len(ids) == len(set(ids))
    for n in nodes:
        assert n.id_.isascii()
        m = n.metadata
        assert m["tool"] and m["file"] and m["file_hash"]
        assert 1 <= m["line_start"] <= m["line_end"]
        # only tool/file/section go into the embedding text
        assert "file_hash" not in n.get_content(metadata_mode="embed")


def test_plan_sync_detects_changes():
    files = discover_files(settings.source_dir)
    a, b, c = files[0], files[1], files[2]
    manifest = {
        a.rel_path: {"hash": a.sha256, "doc_key": a.doc_key},
        b.rel_path: {"hash": "sha256:old", "doc_key": b.doc_key},
        "gone.md": {"hash": "sha256:x", "doc_key": "deadbeef"},
    }
    plan = plan_sync([a, b, c], manifest)
    assert plan.unchanged == [a]
    assert plan.changed == [b]
    assert plan.added == [c]
    assert list(plan.removed) == ["gone.md"]


def test_every_chunk_points_to_its_file():
    files = discover_files(settings.source_dir)
    for n in chunk_documents(load_documents(files)):
        assert n.ref_doc_id == n.metadata["file"]
