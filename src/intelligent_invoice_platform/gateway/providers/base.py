from abc import ABC, abstractmethod

from intelligent_invoice_platform.gateway.schemas import (
    LLMRequest,
    LLMResponse,
)


class BaseLLMProvider(ABC):
    """Common interface for all LLM provider implementations."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the provider identifier."""
        ...

    @abstractmethod
    async def generate(self, request: LLMRequest) -> LLMResponse:
        """Generate a response from the LLM provider."""
        ...