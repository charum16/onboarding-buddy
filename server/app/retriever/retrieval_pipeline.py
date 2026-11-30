import json
import logging
import time
from typing import Any, TypedDict

from fastapi.concurrency import run_in_threadpool

from app.guardrails import InputGuardrail, OutputGuardrail
from app.repository.chunk_repo import ChunkRepo
from app.repository.message_repo import MessageRepo
from app.utils.ai_provider import AIProvider
from app.utils.prompts import Prompt

logger = logging.getLogger("onboarding_buddy.rag")


class RetrievalResult(TypedDict):
    response: str
    chunks: list[dict[str, Any]]


class RetrievalPipeline:
    def __init__(self, chunk_repo: ChunkRepo, message_repo: MessageRepo,
                 ai: AIProvider | None = None,
                 input_guardrail: InputGuardrail | None = None,
                 output_guardrail: OutputGuardrail | None = None) -> None:
        self.ai = ai if ai is not None else AIProvider()
        self.prompt = Prompt()
        self.chunk_repo = chunk_repo
        self.message_repo = message_repo
        self.input_guardrail = input_guardrail or InputGuardrail()
        self.output_guardrail = output_guardrail or OutputGuardrail()

    async def run(self, convo_id: int, user_query: str, history_len: int = 10) -> RetrievalResult:
        query = self.input_guardrail.validate(user_query)
        started = time.perf_counter()
        history = await self.message_repo.get_history(convo_id, history_len)
        history_text = json.dumps([message.content for message in history], ensure_ascii=False)

        stage_started = time.perf_counter()
        rephrase_prompt = self.prompt.rephraser(query, history_text)
        rephrased_query = await run_in_threadpool(self.ai.llm, rephrase_prompt)
        if not rephrased_query or rephrased_query.startswith("Error interacting with llm"):
            raise RuntimeError("Unable to reformulate the user query")
        logger.info("rag_stage stage=query_rephrasing duration_ms=%.2f", (time.perf_counter() - stage_started) * 1000)

        stage_started = time.perf_counter()
        relevant_chunks = await self.chunk_repo.retrieve_chunks(rephrased_query, 3)
        logger.info("rag_stage stage=retrieval duration_ms=%.2f retrieved_chunks=%d",
                    (time.perf_counter() - stage_started) * 1000, len(relevant_chunks))

        if not relevant_chunks:
            safe_response = (
                "I couldn't find relevant information in the uploaded documents "
                "to answer that question. Try rephrasing it or adding the relevant guide."
            )
            await self.message_repo.add_message(convo_id, safe_response)
            logger.info("rag_complete conversation_id=%s total_duration_ms=%.2f retrieved_chunks=0 outcome=no_context",
                        convo_id, (time.perf_counter() - started) * 1000)
            return {"response": safe_response, "chunks": []}

        stage_started = time.perf_counter()
        chunks_text = json.dumps(relevant_chunks, ensure_ascii=False)
        augmentation_prompt = self.prompt.augmenter(query, history_text, chunks_text)
        response = await run_in_threadpool(self.ai.llm, augmentation_prompt)
        if not response or response.startswith("Error interacting with llm"):
            raise RuntimeError("Unable to generate an answer")
        logger.warning("DEBUG generated_response=%r", response)
        logger.warning(
            "DEBUG available_citations=%s",
        [
        (chunk.get("doc_name"), chunk.get("page_number"))
        for chunk in relevant_chunks
        ],
        )
        validated_response = self.output_guardrail.validate(response, relevant_chunks)
        logger.info("rag_stage stage=generation_and_output_validation duration_ms=%.2f",
                    (time.perf_counter() - stage_started) * 1000)

        await self.message_repo.add_message(convo_id, validated_response)
        logger.info("rag_complete conversation_id=%s total_duration_ms=%.2f retrieved_chunks=%d",
                    convo_id, (time.perf_counter() - started) * 1000, len(relevant_chunks))
        return {"response": validated_response, "chunks": relevant_chunks}
