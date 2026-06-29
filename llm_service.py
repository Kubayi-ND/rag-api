"""LLM service implementing grounded RAG over the company knowledge base.

The assistant answers strictly from retrieved company documents and cites its
sources. When the knowledge base does not contain the answer, it says so rather
than fabricating information. This is the core correctness property for a
knowledge-retention tool: never present invented details as company fact.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Iterator

import ollama

from config import settings

logger = logging.getLogger(__name__)

NOT_FOUND_MESSAGE = (
    "I couldn't find anything about that in the company knowledge base. "
    "It may not be documented yet, or you might try rephrasing your question. "
    "If this should be documented, consider asking a teammate to add it."
)


def _build_context(hits: list[dict[str, Any]], max_length: int) -> tuple[str, list[dict]]:
    """Build a numbered context string and the matching citation list.

    Each retrieved chunk becomes a `[n]` block tagged with its source so the
    model can cite it. Citations carry the metadata the client needs to link
    an answer back to the originating document.
    """
    blocks: list[str] = []
    citations: list[dict] = []
    used = 0

    for i, hit in enumerate(hits, start=1):
        source = hit.get("source") or hit.get("title") or "unknown"
        text = hit.get("text") or ""
        block = f"[{i}] (source: {source})\n{text}"

        if used + len(block) > max_length and blocks:
            break
        blocks.append(block)
        used += len(block)

        citations.append(
            {
                "ref": i,
                "document_id": hit.get("document_id"),
                "source": source,
                "title": hit.get("title"),
                "department": hit.get("department"),
                "relevance": hit.get("relevance"),
            }
        )

    return "\n\n".join(blocks), citations


class LLMService:
    """Grounded RAG and chat over Ollama."""

    def __init__(
        self, model: str | None = None, base_url: str | None = None
    ) -> None:
        self.model = model or settings.llm_model
        self.base_url = base_url or settings.ollama_base_url
        self.client = ollama.Client(host=self.base_url)

    # ----------------------------------------------------------- primitives

    def _chat(self, messages: list[dict]) -> str:
        response = self.client.chat(model=self.model, messages=messages)
        return response["message"]["content"]

    def _chat_stream(self, messages: list[dict]) -> Iterator[str]:
        response = self.client.chat(model=self.model, messages=messages, stream=True)
        for chunk in response:
            if "message" in chunk and "content" in chunk["message"]:
                yield chunk["message"]["content"]

    # --------------------------------------------------------------- prompts

    def _grounded_messages(
        self, question: str, context: str, history: list[dict] | None = None
    ) -> list[dict]:
        """Assemble the system + history + grounded-question message list."""
        messages: list[dict] = [{"role": "system", "content": settings.assistant_role}]

        if history:
            # Carry prior turns for conversational context. Only role/content.
            for turn in history:
                role = turn.get("role")
                content = turn.get("content")
                if role in {"user", "assistant"} and content:
                    messages.append({"role": role, "content": content})

        user_prompt = f"""Answer the question using ONLY the company documents below.
Rules:
- Cite the documents you use with their bracket numbers, e.g. [1], [2].
- If the documents do not contain the answer, reply exactly that you don't have
  that information in the knowledge base. Do not guess or use outside knowledge.
- Be concise and practical.

Company documents:
{context}

Question: {question}"""

        messages.append({"role": "user", "content": user_prompt})
        return messages

    # ------------------------------------------------------------- answering

    def answer(
        self,
        question: str,
        search_result: dict[str, Any],
        history: list[dict] | None = None,
    ) -> dict[str, Any]:
        """Generate a grounded answer with citations (non-streaming)."""
        hits = search_result.get("hits", [])
        is_relevant = search_result.get("is_relevant", False)

        if not hits or not is_relevant:
            return {
                "answer": NOT_FOUND_MESSAGE,
                "grounded": False,
                "citations": [],
                "top_relevance": search_result.get("top_relevance", 0.0),
            }

        context, citations = _build_context(hits, settings.max_context_length)
        messages = self._grounded_messages(question, context, history)
        answer = self._chat(messages)

        return {
            "answer": answer,
            "grounded": True,
            "citations": citations,
            "top_relevance": search_result.get("top_relevance", 0.0),
        }

    def answer_stream(
        self,
        question: str,
        search_result: dict[str, Any],
        history: list[dict] | None = None,
    ) -> Iterator[str]:
        """Stream a grounded answer as NDJSON lines.

        Emits a `metadata` line (grounded flag + citations), then `content`
        lines, then a `done` line. On any failure, emits an `error` line.
        """
        hits = search_result.get("hits", [])
        is_relevant = search_result.get("is_relevant", False)

        if not hits or not is_relevant:
            yield json.dumps(
                {
                    "type": "metadata",
                    "data": {"grounded": False, "citations": []},
                }
            ) + "\n"
            yield json.dumps({"type": "content", "data": NOT_FOUND_MESSAGE}) + "\n"
            yield json.dumps({"type": "done", "data": None}) + "\n"
            return

        context, citations = _build_context(hits, settings.max_context_length)
        yield json.dumps(
            {
                "type": "metadata",
                "data": {
                    "grounded": True,
                    "citations": citations,
                    "top_relevance": search_result.get("top_relevance", 0.0),
                },
            }
        ) + "\n"

        try:
            messages = self._grounded_messages(question, context, history)
            for chunk in self._chat_stream(messages):
                yield json.dumps({"type": "content", "data": chunk}) + "\n"
            yield json.dumps({"type": "done", "data": None}) + "\n"
        except Exception as exc:  # noqa: BLE001 - surface to client as error event
            logger.exception("Streaming generation failed")
            yield json.dumps({"type": "error", "data": str(exc)}) + "\n"
