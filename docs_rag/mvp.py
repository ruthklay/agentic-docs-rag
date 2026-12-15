"""Phase A - the MVP: Retrieve -> Postprocess -> Synthesize.

Kept as a reference implementation. The app uses the event-driven workflow
(docs_rag/workflow), which is the same pipeline split into steps.

Run:  python -m docs_rag.mvp "How do I install the project?"
"""

from __future__ import annotations

import sys

from llama_index.core import get_response_synthesizer
from llama_index.core.postprocessor import SimilarityPostprocessor
from llama_index.core.query_engine import RetrieverQueryEngine

from docs_rag.config import get_llm, require_env, settings
from docs_rag.indexing import load_index
from docs_rag.prompts import QA_PROMPT


def build_postprocessors() -> list:
    """Drop weak matches, then (optionally) rerank with Cohere."""
    postprocessors: list = [SimilarityPostprocessor(similarity_cutoff=settings.min_vector_score)]
    if settings.use_rerank:
        from llama_index.postprocessor.cohere_rerank import CohereRerank

        postprocessors.append(
            CohereRerank(
                api_key=require_env("COHERE_API_KEY"),
                model=settings.rerank_model,
                top_n=settings.rerank_top_n,
            )
        )
    return postprocessors


def build_query_engine() -> RetrieverQueryEngine:
    index = load_index()
    retriever = index.as_retriever(similarity_top_k=settings.similarity_top_k)
    synthesizer = get_response_synthesizer(
        llm=get_llm(), response_mode="compact", text_qa_template=QA_PROMPT
    )
    return RetrieverQueryEngine(
        retriever=retriever,
        response_synthesizer=synthesizer,
        node_postprocessors=build_postprocessors(),
    )


def main() -> None:
    question = " ".join(sys.argv[1:]) or "How do I install the project?"
    response = build_query_engine().query(question)
    print(response.response)
    print("\nSources:")
    for sn in response.source_nodes:
        m = sn.node.metadata
        print(f"  [{sn.score:.2f}] {m['tool']}: {m['file']} - {m.get('section', '')}")


if __name__ == "__main__":
    main()
