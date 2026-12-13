from functools import lru_cache
from time import perf_counter
from typing import Any

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_ollama import ChatOllama

from backend.app.config import settings
from backend.app.prompts import CHAT_PROMPT, SYSTEM_GUARDRAILS
from backend.app.services.text_utils import is_small_talk


@lru_cache(maxsize=1)
def get_embeddings() -> HuggingFaceEmbeddings:
    return HuggingFaceEmbeddings(
        model_name=settings.embedding_model,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )


@lru_cache(maxsize=1)
def get_vector_store() -> Chroma:
    settings.ensure_directories()
    return Chroma(
        collection_name=settings.chroma_collection,
        embedding_function=get_embeddings(),
        persist_directory=str(settings.chroma_dir),
    )


@lru_cache(maxsize=1)
def get_chat_model(json_mode: bool = False) -> ChatOllama:
    return ChatOllama(
        model=settings.ollama_model,
        base_url=settings.ollama_base_url,
        temperature=settings.ollama_temperature,
        num_predict=settings.ollama_num_predict,
        num_ctx=settings.ollama_num_ctx,
        format="json" if json_mode else "",
    )


def retrieve_documents(
    query: str,
    k: int | None = None,
    document_ids: list[str] | None = None,
) -> list[tuple[Document, float]]:
    store = get_vector_store()
    query_filter: dict[str, Any] | None = None
    if document_ids:
        query_filter = {"document_id": {"$in": document_ids}}
    results = store.similarity_search_with_relevance_scores(
        query,
        k=k or settings.retrieval_k,
        filter=query_filter,
    )
    return [(doc, float(score)) for doc, score in results]


def make_context(results: list[tuple[Document, float]]) -> tuple[str, list[dict[str, Any]]]:
    blocks: list[str] = []
    sources: list[dict[str, Any]] = []
    seen: set[tuple[str, str, int]] = set()
    source_number = 0
    for doc, score in results:
        metadata = doc.metadata or {}
        filename = str(metadata.get("source", "Unknown document"))
        page = int(metadata.get("page", 0) or 0)
        document_id = str(metadata.get("document_id", ""))
        key = (document_id, filename, page)
        if key not in seen:
            seen.add(key)
            source_number += 1
            source_id = f"S{source_number}"
            sources.append({
                "source_id": source_id,
                "document_id": document_id,
                "document_name": filename,
                "page": page,
                "relevance": round(score, 4),
                "supporting_context": doc.page_content[:1800],
            })
        else:
            source_id = next(
                item["source_id"] for item in sources
                if item["document_id"] == document_id and item["document_name"] == filename and item["page"] == page
            )
        blocks.append(
            f"[{source_id} | document={filename} | page={page} | relevance={score:.3f}]\n"
            f"{doc.page_content}"
        )
    return "\n\n---\n\n".join(blocks), sources


def ask_documents(question: str, document_ids: list[str] | None = None) -> dict[str, Any]:
    started = perf_counter()
    if is_small_talk(question):
        response = (
            "Hello! I'm QA Copilot. I can help analyze requirements, answer questions, "
            "and generate QA artifacts from your uploaded documents."
            if question.strip().lower().rstrip(".!?, ") in {"hi", "hello", "hey", "good morning", "good afternoon", "good evening"}
            else "I'm ready to assist with your testing and requirements analysis. Upload your documents and let's begin."
            if question.strip().lower().rstrip(".!?, ") in {"how are you", "how's it going", "whats up", "what's up"}
            else "You're welcome. Let me know if you need test cases, scenarios, summaries, or requirement analysis."
            if question.strip().lower().rstrip(".!?, ") in {"thank you", "thanks", "thx"}
            else "I'm QA Copilot, your requirements analysis and test design assistant. I work from the documents you upload."
        )
        return {
            "answer": response,
            "sources": [],
            "retrieved_chunks": 0,
            "is_greeting": True,
            "model": settings.ollama_model,
            "processing_ms": int((perf_counter() - started) * 1000),
        }

    results = retrieve_documents(question, document_ids=document_ids)
    useful = [item for item in results if item[1] >= settings.retrieval_min_relevance]
    if not useful:
        response = "I couldn't find this information in the uploaded documents. Please upload a relevant specification or ask about a requirement that is documented."
        return {
            "answer": response,
            "sources": [],
            "retrieved_chunks": len(results),
            "is_greeting": False,
            "model": settings.ollama_model,
            "processing_ms": int((perf_counter() - started) * 1000),
        }

    context, sources = make_context(useful)
    prompt = CHAT_PROMPT.format(question=question, context=context)
    answer = get_chat_model().invoke([
        SystemMessage(content=SYSTEM_GUARDRAILS),
        HumanMessage(content=prompt),
    ]).content
    if isinstance(answer, list):
        answer = "\n".join(str(part) for part in answer)
    return {
        "answer": str(answer).strip(),
        "sources": sources,
        "retrieved_chunks": len(useful),
        "is_greeting": False,
        "model": settings.ollama_model,
        "processing_ms": int((perf_counter() - started) * 1000),
    }
