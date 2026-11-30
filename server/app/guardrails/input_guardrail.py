from dataclasses import dataclass

from app.guardrails.exceptions import InputRejected


@dataclass(frozen=True)
class InputGuardrailConfig:
    max_characters: int = 4_000


class InputGuardrail:
    """Deterministic request validation; this is not a full prompt-injection detector."""

    def __init__(self, config: InputGuardrailConfig | None = None) -> None:
        self._config = config or InputGuardrailConfig()

    def validate(self, query: str) -> str:
        cleaned = (query or "").strip()
        if not cleaned:
            raise InputRejected("Please enter a question.")
        if len(cleaned) > self._config.max_characters:
            raise InputRejected(
                f"Your question is too long. Maximum length is "
                f"{self._config.max_characters} characters."
            )
        if any(ord(char) < 32 and char not in "\n\t\r" for char in cleaned):
            raise InputRejected("Your question contains unsupported control characters.")
        return cleaned
