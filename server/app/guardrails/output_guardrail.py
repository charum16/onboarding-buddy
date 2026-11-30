
import re
from dataclasses import dataclass
from typing import Any

from app.guardrails.exceptions import OutputRejected


_CITATION_PATTERN = re.compile(r"\[\s*([^,\]]+?)\s*,\s*(\d+)\s*\]")

# Only recognize clear, document-related abstentions.
# This avoids allowing arbitrary uncited answers through the guardrail.
_ABSTENTION_PREFIXES = (
    "i am sorry, but the provided documents do not contain",
    "the provided documents do not contain",
    "the retrieved documents do not contain",
    "the available documents do not contain",
    "the retrieved context does not contain",
    "i couldn't find relevant information in the uploaded documents",
    "i could not find relevant information in the uploaded documents",
    "i couldn't find relevant information in the provided documents",
    "i could not find relevant information in the provided documents",
    "the documents do not provide enough information",
    "there is not enough information in the provided documents",
    "the provided information is insufficient to answer",
)


@dataclass(frozen=True)
class OutputGuardrailConfig:
    require_citation_when_sources_exist: bool = True
    reject_unknown_citations: bool = True
    max_response_characters: int = 12_000


class OutputGuardrail:
    """Validates response length and citations against retrieved passages.

    Explicit document-related abstentions are allowed without citations.
    Factual answers still require citations when retrieved sources exist.
    """

    def __init__(self, config: OutputGuardrailConfig | None = None) -> None:
        self._config = config or OutputGuardrailConfig()

    @staticmethod
    def _is_explicit_abstention(answer: str) -> bool:
        normalized = " ".join(answer.casefold().split())
        return any(
            normalized.startswith(prefix)
            for prefix in _ABSTENTION_PREFIXES
        )

    def validate(
        self,
        response: str | None,
        chunks: list[dict[str, Any]],
    ) -> str:
        answer = (response or "").strip()

        if not answer:
            raise OutputRejected(
                "The assistant could not generate a response. Please try again."
            )

        if len(answer) > self._config.max_response_characters:
            raise OutputRejected(
                "The generated response exceeded the allowed length."
            )

        available_sources = {
            (
                str(chunk.get("doc_name", "")).strip().casefold(),
                int(chunk.get("page_number", 0)),
            )
            for chunk in chunks
        }

        citations = [
            (match.group(1).strip().casefold(), int(match.group(2)))
            for match in _CITATION_PATTERN.finditer(answer)
        ]

        # Even abstentions cannot contain fabricated citations.
        if self._config.reject_unknown_citations:
            unknown = [
                citation
                for citation in citations
                if citation not in available_sources
            ]

            if unknown:
                raise OutputRejected(
                    "The generated answer included a citation that "
                    "could not be verified. Please try again."
                )

        # Permit a clear abstention without a citation.
        if self._is_explicit_abstention(answer) and not citations:
            return answer

        # All other answers must cite retrieved material.
        if (
            chunks
            and self._config.require_citation_when_sources_exist
            and not citations
        ):
            raise OutputRejected(
                "I found potentially relevant material but could not "
                "produce a properly cited answer. Please rephrase your "
                "question or try again."
            )

        return answer
