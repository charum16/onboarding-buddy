import pytest

from app.guardrails import InputGuardrail, InputRejected, OutputGuardrail, OutputRejected


def test_input_guardrail_trims_valid_query():
    assert InputGuardrail().validate("  Where is the handbook?  ") == "Where is the handbook?"


def test_input_guardrail_rejects_empty_query():
    with pytest.raises(InputRejected):
        InputGuardrail().validate("  ")


def test_input_guardrail_rejects_oversized_query():
    with pytest.raises(InputRejected):
        InputGuardrail().validate("x" * 4001)


def test_output_guardrail_accepts_matching_citation():
    chunks = [{"doc_name": "handbook.pdf", "page_number": 2, "content": "..."}]
    answer = "Read the handbook [handbook.pdf, 2]."
    assert OutputGuardrail().validate(answer, chunks) == answer


def test_output_guardrail_rejects_missing_citation():
    chunks = [{"doc_name": "handbook.pdf", "page_number": 2, "content": "..."}]
    with pytest.raises(OutputRejected):
        OutputGuardrail().validate("Read the handbook.", chunks)


def test_output_guardrail_rejects_unverified_citation():
    chunks = [{"doc_name": "handbook.pdf", "page_number": 2, "content": "..."}]
    with pytest.raises(OutputRejected):
        OutputGuardrail().validate("See [other.pdf, 8].", chunks)
