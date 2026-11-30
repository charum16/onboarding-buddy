class GuardrailViolation(ValueError):
    """Raised when an input or generated response fails a safety check."""


class InputRejected(GuardrailViolation):
    """The incoming user query is invalid or outside configured limits."""


class OutputRejected(GuardrailViolation):
    """The generated response cannot be safely returned."""
