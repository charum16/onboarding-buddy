from dataclasses import asdict, dataclass
from typing import Any, Protocol


class SimilarityScorer(Protocol):
    def score(self, query: str, passage: str) -> float: ...


@dataclass(frozen=True)
class EvaluationCase:
    question: str
    expected_answer: str
    expected_source: str | None = None


@dataclass(frozen=True)
class CaseResult:
    question: str
    answer: str
    retrieval_hit: bool
    answer_contains_reference: bool
    citation_present: bool


class RAGEvaluator:
    """Small, reproducible offline evaluator for a labelled question set.

    It measures retrieval source hit rate and simple answer/citation checks. These
    are useful baseline metrics, not a substitute for human review or model-based
    faithfulness evaluation.
    """

    def evaluate_case(
        self,
        case: EvaluationCase,
        result: dict[str, Any],
    ) -> CaseResult:
        answer = str(result.get("response", "") or "")
        chunks = result.get("chunks", []) or []
        expected_source = (case.expected_source or "").casefold().strip()
        retrieved_names = [str(chunk.get("doc_name", "")).casefold() for chunk in chunks]
        retrieval_hit = bool(expected_source and any(expected_source in name for name in retrieved_names))
        reference_terms = [term.casefold() for term in case.expected_answer.split() if len(term) >= 4]
        answer_lower = answer.casefold()
        answer_contains_reference = bool(reference_terms) and any(term in answer_lower for term in reference_terms)
        citation_present = "[" in answer and "," in answer and "]" in answer
        return CaseResult(
            question=case.question,
            answer=answer,
            retrieval_hit=retrieval_hit,
            answer_contains_reference=answer_contains_reference,
            citation_present=citation_present,
        )

    def summarize(self, results: list[CaseResult]) -> dict[str, Any]:
        total = len(results)
        if not total:
            return {"cases": 0, "retrieval_hit_rate": 0.0, "reference_term_rate": 0.0, "citation_rate": 0.0}
        return {
            "cases": total,
            "retrieval_hit_rate": round(sum(r.retrieval_hit for r in results) / total, 3),
            "reference_term_rate": round(sum(r.answer_contains_reference for r in results) / total, 3),
            "citation_rate": round(sum(r.citation_present for r in results) / total, 3),
            "results": [asdict(result) for result in results],
        }
